"""Installe les composants Python de WishAI. Lancé par WishAI-Setup avec le Python de WishAI.

    python installateur/composants.py <uv.exe> <fr|en>

Relancer l'installateur répare une installation incomplète ou abîmée : chaque fichier est comparé à
l'empreinte donnée par son paquet, et seuls les paquets touchés sont retéléchargés.
"""

import base64
import csv
import hashlib
import ctypes
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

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


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        while bloc := f.read(1 << 20):
            h.update(bloc)
    return base64.urlsafe_b64encode(h.digest()).rstrip(b"=").decode()


def bon_etat(chemin, attendue, taille):
    try:
        if taille and os.path.getsize(chemin) != int(taille):
            return False
        return empreinte(chemin) == attendue.removeprefix("sha256=")
    except OSError:
        return False


def abimes(site):
    """Noms des paquets dont un fichier manque ou a changé."""
    noms, fichiers = set(), []
    for info in os.listdir(site):
        if not info.endswith(".dist-info"):
            continue
        paquet = info.split("-")[0]
        dossier = os.path.join(site, info)
        liste = os.path.join(dossier, "RECORD")
        if not (os.path.isfile(liste) and os.path.isfile(os.path.join(dossier, "METADATA"))):
            shutil.rmtree(dossier)             # sans sa liste, uv ne peut pas le remplacer : il le verra absent
            noms.add(paquet)
            continue
        with open(liste, encoding="utf-8", newline="") as f:
            fichiers += [(paquet, os.path.join(site, nom), attendue, taille)
                         for nom, attendue, taille in csv.reader(f) if attendue.startswith("sha256=")]
    with ThreadPoolExecutor(8) as groupe:
        etats = groupe.map(lambda x: bon_etat(*x[1:]), fichiers)
        noms.update(x[0] for x, bon in zip(fichiers, etats) if not bon)
    return sorted(noms)


def runtime_absent():
    """Vrai si Windows n'a pas msvcp140.dll, que PyTorch demande sans le fournir."""
    try:
        ctypes.WinDLL("msvcp140.dll")
    except OSError:
        return True
    except AttributeError:      # hors Windows
        pass
    return False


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
    reparer = []
    site = os.path.join(sys.prefix, "Lib", "site-packages")
    if os.path.isdir(os.path.join(site, "torch")):
        dire("Vérification des composants déjà installés…", "Checking the components already installed…")
        noms = abimes(site)
        if noms:
            dire("À réparer : " + ", ".join(noms), "To repair: " + ", ".join(noms))
        else:
            dire("Tous les fichiers sont en bon état.", "All files are in good condition.")
        reparer = [o for n in noms for o in ("--reinstall-package", n.replace("_", "-"))]
    dire("Téléchargement des composants. Cela peut durer plusieurs minutes…",
         "Downloading components. This can take several minutes…")
    premier = os.environ.get("UV_TORCH_BACKEND") or "auto"
    for moteur in ("cpu",) if premier == "cpu" else (premier, "cu126", "cpu"):
        code = installer(uv, moteur, *(reparer if moteur == premier else ("--reinstall-package", "torch")))
        if code not in (0, INCOMPATIBLE):      # sans ça, une coupure donnerait la version lente à une carte NVIDIA
            dire("Téléchargement impossible. Vérifie ta connexion Internet, puis relance l'installateur.",
                 "Download failed. Check your Internet connection, then run the installer again.")
            return 1
        if code == 0 and lancer([sys.executable, "-c", ESSAI]) == 0:
            dire("Composants installés.", "Components installed.")
            return 0
        if code == 0 and runtime_absent():     # aucune version de PyTorch ne marchera sans lui
            dire("Il manque un composant Microsoft (Visual C++). Installe https://aka.ms/vs/17/release/vc_redist.x64.exe "
                 "puis relance l'installateur.",
                 "A Microsoft component (Visual C++) is missing. Install https://aka.ms/vs/17/release/vc_redist.x64.exe "
                 "then run the installer again.")
            return 1
        dire("Cette version de PyTorch ne marche pas sur ce PC, essai suivant…",
             "This PyTorch build does not work on this PC, trying the next one…")
    dire("PyTorch ne fonctionne pas sur ce PC.", "PyTorch does not work on this PC.")
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
