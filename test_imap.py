"""Test de connexion à un serveur IMAP.

Le test vérifie, dans l'ordre :
1. l'accès réseau au serveur, en connexion chiffrée (TLS);
2. les méthodes d'authentification annoncées par le serveur;
3. facultativement, l'authentification par mot de passe et la lecture
   de la boîte de réception, en lecture seule.

Aucun courriel n'est modifié, déplacé ni marqué comme lu.

Utilisation :
    python3 test_imap.py --serveur imap.example.org
    python3 test_imap.py --serveur imap.example.org --port 993
"""

import argparse
import getpass
import imaplib
import socket
import ssl
import sys


def demander_oui_non(question):
    """Pose une question et retourne True pour O, False pour N."""
    while True:
        reponse = input(f"{question} (O/N) ").strip().upper()
        if reponse in ("O", "N"):
            return reponse == "O"
        print("Répondre O ou N.")


def tester_acces(serveur, port):
    """Ouvre une connexion TLS et affiche les capacités du serveur."""
    print(f"\n1. Accès réseau à {serveur}:{port}")
    contexte = ssl.create_default_context()
    try:
        connexion = imaplib.IMAP4_SSL(serveur, port, ssl_context=contexte, timeout=15)
    except ssl.SSLCertVerificationError as erreur:
        print(f"   Échec : {erreur}")
        print("   Python ne trouve pas les certificats racines pour vérifier le serveur.")
        print("   Sur macOS, exécuter « Install Certificates.command » dans le dossier de Python,")
        print("   sous Applications.")
        return None
    except (socket.gaierror, socket.timeout, ConnectionRefusedError, OSError) as erreur:
        print(f"   Échec : {erreur}")
        print("   Vérifier le nom du serveur, le port et la connexion au réseau ou au RPV.")
        return None
    print("   Réussi : connexion chiffrée établie.")

    print("\n2. Méthodes d'authentification annoncées")
    capacites = [c.decode() if isinstance(c, bytes) else c for c in connexion.capabilities]
    methodes = [c.removeprefix("AUTH=") for c in capacites if c.startswith("AUTH=")]
    print(f"   {', '.join(methodes) if methodes else 'aucune méthode AUTH= annoncée'}")
    if "XOAUTH2" in methodes:
        print("   XOAUTH2 : le serveur accepte l'authentification OAuth 2.0.")
    if "LOGINDISABLED" in capacites:
        print("   LOGINDISABLED : l'authentification par mot de passe est refusée.")
    return connexion


def tester_authentification(connexion):
    """Tente une authentification par mot de passe et lit la boîte de réception."""
    print("\n3. Authentification par mot de passe")
    utilisateur = input("   Nom d'utilisateur : ").strip()
    mot_de_passe = getpass.getpass("   Mot de passe (non affiché) : ")
    try:
        connexion.login(utilisateur, mot_de_passe)
    except imaplib.IMAP4.error as erreur:
        print(f"   Échec : {erreur}")
        print("   Le serveur exige probablement OAuth 2.0. Une demande aux TI est nécessaire.")
        return
    print("   Réussi : authentification acceptée.")

    print("\n4. Lecture de la boîte de réception (lecture seule)")
    statut, donnees = connexion.select("INBOX", readonly=True)
    if statut == "OK":
        print(f"   Réussi : {donnees[0].decode()} messages dans INBOX.")
    else:
        print(f"   Échec : {donnees}")


def main():
    analyseur = argparse.ArgumentParser(description="Test de connexion IMAP")
    analyseur.add_argument("--serveur", required=True, help="Nom du serveur IMAP")
    analyseur.add_argument("--port", type=int, default=993, help="Port IMAP sur TLS (993 par défaut)")
    arguments = analyseur.parse_args()

    connexion = tester_acces(arguments.serveur, arguments.port)
    if connexion is None:
        sys.exit(1)

    try:
        if demander_oui_non("\nTester l'authentification par mot de passe?"):
            tester_authentification(connexion)
    finally:
        try:
            connexion.logout()
        except imaplib.IMAP4.error:
            pass
    print("\nTest terminé.")


if __name__ == "__main__":
    main()
