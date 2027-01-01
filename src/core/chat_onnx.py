"""
Chat léger sur processeur avec ONNX Runtime, sans charger PyTorch (Raspberry Pi, petits PC).

L'export ONNX ne garde pas de cache : tout le texte est recalculé à chaque token.
C'est rapide tant que la question est courte, puis de plus en plus lent.
"""

import json
import os

import numpy as np

# Du plus rapide au plus lent sur processeur
PRECISIONS = ("int8", "int4", "fp32", "fp16")
TOP_P = 0.9        # mêmes valeurs que REGLAGES_CHAT dans model.py (qui importe PyTorch)
PENALITE = 1.1


def trouver_export(dossier, nom):
    """Chemin de l'export ONNX à utiliser, ou None."""
    for precision in PRECISIONS:
        chemin = os.path.join(dossier, "export", f"{nom}-{precision}.onnx")
        if os.path.isfile(chemin):
            return chemin
    return None


def export_perime(dossier, chemin):
    """Vrai si le modèle a été réentraîné depuis l'export."""
    for nom in ("modele.safetensors", "modele.pt"):
        source = os.path.join(dossier, nom)
        if os.path.isfile(source):
            return os.path.getmtime(source) > os.path.getmtime(chemin) + 2
    return False


def ouvrir_session(chemin, fils=0):
    try:
        import onnxruntime as ort
    except ImportError:
        raise ValueError("ONNX Runtime n'est pas installé : relance ./installer/install.sh.")
    options = ort.SessionOptions()
    if fils > 0:
        options.intra_op_num_threads = fils
    return ort.InferenceSession(chemin, options, providers=["CPUExecutionProvider"])


def taille_contexte(dossier):
    try:
        with open(os.path.join(dossier, "log_active.json"), encoding="utf-8") as f:
            return int(json.load(f)["hyperparams"]["block_size"])
    except (OSError, ValueError, KeyError, TypeError):
        return 256


def tirer_token(logits, recents, temperature=0.8, top_p=TOP_P, penalite=PENALITE, fin=None, alea=None):
    """Même tirage que _tirer_token de model.py, en NumPy."""
    logits = np.array(logits, dtype=np.float64)
    if penalite != 1.0 and len(recents):
        vus = np.unique(np.asarray(recents, dtype=np.int64))
        if fin is not None:
            vus = vus[vus != fin]                # ne jamais gêner la fin de réponse
        logits[vus] = np.where(logits[vus] > 0, logits[vus] / penalite, logits[vus] * penalite)
    logits /= max(float(temperature), 1e-5)
    ordre = np.argsort(-logits, kind="stable")
    probs = np.exp(logits[ordre] - logits[ordre[0]])
    probs /= probs.sum()
    if top_p < 1.0:
        garder = probs.cumsum() - probs < top_p
        garder[0] = True
        probs = np.where(garder, probs, 0.0)
        probs /= probs.sum()
    alea = alea or np.random.default_rng()
    return int(ordre[alea.choice(len(probs), p=probs)])


def flux(session, ids, max_tokens, temperature, block_size, fin=None, alea=None):
    """Génère les tokens un à un. S'arrête sur `fin`, qui n'est pas renvoyé."""
    ids = list(ids)
    debut = len(ids)
    depart = max(0, len(ids) - block_size)
    for _ in range(max_tokens):
        # Fenêtre pleine : on repart de la moitié, comme le chat PyTorch
        if len(ids) - depart > block_size:
            depart = len(ids) - max(1, block_size // 2)
        entree = np.array([ids[depart:]], dtype=np.int64)
        logits = session.run(["logits"], {"input_ids": entree})[0][0, -1]
        suivant = tirer_token(logits, ids[max(debut, len(ids) - 64):], temperature, fin=fin, alea=alea)
        if fin is not None and suivant == fin:
            return
        ids.append(suivant)
        yield suivant
