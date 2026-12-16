"""Une interface par fichier .drawio.svg : l'image réelle à gauche, le schéma modifiable à droite.

Chaque portion de l'interface a un titre, sur l'image et sur le schéma.
Le schéma montre une seule instance de chaque élément répété.

Usage : python3 interfaces.py DOSSIER_DES_IMAGES DOSSIER_DE_SORTIE
"""
import base64
import html
import io
import os
import sys

from PIL import Image

TEXTE, DISCRET, LIEN, BORDURE, FOND, VERT = "#1f2328", "#59636e", "#0969da", "#d1d9e0", "#f6f8fa", "#1f883d"
POLICE = "Helvetica, Arial, sans-serif"
MARGE, LARGEUR_IMAGE, ECART = 20, 560, 40
X_SCHEMA = MARGE + LARGEUR_IMAGE + ECART
Y_CONTENU = 70
Y_IMAGE = Y_CONTENU + 22

# Styles draw.io de chaque genre d'élément.
STYLES = {
    "legende": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=0;fontSize=11;fontStyle=1;fontColor={DISCRET};",
    "cadre": f"rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={DISCRET};fontColor={DISCRET};align=left;spacingLeft=12;fontSize=12;",
    "zone": f"rounded=0;whiteSpace=wrap;html=1;fillColor={FOND};strokeColor={BORDURE};fontColor={TEXTE};align=left;spacingLeft=8;fontSize=12;",
    "texte": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=8;fontSize=12;fontColor={TEXTE};",
    "gras": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=8;fontSize=13;fontStyle=1;fontColor={TEXTE};",
    "titre": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=8;fontSize=16;fontStyle=1;fontColor={TEXTE};",
    "note": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontColor={DISCRET};",
    "lien": f"text;html=1;align=left;verticalAlign=middle;spacingLeft=8;fontSize=12;fontStyle=1;fontColor={LIEN};",
    "etiquette": f"rounded=1;arcSize=50;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={BORDURE};fontColor={DISCRET};fontSize=11;",
    "bouton": f"rounded=1;arcSize=15;whiteSpace=wrap;html=1;fillColor={FOND};strokeColor={BORDURE};fontColor={TEXTE};fontSize=12;",
    "primaire": f"rounded=1;arcSize=15;whiteSpace=wrap;html=1;fillColor={VERT};strokeColor={VERT};fontColor=#ffffff;fontSize=12;",
}

# Pour chaque interface : titre, image, portions de l'image (début et fin en fraction de la largeur), schéma.
INTERFACES = {
    "interface_infolettre": ("Infolettre", "reel_infolettre.png", [], [
        ("legende", 0, 0, 560, 18, "En-tête"),
        ("cadre", 0, 22, 560, 56, ""),
        ("titre", 0, 28, 560, 24, "Infolettre de la veille informationnelle"),
        ("note", 0, 52, 560, 20, "Jour et date · nombre d'alertes"),
        ("legende", 0, 94, 560, 18, "Source"),
        ("zone", 0, 116, 560, 34, "Nom de la source · nombre d'alertes"),
        ("legende", 0, 166, 560, 18, "Alerte"),
        ("cadre", 0, 188, 560, 60, ""),
        ("lien", 0, 194, 560, 20, "Titre de l'alerte, lien vers le document"),
        ("note", 0, 216, 400, 20, "Contexte : rubrique · domaine · auteur · décision"),
        ("etiquette", 420, 218, 120, 18, "Mot clé retenu"),
        ("legende", 0, 264, 560, 18, "Pied de page"),
        ("cadre", 0, 286, 560, 36, ""),
        ("lien", 0, 294, 560, 20, "Modifier votre profil · Se désabonner"),
    ]),
    "interface_profil": ("Profil de veille", "reel_profil.png", [], [
        ("legende", 0, 0, 560, 18, "En-tête"),
        ("cadre", 0, 22, 560, 40, ""),
        ("titre", 0, 28, 560, 28, "Profil de veille"),
        ("legende", 0, 78, 560, 18, "Mots clés"),
        ("cadre", 0, 100, 560, 124, ""),
        ("etiquette", 8, 110, 110, 20, "Mot clé ×"),
        ("cadre", 8, 140, 432, 30, "Nouveau mot clé"),
        ("bouton", 450, 140, 102, 30, "Ajouter"),
        ("zone", 8, 180, 544, 32, "Aperçu : alertes retenues pour une journée"),
        ("legende", 0, 240, 560, 18, "Sources"),
        ("cadre", 0, 262, 560, 56, ""),
        ("texte", 0, 268, 560, 20, "☑ Source active"),
        ("note", 0, 290, 560, 20, "☐ Source à venir, grisée"),
        ("legende", 0, 334, 560, 18, "Méthode de livraison"),
        ("cadre", 0, 356, 560, 72, ""),
        ("texte", 0, 362, 140, 20, "○ Infolettre"),
        ("texte", 140, 362, 140, 20, "○ Flux RSS"),
        ("texte", 280, 362, 140, 20, "● Les deux"),
        ("zone", 8, 390, 544, 28, "Adresse du flux, jeton masqué"),
        ("legende", 0, 444, 560, 18, "Fréquence"),
        ("cadre", 0, 466, 560, 36, ""),
        ("texte", 0, 474, 220, 20, "● Chaque jour, le matin"),
        ("texte", 220, 474, 240, 20, "○ Chaque semaine, le lundi"),
        ("legende", 0, 518, 560, 18, "Enregistrement"),
        ("primaire", 0, 540, 180, 32, "Enregistrer le profil"),
    ]),
    "interface_lecteur_de_flux": ("Lecteur de flux (NetNewsWire)", "reel_lecteur.png",
        [(0, 0.253, "Barre latérale"), (0.253, 0.585, "Liste des alertes"), (0.585, 1, "Volet de lecture")], [
        ("legende", 0, 0, 160, 18, "Barre latérale"),
        ("cadre", 0, 22, 160, 300, ""),
        ("texte", 0, 30, 160, 20, "Nom du flux"),
        ("note", 0, 50, 160, 18, "Alertes non lues"),
        ("legende", 172, 0, 220, 18, "Liste des alertes"),
        ("cadre", 172, 22, 220, 300, ""),
        ("zone", 178, 30, 208, 66, ""),
        ("note", 178, 32, 208, 18, "Source ou auteur · date"),
        ("gras", 178, 50, 208, 20, "Titre de l'alerte"),
        ("note", 178, 72, 208, 18, "Contexte · Consulter"),
        ("legende", 404, 0, 240, 18, "Volet de lecture"),
        ("cadre", 404, 22, 240, 300, ""),
        ("lien", 404, 30, 240, 20, "Nom du flux"),
        ("lien", 404, 50, 240, 20, "Source ou auteur"),
        ("titre", 404, 82, 240, 26, "Titre de l'alerte"),
        ("note", 404, 108, 240, 18, "Date et heure de réception"),
        ("texte", 404, 138, 240, 20, "Contexte"),
        ("texte", 404, 162, 240, 20, "Mots clés retenus"),
        ("lien", 404, 194, 240, 20, "Consulter"),
    ]),
    "interface_zotero": ("Zotero", "reel_zotero.png",
        [(0, 0.80, "Liste des alertes"), (0.80, 1, "Détails de l'entrée")], [
        ("legende", 0, 0, 360, 18, "Liste des alertes"),
        ("cadre", 0, 22, 360, 300, ""),
        ("zone", 0, 22, 360, 30, "Titre · Créateur · Date"),
        ("texte", 0, 62, 360, 20, "Titre de l'alerte · source ou auteur · date"),
        ("legende", 370, 0, 190, 18, "Détails de l'entrée"),
        ("cadre", 370, 22, 190, 300, ""),
        ("bouton", 378, 32, 174, 26, "Ajouter à Ma bibliothèque"),
        ("gras", 370, 68, 190, 22, "Info"),
        ("note", 370, 90, 190, 18, "Type : Article de revue"),
        ("note", 370, 108, 190, 18, "Titre"),
        ("note", 370, 126, 190, 18, "Auteur : source ou auteur"),
        ("note", 370, 144, 190, 18, "Date"),
        ("note", 370, 162, 190, 18, "URL"),
        ("gras", 370, 192, 190, 22, "Résumé"),
        ("texte", 370, 214, 190, 20, "Contexte"),
        ("lien", 370, 236, 190, 20, "Consulter"),
    ]),
}


def image_jpeg(chemin):
    """Image réduite à 1120 pixels de largeur, en JPEG, et sa hauteur affichée."""
    image = Image.open(chemin).convert("RGB")
    largeur, hauteur = image.size
    reduite = image.resize((1120, round(hauteur * 1120 / largeur)), Image.LANCZOS)
    tampon = io.BytesIO()
    reduite.save(tampon, "JPEG", quality=82)
    return base64.b64encode(tampon.getvalue()).decode(), round(hauteur * LARGEUR_IMAGE / largeur)


def texte_svg(x, y, h, contenu, genre):
    taille = {"titre": 16, "gras": 13, "note": 11, "etiquette": 11, "legende": 11}.get(genre, 12)
    poids = "bold" if genre in ("titre", "gras", "lien", "legende") else "normal"
    couleur = {"note": DISCRET, "etiquette": DISCRET, "legende": DISCRET, "cadre": DISCRET,
               "lien": LIEN, "primaire": "#ffffff"}.get(genre, TEXTE)
    centre = genre in ("etiquette", "bouton", "primaire")
    return (f'<text x="{x}" y="{y + h / 2 + taille * 0.35:.1f}" font-family="{POLICE}" font-size="{taille}" '
            f'font-weight="{poids}" fill="{couleur}" text-anchor="{"middle" if centre else "start"}">'
            f'{html.escape(contenu)}</text>')


def cellule(identifiant, genre, x, y, l, h, contenu):
    return (f'<mxCell id="{identifiant}" value="{html.escape(contenu)}" style="{STYLES[genre]}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{l}" height="{h}" as="geometry"/></mxCell>')


def produire(titre, chemin_image, portions, elements):
    donnees, hauteur_image = image_jpeg(chemin_image)
    largeur_schema = max(x + l for _, x, _, l, _, _ in elements)
    hauteur_schema = max(y + h for _, _, y, _, h, _ in elements)
    largeur = X_SCHEMA + largeur_schema + MARGE
    hauteur = Y_CONTENU + max(22 + hauteur_image, hauteur_schema) + MARGE

    cellules = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>',
                f'<mxCell id="titre" value="{html.escape("<b>" + titre + "</b>")}" '
                f'style="text;html=1;align=left;verticalAlign=middle;fontSize=18;fontColor={TEXTE};" vertex="1" parent="1">'
                f'<mxGeometry x="{MARGE}" y="20" width="800" height="30" as="geometry"/></mxCell>',
                f'<mxCell id="image" value="" style="shape=image;html=1;imageAspect=0;aspect=fixed;'
                f'imageBorder={BORDURE};image=data:image/jpeg,{donnees};" vertex="1" parent="1">'
                f'<mxGeometry x="{MARGE}" y="{Y_IMAGE}" width="{LARGEUR_IMAGE}" height="{hauteur_image}" '
                f'as="geometry"/></mxCell>']
    svg = [f'<rect width="{largeur}" height="{hauteur}" fill="#ffffff"/>',
           f'<text x="{MARGE}" y="41" font-family="{POLICE}" font-size="18" font-weight="bold" fill="{TEXTE}">'
           f'{html.escape(titre)}</text>',
           f'<image x="{MARGE}" y="{Y_IMAGE}" width="{LARGEUR_IMAGE}" height="{hauteur_image}" '
           f'preserveAspectRatio="none" href="data:image/jpeg;base64,{donnees}" '
           f'xlink:href="data:image/jpeg;base64,{donnees}"/>',
           f'<rect x="{MARGE}" y="{Y_IMAGE}" width="{LARGEUR_IMAGE}" height="{hauteur_image}" fill="none" '
           f'stroke="{BORDURE}"/>']

    # Titres des portions de l'image, au-dessus de l'image.
    for numero, (debut, fin, nom) in enumerate(portions):
        x, l = MARGE + debut * LARGEUR_IMAGE, (fin - debut) * LARGEUR_IMAGE
        cellules.append(cellule(f"p{numero}", "legende", round(x), Y_CONTENU, round(l), 18, nom))
        svg.append(texte_svg(round(x), Y_CONTENU, 18, nom, "legende"))
        if debut:
            svg.append(f'<line x1="{x:.0f}" y1="{Y_CONTENU + 2}" x2="{x:.0f}" y2="{Y_IMAGE - 4}" stroke="{BORDURE}"/>')

    for numero, (genre, x, y, l, h, contenu) in enumerate(elements):
        ax, ay = X_SCHEMA + x, Y_CONTENU + y
        cellules.append(cellule(f"e{numero}", genre, ax, ay, l, h, contenu))
        if genre in ("cadre", "zone", "etiquette", "bouton", "primaire"):
            remplissage = {"cadre": "#ffffff", "etiquette": "#ffffff", "primaire": VERT}.get(genre, FOND)
            trait = {"cadre": DISCRET, "primaire": VERT}.get(genre, BORDURE)
            rayon = {"etiquette": h / 2, "zone": 0}.get(genre, 6)
            svg.append(f'<rect x="{ax}" y="{ay}" width="{l}" height="{h}" rx="{rayon}" fill="{remplissage}" '
                       f'stroke="{trait}"/>')
        if contenu:
            if genre in ("etiquette", "bouton", "primaire"):
                svg.append(texte_svg(ax + l / 2, ay, h, contenu, genre))
            elif genre == "cadre":
                svg.append(texte_svg(ax + 12, ay, h, contenu, "cadre"))
            elif genre == "legende":
                svg.append(texte_svg(ax, ay, h, contenu, genre))
            else:
                svg.append(texte_svg(ax + 8, ay, h, contenu, genre))

    modele = (f'<mxGraphModel grid="1" gridSize="10" guides="1" page="1" pageWidth="{largeur}" '
              f'pageHeight="{hauteur}"><root>{"".join(cellules)}</root></mxGraphModel>')
    fichier = f'<mxfile host="Electron"><diagram id="interface" name="{html.escape(titre)}">{modele}</diagram></mxfile>'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
            f'width="{largeur}px" height="{hauteur}px" viewBox="0 0 {largeur} {hauteur}" '
            f'content="{html.escape(fichier, quote=True)}">' + "".join(svg) + "</svg>\n")


if __name__ == "__main__":
    dossier_images, dossier_sortie = sys.argv[1:3]
    for nom, (titre, image, portions, elements) in INTERFACES.items():
        chemin = os.path.join(dossier_images, image)
        if not os.path.exists(chemin):
            print("image absente :", chemin)
            continue
        page = produire(titre, chemin, portions, elements)
        with open(os.path.join(dossier_sortie, nom + ".drawio.svg"), "w", encoding="utf-8") as sortie:
            sortie.write(page)
        print(nom, len(page))
