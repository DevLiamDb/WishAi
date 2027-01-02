"""Seules les sources à licence connue et compatible peuvent être téléchargées.

`src/licenses.json` reprend la licence déclarée par chaque éditeur sur HuggingFace.
Une source absente du fichier (licence inconnue, ou retirée) est refusée.
"""

import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def catalogue(racine=ROOT):
    """Les sources trouvées par `tools/find_sources.py`, en plus de la sélection."""
    try:
        with open(os.path.join(racine, "src", "catalogue.json"), encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return []


def table(racine=ROOT, avec_catalogue=True):
    """Identifiant → licence, pour les seules sources qu'on peut télécharger."""
    with open(os.path.join(racine, "src", "licenses.json"), encoding="utf-8") as f:
        licences = json.load(f)
    if avec_catalogue:
        for e in catalogue(racine):
            if not e.get("zenodo") and not e.get("douteux"):
                licences.setdefault(e["id"], e["licence"])
    return licences


def categorie(licence):
    """'nc' : pas d'usage commercial. 'partage' : redistribuer sous la même licence. Sinon 'libre'."""
    mots = licence.split("-")
    if "nc" in mots:
        return "nc"
    if "sa" in mots or "sharing" in mots or licence in ("gfdl", "odbl"):
        return "partage"
    return "libre"


def autorisee(cle, usage, licences=None):
    licence = (table() if licences is None else licences).get(cle)
    return bool(licence) and (usage == "perso" or categorie(licence) != "nc")


def noter_credit(cle, racine=ROOT, fichier=None):
    """Ajoute la source à data/CREDITS.md (pas .txt : l'IA ne doit pas l'apprendre)."""
    with open(os.path.join(racine, "src", "datasets.json"), encoding="utf-8") as f:
        entree = next((e for e in json.load(f) if e["id"] == cle), None)
    if entree is None:
        entree = next(({**e, "raw_id": e["id"]} for e in catalogue(racine) if e["id"] == cle), {})
    lien = f" https://huggingface.co/datasets/{entree['raw_id']}" if entree.get("raw_id") else ""
    ligne = f"- {entree.get('nom', cle)} : licence {table(racine).get(cle)}{lien}" + (f" · {fichier}" if fichier else "")
    chemin = os.path.join(racine, "data", "CREDITS.md")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    deja = ""
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            deja = f.read()
    if ligne not in deja:
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(f"{ligne} (téléchargé le {datetime.date.today():%d/%m/%Y})\n")
