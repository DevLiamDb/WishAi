#!/usr/bin/env bash
# Essai de WishAI sur une distribution Linux vierge (conteneur lancé par la CI).
# Usage : bash tests/distro_linux.sh <dossier qui contient l'archive WishAI-Linux-*.tar.gz>
# Vérifie l'installation, un mini-entraînement et une réponse, sur processeur seul.
set -euo pipefail

archives="$1"

# Ce qui manque aux images minimales, rien de plus (WishAI apporte son propre Python)
if command -v apt-get >/dev/null 2>&1; then
    apt-get update -qq
    apt-get install -y -qq curl ca-certificates >/dev/null
elif command -v dnf >/dev/null 2>&1; then
    dnf install -y -q tar gzip findutils
elif command -v pacman >/dev/null 2>&1; then
    pacman -Sy --noconfirm --needed curl tar gzip >/dev/null
elif command -v zypper >/dev/null 2>&1; then
    zypper --non-interactive --quiet install curl tar gzip findutils
fi

. /etc/os-release
echo "=== $PRETTY_NAME, $(ldd --version 2>&1 | head -n 1) ==="

travail="$(mktemp -d)"
tar -xzf "$archives"/WishAI-Linux-*.tar.gz -C "$travail"
"$travail"/WishAI-Linux-*/installer/install.sh --backend cpu --cli-only

export WISHAI_SANS_NOTIF=1 WISHAI_LANG=en
wishai="$HOME/.local/bin/wishai"
"$wishai" doctor

texte="$travail/corpus.txt"
for _ in $(seq 1 400); do
    echo "Once upon a time a small AI learned to write on a Linux computer."
done > "$texte"

"$wishai" train essai --size NANO --steps 5 --no-compile --data "$texte"
"$wishai" chat essai "Once upon a time" --tokens 8
echo "=== OK : $PRETTY_NAME ==="
