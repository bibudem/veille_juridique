"""Veille juridique : conversion des alertes par courriel en flux Atom.

Le script lit sa configuration dans des variables d'environnement.
Aucun identifiant n'est écrit dans le code.

Variables obligatoires :
    IMAP_ADRESSE        adresse de la boîte qui reçoit les alertes
    IMAP_MOT_DE_PASSE   mot de passe d'application de cette boîte

Variable facultative :
    IMAP_SERVEUR        serveur IMAP (imap.gmail.com par défaut)
"""

import argparse
import email
import imaplib
import os
import ssl
import sys

SERVEUR_PAR_DEFAUT = "imap.gmail.com"
VARIABLES_OBLIGATOIRES = ("IMAP_ADRESSE", "IMAP_MOT_DE_PASSE")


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
    }


def lire_nouvelles_alertes(configuration, dernier_uid):
    """Retourne la valeur UIDVALIDITY et les courriels dont l'UID dépasse dernier_uid.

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

    return uidvalidity, courriels


def main():
    analyseur = argparse.ArgumentParser(description="Veille juridique")
    analyseur.add_argument(
        "--depuis-uid", type=int, default=0,
        help="UID du dernier courriel déjà traité (0 par défaut : tous les courriels)",
    )
    arguments = analyseur.parse_args()

    configuration = lire_configuration()
    uidvalidity, courriels = lire_nouvelles_alertes(configuration, arguments.depuis_uid)

    # Les journaux peuvent être publics : seuls l'UID et l'expéditeur sont affichés,
    # jamais l'objet ni le contenu d'une alerte.
    print(f"UIDVALIDITY : {uidvalidity}")
    print(f"Nouveaux courriels : {len(courriels)}")
    for uid, message in courriels:
        print(f"  UID {uid} : {message['From']}")


if __name__ == "__main__":
    main()
