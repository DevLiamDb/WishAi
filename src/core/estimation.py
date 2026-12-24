"""Combien de temps prendra une nouvelle IA ? D'après sa taille et les textes choisis.

N'importe pas torch : l'application l'utilise sans toucher à la carte graphique.
"""

import glob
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


# Ce que le mode avancé propose. Rien d'autre n'est accepté.
CHOIX = {
    "n_layer": [4, 6, 8, 10, 12, 16],
    "n_embd": [128, 256, 384, 512, 768],
    "n_head": [4, 6, 8, 12],
    "block_size": [128, 256, 512],
    "batch_size": [2, 4, 8, 16],
    "grad_accum_steps": [1, 2, 4, 8],
    "dropout": [0.0, 0.1, 0.15, 0.2, 0.3],
    "learning_rate": [1e-4, 3e-4, 6e-4, 1e-3],
}
LECTURES_CHOIX = [1, 2, 3, 5, 10]


def valider(reglages):
    """Les réglages avancés, vérifiés. ValueError si l'un d'eux ne convient pas."""
    propre = {}
    for cle, permis in CHOIX.items():
        valeur = (reglages or {}).get(cle)
        if isinstance(valeur, bool) or valeur not in permis:
            raise ValueError(f"Réglage invalide : {cle}.")
        propre[cle] = permis[permis.index(valeur)]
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
    for chemin in sorted(glob.glob(os.path.join(racine, "data", "**", "*.txt"), recursive=True),
                         key=lambda c: (c.count(os.sep), c)):
        octets = os.path.getsize(chemin)
        if octets > 100_000:
            vus.setdefault(octets, {"fichier": os.path.relpath(chemin, racine).replace(os.sep, "/"),
                                    "mo": round(octets / 1e6, 1)})
    return list(vus.values())
