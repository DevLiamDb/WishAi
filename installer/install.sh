#!/usr/bin/env bash
# Installateur WishAI CLI-first pour Linux (x86_64 / arm64) et macOS (Apple Silicon arm64).
# Aucun droit administrateur et aucune dependance graphique (GTK/WebKit) requis :
# utilise uv + un .venv Python 3.12 isole et installe la commande globale `wishai`.
#
# Usage :
#   ./installer/install.sh
#   ./installer/install.sh --backend cuda|rocm|xpu|mps|cpu
#   ./installer/install.sh --cli-only       # pas de raccourci bureau
#   ./installer/install.sh --update         # met a jour les dependances sans toucher a model/ ou data/
#   ./installer/install.sh --lang fr        # messages et commande en francais (anglais par defaut)

set -euo pipefail

BACKEND="auto"
INSTALL_DESKTOP=1
INSTALL_COMPLETION=1
UPDATE_ONLY=0
LANGUE=""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# dire "texte anglais" "texte francais"
dire() {
    if [ "$LANGUE" = "fr" ]; then echo "$2"; else echo "$1"; fi
}

# La langue deja choisie est gardee (mise a jour ou reinstallation)
LANGUE_GARDEE=""
if [ -f "$ROOT/system/langue.json" ]; then
    LANGUE_GARDEE="$(sed -nE 's/.*"langue"[^"]*"(fr|en)".*/\1/p' "$ROOT/system/langue.json" 2>/dev/null || true)"
    case "$LANGUE_GARDEE" in fr|en) LANGUE="$LANGUE_GARDEE" ;; esac
fi

while [ "$#" -gt 0 ]; do
    case "$1" in
        --backend)
            if [ "$#" -lt 2 ]; then
                dire "Option --backend needs a value (auto|cuda|rocm|xpu|mps|cpu)." "Option --backend requiert une valeur (auto|cuda|rocm|xpu|mps|cpu)." >&2
                exit 2
            fi
            BACKEND="$2"
            shift 2
            ;;
        --lang)
            case "${2:-}" in
                fr|en) LANGUE="$2" ;;
                *) echo "Option --lang: fr or en." >&2; exit 2 ;;
            esac
            shift 2
            ;;
        --no-desktop|--cli-only)
            INSTALL_DESKTOP=0
            shift
            ;;
        --no-completion)
            INSTALL_COMPLETION=0
            shift
            ;;
        --update)
            UPDATE_ONLY=1
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [--backend auto|cuda|rocm|xpu|mps|cpu] [--cli-only] [--no-completion] [--update] [--lang en|fr]"
            exit 0
            ;;
        *)
            dire "Unknown option: $1" "Option inconnue : $1" >&2
            exit 2
            ;;
    esac
done

OS="$(uname -s)"
ARCH="$(uname -m)"

echo ""
echo "  WishAI — Installation ($OS $ARCH)"
dire "  Folder: $ROOT" "  Dossier : $ROOT"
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
    dire "  -> Downloading uv..." "  -> Telechargement de uv..."
    # Même version que l'installateur Windows, et empreinte vérifiée avant de l'exécuter
    UV_VERSION=0.13.8
    case "$OS-$ARCH" in
        Linux-x86_64) UV_CIBLE=x86_64-unknown-linux-gnu UV_SHA=5acfd9177cfecf0bf87578f059728215ccc884388988f55f7a65041b57387d91 ;;
        Linux-aarch64|Linux-arm64) UV_CIBLE=aarch64-unknown-linux-gnu UV_SHA=74f2f5c6024d397481db228db8fc25eed420db192243f88438c118e7e013e585 ;;
        Darwin-arm64) UV_CIBLE=aarch64-apple-darwin UV_SHA=6b71028a6b904f2ae3340ef52e595512de807d06c0a20eaef2f692581b246558 ;;
        *) dire "  [ERROR] Unsupported system: $OS $ARCH. Install uv yourself, then run this again." "  [ERREUR] Systeme non pris en charge : $OS $ARCH. Installe uv toi-meme, puis relance." >&2; exit 1 ;;
    esac
    curl -fLsS -o "$UV_TMP/uv.tar.gz" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$UV_CIBLE.tar.gz"
    if command -v sha256sum >/dev/null 2>&1; then
        echo "$UV_SHA  $UV_TMP/uv.tar.gz" | sha256sum -c - >/dev/null
    else
        echo "$UV_SHA  $UV_TMP/uv.tar.gz" | shasum -a 256 -c - >/dev/null
    fi
    tar -xzf "$UV_TMP/uv.tar.gz" -C "$UV_TMP"
    mkdir -p "$HOME/.local/bin"
    cp "$UV_TMP/uv-$UV_CIBLE/uv" "$HOME/.local/bin/uv"
    chmod +x "$HOME/.local/bin/uv"
    UV_BIN="$HOME/.local/bin/uv"
fi

if [ ! -x "$UV_BIN" ]; then
    dire "  [ERROR] uv not found after installing it." "  [ERREUR] uv introuvable apres installation." >&2
    exit 1
fi

# 2. Creer l'environnement Python 3.12 isole dans $ROOT/.venv
dire "  -> Preparing the Python 3.12 environment (.venv)..." "  -> Preparation de l'environnement Python 3.12 (.venv)..."
"$UV_BIN" venv --python 3.12 --allow-existing --seed "$ROOT/.venv"   # --seed : pip, pour « ./wish repair »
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

dire "  -> Accelerator: $BACKEND" "  -> Accelerateur retenu : $BACKEND"

# 4. Installer PyTorch adapte au materiel (sans cache disque)
TORCH_OK=0
case "$BACKEND" in
    cuda)
        # Un torch deja installe sans CUDA satisfait "torch>=2.10" : uv ne changerait rien
        REINSTALL=""
        "$VENV_PY" -c "import sys, torch; sys.exit(0 if torch.version.cuda else 1)" >/dev/null 2>&1 || REINSTALL="--reinstall-package torch"
        for IDX in cu128 cu126; do
            dire "  -> Trying PyTorch ($IDX)..." "  -> Essai PyTorch ($IDX)..."
            if "$UV_BIN" pip install --python "$VENV_PY" --no-cache $REINSTALL "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/$IDX"; then
                if "$VENV_PY" -c "import sys, torch; sys.exit(0 if torch.cuda.is_available() else 1)" >/dev/null 2>&1; then
                    TORCH_OK=1
                    echo "  -> PyTorch CUDA ($IDX) : OK"
                    break
                fi
            fi
        done
        if [ "$TORCH_OK" -eq 0 ]; then
            dire "  -> Falling back to PyTorch CPU..." "  -> Repli sur PyTorch CPU..."
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache $REINSTALL "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        fi
        ;;
    rocm)
        REINSTALL=""
        "$VENV_PY" -c "import sys, torch; sys.exit(0 if torch.version.hip else 1)" >/dev/null 2>&1 || REINSTALL="--reinstall-package torch"
        for IDX in rocm7.2 rocm7.1; do   # les index plus anciens n'ont pas torch 2.10
            dire "  -> Trying PyTorch AMD ($IDX)..." "  -> Essai PyTorch AMD ($IDX)..."
            if "$UV_BIN" pip install --python "$VENV_PY" --no-cache $REINSTALL "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/$IDX"; then
                TORCH_OK=1
                echo "  -> PyTorch ROCm ($IDX) : OK"
                break
            fi
        done
        # Carte vue mais incapable de calculer (modele non pris en charge) : version processeur
        if [ "$TORCH_OK" -eq 1 ]; then
            code=0
            "$VENV_PY" -c "import sys, torch
if not torch.cuda.is_available(): sys.exit(3)
(torch.ones(8, 8, device='cuda') @ torch.ones(8, 8, device='cuda')).sum().item()" >/dev/null 2>&1 || code=$?
            if [ "$code" -eq 3 ]; then
                dire "  /!\\ No AMD card visible: WishAI will use the processor. Check the driver and that you are in the render and video groups." \
                     "  /!\\ Aucune carte AMD visible : WishAI utilisera le processeur. Verifie le pilote et ton appartenance aux groupes render et video."
            elif [ "$code" -ne 0 ]; then
                TORCH_OK=0
            fi
        fi
        if [ "$TORCH_OK" -eq 0 ]; then
            dire "  -> Falling back to PyTorch CPU..." "  -> Repli sur PyTorch CPU..."
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache --reinstall-package torch "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        fi
        ;;
    xpu)
        dire "  -> Installing PyTorch Intel XPU..." "  -> Installation PyTorch Intel XPU..."
        "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
            --index-url "https://download.pytorch.org/whl/xpu"
        ;;
    mps)
        dire "  -> Installing PyTorch Apple Silicon (MPS)..." "  -> Installation PyTorch Apple Silicon (MPS)..."
        "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10"
        ;;
    cpu)
        dire "  -> Installing PyTorch CPU..." "  -> Installation PyTorch CPU..."
        if [ "$OS" = "Linux" ]; then
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10" \
                --index-url "https://download.pytorch.org/whl/cpu"
        else
            "$UV_BIN" pip install --python "$VENV_PY" --no-cache "torch>=2.10"
        fi
        ;;
    *)
        dire "  [ERROR] Unknown backend: $BACKEND" "  [ERREUR] Backend inconnu : $BACKEND" >&2
        exit 2
        ;;
esac

# 5. Installer le reste des dependances (sans re-telecharger torch)
dire "  -> Installing the WishAI dependencies..." "  -> Installation des dependances WishAI..."
TMP_REQ="$(mktemp)"
grep -v -E '^[[:space:]]*(#|torch|gputil|nvidia-ml-py|onnxscript|$)' "$ROOT/requirements.txt" > "$TMP_REQ"
UPGRADE_FLAG=""
[ "$UPDATE_ONLY" -eq 1 ] && UPGRADE_FLAG="--upgrade"
"$UV_BIN" pip install --python "$VENV_PY" --no-cache $UPGRADE_FLAG -r "$TMP_REQ" -c "$ROOT/installer/versions.txt"
rm -f "$TMP_REQ"

# 6. Dossiers de travail + droits d'execution + commande globale wishai dans ~/.local/bin
mkdir -p "$ROOT/system" "$ROOT/model" "$ROOT/data"
[ -n "$LANGUE" ] || LANGUE="en"
printf '{"langue": "%s"}' "$LANGUE" > "$ROOT/system/langue.json"
chmod +x "$ROOT/wish" "$ROOT/wishai" "$ROOT/installer/install.sh"
[ -f "$ROOT/wishai-app" ] && chmod +x "$ROOT/wishai-app"

mkdir -p "$HOME/.local/bin"
ln -sf "$ROOT/wishai" "$HOME/.local/bin/wishai"

# 7. Autocompletion terminal (bash + zsh) pour la commande wishai (ecriture atomique)
if [ "$INSTALL_COMPLETION" -eq 1 ]; then
    BASH_COMP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/bash-completion/completions"
    if mkdir -p "$BASH_COMP_DIR" 2>/dev/null; then
        TMP_COMP="$(mktemp)"
        if "$VENV_PY" "$ROOT/scripts/cli.py" completion bash > "$TMP_COMP" 2>/dev/null && [ -s "$TMP_COMP" ]; then
            mv "$TMP_COMP" "$BASH_COMP_DIR/wishai"
        else
            rm -f "$TMP_COMP"
        fi
    fi
    if command -v zsh >/dev/null 2>&1 || [ -d "$HOME/.zfunc" ]; then
        mkdir -p "$HOME/.zfunc" 2>/dev/null || true
        TMP_COMP="$(mktemp)"
        if "$VENV_PY" "$ROOT/scripts/cli.py" completion zsh > "$TMP_COMP" 2>/dev/null && [ -s "$TMP_COMP" ]; then
            mv "$TMP_COMP" "$HOME/.zfunc/_wishai"
        else
            rm -f "$TMP_COMP"
        fi
    fi
fi

# 8. Raccourci bureau Linux (.desktop) — optionnel, uniquement si l'app Tauri est presente
if [ "$INSTALL_DESKTOP" -eq 1 ] && [ "$OS" = "Linux" ] && [ -x "$ROOT/wishai-app" ]; then
    APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$APP_DIR"
    cat > "$APP_DIR/wishai.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=WishAI
Comment=Train, fine-tune and chat with your own local AI
Exec="$ROOT/wishai-app"
Path=$ROOT
Terminal=false
Categories=Development;Science;ArtificialIntelligence;
EOF
    if [ -f "$ROOT/assets/icon.png" ]; then
        echo "Icon=$ROOT/assets/icon.png" >> "$APP_DIR/wishai.desktop"
    fi
fi

echo ""
if [ "$UPDATE_ONLY" -eq 1 ]; then
    dire "  Update complete! (model/ and data/ kept)" "  Mise a jour terminee ! (model/ et data/ conserves)"
else
    dire "  WishAI CLI installed!" "  Installation WishAI CLI terminee !"
fi
echo ""
dire "  First steps in the terminal:" "  Premiers pas dans le terminal :"
dire "    wishai doctor                 # check GPU, PyTorch, torch.compile" "    wishai doctor                 # verifier GPU, PyTorch, torch.compile"
dire "    wishai train my-ai            # train your first model (--arch v2, --steps N)" "    wishai train mon-ia           # entrainer ton premier modele (--arch v2, --steps N)"
dire "    wishai chat my-ai             # chat in the terminal, live" "    wishai chat mon-ia            # discuter en streaming dans le terminal"
dire "    wishai export my-ai --ollama  # export to GGUF / ONNX / Ollama" "    wishai export mon-ia --ollama # exporter en GGUF / ONNX / Ollama"
dire "    wishai serve                  # headless web dashboard (SSH / browser)" "    wishai serve                  # dashboard web headless (SSH / navigateur)"
dire "    wishai lang fr                # switch to French" "    wishai lang en                # passer en anglais"
if [ -x "$ROOT/wishai-app" ]; then
    echo ""
    dire "  Desktop app (optional): $ROOT/wishai-app" "  Interface bureau (optionnelle) : $ROOT/wishai-app"
fi
case ":${PATH:-}:" in
    *":$HOME/.local/bin:"*) ;;
    *)
        echo ""
        dire "  Note: add ~/.local/bin to your PATH to run 'wishai' from anywhere:" "  Note : ajoute ~/.local/bin a ton PATH pour lancer 'wishai' de partout :"
        echo "    export PATH=\"\$HOME/.local/bin:\$PATH\""
        ;;
esac
echo ""
