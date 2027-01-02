# Contributing to WishAI

Thank you for wanting to improve WishAI! This guide explains how to contribute effectively.

[🇫🇷 Version française](fr/CONTRIBUTING.md)

---

## Project structure

```
WishAi/
├── Start WishAI.bat   ← START HERE (Windows: double-click)
├── ui/                 ← what you see: the application pages
│   ├── index.html      ← home and training
│   ├── finetune/       ← fine-tuning (SFT)
│   ├── chat/           ← talk to your AI
│   ├── words/          ← word map
│   ├── library/        ← text library
│   ├── devices/        ← your machines
│   ├── settings/       ← settings
│   ├── home/           ← list of your AIs
│   └── common/         ← colours, icons, fonts, animations
├── src/                ← the Python engine (training, fine-tuning, servers)
│   ├── core/           ← presets, protection, checkpoints, security
│   └── languages/      ← English translations
├── app/                ← desktop window (Tauri)
├── installer/          ← builds WishAI-Setup
├── tools/              ← maintainer scripts, not in WishAI-Setup
├── examples/           ← question/answer examples for fine-tuning
├── data/               ← your training texts (.txt)
├── model/              ← your AIs
├── wishai, wishai.bat  ← main command line (docs/CLI.md)
├── wish, wish.bat      ← interactive shortcuts
├── scripts/            ← terminal commands
├── tests/              ← automated checks
├── docs/               ← documentation (French: docs/fr/)
├── site/               ← website, built from README.md and docs/
└── system/             ← runtime files, do not edit
```

---

## Before coding

1. **Fork** the repository and clone your fork locally.
2. Create a **virtualenv**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # Linux, macOS
   ```
3. Install dependencies:
   ```bash
   python src/require.py
   ```
4. Create a dedicated **branch**:
   ```bash
   git checkout -b fix/bug-name
   # or
   git checkout -b feat/feature-name
   ```

---

## Code standards

- **Language**: comments and variable names in **French** (project convention). User-facing pages and the `wishai` command follow the language chosen in the app. Translations live in `src/languages/`. Critical error messages can be in English.
- **Encoding**: UTF-8 everywhere. Avoid emojis in f-strings and Python dicts (risk of truncation by some editors).
- **Imports**: no external dependencies not listed in `require.py`. If you add one, update it. Add it to `requirements.txt` and `installer/versions.txt` too.
- **Style**: no imposed linter, but stay consistent with existing code (4 spaces, no trailing whitespace).
- **Checkpoints**: a training is saved at least every 5 minutes so that it can be resumed. The finished model is `modele.safetensors`.

---

## Sensitive zones

| File | Warning |
|---|---|
| `model.py` | Any architecture change **breaks compatibility** with existing models. Document clearly. Renaming a layer also breaks the GGUF name map in `exporter.py`. |
| `tokenizer.py` | BPE must remain reproducible (same seed → same vocab). |
| `train.py` / `core/*.py` | Unicode sections (em dash, emojis) can truncate the file with some tools. Use bash/heredoc to edit them. The training loop lives in `train.py`; hardware/config/data/checkpoint logic lives in `core/` — check both before assuming where something is. |
| `monitor.py` | Port is now dynamic (`system/monitor_port.json`). Do not hardcode a port. |
| `require.py` | Venv detection and lock file are intentional. |
| `system/` | Files in this folder are auto-generated at runtime. Do not edit them manually. |

---

## Making a Pull Request

1. Run the tests:
   ```bash
   python -m unittest discover -s tests
   ```
2. Run a quick training to verify nothing breaks:
   ```bash
   python scripts/quick.py
   ```
3. Describe in the PR:
   - **What**: what you're changing
   - **Why**: the problem it solves
   - **How to test**: steps to verify it works

On GitHub, every pull request also runs the unit tests. Changes to the engine, the command line or the installer run a full Linux and macOS test, and an install test on 8 Linux distributions (`tests/distro_linux.sh`).

---

## Releasing a version (maintainer)

1. Put the same version in `app/Cargo.toml` and `app/tauri.conf.json`, and write its section in both changelogs.
2. Merge into `main`, then push the tag:
   ```bash
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```
3. GitHub runs the tests, builds `WishAI-Setup`, tries it, and prepares a **draft** in Releases. Read it, then press **Publish**.

To build the installer on your PC ([NSIS 3](https://nsis.sourceforge.io) and [uv](https://docs.astral.sh/uv/) needed): `cargo build --release` in `app/`, then `python installer/build_installer.py --uv path/to/uv.exe`. The result goes to `dist/`.

---

## Welcome contribution ideas

- New GPU presets for Windows cards (RTX 4090, and others)
- Multi-GPU support (`torch.nn.DataParallel`)
- Hugging Face export (config.json + HF tokenizer)
- Testing the Linux and macOS beta, above all on a physical Mac
- Keep the French and English documentation in sync

---

## Questions?

Open an **issue** before starting a large piece of work. It avoids duplicates and allows alignment on the project direction.
