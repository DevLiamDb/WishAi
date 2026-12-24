"""Cherche sur HuggingFace et Zenodo des jeux de textes dont la licence est utilisable.

Seules les fiches sont lues : aucun jeu n'est téléchargé, rien n'est ajouté à la bibliothèque.
La licence est celle que déclare l'auteur : elle reste à vérifier avant usage.

    python outils/chercher_sources.py --minutes 30
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(ROOT, "data", "recherche")

CLASSES = {
    "credit": ("Libre, avec crédit", ["cc0-1.0", "pddl", "cc-by-4.0", "cc-by-3.0", "cc-by-2.0", "mit",
                                      "apache-2.0", "bsd-3-clause", "odc-by", "cdla-permissive-2.0"]),
    "partage": ("Avec crédit, partage à l'identique", ["cc-by-sa-4.0", "cc-by-sa-3.0", "gfdl", "odbl",
                                                       "cdla-sharing-1.0"]),
    "nc": ("Non commercial (usage personnel)", ["cc-by-nc-4.0", "cc-by-nc-3.0", "cc-by-nc-2.0",
                                                "cc-by-nc-sa-4.0", "cc-by-nc-sa-3.0"]),
}
ORDRE = ["credit", "partage", "nc"]          # du moins au plus restrictif
MEDIAS = {"modality:audio", "modality:image", "modality:video", "modality:3d"}
# Noms qui signalent des textes dont les droits sont douteux, quelle que soit l'étiquette
DOUTEUX = re.compile(r"books3|bookcorpus|libgen|sci-?hub|anna.?s.?archive|z-?library|subtitle|reddit|"
                     r"twitter|tweet|lyrics|scrape|crawl|youtube|news", re.I)


def classer(licences):
    """Classe la plus restrictive, ou None si une seule des licences n'est pas reconnue."""
    trouvees = []
    for licence in licences:
        classe = next((c for c, (_, ids) in CLASSES.items() if str(licence).lower() in ids), None)
        if classe is None:
            return None
        trouvees.append(classe)
    return max(trouvees, key=ORDRE.index) if trouvees else None


def lire(url, fin):
    """(réponse JSON, adresse de la page suivante). None si la page est perdue."""
    for essai in range(4):
        try:
            requete = urllib.request.Request(url, headers={"User-Agent": "chercheur-de-corpus/1.0"})
            with urllib.request.urlopen(requete, timeout=45) as r:
                suite = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link") or "")
                return json.load(r), suite.group(1) if suite else None
        except urllib.error.HTTPError as e:
            print(f"  réponse {e.code}, essai {essai + 1}", flush=True)
            if e.code != 429 and e.code < 500:
                return None, None
            attente = 60 if e.code == 429 else 5 * (essai + 1)
        except (OSError, ValueError) as e:
            print(f"  {getattr(e, 'reason', e)}, essai {essai + 1}", flush=True)
            attente = 5 * (essai + 1)
        if time.time() + attente >= fin:
            break
        time.sleep(attente)
    return None, None


def huggingface(licence, langue):
    params = [("filter", "license:" + licence), ("filter", "modality:text"), ("filter", "language:" + langue),
              ("sort", "downloads"), ("direction", "-1"), ("limit", "100")]
    url = "https://huggingface.co/api/datasets?" + urllib.parse.urlencode(params)

    def extraire(fiches):
        for f in fiches:
            if MEDIAS.intersection(f.get("tags", [])):
                continue                     # sons, images et vidéos : pas des textes
            licences = [t[8:] for t in f.get("tags", []) if t.startswith("license:")]
            yield {"id": "hf:" + f["id"], "nom": f["id"], "url": "https://huggingface.co/datasets/" + f["id"],
                   "licences": licences, "langue": langue, "popularite": f.get("downloads") or 0,
                   "compte": bool(f.get("gated"))}
    return url, extraire


def zenodo(mots, langue):
    params = {"q": mots, "type": "dataset", "size": 25, "page": 1, "sort": "mostviewed"}
    url = "https://zenodo.org/api/records?" + urllib.parse.urlencode(params)

    def extraire(reponse):
        for f in reponse.get("hits", {}).get("hits", []):
            meta = f.get("metadata", {})
            licence = (meta.get("license") or {}).get("id")
            yield {"id": f"zenodo:{f['id']}", "nom": meta.get("title", str(f["id"])),
                   "url": f"https://zenodo.org/records/{f['id']}", "licences": [licence] if licence else [],
                   "langue": langue, "popularite": (f.get("stats") or {}).get("downloads") or 0,
                   "compte": meta.get("access_right") != "open"}
    return url, extraire


def recherches():
    for _, ids in CLASSES.values():
        for licence in ids:
            for langue in ("fr", "en", "multilingual"):
                yield ("hf", *huggingface(licence, langue))
    for langue, mots in (("fr", "french text corpus"), ("fr", "corpus français"), ("en", "english text corpus"),
                         ("en", "dialogue dataset text"), ("multilingual", "multilingual text corpus")):
        yield ("zenodo", *zenodo(mots, langue))


def ecrire(trouves, dossier, etat):
    os.makedirs(dossier, exist_ok=True)
    fiches = sorted(trouves.values(), key=lambda f: -f["popularite"])
    lignes = ["# Sources trouvées", "", etat, "",
              "Licences déclarées par les auteurs, à vérifier avant usage. Citer chaque source utilisée.", ""]
    for classe, (titre, _) in CLASSES.items():
        groupe = [f for f in fiches if f["classe"] == classe]
        lignes += [f"## {titre} : {len(groupe)}", ""]
        for douteux, sous_titre in ((False, "Les plus téléchargées"), (True, "Droits douteux, à vérifier")):
            choix = [f for f in groupe if f["douteux"] == douteux][:150 if not douteux else 30]
            if choix:
                lignes += [f"### {sous_titre}", "", "| Source | Licence | Langue | Téléchargements |",
                           "|---|---|---|---|"]
                for f in choix:
                    nom = re.sub(r"[\[\]|\r\n<>]", " ", f["nom"])[:90]
                    compte = " (accès restreint)" if f["compte"] else ""
                    lignes.append(f"| [{nom}]({f['url']}){compte} | {', '.join(f['licences'])} | "
                                  f"{f['langue']} | {f['popularite']} |")
                lignes.append("")
    for nom, texte in (("sources.json", json.dumps(fiches, ensure_ascii=False, indent=1)),
                       ("sources.md", "\n".join(lignes))):
        chemin = os.path.join(dossier, nom)
        with open(chemin + ".tmp", "w", encoding="utf-8") as f:
            f.write(texte)
        os.replace(chemin + ".tmp", chemin)


def chercher(minutes, dossier=SORTIE, pause=2.0):
    """S'arrête au bout du temps donné, ou quand toutes les recherches sont épuisées."""
    debut = time.time()
    fin = debut + minutes * 60
    files = list(recherches())
    trouves, rejetes, pages, perdues, note = {}, set(), 0, 0, debut
    echecs = {}
    while files and time.time() < fin:
        for tache in list(files):            # une page de chaque recherche à tour de rôle
            if time.time() >= fin:
                break
            genre, url, extraire = tache
            reponse, suite = lire(url, fin)
            files.remove(tache)
            if reponse is None:
                echecs[url] = echecs.get(url, 0) + 1
                if echecs[url] < 3:
                    files.append(tache)      # on y reviendra
                else:
                    perdues += 1
                    print("page abandonnée : " + url[:120], flush=True)
                continue
            pages += 1
            fiches = list(extraire(reponse))
            for f in fiches:
                classe = classer(f["licences"])
                if classe is None:
                    rejetes.add(f["id"])
                elif f["id"] not in trouves:
                    trouves[f["id"]] = {**f, "classe": classe, "douteux": bool(DOUTEUX.search(f["nom"]))}
            if genre == "zenodo" and len(fiches) == 25:
                page = int(re.search(r"[?&]page=(\d+)", url).group(1))
                if page < 400:               # Zenodo s'arrête à 10 000 résultats
                    suite = re.sub(r"([?&]page=)\d+", rf"\g<1>{page + 1}", url)
            if suite:
                files.append((genre, suite, extraire))
            if time.time() - note > 30:
                note = time.time()
                etat = f"{len(trouves)} retenues, {len(rejetes)} rejetées, {pages} pages lues"
                print(f"{(note - debut) / 60:5.1f} min  {etat}", flush=True)
                ecrire(trouves, dossier, etat)
            time.sleep(pause)
    raison = "plus rien à lire" if not files else "temps écoulé"
    etat = (f"Arrêt : {raison} après {(time.time() - debut) / 60:.1f} min. {len(trouves)} retenues, "
            f"{len(rejetes)} rejetées, {pages} pages lues, {perdues} pages perdues.")
    ecrire(trouves, dossier, etat)
    print(etat, flush=True)
    return trouves


def publier(fichier, destination=os.path.join(ROOT, "src", "catalogue.json")):
    """Met une liste de sources dans la bibliothèque de l'application."""
    with open(fichier, encoding="utf-8") as f:
        fiches = json.load(f)
    with open(os.path.join(ROOT, "src", "datasets.json"), encoding="utf-8") as f:
        deja = {e.get("raw_id") for e in json.load(f)}
    catalogue = []
    for f in sorted(fiches, key=lambda f: -f["popularite"]):
        genre, _, numero = f["id"].partition(":")
        cle = numero if genre == "hf" else f["id"]
        if cle in deja or not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.:/\-]{0,199}$", cle):
            continue
        # la licence la plus restrictive quand il y en a plusieurs
        licence = max((x.lower() for x in f["licences"]), key=lambda x: ORDRE.index(classer([x])))
        e = {"id": cle, "nom": f["nom"][:120], "licence": licence, "lang": {"multilingual": "multi"}.get(f["langue"], f["langue"])}
        for champ, vrai in (("zenodo", genre == "zenodo"), ("douteux", f["douteux"]), ("compte", f["compte"])):
            if vrai:
                e[champ] = True
        catalogue.append(e)
    with open(destination, "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in catalogue) + "\n]\n")
    return len(catalogue)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    analyse = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyse.add_argument("--minutes", type=float, default=30)
    analyse.add_argument("--sortie", default=SORTIE)
    analyse.add_argument("--publier", metavar="sources.json", help="ajoute cette liste à la bibliothèque")
    args = analyse.parse_args()
    if args.publier:
        print(publier(args.publier), "sources dans src/catalogue.json")
    else:
        chercher(args.minutes, args.sortie)
