#!/usr/bin/env bash
# Installateur WishAI pour Linux (x86_64 / arm64) et macOS (Apple Silicon arm64).
# Aucun droit administrateur requis : utilise uv + un .venv Python 3.12 isole.
#
# Usage :
#   ./installer/install.sh
#   ./installer/install.sh --backend cuda|rocm|xpu|mps|cpu
#   ./installer/install.sh --no-desktop

set -euo pipefail

BACKEND="auto"
INSTALL_DESKTOP=1

while [ "$#" -gt 0 ]; do
    case "$1" in
        --backend)
            BACKEND="${2:-auto}"
            shift 2
            ;;
        --no-desktop)
            INSTALL_DESKTOP=0
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [--backend auto|cuda|rocm|xpu|mps|cpu] [--no-desktop]"
            exit 0
            ;;
        *)
            echo "Option inconnue : $1" >&2
            exit 2
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OS="$(uname -s)"
ARCH="$(uname -m)"

echo ""
echo "  WishAI — Installation ($OS $ARCH)"
echo "  Dossier : $ROOT"
echo ""

# Sur Ubuntu 26.04 / Fedora / Arch / WSL2, /tmp est souvent un tmpfs limite en RAM :
# extraire PyTorch CUDA (~4 Go) dedans echoue avec "No space left on device".
# Un dossier temporaire dans $ROOT evite le tmpfs et accelere l'installation (meme disque).
UV_TMP="$ROOT/.uv-tmp"
mkdir -p "$UV_TMP"
trap 'rm -rf "$UV_TMP"' EXIT
export TMPDIR="$UV_TMP"

# 1. Trouver ou installer uv (gestionnaire Python rapide, sans sudo)
UV_BIN=""
if command -v uv >/dev/null 2>&1; then
    UV_BIN="$(command -v uv)"
elif [ -x "$HOME/.local/bin/uv" ]; then
    UV_BIN="$HOME/.local/bin/uv"
else
    echo "  -> Telechargement de uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    UV_BIN="$HOME/.local/bin/uv"
fi

if [ ! -x "$UV_BIN" ]; then
    echo "  [ERREUR] uv introuvable apres installation." >&2
    exit 1
fi

# 2. Creer l'environnement Python 3.12 isole dans $ROOT/.venv
echo "  -> Preparation de l'environnement Python 3.12 (.venv)..."
"$UV_BIN" venv --python 3.12 --allow-existing "$ROOT/.venv"
VENV_PY="$ROOT/.venv/bin/python"

# 3. Detecter le backend GPU si --backend auto
if [ "$BACKEND" = "auto" ]; then
    if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
        BACKEND="cuda"
    elif [ "$OS" = "Darwin" ] && { [ "$ARCH" = "arm64" ] || [ "$ARCH" = "aarch64" ]; }; then
        BACKEND="mps"
    elif [ "$OS" = "Linux" ] && { [ -e /dev/kfd ] || command -v rocm-smi >/dev/null 2>&1; }; then
        BACKEND="rocm"
    else
        BACKEND="cpu"
    fi
fi

echo "  -> Accelerateur retenu : $BACKEND"

# 4. Installer PyTorch adapte au materiel (sans cache disque)
TORCH_OK=0
case "$BACKEND" in
    cuda)
        for IDX in cu128 cu126; do
            echo "  -> Essai PyTorch ($IDX)..."
            if "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/$IDX"; then
                if "$VENV_PY" -c "import sys, torch; sys.exit(0 if torch.cuda.is_available() else 1)" >/dev/null 2>&1; then
                    TORCH_OK=1
                    echo "  -> PyTorch CUDA ($IDX) : OK"
                    break
                fi
            fi
        done
        if [ "$TORCH_OK" -eq 0 ]; then
            echo "  -> Repli sur PyTorch CPU..."
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        fi
        ;;
    rocm)
        for IDX in rocm6.3 rocm6.2; do
            echo "  -> Essai PyTorch AMD ($IDX)..."
            if "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/$IDX"; then
                TORCH_OK=1
                echo "  -> PyTorch ROCm ($IDX) : OK"
                break
            fi
        done
        if [ "$TORCH_OK" -eq 0 ]; then
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        fi
        ;;
    xpu)
        echo "  -> Installation PyTorch Intel XPU..."
        "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
            --index-url "https://download.pytorch.org/whl/xpu"
        ;;
    mps)
        echo "  -> Installation PyTorch Apple Silicon (MPS)..."
        "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10"
        ;;
    cpu)
        echo "  -> Installation PyTorch CPU..."
        if [ "$OS" = "Linux" ]; then
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        else
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10"
        fi
        ;;
    *)
        echo "  [ERREUR] Backend inconnu : $BACKEND" >&2
        exit 2
        ;;
esac

# 5. Installer le reste des dependances (sans re-telecharger torch)
echo "  -> Installation des dependances WishAI..."
TMP_REQ="$(mktemp)"
grep -v -E '^[[:space:]]*(#|torch|gputil|nvidia-ml-py|onnxscript|$)' "$ROOT/requirements.txt" > "$TMP_REQ"
"$UV_BIN" pip install --python "$VENV_PY" --no-cache -r "$TMP_REQ"
rm -f "$TMP_REQ"

# 6. Droits d'execution + commande globale wishai dans ~/.local/bin
chmod +x "$ROOT/wish" "$ROOT/wishai" "$ROOT/installer/install.sh"
[ -f "$ROOT/wishai-app" ] && chmod +x "$ROOT/wishai-app"

mkdir -p "$HOME/.local/bin"
ln -sf "$ROOT/wishai" "$HOME/.local/bin/wishai"

# 7. Raccourci bureau Linux (.desktop) si l'application Tauri est presente
if [ "$INSTALL_DESKTOP" -eq 1 ] && [ "$OS" = "Linux" ] && [ -x "$ROOT/wishai-app" ]; then
    APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$APP_DIR"
    cat > "$APP_DIR/wishai.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=WishAI
Comment=Train, fine-tune and chat with your own local AI
Exec=$ROOT/wishai-app
Path=$ROOT
Terminal=false
Categories=Development;Science;ArtificialIntelligence;
EOF
    if [ -f "$ROOT/assets/icon.png" ]; then
        echo "Icon=$ROOT/assets/icon.png" >> "$APP_DIR/wishai.desktop"
    fi
fi

echo ""
echo "  Installation terminee !"
echo "  CLI : $ROOT/wishai  (ou 'wishai' si ~/.local/bin est dans ton PATH)"
if [ -x "$ROOT/wishai-app" ]; then
    echo "  App : $ROOT/wishai-app"
fi
echo ""
