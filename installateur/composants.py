"""Installe les composants Python de WishAI. Lancé par WishAI-Setup avec le Python de WishAI.

    python installateur/composants.py <uv.exe> <fr|en>

Relancer l'installateur répare une installation incomplète : ce qui est déjà là n'est pas retéléchargé.
"""

import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
JOURNAL = os.path.join(os.path.dirname(ICI), "system", "logs", "installation.log")

# Un vrai calcul : une carte trop ancienne se dit disponible, puis échoue à la première opération.
ESSAI = ("import torch, numpy, safetensors, psutil, datasets\n"
         "if torch.cuda.is_available(): torch.ones(8, device='cuda').sum().item()\n"
         "print('PyTorch', torch.__version__, '| CUDA' if torch.cuda.is_available() else '| CPU')")


INCOMPATIBLE = 1        # code de uv quand aucune version ne convient ; une erreur de réseau donne 2


def lancer(commande):
    """Lance une commande en la recopiant à l'écran et dans le journal."""
    p = subprocess.Popen(commande, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    for ligne in p.stdout:
        ecrire(ligne.rstrip())
    return p.wait()


def ecrire(texte):
    print(texte, flush=True)
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(texte + "\n")


def installer(uv, moteur, *options):
    commande = [uv, "pip", "install", "--no-config", "--no-progress", "--python", sys.executable,
                "--torch-backend", moteur, "-r", os.path.join(ICI, "versions.txt"), *options]
    code = lancer(commande)
    if code not in (0, INCOMPATIBLE):          # coupure passagère : ce qui est déjà téléchargé est gardé
        code = lancer(commande)
    return code


def main(uv, langue):
    def dire(fr, en):
        ecrire(fr if langue == "fr" else en)

    if os.name == "nt":
        sys.stdout.reconfigure(encoding="oem", errors="replace")
    os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
    open(JOURNAL, "w").close()
    dire("Téléchargement des composants. Cela peut durer plusieurs minutes…",
         "Downloading components. This can take several minutes…")
    premier = os.environ.get("UV_TORCH_BACKEND") or "auto"
    for moteur in ("cpu",) if premier == "cpu" else (premier, "cu126", "cpu"):
        code = installer(uv, moteur, *(() if moteur == premier else ("--reinstall-package", "torch")))
        if code not in (0, INCOMPATIBLE):      # sans ça, une coupure donnerait la version lente à une carte NVIDIA
            dire("Téléchargement impossible. Vérifie ta connexion Internet, puis relance l'installateur.",
                 "Download failed. Check your Internet connection, then run the installer again.")
            return 1
        if code == 0 and lancer([sys.executable, "-c", ESSAI]) == 0:
            dire("Composants installés.", "Components installed.")
            return 0
        dire("Cette version de PyTorch ne marche pas sur ce PC, essai suivant…",
             "This PyTorch build does not work on this PC, trying the next one…")
    dire("PyTorch ne fonctionne pas sur ce PC.", "PyTorch does not work on this PC.")
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
