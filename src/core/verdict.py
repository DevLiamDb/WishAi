"""Verdict avant entraînement : est-ce que ça passe sur ce PC ?

N'importe pas torch : l'application l'utilise sans toucher à la carte graphique.
La mémoire est une estimation, calée sur les mesures de scripts/bench.py.
"""

import os
import platform
import subprocess
import sys

_CUDA = 300          # Mo pris par CUDA lui-même
CODE_IMPOSSIBLE = 5  # code de sortie d'un entraînement refusé


def compter_params(n_embd, n_layer, vocab, arch_version=1):
    cache = ((int(8 / 3 * n_embd) + 63) // 64) * 64
    if arch_version >= 2:
        # v2 : GQA (kv = 0.5×) et weight tying (1 seule matrice vocab×n_embd)
        return n_layer * (3 * n_embd**2 + 3 * n_embd * cache + 2 * n_embd) + vocab * n_embd + n_embd
    return n_layer * (4 * n_embd**2 + 3 * n_embd * cache + 2 * n_embd) + 2 * vocab * n_embd + n_embd


def memoire_mo(n_embd, n_layer, block_size, batch_size, vocab, eco_vram=False, arch_version=1):
    """Poids, gradients et AdamW (16 octets par paramètre), plus les calculs d'un batch."""
    poids = compter_params(n_embd, n_layer, vocab, arch_version=arch_version) * 16
    calculs = batch_size * block_size * (n_layer * n_embd * 90 + vocab * 10)
    if eco_vram:
        calculs = int(calculs * 0.4)   # gradient checkpointing : -60 % d'activations en VRAM
    return round((poids + calculs) / 1e6)


def carte_graphique():
    """(mémoire totale, mémoire libre) en Mo, ou None sans GPU supporté (sans importer torch)."""
    # 1. NVIDIA CUDA
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,memory.free", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode == 0 and r.stdout.strip():
            total, libre = r.stdout.splitlines()[0].split(",")
            return int(total), int(libre)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        pass

    # 2. AMD ROCm (Linux)
    if sys.platform.startswith("linux"):
        try:
            r = subprocess.run(["rocm-smi", "--showmeminfo", "vram", "--csv"],
                               capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                for ligne in r.stdout.splitlines()[1:]:
                    cols = [c.strip() for c in ligne.split(",") if c.strip()]
                    if len(cols) >= 3:
                        tot_b, used_b = int(cols[1]), int(cols[2])
                        if tot_b > 0:
                            return tot_b // (1024 * 1024), max(0, (tot_b - used_b) // (1024 * 1024))
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass

    # 3. Apple Silicon MPS (mémoire unifiée : ~60 % utilisable par le GPU)
    if sys.platform == "darwin" and platform.machine() in ("arm64", "aarch64"):
        try:
            import psutil
            vm = psutil.virtual_memory()
            return int(vm.total * 0.6 / 1e6), int(vm.available * 0.6 / 1e6)
        except ImportError:
            pass

    return None


def ram_utilisee():
    try:
        import psutil
        return psutil.virtual_memory().percent
    except ImportError:
        return 0


def verdict(n_embd, n_layer, block_size, batch_size, vocab=4000, gpu=None, ram_pct=None,
            eco_vram=False, arch_version=1):
    """{"niveau": "vert"|"jaune"|"rouge", "texte": ..., "besoin_mo": ...}"""
    gpu = carte_graphique() if gpu is None else gpu
    ram_pct = ram_utilisee() if ram_pct is None else ram_pct
    besoin = memoire_mo(n_embd, n_layer, block_size, batch_size, vocab,
                        eco_vram=eco_vram, arch_version=arch_version) + _CUDA
    fr = f"{besoin / 1000:.1f}".replace(".", ",")

    def rendre(niveau, texte):
        icone = {"vert": "🟢", "jaune": "🟡", "rouge": "🔴"}[niveau]
        return {"niveau": niveau, "texte": f"{icone} {texte}", "besoin_mo": besoin}

    if not gpu:
        try:
            import psutil
            if besoin > psutil.virtual_memory().total / 1e6 * 0.8:
                return rendre("rouge", f"Impossible sur ce PC : il faut environ {fr} Go de mémoire, "
                                       "c'est plus que ce qu'il a.")
        except ImportError:
            pass
        return rendre("jaune", "Pas de carte NVIDIA détectée : ce sera très lent.")
    total, libre = gpu
    if besoin > total * 0.85:      # le même plafond que la protection pendant l'entraînement
        dispo = f"{total / 1000:.1f}".replace(".", ",")
        return rendre("rouge", f"Impossible sur ce PC : il faut environ {fr} Go de mémoire "
                               f"graphique, ta carte en a {dispo} Go.")
    if besoin > libre * 0.9:
        return rendre("jaune", f"Ça risque de coincer : environ {fr} Go nécessaires, "
                               "ferme les applications qui utilisent la carte graphique.")
    if besoin > total * 0.7:
        return rendre("jaune", f"Ça passe, mais ce sera juste : environ {fr} Go de mémoire graphique.")
    if ram_pct > 80:
        return rendre("jaune", f"La RAM est déjà remplie à {ram_pct:.0f} % : ferme des applications "
                               "pour éviter les pauses.")
    return rendre("vert", f"Ça passe sur ce PC (environ {fr} Go de mémoire graphique).")


def refuser(v):
    """Vrai s'il faut arrêter là (WISHAI_FORCE=1 permet d'essayer quand même)."""
    return v["niveau"] == "rouge" and os.environ.get("WISHAI_FORCE") != "1"


def batch_sft(n_embd, n_layer, block_size, vocab=4000, gpu=None, ram_pct=None):
    """Lot conseillé pour un SFT : 16, sinon 8, sinon 4 (premier qui passe au vert)."""
    gpu = gpu or carte_graphique()
    for batch in (16, 8):
        if verdict(n_embd, n_layer, block_size, batch, vocab, gpu, ram_pct)["niveau"] == "vert":
            return batch
    return 4
