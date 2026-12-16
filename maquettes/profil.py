"""Maquette de la page « Profil de veille », produite à partir d'une copie du flux Atom.

Usage : python3 profil.py flux.atom AAAA-MM-JJ sortie.html [autre_sortie.html]
"""
import datetime
import json
import sys
import xml.etree.ElementTree as ET

NS = {"a": "http://www.w3.org/2005/Atom"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
MOTS_CLES = ["Procureur général", "vie privée", "travail", "Québec"]
SOURCES_ACTIVES = ["Cour suprême du Canada", "Actu-Juridique"]
SOURCES_A_VENIR = ["SOQUIJ", "CAIJ", "Lexis", "Westlaw", "HeinOnline", "Doctrinal Plus", "Web of Science"]


def titres_du_jour(chemin, jour):
    racine = ET.parse(chemin).getroot()
    titres = []
    for entree in racine.findall("a:entry", NS):
        source = entree.find("a:category", NS).get("term")
        recue = datetime.date.fromisoformat(entree.findtext("a:updated", namespaces=NS)[:10])
        if source != "Test" and recue == jour:
            titres.append(entree.findtext("a:title", namespaces=NS))
    return titres


def sources():
    lignes = [f'<label class="ligne"><input type="checkbox" checked> {nom}</label>' for nom in SOURCES_ACTIVES]
    lignes += [f'<label class="ligne inactive"><input type="checkbox" disabled> {nom}'
               '</label>' for nom in SOURCES_A_VENIR]
    return "\n".join(lignes)


def produire(titres, jour):
    date = f"{jour.day} {MOIS[jour.month - 1]}"
    return f"""<!DOCTYPE html>
<html lang="fr-CA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Profil de veille</title>
<style>
  body {{ margin: 0; background: #ffffff; color: #1f2328;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif;
    font-size: 14px; line-height: 20px; }}
  main {{ max-width: 640px; margin: 0 auto; padding: 24px 16px 48px; }}
  .legende {{ font-size: 12px; line-height: 18px; color: #59636e; padding-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 20px; font-weight: 600; line-height: 30px; }}
  h2 {{ margin: 0 0 8px; padding-bottom: 8px; border-bottom: 1px solid #d1d9e0;
    font-size: 16px; font-weight: 600; line-height: 24px; }}
  section {{ margin-top: 32px; }}
  .discret, .note {{ color: #59636e; }}
  .note {{ font-size: 12px; line-height: 18px; }}
  p {{ margin: 0 0 12px; }}
  .etiquette {{ display: inline-block; margin: 0 6px 6px 0; padding: 0 4px 0 8px; border: 1px solid #d1d9e0;
    border-radius: 2em; font-size: 12px; font-weight: 500; line-height: 22px; color: #1f2328; }}
  .etiquette button {{ border: 0; background: none; color: #59636e; cursor: pointer; font-size: 14px;
    line-height: 20px; padding: 0 4px; }}
  .ajout {{ display: flex; gap: 8px; margin-top: 6px; }}
  input[type=text] {{ flex: 1; padding: 5px 12px; border: 1px solid #d1d9e0; border-radius: 6px;
    font: inherit; color: #1f2328; background: #ffffff; }}
  input[type=text]:focus {{ outline: 2px solid #0969da; outline-offset: -1px; }}
  input[readonly] {{ background: #f6f8fa; color: #59636e; }}
  .btn {{ padding: 5px 16px; border: 1px solid #d1d9e0; border-radius: 6px; background: #f6f8fa;
    font: inherit; font-weight: 500; color: #1f2328; cursor: pointer; }}
  .btn-primaire {{ background: #1f883d; border-color: #1f883d; color: #ffffff; }}
  .ligne {{ display: block; padding: 4px 0; }}
  .inactive {{ color: #818b98; }}
  .apercu {{ margin-top: 12px; padding: 8px 12px; border: 1px solid #d1d9e0; border-radius: 6px;
    background: #f6f8fa; }}
  .adresse {{ display: flex; margin: 4px 0 0 22px; }}
  .actions {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #d1d9e0; }}
  a {{ color: #0969da; text-decoration: none; }}
</style>
</head>
<body>
<main>
<h1>Profil de veille</h1>

<section>
<h2>Mots clés</h2>
<div id="mots"></div>
<div class="ajout">
<input type="text" id="nouveau" placeholder="Mot clé" aria-label="Nouveau mot clé">
<button class="btn" id="ajouter" type="button">Ajouter</button>
</div>
<div class="apercu" id="apercu"></div>
</section>

<section>
<h2>Sources</h2>
{sources()}
</section>

<section>
<h2>Méthode de livraison</h2>
<label class="ligne"><input type="radio" name="canal" value="infolettre"> Infolettre par courriel</label>
<label class="ligne"><input type="radio" name="canal" value="flux"> Flux RSS</label>
<label class="ligne"><input type="radio" name="canal" value="deux" checked> Les deux</label>
<div class="adresse" id="adresse"><input type="text" readonly value="https://….supabase.co/functions/v1/flux?jeton=••••••••" aria-label="Adresse du flux RSS"></div>
</section>

<section id="frequence">
<h2>Fréquence</h2>
<label class="ligne"><input type="radio" name="frequence" checked> Chaque jour, le matin</label>
<label class="ligne"><input type="radio" name="frequence"> Chaque semaine, le lundi</label>
</section>

<div class="actions">
<button class="btn btn-primaire" id="enregistrer" type="button">Enregistrer le profil</button>
</div>
</main>
<script>
const TITRES = {json.dumps(titres, ensure_ascii=False)};
const mots = {json.dumps(MOTS_CLES, ensure_ascii=False)};
const normaliser = (texte) => texte.toLocaleLowerCase("fr").normalize("NFD").replace(/\\p{{Diacritic}}/gu, "");

function afficher() {{
  const zone = document.getElementById("mots");
  zone.innerHTML = "";
  mots.forEach((mot, i) => {{
    const etiquette = document.createElement("span");
    etiquette.className = "etiquette";
    etiquette.textContent = mot;
    const retirer = document.createElement("button");
    retirer.type = "button";
    retirer.textContent = "×";
    retirer.setAttribute("aria-label", "Retirer " + mot);
    retirer.onclick = () => {{ mots.splice(i, 1); afficher(); }};
    etiquette.appendChild(retirer);
    zone.appendChild(etiquette);
  }});
  const retenues = TITRES.filter((titre) => mots.some((mot) => normaliser(titre).includes(normaliser(mot))));
  document.getElementById("apercu").textContent =
    "Le {date} : " + retenues.length + " alertes sur " + TITRES.length + ".";
}}

function ajouter() {{
  const champ = document.getElementById("nouveau");
  const mot = champ.value.trim();
  if (mot && !mots.some((m) => normaliser(m) === normaliser(mot))) {{ mots.push(mot); afficher(); }}
  champ.value = "";
  champ.focus();
}}

document.getElementById("ajouter").onclick = ajouter;
document.getElementById("nouveau").addEventListener("keydown", (e) => {{ if (e.key === "Enter") ajouter(); }});
document.querySelectorAll("input[name=canal]").forEach((choix) => choix.addEventListener("change", () => {{
  const canal = document.querySelector("input[name=canal]:checked").value;
  document.getElementById("adresse").style.display = canal === "infolettre" ? "none" : "flex";
  document.getElementById("frequence").style.display = canal === "flux" ? "none" : "block";
}}));
afficher();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    flux, jour, *sorties = sys.argv[1:]
    jour = datetime.date.fromisoformat(jour)
    page = produire(titres_du_jour(flux, jour), jour)
    for sortie in sorties:
        with open(sortie, "w", encoding="utf-8") as fichier:
            fichier.write(page)
    print("ok", len(page))
