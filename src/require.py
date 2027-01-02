# require.py -- installe les dependances WishAI (une seule fois)
#
# Systeme de lock : si tout est deja installe, demarre en < 1 seconde.
# Reinstalle uniquement ce qui manque ou si les paquets ont change.

import subprocess, sys, os, json, hashlib, re, time
from importlib import metadata

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK_FILE = os.path.join(ROOT, "system", "deps.lock")

# -- Paquets requis --------------------------------------------------
PAQUETS_BASE = {
    "psutil"         : "psutil",
    "numpy"          : "numpy",
    "safetensors"    : "safetensors",
    "requests"       : "requests",
    "datasets"       : "datasets>=5.0.1",   # avant : lecture de fichiers hors du jeu téléchargé
    "huggingface_hub": "huggingface_hub",
    "gguf"           : "gguf",
    "onnx"           : "onnx",
    "onnx_ir"        : "onnx-ir",
    "onnxruntime"    : "onnxruntime",
}

# WishAI n'utilise que torch (ni torchvision ni torchaudio : plusieurs Go inutiles).
# 2.10 : les versions antérieures laissent un .pt piégé contourner le chargement sûr
TORCH_PKGS = "torch>=2.10"
TORCH_CPU  = TORCH_PKGS
# Index CUDA essayés du plus récent au plus ancien : un index qui ne publie plus de
# roues pour ta version de Python échoue vite, on passe au suivant. Pour forcer :
#   WISHAI_TORCH_INDEX=cu126  python go.py   (ou xpu, rocm6.2, cpu)
TORCH_INDEX_CUDA = ["cu132", "cu130", "cu128", "cu126"]   # les plus anciens n'ont pas torch 2.10
TORCH_INDEX_ROCM = ["rocm7.1", "rocm7.0", "rocm6.4", "rocm6.3"]  # AMD Radeon sous Linux
TORCH_URL        = "https://download.pytorch.org/whl/"

PAQUETS_GPU = {}


def gpu_nvidia():
    try:
        return subprocess.run(
            ["nvidia-smi"], capture_output=True, timeout=5
        ).returncode == 0
    except Exception:
        return False


# Versions sous lesquelles une faille connue oblige à mettre à jour
MINIMUMS = {"torch": (2, 10), "datasets": (5, 0, 1)}


def version_suffisante(nom_import):
    minimum = MINIMUMS.get(nom_import)
    if not minimum:
        return True
    try:
        texte = metadata.version(nom_import).split("+")[0]
    except metadata.PackageNotFoundError:
        return False
    return tuple(int(n) for n in re.findall(r"\d+", texte)[:len(minimum)]) >= minimum


def importer_ok(nom_import):
    """Retourne True si le paquet est importable et fonctionnel."""
    try:
        __import__(nom_import)
        return version_suffisante(nom_import)
    except Exception:
        return False


def torch_status():
    """Retourne 'ok', 'absent' ou 'corrompu'."""
    try:
        __import__("torch")
        return "ok" if version_suffisante("torch") else "ancien"
    except ImportError:
        return "absent"
    except OSError:
        return "corrompu"
    except Exception:
        return "corrompu"


def gpu_amd_linux():
    if not sys.platform.startswith("linux"):
        return False
    if os.path.exists("/dev/kfd"):
        return True
    try:
        return subprocess.run(
            ["rocm-smi", "--showid"], capture_output=True, timeout=3
        ).returncode == 0
    except Exception:
        return False


def backend_utilisable(backend="cuda"):
    """True si torch (déjà installé) voit l'accélérateur demandé. Lancé en sous-processus."""
    checks = {
        "cuda": "torch.cuda.is_available()",
        "rocm": "torch.cuda.is_available()",
        "xpu":  "getattr(torch, 'xpu', None) is not None and torch.xpu.is_available()",
        "mps":  "getattr(torch.backends, 'mps', None) is not None and torch.backends.mps.is_available()",
    }
    expr = checks.get(backend, "torch.cuda.is_available()")
    try:
        return subprocess.run(
            [sys.executable, "-c",
             f"import sys, torch; sys.exit(0 if ({expr}) else 1)"],
            capture_output=True, timeout=120
        ).returncode == 0
    except Exception:
        return False


def cuda_utilisable():
    """True si torch (deja installe) voit le GPU. Lance dans un sous-processus :
    un torch tout juste installe ne se recharge pas dans ce processus."""
    return backend_utilisable("cuda")


def _installer_torch_cpu():
    """Sous Linux, utilise l'index /whl/cpu (~200 Mo au lieu de ~3 Go PyPI avec CUDA)."""
    if sys.platform.startswith("linux"):
        return pip_install(TORCH_CPU + " --index-url " + TORCH_URL + "cpu")
    return pip_install(TORCH_CPU)


def installer_torch(gpu):
    """Installe torch adapté au matériel.
    • Variable WISHAI_TORCH_INDEX : force un index précis (ex. cu128, xpu, rocm6.3, cpu).
    • GPU NVIDIA : essaie les index CUDA un par un et garde le premier fonctionnel.
    • AMD Linux (ROCm) : essaie les index ROCm.
    • Apple Silicon (macOS ARM64) : wheel officiel PyTorch (inclut MPS).
    • Repli : version CPU.
    """
    force = os.environ.get("WISHAI_TORCH_INDEX", "").strip().lower()
    if force == "cpu":
        print("  Installation PyTorch CPU (demandee via WISHAI_TORCH_INDEX=cpu)")
        return _installer_torch_cpu()
    if force:
        cible = "xpu" if force == "xpu" else ("rocm" if force.startswith("rocm") else "cuda")
        print("  essai de l'index PyTorch " + force + " ...")
        if pip_install(TORCH_PKGS + " --index-url " + TORCH_URL + force):
            if backend_utilisable(cible):
                print("  torch (" + force + ") : OK")
                return True
            print("  torch installe mais accelerateur inutilisable avec " + force + " -- repli CPU")
            pip_run("uninstall torch -y")
        return _installer_torch_cpu()

    if gpu:
        print("  GPU NVIDIA detecte (CUDA)")
        for index in TORCH_INDEX_CUDA:
            print("  essai de l'index PyTorch " + index + " ...")
            if pip_install(TORCH_PKGS + " --index-url " + TORCH_URL + index):
                if cuda_utilisable():
                    print("  torch + CUDA (" + index + ") : OK")
                    return True
                print("  torch installe mais CUDA inutilisable avec " + index
                      + " (pilote NVIDIA trop ancien ?) -- essai suivant")
                pip_run("uninstall torch -y")
        print("  Aucun index CUDA n'a fonctionne -- installation CPU (plus lent).")
    elif gpu_amd_linux():
        print("  GPU AMD detecte (ROCm Linux)")
        for index in TORCH_INDEX_ROCM:
            print("  essai de l'index PyTorch " + index + " ...")
            if pip_install(TORCH_PKGS + " --index-url " + TORCH_URL + index):
                if backend_utilisable("rocm"):
                    print("  torch + ROCm (" + index + ") : OK")
                    return True
                pip_run("uninstall torch -y")
        print("  Aucun index ROCm n'a fonctionne -- installation CPU.")
    elif sys.platform == "darwin":
        print("  macOS detecte (PyTorch standard avec support Apple Silicon MPS)")
    else:
        print("  CPU uniquement (pour Intel Arc/Core Ultra : WISHAI_TORCH_INDEX=xpu)")
    return _installer_torch_cpu()


def _confirmer(question):
    """Question o/N ; toujours « non » si le terminal n'est pas interactif."""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    try:
        return input("  " + question + " [o/N] > ").strip().lower() in ("o", "oui", "y", "yes")
    except EOFError:
        return False


def check_and_install_julia():
    """Verifie si Julia est installe ; propose (sur confirmation) de l'installer via
    winget sur Windows. Julia n'est utile que pour les estimations avancees."""
    try:
        subprocess.run(["julia", "--version"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        if sys.platform == "win32":
            print("\n  Julia est introuvable (optionnel : estimations avancees de duree).")
            if not _confirmer("Installer Julia avec winget maintenant ?"):
                print("  Ignore. Tu pourras l'installer plus tard depuis julialang.org")
                return
            print("\n  📥 Installation de Julia (cela peut prendre quelques minutes)...")
            try:
                subprocess.run(["winget", "install", "--id", "Julialang.Juliaup", "-e", "--silent", "--accept-package-agreements", "--accept-source-agreements"])
                print("  ✅ Julia installe avec succes !")
                # Laisse un instant a Windows pour mettre a jour le PATH si possible
                time.sleep(2)
            except Exception as e:
                print(f"  ⚠️ Erreur lors de l'installation de Julia : {e}")
                print("     Veuillez installer Julia manuellement depuis julialang.org")
                return
        else:
            print("  Julia : optionnel, absent (ignoré).")
            return

    # Installe aussi les paquets Julia
    try:
        print("  Verification des paquets Julia (LsqFit, JSON)...")
        # Pkg.add installe s'il manque, met a jour ou ignore s'il est a jour
        subprocess.run(["julia", "-e", "using Pkg; Pkg.add([\"LsqFit\", \"JSON\"])"], capture_output=True, check=True)
    except Exception:
        pass


def pip_run(commande):
    """Lance une commande pip simple (pas de capture)."""
    subprocess.run([sys.executable, "-m", "pip"] + commande.split())


def pip_install(commande):
    """Lance pip install sans cache disque (évite d'accumuler 2,5 à 7,5 Go de roues PyTorch).
    Gère Ctrl+C proprement."""
    proc = subprocess.Popen(
        [sys.executable, "-m", "pip", "install", "--no-cache-dir"] + commande.split(),
        stderr=subprocess.PIPE,
    )
    try:
        _, stderr = proc.communicate()
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        print("\n  Installation annulee (Ctrl+C).")
        sys.exit(0)
    if proc.returncode != 0:
        print("  [ERREUR pip] " + stderr.decode(errors="ignore").strip()[-300:])
        return False
    return True


def empreinte_env():
    gpu = gpu_nvidia()
    force = os.environ.get("WISHAI_TORCH_INDEX", "").strip().lower()
    contenu = (
        sys.version + "|gpu=" + str(gpu)
        + "|rocm=" + str(gpu_amd_linux())
        + "|index=" + force
        + "|" + str(sorted(PAQUETS_BASE.keys()))
        + "|" + str(sorted(PAQUETS_GPU.keys()))
        + "|" + str(sorted(MINIMUMS.items()))
    )
    return hashlib.sha256(contenu.encode()).hexdigest()[:16], gpu


def lire_lock():
    try:
        with open(LOCK_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def ecrire_lock(empreinte):
    try:
        with open(LOCK_FILE, "w", encoding="utf-8") as f:
            json.dump({"empreinte": empreinte, "python": sys.version}, f)
    except Exception:
        pass


# -- Avertissement si hors virtualenv --------------------------------
def _dans_venv():
    if sys.prefix != sys.base_prefix:
        return True
    if os.environ.get("CONDA_DEFAULT_ENV"):
        return True
    return False

# -- Verification rapide via lock file -------------------------------
empreinte, gpu = empreinte_env()
lock = lire_lock()

if lock.get("empreinte") == empreinte:
    if importer_ok("torch") and importer_ok("safetensors") and importer_ok("psutil") and importer_ok("datasets"):
        print("  dependances OK")
        sys.exit(0)

# On n'avertit que s'il y a quelque chose à installer
_a_installer = torch_status() != "ok" or any(not importer_ok(n) for n in PAQUETS_BASE)
if _a_installer and not _dans_venv():
    print()
    print("  /!\\ ATTENTION : pas de virtualenv detecte.")
    print("  Les paquets vont etre installes dans Python GLOBAL.")
    print()
    print("  Conseil : cree un venv d'abord :")
    print("    python -m venv .venv")
    print("    .venv\\Scripts\\activate    (Windows)")
    print("    source .venv/bin/activate   (Linux/Mac)")
    print()
    if not _confirmer("Continuer quand meme ?"):
        print("  Annule.")
        sys.exit(1)
    print()

# -- Installation necessaire -----------------------------------------
print("\n  WishAI -- verification des dependances\n")

# Torch
_torch = torch_status()
_index_force = os.environ.get("WISHAI_TORCH_INDEX", "").strip().lower()
if _index_force and lock.get("empreinte") != empreinte:
    print(f"  changement d'index PyTorch demande ({_index_force}) -- reinstallation...")
    pip_run("uninstall torch -y")
    installer_torch(gpu)
elif _torch == "ok":
    print("  torch : OK")
elif _torch == "ancien":
    print("  torch trop ancien (faille connue) -- mise a jour...")
    installer_torch(gpu)
elif _torch == "corrompu":
    print("  torch corrompu (DLL invalide) -- desinstallation + reinstallation...")
    pip_run("uninstall torch torchvision torchaudio -y")
    installer_torch(gpu)
else:
    print("  torch absent -- installation...")
    installer_torch(gpu)

# Paquets de base
manquants = [pip for nom, pip in PAQUETS_BASE.items() if not importer_ok(nom)]
if manquants:
    print("  installation : " + " ".join(manquants))
    pip_install(" ".join(manquants))
else:
    print("  paquets de base : OK")

# Paquets GPU
if gpu:
    manquants_gpu = [pip for nom, pip in PAQUETS_GPU.items() if not importer_ok(nom)]
    if manquants_gpu:
        print("  installation GPU : " + " ".join(manquants_gpu))
        pip_install(" ".join(manquants_gpu))
    else:
        print("  paquets GPU : OK")

# Verification finale
erreurs = [n for n in PAQUETS_BASE if not importer_ok(n)]
_torch_final = torch_status()
if erreurs or _torch_final != "ok":
    print("\n  ATTENTION : paquets toujours manquants : " + str(erreurs))
    if _torch_final != "ok":
        print("  torch inaccessible -- essaie manuellement :")
        print("    pip uninstall torch -y")
        if gpu:
            print("    pip install torch --index-url " + TORCH_URL + "cu126   (ou cu128, cu130...)")
        else:
            print("    pip install torch")
    sys.exit(1)

check_and_install_julia()

ecrire_lock(empreinte)
print("\n  tout est installe OK\n")
