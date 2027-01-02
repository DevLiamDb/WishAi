"""
Couche matérielle universelle PyTorch — WishAI.

Centralise la détection et l'utilisation du matériel (NVIDIA CUDA, AMD ROCm,
Intel XPU, Apple Silicon MPS, CPU) ainsi que les optimisations PyTorch 2.10+ :
  • TF32 (set_float32_matmul_precision("high")) sur CUDA / XPU
  • Précision mixte (AMP) adaptée à chaque accélérateur (bf16 / fp16 / fp32)
  • AdamW fusionné (fused=True) avec weight decay sélectif (excluant RMSNorm/1D)
  • Reprise compatible avec les anciens checkpoints à un seul groupe d'optimiseur
  • Synchronisation, vidage cache et suivi mémoire multi-backend
"""

import contextlib
import os
import platform
import shutil
import subprocess
import sys

import psutil
import torch


class _ScalerInactif:
    """Remplaçant léger de GradScaler quand fp16 n'est pas utilisé (bf16, MPS, XPU, CPU).
    Évite les avertissements PyTorch sur les backends sans GradScaler."""

    def is_enabled(self):
        return False

    def scale(self, perte):
        return perte

    def unscale_(self, optimiseur):
        pass

    def step(self, optimiseur):
        optimiseur.step()

    def update(self):
        pass


def _xpu_disponible():
    xpu = getattr(torch, "xpu", None)
    try:
        return xpu is not None and bool(xpu.is_available())
    except Exception:
        return False


def _mps_disponible():
    mps = getattr(torch.backends, "mps", None)
    try:
        return mps is not None and bool(mps.is_available())
    except Exception:
        return False


def est_rocm():
    """Vrai si PyTorch tourne sur AMD ROCm (qui expose l'API torch.cuda via HIP)."""
    return bool(torch.cuda.is_available() and getattr(torch.version, "hip", None))


def detecter_device():
    """Retourne le meilleur device PyTorch disponible : 'cuda', 'xpu', 'mps' ou 'cpu'.
    Respecte WISHAI_DEVICE si demandé explicitement et disponible."""
    force = os.environ.get("WISHAI_DEVICE", "").strip().lower()
    if force == "cpu":
        return "cpu"
    if force == "cuda" and torch.cuda.is_available():
        return "cuda"
    if force == "xpu" and _xpu_disponible():
        return "xpu"
    if force == "mps" and _mps_disponible():
        return "mps"

    if torch.cuda.is_available():
        return "cuda"
    if _xpu_disponible():
        return "xpu"
    if _mps_disponible():
        return "mps"
    return "cpu"


def infos_materiel(device=None):
    """Retourne un dict décrivant l'accélérateur actif :
    {device, backend, nom, vram_go, memoire_unifiee}.
    """
    dev = device or detecter_device()
    if dev == "cuda" and torch.cuda.is_available():
        backend = "rocm" if est_rocm() else "cuda"
        nom = torch.cuda.get_device_name(0)
        vram_go = torch.cuda.get_device_properties(0).total_memory / 1e9
        return {
            "device": "cuda",
            "backend": backend,
            "nom": nom,
            "vram_go": vram_go,
            "memoire_unifiee": False,
        }
    if dev == "xpu" and _xpu_disponible():
        nom = torch.xpu.get_device_name(0)
        vram_go = torch.xpu.get_device_properties(0).total_memory / 1e9
        return {
            "device": "xpu",
            "backend": "xpu",
            "nom": nom,
            "vram_go": vram_go,
            "memoire_unifiee": False,
        }
    if dev == "mps" and _mps_disponible():
        ram_totale = psutil.virtual_memory().total / 1e9
        return {
            "device": "mps",
            "backend": "mps",
            "nom": "Apple Silicon (MPS)",
            "vram_go": ram_totale * 0.6,
            "memoire_unifiee": True,
        }
    return {
        "device": "cpu",
        "backend": "cpu",
        "nom": "Pas de GPU (CPU uniquement)",
        "vram_go": 0.0,
        "memoire_unifiee": False,
    }


def configurer_allocateur():
    """Configure PYTORCH_ALLOC_CONF de façon sûre selon l'OS (à appeler avant l'init CUDA).
    • Linux : expandable_segments:True réduit fortement la fragmentation VRAM.
    • Windows : max_split_size_mb:128 (expandable_segments n'est pas supporté sous Windows).
    """
    if sys.platform.startswith("linux"):
        os.environ.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
    elif sys.platform == "win32":
        os.environ.setdefault("PYTORCH_ALLOC_CONF", "max_split_size_mb:128")


def _mps_bf16_supporte():
    """bfloat16 sur Apple Silicon MPS requiert macOS 14+ (Sonoma / Sequoia)."""
    if sys.platform != "darwin":
        return True
    try:
        ver = platform.mac_ver()[0]
        return bool(ver) and int(ver.split(".")[0]) >= 14
    except Exception:
        return False


def _cuda_bf16_natif():
    """Vrai uniquement si le GPU NVIDIA supporte bfloat16 matériellement (Ampere+ / sm_80+),
    sans émulation logicielle lente sur Turing/Volta/Pascal."""
    try:
        return bool(torch.cuda.is_bf16_supported(including_emulation=False))
    except TypeError:
        return bool(torch.cuda.is_bf16_supported())


def dtype_inference(device):
    """Précision optimale des poids en inférence/chat : bf16/fp16 sur GPU (-50 % VRAM),
    float32 sur CPU (évite aussi le surcoût de dispatch d'autocast en T=1)."""
    if device == "cuda" and torch.cuda.is_available():
        return torch.bfloat16 if _cuda_bf16_natif() else torch.float16
    if device == "xpu" and _xpu_disponible():
        return torch.bfloat16
    if device == "mps" and _mps_disponible():
        return torch.bfloat16 if _mps_bf16_supporte() else torch.float16
    return torch.float32


def activer_optimisations(device):
    """Active les optimisations PyTorch sûres (allocateur + TF32 sur GPU compatible)."""
    configurer_allocateur()
    if device in ("cuda", "xpu") and hasattr(torch, "set_float32_matmul_precision"):
        try:
            torch.set_float32_matmul_precision("high")
        except Exception:
            pass


def configurer_amp(device):
    """Configure la précision mixte adaptée au matériel.

    Retourne (amp_on, amp_dtype, amp_ctx, scaler, etiquette).
    """
    if device == "cuda" and torch.cuda.is_available():
        bf16 = _cuda_bf16_natif()
        dtype = torch.bfloat16 if bf16 else torch.float16
        ctx = torch.amp.autocast(device_type="cuda", dtype=dtype)
        scaler = torch.amp.GradScaler("cuda", enabled=True) if dtype == torch.float16 else _ScalerInactif()
        label = "bfloat16" if bf16 else "float16"
        return True, dtype, ctx, scaler, label

    if device == "xpu" and _xpu_disponible():
        dtype = torch.bfloat16
        ctx = torch.amp.autocast(device_type="xpu", dtype=dtype)
        return True, dtype, ctx, _ScalerInactif(), "bfloat16"

    if device == "mps" and _mps_disponible():
        if _mps_bf16_supporte():
            dtype = torch.bfloat16
            ctx = torch.amp.autocast(device_type="mps", dtype=dtype)
            return True, dtype, ctx, _ScalerInactif(), "bfloat16"
        return False, torch.float32, contextlib.nullcontext(), _ScalerInactif(), "float32"

    return False, torch.float32, contextlib.nullcontext(), _ScalerInactif(), "float32"


def creer_adamw(modele, lr, device="cpu", weight_decay=0.01):
    """Crée un AdamW optimisé :
    • Sépare les tenseurs 2D+ (weight_decay appliqué) des tenseurs 1D comme RMSNorm (weight_decay=0).
    • Active fused=True sur CUDA et XPU (un seul noyau GPU pour tous les paramètres).
    """
    avec_decay = [p for p in modele.parameters() if p.requires_grad and p.ndim >= 2]
    sans_decay = [p for p in modele.parameters() if p.requires_grad and p.ndim < 2]
    groupes = []
    if avec_decay:
        groupes.append({"params": avec_decay, "weight_decay": weight_decay})
    if sans_decay:
        groupes.append({"params": sans_decay, "weight_decay": 0.0})
    if not groupes:
        groupes = [{"params": list(modele.parameters()), "weight_decay": weight_decay}]

    if device in ("cuda", "xpu"):
        try:
            return torch.optim.AdamW(groupes, lr=lr, fused=True)
        except Exception:
            pass
    return torch.optim.AdamW(groupes, lr=lr)


def charger_optimiseur(optimiseur, state_dict):
    """Recharge l'état de l'optimiseur, avec repli propre si le checkpoint vient
    d'une version antérieure (1 groupe au lieu de 2) ou d'un autre backend (ex. CUDA → CPU/MPS)."""
    if not state_dict:
        return False
    fused_cible = [g.get("fused", False) for g in optimiseur.param_groups]
    try:
        optimiseur.load_state_dict(state_dict)
        for g, f in zip(optimiseur.param_groups, fused_cible):
            if "fused" in g:
                g["fused"] = f
            if f:
                # AdamW non-fused stocke step sur CPU ; fused=True exige step sur p.device
                for p in g["params"]:
                    st = optimiseur.state.get(p)
                    if st and isinstance(st.get("step"), torch.Tensor) and st["step"].device != p.device:
                        st["step"] = st["step"].to(p.device)
        return True
    except (ValueError, RuntimeError, KeyError) as e:
        print(f"  ⚠️  État optimiseur incompatible ({e}) — "
              "poids du modèle repris, optimiseur réinitialisé.")
        return False


def synchroniser(device):
    """Attend la fin des calculs GPU en cours (utile pour mesurer la vitesse)."""
    try:
        if device == "cuda" and torch.cuda.is_available():
            torch.cuda.synchronize()
        elif device == "xpu" and _xpu_disponible():
            torch.xpu.synchronize()
        elif device == "mps" and _mps_disponible():
            torch.mps.synchronize()
    except Exception:
        pass


def vider_cache(device=None):
    """Libère la mémoire tampon inutilisée du GPU actif."""
    dev = device or detecter_device()
    try:
        if dev == "cuda" and torch.cuda.is_available():
            torch.cuda.empty_cache()
        elif dev == "xpu" and _xpu_disponible():
            torch.xpu.empty_cache()
        elif dev == "mps" and _mps_disponible():
            torch.mps.empty_cache()
    except Exception:
        pass


def memoire_allouee_go(device=None):
    """Mémoire GPU actuellement allouée par PyTorch (en Go), 0.0 sur CPU."""
    dev = device or detecter_device()
    try:
        if dev == "cuda" and torch.cuda.is_available():
            return torch.cuda.memory_allocated() / 1e9
        if dev == "xpu" and _xpu_disponible():
            return torch.xpu.memory_allocated() / 1e9
        if dev == "mps" and _mps_disponible():
            return torch.mps.current_allocated_memory() / 1e9
    except Exception:
        pass
    return 0.0


def memoire_totale_go(device=None):
    """Mémoire GPU totale (en Go), ou 0.0 sur CPU."""
    return infos_materiel(device)["vram_go"]


def _compilateur_cpp_disponible():
    """Vrai si un compilateur C/C++ (requis par TorchInductor/Triton sur Linux) est présent."""
    return any(shutil.which(c) for c in ("g++", "gcc", "clang++", "clang"))


def peut_compiler(device):
    """Vrai si torch.compile est stable et utilisable sur cette plateforme."""
    if os.environ.get("WISHAI_COMPILE", "").strip().lower() in ("0", "false", "non", "no"):
        return False
    if not hasattr(torch, "compile"):
        return False
    if not (device in ("cuda", "xpu") and sys.platform.startswith("linux")):
        return False
    return _compilateur_cpp_disponible()


def _securiser_dynamo_wsl():
    """Contourne un bug PyTorch 2.x sur WSL2/Linux : _cuda_system_info_comment()
    appelle subprocess.check_output(['nvcc', '--version']) en ne capturant pas
    PermissionError (OSError) quand un dossier Windows protégé figure dans PATH."""
    try:
        import torch._dynamo.debug_utils as _du
        orig = getattr(_du, "_cuda_system_info_comment", None)
        if orig is None or getattr(orig, "_wishai_safe", False):
            return
        def _safe():
            try:
                return orig()
            except OSError:
                return "# nvcc unavailable\n"
        _safe._wishai_safe = True
        _du._cuda_system_info_comment = _safe
    except Exception:
        pass


def compiler_modele(modele, device):
    """Compile le modèle avec torch.compile sur Linux+GPU avec repli automatique sûr.

    Retourne (modele_pret, actif: bool, detail: str).
    Active suppress_errors=True pour qu'un échec tardif d'Inductor/Triton au pas 0
    bascule silencieusement en mode eager sans jamais planter l'entraînement.
    """
    if not peut_compiler(device):
        raison = "désactivé (WISHAI_COMPILE=0)" if os.environ.get("WISHAI_COMPILE", "").strip().lower() in ("0", "false", "non", "no") else "ignoré (Linux+GPU+g++ requis)"
        return modele, False, raison
    try:
        _securiser_dynamo_wsl()
        try:
            import torch._dynamo as _dynamo
            _dynamo.config.suppress_errors = True
        except Exception:
            pass
        return torch.compile(modele), True, "activé"
    except Exception as e:
        return modele, False, f"indisponible ({e})"


def eco_vram_demande():
    """Vrai si le mode Éco VRAM (gradient checkpointing) est activé via WISHAI_ECO_VRAM=1."""
    return os.environ.get("WISHAI_ECO_VRAM", "").strip().lower() in ("1", "true", "oui", "yes")


def lire_rocm_temp():
    """Lit la température GPU AMD via rocm-smi (Linux), ou None si indisponible."""
    try:
        r = subprocess.run(
            ["rocm-smi", "--showtemp", "--csv"],
            capture_output=True, text=True, timeout=2,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if r.returncode != 0:
            return None
        for ligne in r.stdout.splitlines()[1:]:
            for champ in ligne.split(",")[1:]:
                champ = champ.strip()
                if champ:
                    try:
                        return float(champ)
                    except ValueError:
                        continue
    except Exception:
        return None
    return None
