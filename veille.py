"""Veille juridique : conversion des alertes par courriel en flux Atom.

Le script lit sa configuration dans des variables d'environnement.
Aucun identifiant n'est écrit dans le code.

Variables obligatoires :
    IMAP_ADRESSE          adresse de la boîte qui reçoit les alertes
    IMAP_MOT_DE_PASSE     mot de passe d'application de cette boîte
    SUPABASE_URL          adresse du projet Supabase
    SUPABASE_CLE_SECRETE  clé secrète du projet Supabase

Variable facultative :
    IMAP_SERVEUR          serveur IMAP (imap.gmail.com par défaut)
"""

import argparse
import email
import email.utils
from datetime import datetime, timezone
import imaplib
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

SERVEUR_PAR_DEFAUT = "imap.gmail.com"
VARIABLES_OBLIGATOIRES = (
    "IMAP_ADRESSE",
    "IMAP_MOT_DE_PASSE",
    "SUPABASE_URL",
    "SUPABASE_CLE_SECRETE",
)


def lire_configuration():
    """Retourne la configuration lue dans les variables d'environnement.

    Le script s'arrête avec un message si une variable obligatoire manque.
    """
    manquantes = [nom for nom in VARIABLES_OBLIGATOIRES if not os.environ.get(nom)]
    if manquantes:
        sys.exit(f"Variables d'environnement manquantes : {', '.join(manquantes)}")

    return {
        "adresse": os.environ["IMAP_ADRESSE"],
        "mot_de_passe": os.environ["IMAP_MOT_DE_PASSE"],
        "serveur": os.environ.get("IMAP_SERVEUR", SERVEUR_PAR_DEFAUT),
        "supabase_url": os.environ["SUPABASE_URL"].rstrip("/"),
        "supabase_cle": os.environ["SUPABASE_CLE_SECRETE"],
    }


def requete_supabase(configuration, methode, chemin, donnees=None, preferences=None):
    """Envoie une requête à l'API REST de Supabase et retourne la réponse JSON.

    chemin : partie de l'adresse après /rest/v1/, par exemple « etat_lecture ».
    donnees : objet Python envoyé en JSON, ou None.
    preferences : valeur de l'en-tête Prefer, ou None.
    """
    adresse = f"{configuration['supabase_url']}/rest/v1/{chemin}"
    entetes = {
        # La clé secrète va dans l'en-tête apikey, selon la documentation de Supabase.
        "apikey": configuration["supabase_cle"],
        "Content-Type": "application/json",
    }
    if preferences:
        entetes["Prefer"] = preferences

    corps = json.dumps(donnees).encode() if donnees is not None else None
    requete = urllib.request.Request(adresse, data=corps, headers=entetes, method=methode)
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        contenu = reponse.read()
    return json.loads(contenu) if contenu else None


def lire_etat(configuration):
    """Retourne l'état de lecture de la boîte, ou None s'il n'existe pas encore."""
    adresse = urllib.parse.quote(configuration["adresse"])
    lignes = requete_supabase(
        configuration, "GET",
        f"etat_lecture?adresse=eq.{adresse}&select=uidvalidity,dernier_uid",
    )
    return lignes[0] if lignes else None


def enregistrer_etat(configuration, uidvalidity, dernier_uid):
    """Crée ou met à jour l'état de lecture de la boîte."""
    requete_supabase(
        configuration, "POST", "etat_lecture",
        donnees={
            "adresse": configuration["adresse"],
            "uidvalidity": uidvalidity,
            "dernier_uid": dernier_uid,
            "mis_a_jour_le": datetime.now(timezone.utc).isoformat(),
        },
        # Si la ligne existe déjà, elle est mise à jour au lieu d'être refusée.
        preferences="resolution=merge-duplicates",
    )


def lire_nouvelles_alertes(configuration, etat):
    """Retourne la valeur UIDVALIDITY et les courriels non encore traités.

    etat : état de lecture enregistré, ou None. Si la valeur UIDVALIDITY
    a changé, les anciens UID ne sont plus valides et la lecture reprend
    depuis le début.

    La boîte est ouverte en lecture seule : aucun courriel n'est modifié,
    déplacé ni marqué comme lu. Chaque courriel est un couple (UID, message).
    """
    # Sans contexte explicite, imaplib ne vérifie pas le certificat du serveur.
    contexte = ssl.create_default_context()
    with imaplib.IMAP4_SSL(
        configuration["serveur"], 993, ssl_context=contexte, timeout=30
    ) as connexion:
        connexion.login(configuration["adresse"], configuration["mot_de_passe"])
        connexion.select("INBOX", readonly=True)

        reponse = connexion.response("UIDVALIDITY")[1][0]
        uidvalidity = int(reponse)

        if etat and etat["uidvalidity"] == uidvalidity:
            dernier_uid = etat["dernier_uid"]
        else:
            dernier_uid = 0

        _, donnees = connexion.uid("search", None, f"UID {dernier_uid + 1}:*")
        uids = [int(uid) for uid in donnees[0].split()]
        # Une plage « n:* » renvoie toujours au moins le dernier courriel,
        # même si son UID est inférieur à n. Le filtre l'écarte.
        uids = [uid for uid in uids if uid > dernier_uid]

        courriels = []
        for uid in uids:
            # BODY.PEEK lit le courriel sans le marquer comme lu.
            _, contenu = connexion.uid("fetch", str(uid), "(BODY.PEEK[])")
            courriels.append((uid, email.message_from_bytes(contenu[0][1])))

    return uidvalidity, dernier_uid, courriels


def extraire_html(message):
    """Retourne la partie HTML d'un courriel, décodée en texte, ou None."""
    partie = message.get_body(preferencelist=("html",)) if hasattr(message, "get_body") else None
    if partie is None:
        for sous_partie in message.walk():
            if sous_partie.get_content_type() == "text/html":
                partie = sous_partie
                break
    if partie is None:
        return None
    contenu = partie.get_payload(decode=True)
    jeu = partie.get_content_charset() or "utf-8"
    return contenu.decode(jeu, errors="replace")


# Mots qui signalent un lien de service, et non une nouveauté.
MOTS_DE_SERVICE = ("unsubscribe", "désabonn", "desabonn", "preferences", "préférences")


def analyseur_generique(html):
    """Retourne chaque lien du courriel comme une nouveauté (titre, lien).

    Cet analyseur sert à tester la chaîne. Chaque base de données aura
    son propre analyseur, écrit à partir d'une alerte réelle.
    """
    soupe = BeautifulSoup(html, "html.parser")
    nouveautes = []
    for balise in soupe.find_all("a", href=True):
        titre = balise.get_text(" ", strip=True)
        lien = balise["href"]
        if not titre or not lien.startswith("http"):
            continue
        if any(mot in (titre + lien).lower() for mot in MOTS_DE_SERVICE):
            continue
        nouveautes.append({"titre": titre, "lien": lien})
    return nouveautes


def analyseur_par_intertitres(html):
    """Retourne une nouveauté par intertitre (h2 ou h4) qui est suivi d'un lien.

    Le titre est le texte de l'intertitre. Le lien est le premier lien web
    qui le suit, avant l'intertitre suivant. Un intertitre sans lien est écarté.
    """
    soupe = BeautifulSoup(html, "html.parser")
    nouveautes = []
    for intertitre in soupe.find_all(["h2", "h4"]):
        titre = intertitre.get_text(" ", strip=True)
        for element in intertitre.find_all_next(["a", "h2", "h4"]):
            if element.name in ("h2", "h4"):
                break
            lien = element.get("href", "")
            if lien.startswith("http"):
                nouveautes.append({"titre": titre, "lien": lien})
                break
    return nouveautes


# Analyseur à utiliser selon l'adresse de l'expéditeur.
# Chaque base de données s'ajoute ici avec son propre analyseur.
ANALYSEURS = {
    "hugo.bernier@umontreal.ca": ("Test", analyseur_generique),
}

# Analyseurs disponibles par nom, pour tester un fichier .eml avec --analyseur.
ANALYSEURS_PAR_NOM = {
    "generique": analyseur_generique,
    "intertitres": analyseur_par_intertitres,
}


def defaire_safelinks(lien):
    """Retourne le vrai lien caché dans un lien Safe Links de Microsoft.

    Une boîte Microsoft 365 peut remplacer chaque lien par un lien de
    vérification qui contient le vrai lien dans le paramètre « url ».
    Un autre lien est retourné tel quel.
    """
    parties = urllib.parse.urlsplit(lien)
    if parties.hostname and parties.hostname.endswith("safelinks.protection.outlook.com"):
        return urllib.parse.parse_qs(parties.query).get("url", [lien])[0]
    return lien


def extraire_nouveautes(uid, message, impose=None):
    """Retourne les nouveautés d'un courriel, ou None si aucun analyseur ne convient.

    impose : couple (base de données, analyseur) à utiliser au lieu de celui
    de l'expéditeur, ou None.
    """
    if impose:
        base_de_donnees, analyseur = impose
    else:
        _, expediteur = email.utils.parseaddr(message["From"])
        if expediteur.lower() not in ANALYSEURS:
            return None
        base_de_donnees, analyseur = ANALYSEURS[expediteur.lower()]

    html = extraire_html(message)
    if html is None:
        return []
    date_courriel = email.utils.parsedate_to_datetime(message["Date"]).isoformat()

    # Un même lien peut apparaître plusieurs fois dans un courriel :
    # seule sa première occurrence est conservée.
    nouveautes = {}
    for nouveaute in analyseur(html):
        nouveaute["lien"] = defaire_safelinks(nouveaute["lien"])
        nouveautes.setdefault(nouveaute["lien"], nouveaute)

    return [
        {
            "base_de_donnees": base_de_donnees,
            "titre": nouveaute["titre"],
            "lien": nouveaute["lien"],
            "date_courriel": date_courriel,
            "uid_courriel": uid,
        }
        for nouveaute in nouveautes.values()
    ]


def enregistrer_nouveautes(configuration, nouveautes):
    """Ajoute les nouveautés dans Supabase. Un lien déjà connu est ignoré."""
    if nouveautes:
        requete_supabase(
            configuration, "POST", "nouveautes?on_conflict=lien",
            donnees=nouveautes,
            preferences="resolution=ignore-duplicates",
        )


def tester_fichier(chemin, nom_analyseur=None):
    """Affiche les nouveautés extraites d'un fichier .eml local.

    Ce mode n'utilise ni Gmail ni Supabase. Il sert à écrire un analyseur
    sur le Mac. Son affichage ne paraît dans aucun journal public.
    """
    with open(chemin, "rb") as fichier:
        message = email.message_from_binary_file(fichier)
    impose = None
    if nom_analyseur:
        impose = ("Test", ANALYSEURS_PAR_NOM[nom_analyseur])
    nouveautes = extraire_nouveautes(0, message, impose)
    if nouveautes is None:
        print(f"Aucun analyseur pour l'expéditeur : {message['From']}")
        return
    print(f"{len(nouveautes)} nouveautés :")
    for nouveaute in nouveautes:
        print(f"- {nouveaute['titre']}")
        print(f"  {nouveaute['lien']}")


def main():
    parametres = argparse.ArgumentParser(description="Veille juridique")
    parametres.add_argument("--eml", help="Fichier .eml local à analyser, sans Gmail ni Supabase")
    parametres.add_argument(
        "--analyseur", choices=ANALYSEURS_PAR_NOM,
        help="Analyseur à utiliser avec --eml, au lieu de celui de l'expéditeur",
    )
    arguments = parametres.parse_args()
    if arguments.eml:
        tester_fichier(arguments.eml, arguments.analyseur)
        return

    configuration = lire_configuration()
    etat = lire_etat(configuration)
    uidvalidity, dernier_uid, courriels = lire_nouvelles_alertes(configuration, etat)

    # Les journaux peuvent être publics : seuls l'UID, l'expéditeur et des nombres
    # sont affichés, jamais l'objet, le contenu ni les nouveautés d'une alerte.
    print(f"UIDVALIDITY : {uidvalidity}")
    print(f"Lecture à partir de l'UID : {dernier_uid + 1}")
    print(f"Nouveaux courriels : {len(courriels)}")

    for uid, message in sorted(courriels, key=lambda courriel: courriel[0]):
        nouveautes = extraire_nouveautes(uid, message)
        if nouveautes is None:
            # L'état s'arrête avant ce courriel : il sera relu quand
            # son analyseur existera.
            print(f"  UID {uid} : {message['From']} : aucun analyseur, lecture arrêtée")
            break
        enregistrer_nouveautes(configuration, nouveautes)
        print(f"  UID {uid} : {message['From']} : {len(nouveautes)} nouveautés")
        dernier_uid = uid

    enregistrer_etat(configuration, uidvalidity, dernier_uid)
    print(f"État enregistré : dernier UID traité = {dernier_uid}")


if __name__ == "__main__":
    main()
