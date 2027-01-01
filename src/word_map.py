"""Carte des mots d'une IA : une place pour chaque mot entier, ses voisins et des groupes de sens.

Tout vient des poids et du tokenizer du modèle : rien à préparer pendant l'entraînement.
Le placement prend quelques secondes, puis il est gardé dans model/<nom>/carte_mots.json.
"""

import hashlib
import json
import os
import re
import struct
import threading
from collections import Counter

import model_manager as gm

VOISINS = 10
MAX_MOTS = 2000                  # le placement compare tous les mots deux à deux
VERSION = 3                      # à changer quand le calcul change : les cartes gardées sont refaites
_TEXTE = os.path.join(gm.ROOT, "data", "data.txt")
_LU = 15_000_000                 # le début du texte suffit pour savoir quels mots existent
# Restes d'apostrophes : « Let’s » abîmé en « Letâs », ou la fin de « I’ll »
_ABIME = re.compile(r"â(s|m|re|ll|ve|d)$|nât$|^(ll|ve|re)$")
_verrou = threading.Lock()       # une seule carte calculée à la fois


def _compte():
    """Compte les mots courants sans conserver le Counter en RAM après le calcul."""
    candidats = [_TEXTE,
                 os.path.join(gm.ROOT, "data", "en", "data.txt"),
                 os.path.join(gm.ROOT, "data", "fr", "data.txt")]
    for chemin in candidats:
        try:
            with open(chemin, encoding="utf-8", errors="ignore") as f:
                return Counter(re.findall(r"[^\W\d_]+", f.read(_LU)))
        except OSError:
            continue
    return Counter()


def _lire_tenseur_safetensors_fp32(chemin, cle):
    """Lit un tenseur float32/float16/bfloat16 depuis un fichier .safetensors en pur NumPy
    (sans importer torch → dashboard.py reste léger sous ~30 Mo RAM)."""
    import numpy as np
    with open(chemin, "rb") as f:
        n_entete = struct.unpack("<Q", f.read(8))[0]
        entete = json.loads(f.read(n_entete).decode("utf-8"))
        info = entete[cle]
        debut, fin = info["data_offsets"]
        f.seek(8 + n_entete + debut)
        brut = f.read(fin - debut)
    dtype = info["dtype"]
    shape = tuple(info["shape"])
    if dtype == "F32":
        return np.frombuffer(brut, dtype="<f4").reshape(shape).copy()
    if dtype == "F16":
        return np.frombuffer(brut, dtype="<f2").reshape(shape).astype(np.float32)
    if dtype == "BF16":
        u16 = np.frombuffer(brut, dtype="<u2").reshape(shape)
        return (u16.astype(np.uint32) << 16).view(np.float32)
    raise ValueError(f"Type safetensors non supporté : {dtype}")


def _mots_entiers(vocab, compte):
    """[(mot, id)], du plus courant au plus rare, sans les morceaux comme « ing »."""
    entiers = [(t[:-4], i) for t, i in vocab.items() if t.endswith("</w>") and len(t) > 5 and t[:-4].isalpha()
               and not _ABIME.search(t[:-4])]
    connus = [(m, i) for m, i in entiers if compte[m] >= 40]
    if len(connus) < len(entiers) * .3:      # le texte sur ce PC n'est pas celui de cette IA
        connus = sorted(entiers, key=lambda x: x[1])
    else:
        connus.sort(key=lambda x: -compte[x[0]])
    uniques = {}
    for m, i in connus:                      # « Mom » et « mom » : seulement la forme la plus courante
        uniques.setdefault(m.lower(), (m, i))
    return list(uniques.values())[:MAX_MOTS]


def voisins(poids, combien=VOISINS):
    """(indices, scores) des lignes les plus proches de chaque ligne (cosinus), par blocs pour ménager la RAM."""
    import numpy as np
    n = poids / np.maximum(np.linalg.norm(poids, axis=1, keepdims=True), 1e-8)
    res, scores = [], []
    for debut in range(0, len(n), 512):
        s = n[debut:debut + 512] @ n.T
        s[np.arange(len(s)), np.arange(debut, debut + len(s))] = -2      # pas lui-même
        ordre = np.argsort(-s, axis=1)[:, :combien]
        res += ordre.tolist()
        scores += np.round(np.take_along_axis(s, ordre, axis=1), 3).tolist()
    return res, scores


def niveaux(scores):
    """3 très proche, 2 proche, 1 un peu proche, par rapport à ce qui est habituel pour cette IA."""
    tous = sorted(x for s in scores for x in s)
    haut, bas = tous[len(tous) * 3 // 4], tous[len(tous) // 3]
    return [[3 if x >= haut else 2 if x >= bas else 1 for x in s] for s in scores]


def placer(poids, tours=320, perplexite=18):
    """Place les mots sur un plan en gardant les voisins ensemble (t-SNE). Résultat entre -1 et 1."""
    import numpy as np
    n = len(poids)
    x = poids - poids.mean(0)
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-8)
    d = np.maximum(2 - 2 * (x @ x.T), 0).astype("float32")
    np.fill_diagonal(d, np.inf)
    d -= d.min(1, keepdims=True)

    # Largeur du voisinage de chaque mot, par dichotomie
    bas, haut, b = np.zeros((n, 1), "float32"), np.full((n, 1), np.inf, "float32"), np.full((n, 1), 20, "float32")
    but = np.log(min(perplexite, (n - 1) / 3))
    for _ in range(24):
        q = np.exp(-d * b)
        q /= q.sum(1, keepdims=True)
        large = -(q * np.log(np.maximum(q, 1e-12))).sum(1, keepdims=True) > but
        bas, haut = np.where(large, b, bas), np.where(large, haut, b)
        b = np.where(np.isinf(haut), b * 2, (bas + haut) / 2).astype("float32")
    p = np.maximum((q + q.T) / (2 * n), 1e-12).astype("float32")

    # Départ sur les deux axes principaux : la même IA donne toujours la même carte
    val, vec = np.linalg.eigh(x.T @ x)
    y = (x @ vec[:, -2:]).astype("float32")
    y *= 1e-2 / max(float(y.std()), 1e-8)
    vitesse, gain, pas = np.zeros_like(y), np.ones_like(y), max(n / 3, 50)
    debut = tours // 4
    w = np.empty((n, n), "float32")
    for t in range(tours):
        carres = (y * y).sum(1)
        np.dot(y, y.T, out=w)
        w *= -2
        w += carres[:, None]
        w += carres
        w += 1
        np.reciprocal(w, out=w)
        np.fill_diagonal(w, 0)
        force = w * (-1 / w.sum())
        force += p * 8 if t < debut else p
        force *= w
        pente = 4 * (force.sum(1)[:, None] * y - force @ y)
        gain = np.where(np.sign(pente) != np.sign(vitesse), gain + .2, np.maximum(gain * .8, .01)).astype("float32")
        vitesse = (.5 if t < debut else .8) * vitesse - pas * gain * pente
        y += vitesse
        y -= y.mean(0)
    y -= (y.max(0) + y.min(0)) / 2
    return y / max(float(np.abs(y).max()), 1e-8)


def grouper(y, poids, combien=None):
    """(groupe de chaque mot, [mots qui le représentent]) : des zones voisines sur la carte."""
    import numpy as np
    n = len(y)
    k = combien or int(np.clip(n // 42, 3, 40))
    # Départs bien écartés, puis k-moyennes
    centres = [int(np.argmin((y ** 2).sum(1)))]
    loin = ((y - y[centres[0]]) ** 2).sum(1)
    for _ in range(k - 1):
        centres.append(int(loin.argmax()))
        loin = np.minimum(loin, ((y - y[centres[-1]]) ** 2).sum(1))
    c = y[centres].copy()
    for _ in range(40):
        g = ((y[:, None] - c[None]) ** 2).sum(2).argmin(1)
        for i in range(k):
            if (g == i).any():
                c[i] = y[g == i].mean(0)
    # Un mot isolé ne fait pas un groupe : les trop petits rejoignent leur voisin
    c = c[np.bincount(g, minlength=k) >= max(1, n // (k * 6))]
    k = len(c)
    g = ((y[:, None] - c[None]) ** 2).sum(2).argmin(1)
    u = poids / np.maximum(np.linalg.norm(poids, axis=1, keepdims=True), 1e-8)
    groupes, noms = np.zeros(n, int), []
    for i in range(k):
        membres = np.flatnonzero(g == i)
        if not len(membres):
            continue
        # Les mots les plus typiques du groupe, puis les plus courants d'entre eux (ils sont triés ainsi)
        typiques = membres[np.argsort(-(u[membres] @ u[membres].mean(0)))[:10]]
        groupes[membres] = len(noms)
        noms.append(sorted(typiques.tolist())[:3])
    return groupes.tolist(), noms


def carte(d):
    nom = str((d or {}).get("nom", ""))
    if nom not in (m["nom"] for m in gm.lister()):
        raise ValueError("IA introuvable.")
    dossier = os.path.join(gm.MODELES, nom)
    garde = os.path.join(dossier, "carte_mots.json")
    with _verrou:
        try:
            st_path = os.path.join(dossier, "modele.safetensors")
            if os.path.isfile(st_path):
                poids = _lire_tenseur_safetensors_fp32(st_path, "token_embedding.weight")
            else:
                from core.checkpoints import charger_modele_dossier
                ckpt = charger_modele_dossier(dossier, map_location="cpu", en_fp32=True)
                poids = ckpt["modele_state"]["token_embedding.weight"].detach().float().numpy()
            with open(os.path.join(dossier, "tokenizer.json"), encoding="utf-8") as f:
                vocab = json.load(f)["token_vers_id"]
        except (OSError, KeyError, ValueError):
            raise ValueError("Il manque un fichier à cette IA pour lire ses mots.")
        # L'empreinte suit les poids, pas le nom ni la date : renommer l'IA ne refait pas la carte
        empreinte = f"{VERSION}-{hashlib.sha1(poids.tobytes()).hexdigest()}"
        try:
            with open(garde, encoding="utf-8") as f:
                deja = json.load(f)
            if deja.get("empreinte") == empreinte:
                return deja
        except (OSError, ValueError, AttributeError):
            pass
        mots = [(m, i) for m, i in _mots_entiers(vocab, _compte()) if i < len(poids)]
        if len(mots) < 30:
            raise ValueError("Cette IA connaît trop peu de mots entiers pour dessiner sa carte.")
        poids = poids[[i for _, i in mots]]
        proches, scores = voisins(poids)
        y = placer(poids)
        groupe, noms = grouper(y, poids)
        res = {"empreinte": empreinte, "mots": [m for m, _ in mots], "voisins": proches, "niveaux": niveaux(scores),
               "x": [round(v, 4) for v in y[:, 0].tolist()], "y": [round(v, 4) for v in y[:, 1].tolist()],
               "groupe": groupe, "groupes": noms}
        try:
            gm._ecrire_json(garde, res)
        except OSError:
            pass                              # dossier protégé : la carte marche, elle sera seulement recalculée
        return res
