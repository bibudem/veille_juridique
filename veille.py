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

import email
from datetime import datetime, timezone
import imaplib
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request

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


def main():
    configuration = lire_configuration()
    etat = lire_etat(configuration)
    uidvalidity, dernier_uid, courriels = lire_nouvelles_alertes(configuration, etat)

    # Les journaux peuvent être publics : seuls l'UID et l'expéditeur sont affichés,
    # jamais l'objet ni le contenu d'une alerte.
    print(f"UIDVALIDITY : {uidvalidity}")
    print(f"Lecture à partir de l'UID : {dernier_uid + 1}")
    print(f"Nouveaux courriels : {len(courriels)}")
    for uid, message in courriels:
        print(f"  UID {uid} : {message['From']}")

    if courriels:
        dernier_uid = max(uid for uid, _ in courriels)
    enregistrer_etat(configuration, uidvalidity, dernier_uid)
    print(f"État enregistré : dernier UID traité = {dernier_uid}")


if __name__ == "__main__":
    main()
