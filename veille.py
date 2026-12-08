"""Veille juridique : conversion des alertes par courriel en flux Atom.

Le script lit sa configuration dans des variables d'environnement.
Aucun identifiant n'est écrit dans le code.

Variables obligatoires :
    IMAP_ADRESSE        adresse de la boîte qui reçoit les alertes
    IMAP_MOT_DE_PASSE   mot de passe d'application de cette boîte

Variable facultative :
    IMAP_SERVEUR        serveur IMAP (imap.gmail.com par défaut)
"""

import os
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


def main():
    configuration = lire_configuration()
    print(f"Boîte : {configuration['adresse']} sur {configuration['serveur']}")


if __name__ == "__main__":
    main()
