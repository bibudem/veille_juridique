"""Conversion de courriels .eml en flux Atom, pour un test de lecture.

Chaque fichier .eml du dossier devient une entrée du flux :
- titre : objet du courriel;
- lien : premier lien de la partie HTML;
- date : date du courriel;
- contenu : partie HTML du courriel.

Utilisation :
    python3 eml_vers_atom.py
Le flux est écrit dans flux_test.atom, dans le même dossier.
"""

import email
import hashlib
from datetime import datetime, timezone
from email import policy
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

DOSSIER = Path(__file__).parent
SORTIE = DOSSIER / "flux_test.atom"
ATOM = "http://www.w3.org/2005/Atom"


class PremierLien(HTMLParser):
    """Repère le premier lien d'une page HTML."""

    def __init__(self):
        super().__init__()
        self.lien = None

    def handle_starttag(self, tag, attrs):
        if tag == "a" and self.lien is None:
            self.lien = dict(attrs).get("href")


def lire_courriel(chemin):
    """Retourne les éléments d'une entrée à partir d'un fichier .eml."""
    with open(chemin, "rb") as fichier:
        message = email.message_from_binary_file(fichier, policy=policy.default)
    partie_html = message.get_body(preferencelist=("html", "plain"))
    contenu = partie_html.get_content() if partie_html else ""
    analyseur = PremierLien()
    analyseur.feed(contenu)
    return {
        "titre": str(message["Subject"] or chemin.stem),
        "lien": analyseur.lien,
        "date": parsedate_to_datetime(message["Date"]),
        "contenu": contenu,
        "identifiant": str(message["Message-ID"] or chemin.name),
    }


def ecrire_flux(entrees):
    """Écrit le flux Atom à partir de la liste des entrées."""
    ET.register_namespace("", ATOM)
    flux = ET.Element(f"{{{ATOM}}}feed")
    ET.SubElement(flux, f"{{{ATOM}}}title").text = "Veille juridique : test"
    ET.SubElement(flux, f"{{{ATOM}}}id").text = "urn:veille-juridique:test"
    ET.SubElement(flux, f"{{{ATOM}}}updated").text = datetime.now(timezone.utc).isoformat()
    auteur = ET.SubElement(flux, f"{{{ATOM}}}author")
    ET.SubElement(auteur, f"{{{ATOM}}}name").text = "Veille juridique"
    for entree in sorted(entrees, key=lambda e: e["date"], reverse=True):
        element = ET.SubElement(flux, f"{{{ATOM}}}entry")
        ET.SubElement(element, f"{{{ATOM}}}title").text = entree["titre"]
        empreinte = hashlib.sha1(entree["identifiant"].encode()).hexdigest()
        ET.SubElement(element, f"{{{ATOM}}}id").text = f"urn:sha1:{empreinte}"
        ET.SubElement(element, f"{{{ATOM}}}updated").text = entree["date"].isoformat()
        if entree["lien"]:
            ET.SubElement(element, f"{{{ATOM}}}link", href=entree["lien"])
        contenu = ET.SubElement(element, f"{{{ATOM}}}content", type="html")
        contenu.text = entree["contenu"]
    ET.ElementTree(flux).write(SORTIE, encoding="utf-8", xml_declaration=True)


def main():
    fichiers = sorted(DOSSIER.glob("*.eml"))
    if not fichiers:
        print("Aucun fichier .eml dans le dossier.")
        return
    entrees = [lire_courriel(f) for f in fichiers]
    ecrire_flux(entrees)
    print(f"{len(entrees)} entrée(s) écrite(s) dans {SORTIE.name}.")


if __name__ == "__main__":
    main()
