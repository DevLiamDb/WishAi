"""Construit une archive tar.gz (+ .sha256) de WishAI pour Linux ou macOS.

    python installer/build_unix.py --os linux --arch x86_64 [--app app/target/release/wishai]
    python installer/build_unix.py --os macos --arch arm64  [--app app/target/release/wishai]

Fonctionne sur Linux, macOS et Windows (pose les droits POSIX 0755 dans le tar).
"""

import argparse
import hashlib
import io
import os
import tarfile

import build_installer as bi

ICI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ICI)

FICHIERS_UNIX = (
    "LICENSE", "NOTICE", "THIRD-PARTY-LICENSES.txt", "requirements.txt",
    "go.py", "wish", "wishai", "installer/install.sh",
)
EXECUTABLES = {"wish", "wishai", "installer/install.sh", "wishai-app"}


def collecter_fichiers():
    base = set(bi.fichiers())
    for extra in FICHIERS_UNIX:
        if os.path.isfile(os.path.join(ROOT, extra)):
            base.add(extra)
    # Exclut les lanceurs Windows de l'archive Unix
    return sorted(f for f in base if not f.endswith(".bat"))


def construire(os_nom, arch, app_bin=None, dossier_sortie=None):
    v = bi.version()
    etiquette_os = {"linux": "Linux", "macos": "macOS"}[os_nom.lower()]
    dossier_sortie = dossier_sortie or os.path.join(ROOT, "dist")
    os.makedirs(dossier_sortie, exist_ok=True)

    racine_tar = f"WishAI-{etiquette_os}-{arch}-{v}"
    archive = os.path.join(dossier_sortie, f"{racine_tar}.tar.gz")

    def _ajouter(tf, chemin_src, chemin_rel, executable=False):
        est_exec = executable or chemin_rel in EXECUTABLES
        est_script = chemin_rel in {"wish", "wishai", "installer/install.sh"}
        info = tf.gettarinfo(chemin_src, arcname=f"{racine_tar}/{chemin_rel}")
        info.uid = 0
        info.gid = 0
        info.uname = ""
        info.gname = ""
        info.mode = 0o755 if est_exec else 0o644
        if est_script:
            with open(chemin_src, "rb") as f:
                brut = f.read().replace(b"\r\n", b"\n")
            info.size = len(brut)
            tf.addfile(info, io.BytesIO(brut))
        else:
            with open(chemin_src, "rb") as f:
                tf.addfile(info, f)

    if app_bin and not os.path.isfile(app_bin):
        raise SystemExit(f"Binaire introuvable : {app_bin}")

    with tarfile.open(archive, "w:gz") as tf:
        for rel in collecter_fichiers():
            _ajouter(tf, os.path.join(ROOT, rel), rel)
        if app_bin:
            _ajouter(tf, app_bin, "wishai-app", executable=True)
        icone = os.path.join(ROOT, "app", "icons", "icon.png")
        if os.path.isfile(icone):
            _ajouter(tf, icone, "assets/icon.png")

    h = hashlib.sha256()
    with open(archive, "rb") as f:
        while bloc := f.read(1 << 20):
            h.update(bloc)
    sha_path = archive + ".sha256"
    with open(sha_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{h.hexdigest()}  {os.path.basename(archive)}\n")

    print(f"  OK {archive} ({os.path.getsize(archive) / 1e6:.2f} Mo)")
    print(f"  OK {sha_path}")
    return archive, sha_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Construit l'archive tar.gz Linux/macOS de WishAI")
    ap.add_argument("--os", required=True, choices=("linux", "macos"))
    ap.add_argument("--arch", required=True, choices=("x86_64", "arm64"))
    ap.add_argument("--app", default=None, help="Chemin du binaire Tauri compilé (optionnel)")
    ap.add_argument("--out", default=None, help="Dossier de sortie (défaut : dist/)")
    a = ap.parse_args()
    construire(a.os, a.arch, a.app, a.out)
