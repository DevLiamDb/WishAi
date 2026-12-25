# Contributing to WishAI

Thank you for wanting to improve WishAI! This guide explains how to contribute effectively.

[🇫🇷 Version française](fr/CONTRIBUTING.md)

---

## Project structure

```
WishAi/
├── Lancer WishAI.bat   ← START HERE (Windows: double-click)
├── ui/                 ← what you see: the application pages
│   ├── index.html      ← home and training
│   ├── affiner/        ← fine-tuning (SFT)
│   ├── chat/           ← talk to your AI
│   ├── mots/           ← word map
│   ├── donnees/        ← text library
│   ├── accueil/        ← list of your AIs
│   └── commun/         ← colours, icons, fonts, animations
├── src/                ← the Python engine (training, fine-tuning, servers)
├── app/                ← desktop window (Tauri)
├── installateur/       ← builds WishAI-Setup
├── outils/             ← maintainer scripts, not in WishAI-Setup
├── exemples/           ← question/answer examples for fine-tuning
├── data/               ← your training texts (.txt)
├── model/              ← your AIs
├── scripts/            ← terminal commands
├── tests/              ← automated checks
├── docs/               ← documentation (French: docs/fr/)
└── system/             ← runtime files, do not edit
```

---

## Before coding

1. **Fork** the repository and clone your fork locally.
2. Create a **virtualenv**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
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

- **Language**: comments and variable names in **French** (project convention). Critical error messages can be in English.
- **Encoding**: UTF-8 everywhere. Avoid emojis in f-strings and Python dicts (risk of truncation by some editors).
- **Imports**: no external dependencies not listed in `require.py`. If you add one, update it. Add it to `requirements.txt` and `installateur/versions.txt` too.
- **Style**: no imposed linter, but stay consistent with existing code (4 spaces, no trailing whitespace).
- **Checkpoints**: a training is saved at least every 5 minutes so that it can be resumed. The finished model is `modele.pt` + `modele.safetensors`.

---

## Sensitive zones

| File | Warning |
|---|---|
| `model.py` | Any architecture change **breaks compatibility** with existing models. Document clearly. Renaming a layer also breaks the GGUF name map in `exporter.py`. |
| `tokenizer.py` | BPE must remain reproducible (same seed → same vocab). |
| `nanogpt_bpe.py` / `core/*.py` | Unicode sections (em dash, emojis) can truncate the file with some tools. Use bash/heredoc to edit them. The training loop lives in `nanogpt_bpe.py`; hardware/config/data/checkpoint logic lives in `core/` — check both before assuming where something is. |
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

---

## Releasing a version (maintainer)

1. Put the same version in `app/Cargo.toml` and `app/tauri.conf.json`, and write its section in both changelogs.
2. Merge into `main`, then push the tag:
   ```bash
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```
3. GitHub runs the tests, builds `WishAI-Setup`, tries it, and prepares a **draft** in Releases. Read it, then press **Publish**.

To build the installer on your PC ([NSIS 3](https://nsis.sourceforge.io) and [uv](https://docs.astral.sh/uv/) needed): `cargo build --release` in `app/`, then `python installateur/construire.py --uv path/to/uv.exe`. The result goes to `dist/`.

---

## Welcome contribution ideas

- New GPU presets (RTX 4090, A100, Mac M3...)
- Multi-GPU support (`torch.nn.DataParallel`)
- HuggingFace export (config.json + HF tokenizer)
- Streaming output in terminal mode (`./wish chat --terminal`)
- Comment / doc translation

---

## Questions?

Open an **issue** before starting a large piece of work. It avoids duplicates and allows alignment on the project direction.
