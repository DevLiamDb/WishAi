"""Construit dist/WishAI-Setup-<version>.exe, ou écrit les notes d'une version.

    python installer/build_installer.py --uv chemin/uv.exe [--app chemin/wishai.exe] [--makensis chemin]
    python installer/build_installer.py --notes notes.md
    python installer/build_installer.py --verifier v1.6.3

L'application doit déjà être compilée (cargo build --release dans app/). NSIS 3 est nécessaire.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)
DEPOT = "https://github.com/DevLiamDb/WishAi"

# Seuls ces fichiers partent chez les gens : jamais model/, data/ ni system/.
FICHIERS = ("LICENSE", "NOTICE", "THIRD-PARTY-LICENSES.txt", "requirements.txt", "go.py", "wishai.bat", "wish.bat",
            "installer/components.py", "installer/versions.txt",
            # envoyés tels quels à un Raspberry Pi ou un Mac par « wishai install »
            "wish", "wishai", "installer/install.sh")
DOSSIERS = ("src/", "ui/", "scripts/", "examples/")
# Modifiés par l'utilisateur : une mise à jour les laisse en place, comme la désinstallation.
GARDES = ("src/custom_sources.json",)


def lire(*parties):
    with open(os.path.join(ROOT, *parties), encoding="utf-8") as f:
        return f.read()


def version():
    return re.search(r'(?m)^version = "(.+)"', lire("app", "Cargo.toml"))[1]


def section(v, *chemin):
    """Le texte d'une version dans un changelog, sans son titre."""
    m = re.search(rf"(?ms)^## \[{re.escape(v)}\][^\n]*\n(.*?)(?=^## \[|\Z)", lire(*chemin))
    if not m:
        raise SystemExit(f"{'/'.join(chemin)} ne parle pas de la version {v}.")
    return m[1]


def verifier(tag=None):
    v = version()
    if json.loads(lire("app", "tauri.conf.json"))["version"] != v:
        raise SystemExit("app/tauri.conf.json et app/Cargo.toml n'ont pas la même version.")
    m_cli = re.search(r'(?m)^VERSION = "(.+)"', lire("scripts", "cli.py"))
    if not m_cli or m_cli[1] != v:
        raise SystemExit("scripts/cli.py et app/Cargo.toml n'ont pas la même version.")
    section(v, "docs", "CHANGELOG.md")
    section(v, "docs", "fr", "CHANGELOG.md")
    if tag and tag != "v" + v:
        raise SystemExit(f"Le tag {tag} ne correspond pas à la version {v}.")
    return v


def fichiers():
    """Les fichiers du projet à installer. Git écarte ceux du .gitignore (jetons, textes, caches)."""
    noms = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                          capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    return sorted(n for n in set(noms) if (n in FICHIERS or n.startswith(DOSSIERS))
                  and os.path.isfile(os.path.join(ROOT, n)))


def nsis(chemin):
    return chemin.replace("/", "\\").replace("$", "$$")


def listes(noms, dossier):
    """Écrit la liste des fichiers à copier, et la même à retirer : rien d'autre ne sera supprimé."""
    copier, retirer, dossiers = [], [], set()
    for nom in noms:
        parent = os.path.dirname(nom)
        while parent:
            dossiers.add(parent)
            parent = os.path.dirname(parent)
    for d in [""] + sorted(dossiers):
        copier.append(f'SetOutPath "$INSTDIR\\{nsis(d)}"' if d else 'SetOutPath "$INSTDIR"')
        for nom in (n for n in noms if os.path.dirname(n) == d):
            garde = nom in GARDES
            copier += ["SetOverwrite off"] * garde
            copier.append(f'File "{nsis(os.path.join(ROOT, nom))}"')
            copier += ["SetOverwrite on"] * garde
            if not garde:
                retirer.append(f'Delete "$INSTDIR\\{nsis(nom)}"')
    for d in sorted(dossiers, reverse=True):
        retirer += [f'RMDir /r "$INSTDIR\\{nsis(d)}\\__pycache__"', f'RMDir "$INSTDIR\\{nsis(d)}"']
    for nom, lignes in (("copier.nsh", copier), ("retirer.nsh", retirer)):
        with open(os.path.join(dossier, nom), "w", encoding="utf-8-sig") as f:
            f.write("\n".join(lignes) + "\n")


def trouver_makensis():
    for c in (shutil.which("makensis"), os.path.expandvars(r"%ProgramFiles(x86)%\NSIS\makensis.exe"),
              os.path.expandvars(r"%LOCALAPPDATA%\tauri\NSIS\makensis.exe")):
        if c and os.path.isfile(c):
            return c
    raise SystemExit("NSIS est introuvable : installe-le depuis https://nsis.sourceforge.io")


def construire(uv, app, makensis):
    v = verifier()
    for f in (uv, app):
        if not os.path.isfile(f):
            raise SystemExit(f"Fichier introuvable : {f}")
    dist = os.path.join(ROOT, "dist")
    travail = os.path.join(dist, "travail")
    os.makedirs(travail, exist_ok=True)
    noms = fichiers()
    listes(noms, travail)
    sortie = os.path.join(dist, f"WishAI-Setup-{v}.exe")
    subprocess.run([makensis or trouver_makensis(), "/V2", "/INPUTCHARSET", "UTF8", f"/DVERSION={v}",
                    f"/DAPP={os.path.abspath(app)}", f"/DUV={os.path.abspath(uv)}", f"/DLISTES={travail}",
                    f"/DSORTIE={sortie}", os.path.join(ICI, "wishai.nsi")], check=True)
    with open(sortie, "rb") as f:
        empreinte = hashlib.sha256(f.read()).hexdigest()
    with open(sortie + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write(f"{empreinte}  {os.path.basename(sortie)}\n")
    print(f"{sortie}\n{len(noms)} fichiers, {os.path.getsize(sortie) / 1e6:.1f} Mo, SHA256 {empreinte}")


def _resume(texte):
    """La première rubrique du changelog : « Highlights » ou « À retenir »."""
    return re.search(r"(?ms)^### [^\n]*\n(.*?)(?=^### |^---|\Z)", texte)[1].strip()


def notes():
    v = verifier()
    base = f"{DEPOT}/blob/v{v}/docs"
    return f"""**Windows 10 / 11:** download `WishAI-Setup-{v}.exe` below and open it. You choose English or French, and it installs everything, Python included. Allow about 2.5 GB of download with an NVIDIA card.

Windows may show "Windows protected your PC", because the installer is not signed yet: **More info**, then **Run anyway**. You can compare the file with its `.sha256`.

**Linux (x86_64, arm64) and macOS Apple Silicon, beta:** take the `.tar.gz` archive for your system, then see [Compatibility]({DEPOT}/blob/v{v}/README.md#compatibility). With an AMD card, the Linux installer currently gets the processor version of PyTorch.

## ⭐ Highlights

{_resume(section(v, "docs", "CHANGELOG.md"))}

[Full changelog]({base}/CHANGELOG.md)

---

# 🇫🇷 En français

**Windows 10 / 11 :** télécharge `WishAI-Setup-{v}.exe` ci-dessous et ouvre-le. Tu choisis français ou anglais, et il installe tout, Python compris. Prévois environ 2,5 Go de téléchargement avec une carte NVIDIA.

Windows peut afficher « Windows a protégé votre ordinateur », car l'installateur n'est pas encore signé : **Informations complémentaires**, puis **Exécuter quand même**. Tu peux comparer le fichier avec son `.sha256`.

**Linux (x86_64, arm64) et macOS Apple Silicon, en bêta :** prends l'archive `.tar.gz` de ton système, puis vois la [compatibilité]({DEPOT}/blob/v{v}/docs/fr/README.md#compatibilite). Avec une carte AMD, l'installateur Linux installe pour l'instant la version processeur de PyTorch.

## ⭐ À retenir

{_resume(section(v, "docs", "fr", "CHANGELOG.md"))}

[Changelog complet]({base}/fr/CHANGELOG.md)
"""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--uv")
    p.add_argument("--app", default=os.path.join(ROOT, "app", "target", "release", "wishai.exe"))
    p.add_argument("--makensis")
    p.add_argument("--notes", metavar="FICHIER")
    p.add_argument("--verifier", metavar="TAG")
    a = p.parse_args()
    if a.verifier:
        print("Version", verifier(a.verifier))
    elif a.notes:
        with open(a.notes, "w", encoding="utf-8", newline="\n") as f:
            f.write(notes())
    elif a.uv:
        construire(a.uv, a.app, a.makensis)
    else:
        p.error("il manque --uv, --notes ou --verifier")


if __name__ == "__main__":
    sys.exit(main())
