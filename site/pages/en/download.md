# Download WishAI

Install WishAI on Windows, Linux (beta) or macOS Apple Silicon (beta), and check the file fingerprint.

- **Windows** Full installer (Python and components included).
- **Linux & macOS** `.tar.gz` archives + `uv`-based `install.sh` script (1.7 beta).
- **SHA-256** A fingerprint is published with each release.
- **Guide** Then follow the [3 steps](../../../README.md).

## Windows — Installer

Download `WishAI-Setup` from the [latest release](https://github.com/DevLiamDb/WishAi/releases/latest). Also take the `WishAI-Setup-<version>.exe.sha256` file published next to it.

The installer does not need administrator rights. It installs Python and the components, about 2.5 GB with an NVIDIA card.

### Windows protected your PC

The installer is not signed yet, so Windows may show this warning. That is not proof that the file is dangerous, but you should check it before you continue.

1. Compute the fingerprint of the downloaded file:

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

2. Compare it with the `.sha256` file from the same release.
3. If it matches: **More info**, then **Run anyway**.
4. If it does not match: delete the file and download it again.

## Linux (x86_64) & macOS Apple Silicon (arm64) — CLI-first Beta

Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly. For a Raspberry Pi, take `WishAI-Linux-arm64-<version>.tar.gz`.

On Linux and macOS, WishAI puts a **complete, zero-GUI-dependency CLI first** (built for dev machines, WSL2, SSH servers, and Raspberry Pi): no GTK/WebKit required, `bash`/`zsh` tab completion, streaming interactive chat, GGUF/ONNX/Ollama export, and headless web dashboard (`wishai serve`). The desktop window (`wishai-app`) is optional.

Download `WishAI-Linux-x86_64-<version>.tar.gz` or `WishAI-macOS-arm64-<version>.tar.gz` (along with its `.sha256`) from the [latest release](https://github.com/DevLiamDb/WishAi/releases/latest), then run:

```bash
sha256sum -c WishAI-*.tar.gz.sha256        # on macOS: shasum -a 256 -c WishAI-*.tar.gz.sha256
tar -xzf WishAI-*.tar.gz
cd WishAI-*/
./installer/install.sh
wishai doctor
```

`install.sh` installs `uv`, sets up an isolated Python 3.12 `.venv`, adds the global `wishai` command (with shell completion), and picks the PyTorch backend (**NVIDIA CUDA**, **Apple Silicon MPS**, or **CPU**; pass `--backend xpu` for Intel Arc / Core Ultra). With an **AMD** card, version 1.7.0 ends up with the CPU version.

Key commands:

```bash
wishai train my-ai --size MINI --arch v2    # train a model (NANO → LARGE, --steps, --eco-vram)
wishai chat my-ai                           # streaming interactive terminal chat
wishai info my-ai                           # detailed model card (architecture, size, loss)
wishai export my-ai --format gguf --ollama  # export to GGUF / ONNX / Ollama
wishai serve                                # headless web dashboard (SSH / browser)
```

## Next

Open WishAI, then follow the [user guide](../../../README.md). The [tutorials](tutorials.md) show a first training run, a fine-tune and an export.
