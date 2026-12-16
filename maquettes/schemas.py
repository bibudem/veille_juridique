"""Schémas de la veille informationnelle, en .drawio.svg.

Chaque fichier s'ouvre dans un navigateur (SVG) et se modifie dans draw.io (XML intégré).
Chaque portion du schéma a un titre. Chaque élément apparaît une seule fois.

Usage : python3 schemas.py DOSSIER_DE_SORTIE
"""
import html
import os
import sys

TEXTE = "#1f2328"
DISCRET = "#59636e"
FOND = "#f6f8fa"
POLICE = "Helvetica, Arial, sans-serif"

# Titres des portions : nom, x, largeur. Ils sont communs aux deux schémas.
PORTIONS = [
    ("Sources", 20, 190), ("Réception", 260, 190), ("Traitement", 500, 220),
    ("Stockage", 770, 200), ("Diffusion", 1020, 200), ("Utilisateurs", 1340, 190),
]

# Boîtes : identifiant, x, y, largeur, hauteur, lignes (la première en gras).
# Une boîte dont l'identifiant commence par « groupe_ » en contient d'autres.
# Flèches : source, cible, étiquette, départ, arrivée. Un départ et une arrivée
# qui n'ont ni le même x ni le même y donnent une flèche en L, verticale d'abord.
SCHEMAS = {
    "architecture_veille_informationnelle": {
        "titre": "Veille informationnelle : prototype",
        "largeur": 1550, "hauteur": 450,
        "boites": [
            ("groupe_supabase", 770, 100, 200, 240, ["Supabase, au Canada"]),
            ("bases", 20, 245, 190, 60, ["Bases de données", "juridiques"]),
            ("gmail", 260, 245, 190, 60, ["Boîte Gmail dédiée"]),
            ("udem", 260, 355, 190, 60, ["Boîte UdeM", "d'un demandeur"]),
            ("collecte", 500, 235, 220, 80, ["Collecte", "script Python, chaque heure"]),
            ("utilisateurs", 790, 130, 160, 60, ["Utilisateurs", "et mots clés"]),
            ("alertes", 790, 250, 160, 50, ["Alertes"]),
            ("fonction", 1020, 245, 200, 60, ["Fonction du flux", "choix par mots clés"]),
            ("lecteur", 1340, 245, 190, 60, ["Lecteur de flux", "ou Zotero"]),
        ],
        "fleches": [
            ("bases", "gmail", "Courriels", (210, 275), (260, 275)),
            ("bases", "udem", "Si Gmail n'est pas permis", (115, 305), (260, 385)),
            ("udem", "gmail", "Transfert en pièce jointe", (355, 355), (355, 305)),
            ("gmail", "collecte", "IMAP", (450, 275), (500, 275)),
            ("collecte", "alertes", "Écriture", (720, 275), (790, 275)),
            ("groupe_supabase", "fonction", "Lecture", (970, 275), (1020, 275)),
            ("fonction", "lecteur", "Flux RSS", (1220, 275), (1340, 275)),
        ],
    },
    "infolettre_veille_informationnelle": {
        "titre": "Infolettre de la veille informationnelle : solution proposée",
        "largeur": 1550, "hauteur": 460,
        "boites": [
            ("groupe_supabase", 770, 100, 200, 330, ["Supabase, au Canada"]),
            ("bases", 20, 245, 190, 60, ["Bases de données", "juridiques"]),
            ("gmail", 260, 245, 190, 60, ["Boîte Gmail dédiée"]),
            ("udem", 260, 355, 190, 60, ["Autre boîte", "de courriel"]),
            ("collecte", 500, 235, 220, 80, ["Collecte", "script Python, chaque heure"]),
            ("profils", 790, 130, 160, 60, ["Profils", "mots clés,", "méthode de livraison"]),
            ("alertes", 790, 250, 160, 50, ["Alertes"]),
            ("infolettre", 1020, 245, 200, 60, ["Infolettre"]),
            ("flux", 1020, 355, 200, 60, ["Flux RSS"]),
            ("bibliothecaire", 1340, 130, 190, 60, ["Utilisateur"]),
            ("outlook", 1340, 245, 190, 60, ["Boîte de courriel"]),
            ("lecteur", 1340, 355, 190, 60, ["Lecteur de flux", "ou Zotero"]),
        ],
        "fleches": [
            ("bases", "gmail", "Courriels", (210, 275), (260, 275)),
            ("bases", "udem", "Si Gmail n'est pas permis", (115, 305), (260, 385)),
            ("udem", "gmail", "Transfert en pièce jointe", (355, 355), (355, 305)),
            ("gmail", "collecte", "IMAP", (450, 275), (500, 275)),
            ("collecte", "alertes", "Écriture", (720, 275), (790, 275)),
            ("groupe_supabase", "infolettre", "Lecture", (970, 275), (1020, 275)),
            ("groupe_supabase", "flux", "Lecture", (970, 385), (1020, 385)),
            ("infolettre", "outlook", "Courriel quotidien", (1220, 275), (1340, 275)),
            ("flux", "lecteur", "HTTPS", (1220, 385), (1340, 385)),
            ("bibliothecaire", "profils", "Profil de veille, sans programmation", (1340, 160), (950, 160)),
        ],
    },
}

Y_PORTIONS = 78


def decaler(x):
    """Élargit l'espace entre les colonnes : 80 pixels, puis 120 avant les utilisateurs."""
    for seuil, decalage in ((1340, 120), (1020, 120), (770, 90), (500, 60), (260, 30)):
        if x >= seuil:
            return x + decalage
    return x


PORTIONS = [(nom, decaler(x), l) for nom, x, l in PORTIONS]
for schema in SCHEMAS.values():
    schema["largeur"] += 120
    schema["boites"] = [(i, decaler(x), y, l, h, lignes) for i, x, y, l, h, lignes in schema["boites"]]
    schema["fleches"] = [(s, c, e, (decaler(d[0]), d[1]), (decaler(a[0]), a[1]))
                         for s, c, e, d, a in schema["fleches"]]


def xml_drawio(schema):
    """Modèle draw.io (mxGraphModel) non compressé."""
    cellules = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    style_texte = "text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;"
    cellules.append(
        f'<mxCell id="titre" value="{html.escape("<b>" + schema["titre"] + "</b>")}" '
        f'style="{style_texte}fontSize=18;fontColor={TEXTE};" vertex="1" parent="1">'
        f'<mxGeometry x="20" y="30" width="800" height="30" as="geometry"/></mxCell>')
    for numero, (nom, x, largeur) in enumerate(PORTIONS):
        cellules.append(
            f'<mxCell id="portion{numero}" value="{html.escape(nom)}" '
            f'style="{style_texte}spacingLeft=0;fontSize=12;fontStyle=1;fontColor={DISCRET};" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{Y_PORTIONS}" width="{largeur}" height="18" as="geometry"/></mxCell>')
    for ident, x, y, l, h, lignes in schema["boites"]:
        if ident.startswith("groupe_"):
            valeur = "<b>" + html.escape(lignes[0]) + "</b>"
            style = (f"rounded=1;arcSize=4;whiteSpace=wrap;html=1;fillColor={FOND};strokeColor={TEXTE};"
                     f"fontColor={TEXTE};fontSize=13;verticalAlign=top;spacingTop=6;")
        else:
            valeur = "<b>" + html.escape(lignes[0]) + "</b>" + "".join(
                "<br>" + html.escape(ligne) for ligne in lignes[1:])
            style = (f"rounded=1;arcSize=10;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={TEXTE};"
                     f"fontColor={TEXTE};fontSize=13;")
        cellules.append(
            f'<mxCell id="{ident}" value="{html.escape(valeur)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{l}" height="{h}" as="geometry"/></mxCell>')
    boites = {b[0]: b for b in schema["boites"]}
    for numero, (source, cible, etiquette, depart, arrivee) in enumerate(schema["fleches"]):
        _, sx, sy, sl, sh, _ = boites[source]
        _, cx, cy, cl, ch, _ = boites[cible]
        contraintes = (
            f"exitX={(depart[0] - sx) / sl:.4f};exitY={(depart[1] - sy) / sh:.4f};exitDx=0;exitDy=0;"
            f"entryX={(arrivee[0] - cx) / cl:.4f};entryY={(arrivee[1] - cy) / ch:.4f};entryDx=0;entryDy=0;")
        horizontale = depart[1] == arrivee[1]
        position = "verticalAlign=bottom;labelBackgroundColor=none;" if horizontale else "labelBackgroundColor=#ffffff;"
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=classic;endSize=6;"
                 f"strokeColor={TEXTE};fontColor={DISCRET};fontSize=11;" + position + contraintes)
        cellules.append(
            f'<mxCell id="fleche{numero}" value="{html.escape(etiquette)}" style="{style}" edge="1" '
            f'parent="1" source="{source}" target="{cible}"><mxGeometry relative="1" as="geometry"/></mxCell>')
    modele = (f'<mxGraphModel grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
              f'fold="1" page="1" pageScale="1" pageWidth="{schema["largeur"]}" '
              f'pageHeight="{schema["hauteur"]}" math="0" shadow="0"><root>{"".join(cellules)}</root>'
              f'</mxGraphModel>')
    return f'<mxfile host="Electron"><diagram id="schema" name="Schéma">{modele}</diagram></mxfile>'


def texte_svg(x, y, lignes, taille=13, centre=True, gras_premiere=True, couleur=TEXTE):
    ancre = "middle" if centre else "start"
    morceaux = []
    for i, ligne in enumerate(lignes):
        poids = "bold" if (i == 0 and gras_premiere) else "normal"
        morceaux.append(
            f'<text x="{x}" y="{y + i * (taille + 4)}" text-anchor="{ancre}" font-family="{POLICE}" '
            f'font-size="{taille}" font-weight="{poids}" fill="{couleur}">{html.escape(ligne)}</text>')
    return "".join(morceaux)


def etiquette_verticale(x, y, etiquette):
    largeur = len(etiquette) * 6.2 + 8
    return (f'<rect x="{x + 6}" y="{y - 9}" width="{largeur}" height="16" fill="#ffffff"/>'
            + texte_svg(x + 10, y + 3, [etiquette], taille=11, centre=False, gras_premiere=False,
                        couleur=DISCRET))


def svg(schema):
    largeur_page, hauteur_page = schema["largeur"], schema["hauteur"]
    elements = [texte_svg(20, 52, [schema["titre"]], taille=18, centre=False)]
    for nom, x, _ in PORTIONS:
        elements.append(texte_svg(x, Y_PORTIONS + 13, [nom], taille=12, centre=False, couleur=DISCRET))
    for ident, x, y, l, h, lignes in schema["boites"]:
        groupe = ident.startswith("groupe_")
        elements.append(f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="{8 if groupe else 6}" '
                        f'fill="{FOND if groupe else "#ffffff"}" stroke="{TEXTE}" stroke-width="1"/>')
        if groupe:
            elements.append(texte_svg(x + l / 2, y + 24, lignes))
        else:
            hauteur_texte = len(lignes) * 17 - 4
            elements.append(texte_svg(x + l / 2, y + (h - hauteur_texte) / 2 + 11, lignes))
    for _, _, etiquette, (x1, y1), (x2, y2) in schema["fleches"]:
        if x1 != x2 and y1 != y2:
            # Flèche en L : verticale, puis horizontale.
            elements.append(f'<polyline points="{x1},{y1} {x1},{y2} {x2},{y2}" fill="none" stroke="{TEXTE}" '
                            f'stroke-width="1" marker-end="url(#pointe)"/>')
            elements.append(etiquette_verticale(x1, (y1 + y2) / 2, etiquette))
            continue
        elements.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{TEXTE}" '
                        f'stroke-width="1" marker-end="url(#pointe)"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if x1 == x2:
            elements.append(etiquette_verticale(mx, my, etiquette))
        else:
            elements.append(texte_svg(mx, my - 6, [etiquette], taille=11, gras_premiere=False,
                                      couleur=DISCRET))
    contenu = html.escape(xml_drawio(schema), quote=True)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{largeur_page}px" '
        f'height="{hauteur_page}px" viewBox="0 0 {largeur_page} {hauteur_page}" style="background:#ffffff;" '
        f'content="{contenu}">'
        '<defs><marker id="pointe" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" '
        f'markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{TEXTE}"/>'
        '</marker></defs>'
        f'<rect width="{largeur_page}" height="{hauteur_page}" fill="#ffffff"/>'
        + "".join(elements) + "</svg>\n")


if __name__ == "__main__":
    dossier = sys.argv[1]
    for nom, schema in SCHEMAS.items():
        page = svg(schema)
        with open(os.path.join(dossier, nom + ".drawio.svg"), "w", encoding="utf-8") as fichier:
            fichier.write(page)
        print(nom, len(page))
