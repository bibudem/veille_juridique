"""Maquette de l'Infolettre de la veille informationnelle, produite à partir d'une copie du flux Atom.

Usage : python3 infolettre.py flux.atom AAAA-MM-JJ sortie.html [autre_sortie.html] [--mots=mot1,mot2]
"""
import datetime
import html
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

NS = {"a": "http://www.w3.org/2005/Atom"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DECISIONS = {"Accordées": "succes", "Rejetées": "neutre"}

# Couleurs et typographie de GitHub Primer (thème clair).
TEXTE = "#1f2328"
DISCRET = "#59636e"
LIEN = "#0969da"
BORDURE = "#d1d9e0"
FOND_ENTETE = "#f6f8fa"
COMPTEUR = "#eff1f3"
SUCCES = "#1a7f37"
POLICE = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def insecables(texte):
    """Rend insécables les espaces avant « : ? ! » et après les guillemets."""
    for avant, apres in ((" :", " :"), (" ?", " ?"), (" !", " !"),
                         (" »", " »"), ("« ", "« ")):
        texte = texte.replace(avant, apres)
    return texte


def lire_flux(chemin, jour):
    """Retourne les alertes du flux reçues le jour donné, sans les entrées de test."""
    racine = ET.parse(chemin).getroot()
    alertes = []
    for entree in racine.findall("a:entry", NS):
        source = entree.find("a:category", NS).get("term")
        recue = datetime.date.fromisoformat(entree.findtext("a:updated", namespaces=NS)[:10])
        if source == "Test" or recue != jour:
            continue
        paragraphes = re.findall(r"<p>(.*?)</p>", entree.findtext("a:content", namespaces=NS))
        contexte = paragraphes[0] if paragraphes and not paragraphes[0].startswith("Source") else ""
        parties = [p for p in html.unescape(contexte).split(" · ") if p and not ISO.match(p)]
        alertes.append({
            "titre": entree.findtext("a:title", namespaces=NS),
            "lien": entree.find("a:link", NS).get("href"),
            "source": source,
            "parties": parties,
        })
    return alertes


def normaliser(texte):
    """Met en minuscules et retire les accents, comme la fonction Edge du flux."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def filtrer(alertes, mots_cles):
    """Garde les alertes dont le titre contient au moins un mot clé."""
    retenues = []
    for alerte in alertes:
        trouves = [mot for mot in mots_cles if normaliser(mot) in normaliser(alerte["titre"])]
        if trouves:
            retenues.append({**alerte, "mots": trouves})
    return retenues


def etiquette(texte):
    """Étiquette Primer (Label) grise, pour un mot clé retenu."""
    couleur, bordure = DISCRET, BORDURE
    return (f'<span style="display:inline-block;padding:0 7px;border:1px solid {bordure};'
            f'border-radius:2em;color:{couleur};font-size:12px;font-weight:500;'
            f'line-height:18px;vertical-align:middle;">{html.escape(texte)}</span>')


def ligne_contexte(alerte):
    texte = " · ".join(
        f'<span style="color:{SUCCES};font-weight:600;">{html.escape(p)}</span>'
        if DECISIONS.get(p) == "succes" else html.escape(p)
        for p in alerte["parties"])
    etiquettes = [etiquette(mot) for mot in alerte.get("mots", [])]
    return " ".join(morceau for morceau in [texte, *etiquettes] if morceau)


def boite(source, liste):
    """Boîte Primer (Box) : en-tête avec la source et son compteur, puis une ligne par alerte."""
    lignes = "".join(
        f'<tr><td style="padding:12px 16px;border-top:1px solid {BORDURE};">'
        f'<a href="{html.escape(n["lien"])}" style="color:{LIEN};font-size:14px;font-weight:600;'
        f'line-height:20px;text-decoration:none;">{html.escape(insecables(n["titre"]))}</a>'
        f'<div style="color:{DISCRET};font-size:12px;line-height:18px;margin-top:4px;">'
        f'{ligne_contexte(n)}</div></td></tr>'
        for n in liste)
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="border:1px solid {BORDURE};border-radius:6px;border-collapse:separate;'
        f'margin-top:16px;background:#ffffff;">'
        f'<tr><td style="padding:12px 16px;background:{FOND_ENTETE};border-radius:6px 6px 0 0;'
        f'font-size:14px;font-weight:600;line-height:20px;color:{TEXTE};">{html.escape(source)} '
        f'<span style="display:inline-block;padding:0 6px;border-radius:2em;background:{COMPTEUR};'
        f'font-size:12px;font-weight:500;line-height:18px;color:{TEXTE};">{len(liste)}</span>'
        f'</td></tr>{lignes}</table>')


def produire(alertes, jour, mots_cles=()):
    sources = {}
    for alerte in alertes:
        sources.setdefault(alerte["source"], []).append(alerte)
    date = f"{JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]} {jour.year}"
    nombre = f"{len(alertes)} alerte" + ("s" if len(alertes) > 1 else "")
    boites = "".join(boite(source, liste) for source, liste in sources.items())

    return f"""<!DOCTYPE html>
<html lang="fr-CA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Infolettre de la veille informationnelle · {html.escape(date)}</title>
</head>
<body style="margin:0;padding:0;background:#ffffff;font-family:{POLICE};color:{TEXTE};">
<div style="max-width:600px;margin:0 auto;padding:24px 16px 40px;">
<h1 style="margin:0;font-size:20px;font-weight:600;line-height:30px;color:{TEXTE};">Infolettre de la veille informationnelle</h1>
<div style="font-size:14px;line-height:20px;color:{DISCRET};">{date} · {nombre}</div>
{boites}
<div style="margin-top:24px;font-size:12px;line-height:18px;color:{DISCRET};">
<a href="profil_de_veille.html" style="color:{LIEN};text-decoration:none;">Modifier votre profil</a> · <a href="#" style="color:{LIEN};text-decoration:none;">Se désabonner</a>
</div>
</div>
</body>
</html>
"""


if __name__ == "__main__":
    arguments = [a for a in sys.argv[1:] if not a.startswith("--mots=")]
    mots_cles = [m.strip() for a in sys.argv[1:] if a.startswith("--mots=")
                 for m in a[len("--mots="):].split(",") if m.strip()]
    flux, jour, *sorties = arguments
    jour = datetime.date.fromisoformat(jour)
    alertes = lire_flux(flux, jour)
    if mots_cles:
        alertes = filtrer(alertes, mots_cles)
    page = produire(alertes, jour, mots_cles)
    for sortie in sorties:
        with open(sortie, "w", encoding="utf-8") as fichier:
            fichier.write(page)
    print("ok", len(page))
