# protection.py — niveaux de sécurité pour l'entraînement WishAI
# Utilisé par nanogpt_bpe.py, monitor.py et go.py
#
# Choix du niveau (dans cet ordre) :
#   1. variable d'environnement WISHAI_PROTECTION=minim|standard|protection|max
#   2. fichier system/protection.json  →  {"niveau": "max"}
#   3. automatique selon la RAM totale de la machine (voir niveau_auto)
#
# 3 phases par niveau :
#   Phase 1 — alerte_ram       → alerte console + ralentit l'entraînement
#   Phase 2 — pause_ram        → pause (nanogpt_bpe attend en boucle)
#   Phase 3 — critique_ram/temp → arrêt propre + reprise automatique via monitor

import os
import json
import subprocess
import time

NIVEAUX = {
    "minim": {
        "label":         "Minim      — machines puissantes (>32 Go RAM)",
        # Phase 1
        "alerte_ram":    85,    # % RAM → alerte + ralentit
        "ralentir_ms":   80,    # ms de pause ajoutés par itération
        # Phase 2
        "pause_ram":     90,    # % RAM → pause temporaire
        # Phase 3
        "critique_ram":  95,    # % RAM → arrêt + reprise auto
        "critique_temp": 90,    # °C    → arrêt + reprise auto
        # Seuils de reprise (après pause ou critique)
        "resume_ram":    82,    # % RAM → OK pour reprendre
        "resume_temp":   78,    # °C    → OK pour reprendre
    },
    "standard": {
        "label":         "Standard   — recommandé (16-32 Go RAM)",
        "alerte_ram":    75,
        "ralentir_ms":   150,
        "pause_ram":     82,
        "critique_ram":  92,
        "critique_temp": 90,
        "resume_ram":    70,
        "resume_temp":   75,
    },
    "protection": {
        "label":         "Protection — PC moyen ou laptop (8-16 Go RAM)",
        "alerte_ram":    70,
        "ralentir_ms":   200,
        "pause_ram":     78,
        "critique_ram":  85,
        "critique_temp": 90,
        "resume_ram":    65,
        "resume_temp":   72,
    },
    "max": {
        "label":         "Max        — PC ancien ou très limité (<8 Go RAM)",
        "alerte_ram":    60,
        "ralentir_ms":   300,
        "pause_ram":     70,
        "critique_ram":  80,
        "critique_temp": 89,
        "resume_ram":    55,
        "resume_temp":   70,
    },
}

DEFAUT = "standard"
ENV_NIVEAU = "WISHAI_PROTECTION"

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER_NIVEAU = os.path.join(_ROOT, "system", "protection.json")


def niveau_auto(ram_go):
    """Niveau adapté à la RAM totale (tolérance : 32 Go annoncés ≈ 31,8 Go visibles)."""
    if ram_go >= 30:
        return "minim"
    if ram_go >= 15:
        return "standard"
    if ram_go >= 7.5:
        return "protection"
    return "max"


def _ram_totale_go():
    try:
        import psutil
        return psutil.virtual_memory().total / 1e9
    except Exception:
        return None


def choisir_niveau(config_path="", ram_go=None):
    """Retourne le nom du niveau de protection à appliquer (voir l'ordre en tête de fichier)."""
    env = os.environ.get(ENV_NIVEAU, "").strip().lower()
    if env in NIVEAUX:
        return env

    chemin = config_path or FICHIER_NIVEAU
    try:
        with open(chemin, encoding="utf-8") as f:
            niveau = str(json.load(f).get("niveau", "")).strip().lower()
        if niveau in NIVEAUX:
            return niveau
    except Exception:
        pass

    if ram_go is None:
        ram_go = _ram_totale_go()
    return niveau_auto(ram_go) if ram_go else DEFAUT


def charger_seuils(config_path="", ram_go=None):
    """Retourne (dict de seuils, nom du niveau) pour le niveau choisi."""
    nom = choisir_niveau(config_path, ram_go)
    return NIVEAUX[nom], nom


# ── Lecture nvidia-smi (partagée par monitor.py et protection_runtime.py) ──
_avertis = set()
_cache_sante = {}   # gpu -> (timestamp, (memory_used_mib, temp_c))


def _float_ou_none(texte):
    try:
        return float(texte.strip())
    except (TypeError, ValueError, AttributeError):
        return None


def lire_nvidia_sante(gpu=0, ttl=2.0, timeout=2, avertir=False):
    """Lit (memory.used en MiB, temperature.gpu en °C) en UN seul appel nvidia-smi,
    mis en cache pendant `ttl` secondes pour éviter les pauses répétées sous Windows.
    Chaque colonne est parsée séparément ([N/A] sur l'une ne casse pas l'autre)."""
    maintenant = time.monotonic()
    entree = _cache_sante.get(gpu)
    if entree is not None and (maintenant - entree[0]) < ttl:
        res = entree[1]
        if avertir and res == (None, None) and "sante" not in _avertis:
            _avertis.add("sante")
            print("  ⚠️  nvidia-smi illisible — la protection GPU (température/VRAM) est désactivée.")
        return res
    try:
        r = subprocess.run(
            ["nvidia-smi", "--id=" + str(gpu),
             "--query-gpu=memory.used,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if r.returncode != 0:
            raise RuntimeError(f"code {r.returncode}")
        lignes = [l for l in r.stdout.strip().splitlines() if l.strip()]
        parties = lignes[0].split(",") if lignes else []
        mem = _float_ou_none(parties[0]) if len(parties) >= 1 else None
        temp = _float_ou_none(parties[1]) if len(parties) >= 2 else None
        resultat = (mem, temp)
        _cache_sante[gpu] = (time.monotonic(), resultat)
        return resultat
    except Exception as e:
        if avertir and "sante" not in _avertis:
            _avertis.add("sante")
            print(f"  ⚠️  nvidia-smi illisible : {type(e).__name__} — "
                  "la protection GPU (température/VRAM) est désactivée.")
        _cache_sante[gpu] = (time.monotonic(), (None, None))
        return (None, None)


def lire_nvidia(champ, gpu=0, timeout=2, avertir=False):
    """
    Lit un champ nvidia-smi pour le GPU `gpu` (ex: "temperature.gpu", "memory.used").
    Retourne un float, ou None si la lecture échoue. Avec avertir=True, le premier
    échec est signalé (une seule fois) au lieu d'être silencieux.
    """
    try:
        r = subprocess.run(
            ["nvidia-smi", "--id=" + str(gpu), "--query-gpu=" + champ,
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        ligne = r.stdout.strip().splitlines()[0]
        return float(ligne.split(",")[0])
    except Exception as e:
        if avertir and champ not in _avertis:
            _avertis.add(champ)
            print(f"  ⚠️  nvidia-smi illisible ({champ}) : {type(e).__name__} — "
                  "la protection GPU (température/VRAM) est désactivée pour ce champ.")
        return None


def vram_disponible(part_max=0.80):
    """False si la carte est encore presque pleine : relancer retomberait sur le même arrêt."""
    utilisee, totale = lire_nvidia("memory.used"), lire_nvidia("memory.total")
    return utilisee is None or not totale or utilisee / totale <= part_max
