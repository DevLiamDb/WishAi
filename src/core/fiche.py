"""La fiche « Créé avec WishAI » de chaque IA : model/<nom>/wishai.json (nom, date, données, crédits).

C'est une marque de reconnaissance, pas une preuve de propriété : un fichier texte se copie et se modifie.
Elle sert à WishAI pour ne jamais supprimer un dossier de model/ qu'il n'a pas créé.
"""

import json
import os
import re
import time
import unicodedata

from core.web_security import nom_modele_valide

SIGNATURE = "Créé avec WishAI"
NOM = "wishai.json"


def _lire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def est_wishai(dossier):
    """Vrai si WishAI a créé ce dossier : sa fiche, ou le journal qu'il écrit depuis la première version."""
    if _lire(os.path.join(dossier, NOM)).get("signature") == SIGNATURE:
        return True
    h = _lire(os.path.join(dossier, "log_active.json")).get("hyperparams")
    if isinstance(h, dict) and "n_embd" in h:
        return True
    if os.path.isfile(os.path.join(dossier, "reprise.json")):
        return True
    # un dossier qui ne contient encore aucun fichier d'IA : réservé par WishAI (couleur choisie, départ interrompu)
    return os.path.isdir(dossier) and set(os.listdir(dossier)) <= {"couleur.json", "tokenizer.json", "distant.id", ".gitkeep"}


def occupe(dossier):
    """Un dossier de model/ pris par autre chose que WishAI : rien ne doit y être écrit."""
    return os.path.isdir(dossier) and not est_wishai(dossier)


def _fichier_source(nom):
    """Le nom de fichier que downloader.slug_source donne à une source."""
    nom = "".join(c for c in unicodedata.normalize("NFD", nom) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", nom.split("(")[0].strip().lower()).strip("_") + ".txt"


def _credits(racine, textes):
    """Les sources de data/CREDITS.md dont viennent les fichiers appris (data.txt les mélange : toutes)."""
    appris = textes.split(", ")
    try:
        with open(os.path.join(racine, "data", "CREDITS.md"), encoding="utf-8") as f:
            lignes = [ligne[2:].strip() for ligne in f if ligne.startswith("- ")]
    except (OSError, UnicodeDecodeError):
        return []
    # la ligne finit par « · fichier.txt » ; celles d'avant la 1.7 se reconnaissent au nom de la source
    return [c for c in lignes if "data.txt" in appris or any(f"· {f} (" in c for f in appris)
            or "· " not in c and _fichier_source(c.split(" : ")[0]) in appris]


def ecrire(dossier, racine, vus=()):
    """Crée ou met à jour la fiche d'une IA de WishAI. Ne touche à rien d'autre, et à aucun dossier venu d'ailleurs."""
    log = _lire(os.path.join(dossier, "log_active.json"))
    if not log or not est_wishai(dossier):
        return
    chemin = os.path.join(dossier, NOM)
    ancienne = _lire(chemin)
    h = log.get("hyperparams") or {}
    base = log.get("modele_base")
    donnees = log.get("dataset") or log.get("textes") or ancienne.get("donnees")
    # les crédits sont notés une fois, à la création : ceux des IA d'avant sont inconnus, on n'en invente pas
    credits = ancienne.get("credits")
    if credits is None:
        de_base = None
        # le journal peut venir d'ailleurs : jamais un chemin (ni un partage réseau) à la place d'un nom
        if base and base not in vus and nom_modele_valide(base):          # un affinage hérite : la fiche de la base d'abord
            source = os.path.join(os.path.dirname(dossier), str(base))
            ecrire(source, racine, (*vus, os.path.basename(dossier)))
            de_base = _lire(os.path.join(source, NOM)).get("credits")
        credits = de_base or (_credits(racine, log["textes"]) if log.get("textes") else [])
    neuve = {"signature": SIGNATURE, "nom": os.path.basename(dossier),
             "cree_le": ancienne.get("cree_le") or time.strftime("%Y-%m-%d", time.localtime(log.get("last_update"))),
             "genre": "affinage" if log.get("mode") == "sft" else "entraînement",
             "base": base, "parametres": h.get("nb_params"), "donnees": donnees, "credits": credits}
    if neuve == ancienne:
        return
    try:
        with open(chemin + ".tmp", "w", encoding="utf-8") as f:
            json.dump(neuve, f, ensure_ascii=False, indent=2)
        os.replace(chemin + ".tmp", chemin)
    except OSError:
        pass                                            # disque plein ou fichier ouvert : au prochain affichage
