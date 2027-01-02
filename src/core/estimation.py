"""Combien de temps prendra une nouvelle IA ? D'après sa taille et les textes choisis.

N'importe pas torch : l'application l'utilise sans toucher à la carte graphique.
"""

import glob
import hashlib
import json
import math
import os
import statistics

from core import verdict as vd
from core.presets import PRESETS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TAILLES = {"NANO": "Très petite", "SMALL": "Petite", "MINI": "Normale", "MEDIUM": "Grande"}
LECTURES = 3           # fois où l'IA lit tous les textes
ETAPES_MIN = 2000      # même avec très peu de texte
OCTETS_PAR_TOKEN = 4.8  # octets de fichier par token appris (le reste sert aux tests)
TELECHARGEMENT_MO = 50  # TinyStories, pris quand data/ est vide

# Tokens appris par seconde, mesurés sur une RTX 3050 Ti 4 Go
_DEBIT = {"NANO": 22_700, "SMALL": 31_900, "MINI": 17_500, "MEDIUM": 13_700}


# Le mode avancé : n'importe quelle valeur entre ces bornes. C'est le verdict mémoire
# qui dit ensuite si ce PC peut vraiment l'entraîner.
BORNES = {
    "n_layer": (1, 48),
    "n_embd": (64, 2048),
    "n_head": (1, 32),
    "block_size": (32, 2048),
    "batch_size": (1, 128),
    "grad_accum_steps": (1, 64),
    "dropout": (0.0, 0.5),
    "learning_rate": (1e-6, 1e-2),
}
DECIMAUX = ("dropout", "learning_rate")
LECTURES_CHOIX = [1, 2, 3, 5, 10]


def valider(reglages):
    """Les réglages avancés, vérifiés. ValueError si l'un d'eux ne convient pas."""
    propre = {}
    for cle, (mini, maxi) in BORNES.items():
        valeur = (reglages or {}).get(cle)
        genre = (int, float) if cle in DECIMAUX else int
        if isinstance(valeur, bool) or not isinstance(valeur, genre) or not mini <= valeur <= maxi:
            raise ValueError(f"Réglage invalide : {cle}.")
        propre[cle] = valeur
    # chaque tête doit recevoir un nombre entier et pair de dimensions (RoPE)
    if propre["n_embd"] % (2 * propre["n_head"]):
        raise ValueError(f"{propre['n_head']} têtes ne vont pas avec une largeur de {propre['n_embd']}.")
    return propre


def _reglages(taille):
    return PRESETS[taille] if isinstance(taille, str) else taille


def parametres(taille):
    p = _reglages(taille)
    return vd.compter_params(p["n_embd"], p["n_layer"], 4000)


def debit(taille):
    """Tokens par seconde : la mesure, ou entre les deux mesures les plus proches en taille."""
    points = sorted((math.log(parametres(n)), d) for n, d in _DEBIT.items())
    x = math.log(parametres(taille))
    if x <= points[0][0]:
        return points[0][1]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return points[-1][1] * math.exp(points[-1][0] - x)     # plus gros : ralentit d'autant


def plafond(ram_mo, carte_mo=None):
    """Le plus gros modèle que cette mémoire peut entraîner : les mêmes limites que le verdict « Impossible ».
    {"params": maximum en mémoire (réglages avancés), "taille": nom de la plus grande taille proposée qui tient,
    "params_taille": ses paramètres} ; "taille" vaut None si aucune ne tient."""
    limite = carte_mo * 0.85 if carte_mo else ram_mo * 0.8

    def tient(n_embd, n_layer):
        return vd.memoire_mo(n_embd, n_layer, 256, 4, 4000) + vd._CUDA <= limite

    formes = [(l, c) for c in range(64, 2049, 64) for l in range(1, 49) if tient(c, l)]
    maxi = max((vd.compter_params(c, l, 4000) for l, c in formes), default=0)
    proposees = [n for n in TAILLES
                 if vd.memoire_mo(PRESETS[n]["n_embd"], PRESETS[n]["n_layer"], PRESETS[n]["block_size"],
                                  PRESETS[n]["batch_size"], 4000) + vd._CUDA <= limite]
    grande = max(proposees, key=parametres) if proposees else None
    return {"params": maxi, "taille": grande and TAILLES[grande], "params_taille": parametres(grande) if grande else 0}


def _par_pas(taille):
    p = _reglages(taille)
    return p["batch_size"] * p["grad_accum_steps"] * p["block_size"]


def etapes(taille, tokens, lectures=LECTURES):
    return max(ETAPES_MIN, round(lectures * tokens / _par_pas(taille)))


def facteur_pc(modeles=None, defaut=1.0):
    """Vitesse de ce PC comparée à la référence, d'après les entraînements déjà faits.
    `defaut` est rendu quand aucun entraînement ne permet de la mesurer."""
    rapports = []
    for chemin in glob.glob(os.path.join(modeles or os.path.join(ROOT, "model"), "*", "log_active.json")):
        try:
            with open(chemin, encoding="utf-8") as f:
                log = json.load(f)
            taille = log["preset"]
            if log["iteration_courante"] < 3000:     # trop court : la mesure ne dit rien
                continue
            rapports.append(log["vitesse_its"] * _par_pas(taille) / _DEBIT[taille])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return statistics.median(rapports) if rapports else defaut


def minutes(taille, mo, facteur=1.0, lectures=LECTURES):
    tokens = mo * 1e6 / OCTETS_PAR_TOKEN
    secondes = etapes(taille, tokens, lectures) * _par_pas(taille) / (debit(taille) * facteur)
    return round(secondes / 60) + 1        # environ une minute pour préparer les textes


def sources(racine=ROOT):
    """Les fichiers de textes de data/ : [{"fichier": "data/…", "mo": …}], sans les copies."""
    vus = {}
    miens = os.path.join("data", "mes_textes", "")
    for chemin in sorted(glob.glob(os.path.join(racine, "data", "**", "*.txt"), recursive=True),
                         key=lambda c: (c.count(os.sep), c)):
        octets = os.path.getsize(chemin)
        if "_melanges" in chemin:
            continue
        # mes textes restent proposés même petits
        if octets > 100_000 or miens in chemin:
            with open(chemin, "rb") as f:                # hachage en flux : évite de charger tout le corpus en RAM
                empreinte = hashlib.file_digest(f, "sha1").hexdigest()
            vus.setdefault(empreinte, {"fichier": os.path.relpath(chemin, racine).replace(os.sep, "/"),
                                    "mo": max(round(octets / 1e6, 1), 0.1)})
    return list(vus.values())
