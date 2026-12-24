# Changelog

All notable changes and improvements to WishAI.

Format inspired by [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Times are US Eastern (ET).

[🇫🇷 Version française](fr/CHANGELOG.md)

---

## [1.6.0] - 2026-12-23

### 📁 Simpler to start and to browse

- **One double-click to start** (Windows): `Lancer WishAI.bat` installs what is missing, then opens WishAI. Both READMEs begin with these three steps.
- **Files reorganised**: all pages in `ui/`, the Python engine (fine-tuning included) in `src/`, example datasets in `exemples/`, documentation in `docs/` (French in `docs/fr/`). The old address `/index.html` redirects to the new page.

### ⏯️ Resume, follow and keep the best

- **Resume an interrupted training or fine-tuning**, from the home screen or with `wishai resume`.
- **Fine-tuning is followed on the dashboard**, with its own figures and trial answers; it stops on its own, and the command line sends a notification.
- **At the end, keep the best moment, the end, or both**; the state you do not pick is deleted, and the `best_model.pt` copy goes away once the AI is saved (about 80 MB less per AI).
- **Detailed prompt by category** to have an AI write your examples.
- LED progress bar; a regenerated chat answer now fades instead of dissolving; the "Effets" button is gone.

### 🎨 Look

- New application icon; the "WishAI" titles lead back home; AIs without fine-tuning are labelled "Remplisseur".
- The chat takes the colour of the loaded AI and links to Home, Data and Fine-tune. The "light theme" setting, which did nothing, is removed.

### 🔒 Security and fixes

- A page served by another server on the same computer can no longer drive WishAI (`Origin` must use the same port as `Host`).
- **Fixed**: when several AIs were requested in a row, the last one is now the one loaded.
- **Fixed**: with two dashboards open, the chat's links lead back to the one that opened it.

### 🪟 Fine-tuning page and first AI

- **Fine-tuning has its own page** (`ui/affiner/`): starting AI, examples (existing file, import or built-in editor), name, steps, live progress, stop and result. It replaces the small form on the home screen and the old `sft.html` page.
- **Create an AI from the home screen**, with the name you want, even when you already have some. A welcome screen appears when there is none yet.
- **Pick its colour** when you create or fine-tune an AI (six choices). The colour is kept when you rename it.
- **The home light follows your AIs**: hover or open one and the background, the logo, the buttons and their glow take its colour. The fine-tuning and training screens do the same.
- **Training goes on when you close the app**: the window and the chat are removed from memory, only an icon near the clock stays. Click it, or open WishAI again, to come back to the same training. A notification tells you when the AI is ready. "Arrêter et quitter" in the icon menu saves the AI first.
- **A real report when training ends**: progress curve, best and worst moment, biggest leap, first and last texts. Open it for any AI from its card. "Discuter avec lui" and "L'affiner (SFT)" are right there.
- **Choose size and texts for a new AI**: four sizes, any text file in `data/`. The training time is estimated for your PC and replaces the fixed 30 minutes.
- **Simple and advanced modes** to create an AI: advanced lets you set layers, width, heads, context, batch, dropout, learning rate and number of reads.
- **Library downloads fixed**: a second source no longer crashes the merge, the page shows the real result, and your `data/data.txt` is no longer overwritten.
- **CLI**: `download`, `train --size/--data`, `help`, clearer errors and status. Downloading non fr/en library sources no longer fails with "lang invalide".
- **CLI**: `wishai` alone (everything, important first) and `wishai data` (list and search sources).
- **Catalogue**: the library also lists the text sources found by `src/chercher_sources.py` (declared licences, unverified).
- **Filters**: filter by publisher, and an "All" button showing every entry unfiltered.
- **Licences**: only sources with a known licence can be downloaded; non-commercial ones are offered for personal use only. Credits are written to `data/CREDITS.md`. Downloading most library entries now works (they were all rejected).
- **Download everything**: each card shows the maximum size and word count, with a "download all" button. Card glows follow the logo colour.
- **Publisher logos** on library cards, and cards restyled like the model panel.
- **Cards that flip** in the library: tap one to read what it is and what your AI learns from it.
- **Library redesigned**: same look as the app, live download state on each card, and a "My texts" tab to see and delete downloaded files.
- **Pause button**, in the app and in the icon menu. The pause does not count in the 30 minutes.
- **Fuller icon menu**: live progress, pause, stop, keep the PC awake; then report and chat once the AI is ready.
- **Lighter app server**: about 35 MB of RAM instead of 480, because it no longer loads PyTorch.
- **Word map** (`ui/mots/`) rebuilt as a full-screen page: every whole word your AI knows is a point of light, close to the words the AI finds similar. Zoom, drag, search, groups in six colours, filters by family and by how common a word is, links between words, and a card for each word. Opens from each AI, works for fine-tuned models and needs no Internet. It replaces the old point cloud; training no longer writes `embeddings.json`.
- Home page is now `ui/index.html` (`/dashboard.html` still redirects to it).
- When WishAI is not running, the pages say so and reconnect on their own, instead of showing "Failed to fetch".
- **Fixed**: the training dashboard stayed at 0 % for fine-tuned models; a memory pause was shown as a frozen training.
- **Fixed**: in the app, "Stop" lost the AI being created and left up to 250 MB of hidden files. It now saves the AI first; if there is nothing to save yet, the leftovers go to the Recycle Bin.
- **Fixed**: the training screen only moved at each test. Progress, speed and pauses now update live, a safety stop is shown as a pause with what to do, and the remaining time no longer starts at "1s".
- **Fixed**: after closing the app during a start, the next launch showed "Preparing data" although nothing was running.
- **Fixed**: a stop asked while a fine-tuning was still loading was ignored.
- **Fixed**: the chat could open half loaded ("No model loaded", broken layout) while the AI was loading.

### 🟪 Models as tiles

- Home screen: one colored square per model, with appearance animations.
- **SFT settings**: batch up to 16 depending on the graphics card, learning rate 1e-4, number of steps chosen from the number of examples; shuffled and complete validation.
- New example file `english_basics.json` (250 simple questions and answers).

### 💬 Chat answers

- **Fewer repetitions**: the chat now uses top-p (0.9) and a light repetition penalty (1.1).
- **KV cache** during generation: about 3x faster on CPU, no measurable gain on GPU for current model sizes.

### 🧰 `wishai` command line

- **One command for everything**: `wishai list | check | train | sft | chat | status | stop | rename | delete | bench`. `--json` and fixed exit codes for scripts and AI agents.
- **Verdict before training** (🟢 🟡 🔴): tells whether it fits your graphics card, in the CLI, `go.py`, SFT and the app.
- **Faster attention** (PyTorch SDPA): on a 10 M model (RTX 3050 Ti), about 13 % more training steps per second and 14 % less GPU memory.
- Each model now keeps its own tokenizer.

### 📄 License & repository

- **New license: Apache License 2.0**, which replaces the previous WishAI license. WishAI can now be used, modified, shared, and sold under the terms of `LICENSE`. A `NOTICE` file was added.
- Repository moved to `github.com/DevLiamDb/WishAi` (clone URL updated in both READMEs).

### 🖥️ Desktop app (Tauri 2)

- **New WishAI desktop app** (`app/`, Windows): opens the dashboard in its own window, no browser needed. Build with `cargo build --release` in `app/`; keep the executable inside the WishAI folder. Python and its modules are still required.
- **Model list** on the home screen: chat, fine-tune (SFT), rename (updates the folder and the model files) and delete (to the Recycle Bin). A button creates your first model.
- **SFT without commands**: pick or add an example file and start. Question/answer files teach the model to answer; plain text files fine-tune on the text only.

### 🎨 New design

- **New font: Geist** (SIL OFL), bundled, works offline.
- **Chat interface redesigned** (dark theme only): new message box, model menu, search window, collapsible sidebar and SVG icons. Deleted text dissolves into a mist of particles.
- **Dashboard rebuilt in the same design**: one main status, the metrics, and a report that explains the state of the model and what to do in plain questions and answers. When no training is running, a home screen gives access to the dashboard, the library, the chat, and the effects page.
- **One color rule**: green = all good, yellow = watch, orange = act soon, red = stop, blue = information. A soft glow highlights what needs attention.
- **Animated AI states**: an atom while the model thinks, a network while it loads, and a thermometer when the GPU reaches 80 °C.
- Animations are gentler when the system asks for reduced motion.
- **Design trailer**: `assets/trailer_design.mp4` (16 s, no sound).

### 🔒 Security

- **Local servers hardened** (dashboard, monitor, chat, visual): they still bind to localhost (`./wish visual` now goes through `dashboard.py` instead of `python -m http.server`) and refuse any request whose `Host` or `Origin` is not local (CSRF / DNS rebinding), no longer send `Access-Control-Allow-Origin: *`, serve only a static whitelist of files (never `system/`, tokens, sources or checkpoints), validate model names / paths / dataset ids (path traversal in `/api/load` fixed, argument injection in the downloader fixed), limit request bodies to 1 MB and add `nosniff` / `X-Frame-Options` / `Referrer-Policy` headers. New module `src/core/web_security.py`.
- **Safe checkpoint loading**: every `.pt` is now loaded with `weights_only=True` through `src/core/safe_load.py`, so a malicious checkpoint can no longer execute code. Old checkpoints that need the unsafe mode can opt in with `WISHAI_UNSAFE_LOAD=1`.
- **XSS fixed** in the dataset library, the dashboard event log/params and the visualizer tooltip (all external text is escaped; links validated; `rel="noopener noreferrer"`).
- Optional Julia install and virtual-env creation now require explicit confirmation (non-interactive runs answer "no").

### 🐛 Fixed

- **Automatic resume after a critical stop never worked**: `go.py` read `control.json` once, before the monitor could write `reprendre`. Training now exits with code 3, the launcher waits (`src/core/reprise.py`), then relaunches with `--resume` (max 8 restarts). Same logic in `quick.py`, which restarts from scratch.
- The library always showed the "Python server not running" banner, even when the server was running.
- The chat could stay stuck on "Préparation…". Chat errors now say what happened and what to do.
- **Protection levels were ignored**: the level is now chosen from total RAM, or forced with `WISHAI_PROTECTION` / `system/protection.json`. VRAM overflow now writes a real critical stop, and protection is re-checked every ≥ 5 s.
- **Training reliability**: single shared training step (gradient accumulation, `clip_grad_norm_`, NaN/inf guard, divergence exit after 20 invalid steps); timed runs plan 90% of the requested duration with a hard deadline; `best_model.pt` saved in every mode and restored at the end if better; atomic checkpoint writes; corrupt checkpoints renamed `.corrompu` instead of crashing; stable train/validation split when data is appended; chunked BPE encoding with a warning for unknown characters.
- `go.py` / `quick.py` now stop the dashboard and monitor they started when they exit (no orphan processes).
- Broken links between `dashboard.html` and the library, wrong `session.json` path, missing `import sys` in `scripts/Config/utils.py`, chat server crash when the client disconnects mid-stream, whitespace mismatch between chat and training tokenization.
- `require.py`: ONNX export dependency (`onnxscript`) added; PyTorch CUDA build picked automatically (with CPU fallback, `WISHAI_TORCH_INDEX` override); no more `torchvision` / `torchaudio` download.

### ♻️ Changed

- `/api/status` in the chat server now also returns the GPU temperature (`temp`).
- **Papers with Code removed** from the dataset library (the service was shut down); the `/api/pwc` route is gone.

### ✨ Added

- **Supervised Fine-Tuning (`./wish sft`)**: `src/sft_train.py` and `src/sft_pipeline.py` to fine-tune any pretrained WishAI model on prompt/response JSON datasets (`exemples/`), with special tokens (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`), prompt-masked next-token loss, cosine LR schedule, gradient clipping, `best_model.pt` restoration, and automatic SFT prompt formatting + stop-token handling in both web and terminal chat.
- **Improved ONNX/GGUF export (`scripts/export.py`)**: reads model architecture directly from `modele.pt` (fallback to `log_active.json`), embeds BPE tokenizer metadata (`tokenizer.ggml.*`) into GGUF files, and validates model names.
- **Unit tests**: 155 tests in `tests/`, CPU only, no download. Run with `python -m unittest discover -s tests`.
- **Redesigned `README.md` with custom visuals & real live GIF**: new dark-mode hero banner (`assets/banner.png`), animated terminal workflow GIF (`assets/demo_workflow.gif`), architecture pipeline diagram (`assets/architecture.png`), side-by-side layouts, and a **real live recording of `dashboard.html`** (`assets/dashboard_live.gif`) captured via Playwright while training a real tiny `WishAI_BPE` model on GPU.
- **GitHub Actions** workflow (`.github/workflows/tests.yml`) running the test suite on every push and pull request.

---

## [1.5.3] — 2026-08-11

Internal refactor, security hardening, and dataset library fixes.

### 📚 Dataset library

- **Fixed raw HuggingFace downloads**: `--is_raw_hf` was never a recognized argument in `telecharger.py`, silently breaking 99 of the 135 curated sources (73% of the library) regardless of whether the underlying HuggingFace dataset was valid. `telecharger.py` now auto-detects the HF config, split, and text field from the `raw_id`, so these sources work again.
- **Removed 26 non-working sources**: 18 dead HuggingFace identifiers (confirmed via search — renamed, removed, or never valid) and 8 gated datasets (require an HF account + license acceptance) removed from `datasets.json`, `library.html`, and `DATASETS.md` (EN+FR). Library goes from 135 to 109 sources — all verified as existing and accessible without extra manual steps.

### ♻️ Changed

- **`nanogpt_bpe.py` split into `src/core/`**: the 1758-line training script is now a ~640-line orchestrator that delegates to five focused modules — `presets.py` (hardware presets + PC detection), `protection_runtime.py` (RAM/VRAM/temperature monitoring), `config_wizard.py` (interactive configuration wizard), `data_pipeline.py` (tokenizer + BPE encoding + cache), and `checkpoints.py` (resume, fine-tuning, model saving).
- **Documentation**: `README.md` / `CONTRIBUTING.md` / `DATASETS.md` (and French versions) updated to reflect the new `src/core/` structure and the 109-source library.

### 🔒 Security

- **`torch.load()` hardened**: every checkpoint/model load (7 call sites) now tries `weights_only=True` first, falling back to `weights_only=False` only if that fails — reduces the risk of arbitrary code execution from a malicious `.pt` file, without breaking existing checkpoints.
- **Removed `shell=True`** in `require.py` and **`os.system()`** in `monitor.py`, replaced with direct `subprocess` calls.

### 🧹 Cleaned

- Removed the empty `tests/` folder.
- Deduplicated repeated lines in `.gitignore`.
- Project is now tracked in git (first commit).

---

## [1.5.2] — 2026-06-25

Major update improving training reliability, logging, and internal architecture.

### ✨ Added

- **Training Recovery System**: The AI now robustly saves its state, allowing users to resume a training session exactly where it stopped (useful after a crash, manual interruption, or human error).
- **Advanced Logging & Temporary Storage**: Created a dedicated `TEMP/` subdirectory with precise timestamps (exact date, hours, seconds) for a granular training history without polluting the main directory.
- **Enriched `log_active.json`**: Added critical real-time system information:
  - AMP (Automatic Mixed Precision) and `torch.compile()` activation status.
  - Real model parameter count.
  - BPE and Tokenization status, including data download percentages and specific files/folders used.

### ♻️ Changed

- **Dynamic Model Detection**: Improved the dashboard's active model detection (no longer blindly relies on `active.json`).
- **Word Cloud User Experience (UX)**: The 4,000 token point cloud has been strictly flattened into 2D (Z-axis fixed to 0) and 3D rotation has been disabled, making the interface significantly more legible.
- **Modular configuration architecture**: `scripts/config.py` has been refactored. Instead of one giant file, the codebase is now cleanly separated into a `scripts/Config/` directory (`donnees.py`, `modeles.py`, `systeme.py`, `utilitaires.py`).
- **ONNX/GGUF export optimization**: Model exports are now neatly generated directly inside each model's directory (`model/<model_name>/`) along with an automatic copy of the `tokenizer.json` file, rather than prompting the user to copy the entire folder to the Desktop.

### 🐛 Fixed

- **"Shadowing" bug (`token.py`)**: The `scripts/token.py` script created an internal namespace conflict with standard Python packages, which randomly reset the tokenizer during model exports. It has been renamed to `scripts/reset_token.py`.
- **Export loading crash**: `export.py` was modified to correctly handle dynamic model loading from training checkpoints (weight dictionaries + `log_active.json` for config) instead of assuming the full PyTorch object was saved in the `.pt` file, fixing the `AttributeError: 'dict' object has no attribute 'eval'` crash.

---

## [1.5.1] — 2026-06-25

### ✨ Added

- **Julia Analytic Engine — Advanced Convergence Predictions**
  - **`src/estimations.jl`** — new Julia background process running alongside the Python training loop. Performs two analyses Python cannot do efficiently:
    - **Chinchilla overfitting risk** — computes the parameter-to-token ratio and classifies risk.
    - **Exponential plateau prediction** — fits a curve to estimate the asymptotic loss the model will converge to.
  - **File-based IPC** — Julia reads `model/{name}/log_active.json` and outputs `model/{name}/insights.json`.
  - **Automatic Julia installation** — `src/require.py` calls `check_and_install_julia()` at startup.
  - **Graceful degradation** — if Julia is absent, `go.py` skips the Julia process without crashing.
- **Best Model Checkpointing**: `nanogpt_bpe.py` now saves `best_model.pt` whenever `val_loss` reaches a new all-time low.
- **Tests**: **`tests/test_all.py`** — automated test suite covering all v1.5.1 features.

### ♻️ Changed

- **Adaptive Learning Rate (Cosine Decay)**
  - **`get_lr(iteration)`** in `nanogpt_bpe.py` — replaces the previous fixed learning rate with a two-phase schedule (Warmup then Cosine decay).
  - Current LR is logged to `log_active.json` as `lr_actuel`.
- **Dashboard — Julia Metrics Integration**
  - **Learning Rate card** — new card in the main metrics row showing the current LR.
  - **Plateau prediction (Julia)** — the "Plateau estimé" cell now displays Julia's exponential curve fit result.
  - **Chinchilla Overfitting cell** — new cell showing the risk level.

---

## [1.5.0] — 2026-06-24

### ✨ Added

- **Download bot — real sizes & custom sources**
  - **Real HuggingFace dataset sizes** — `obtenir_taille_hf()` queries the HuggingFace API for actual dataset sizes.
  - **Size display in source menu** — each source now shows its max and typical size.
  - **Custom sources** (`src/custom_sources.json`) — add your own HuggingFace datasets without touching the Python code.
  - **Language filter on HuggingFace datasets** — new `langue_cible` field on sources that mix multiple languages.
  - **Mandatory language selection** — forces an explicit language choice in both preset and custom bot modes.
  - **`langdetect` integration** — optional library imported at startup via `try/except`.
- **Hot-reload & checkpoints during training**
  - **Hot-reload** — after a new source is downloaded, training automatically incorporates it without restarting via `reload_requested.flag`.
  - **Checkpoint saving during training** — checkpoints are now saved every `checkpoint_interval` steps.

### ♻️ Changed

- **Manifest system — 50% disk space saved**
  - **`data/{lang}/manifest.json`** replaces `data.txt` copying, files read via streaming.
  - **`telecharger.py`** — writes the manifest without copying any file.
  - **`tokenizer.py`** and **`nanogpt_bpe.py`** modified to read via manifest.

---

## [1.4.0] — 2026-06-24

### ✨ Added

- **Auto-bot & data download**
  - **Auto-bot** (`[a]` in the library) — intelligent download system detecting free disk space (Preset or Custom mode).
  - **HuggingFace retry** — up to 4 attempts with exponential backoff on connection reset.
- **Logging & auto-repair**
  - **`src/bot_logger.py`** — logging system for the bot.
  - **Auto-repair** — automatically uninstalls and reinstalls missing or corrupted dependencies via pip.
  - **`tests/test_sources.py`** — sends a request to every HuggingFace source and reports speed/status.
- **New commands**
  - `./wish token`, `./wish repair`, `./wish logs`, `./wish chat --terminal`

### ♻️ Changed

- **Tokenizer**: **Dynamic sample size** — BPE training now uses 15% of the data file (min 5 MB, max 50 MB) instead of a fixed 5 MB.

### 🐛 Fixed

- **Library menu**: empty input or invalid choice no longer exits; loops until a valid selection is made.

---

## [1.3.3] — 2026-06-24

### ✨ Added

- **Launcher system (`wish.bat`)** — single entry point for all commands (`go`, `chat`, `quick`, `config`, `serve`, `visual`).
- **Uninstall dependencies**: new option `[16]` in `config.py`.

---

## [1.3.2] — 2026-06-24

### ♻️ Changed

- **Project structure**
  - Root cleanup (only 8 files remain).
  - Launcher scripts moved to `scripts/`.
  - Documentation moved to `docs/`.
  - Interface HTML moved to `web/`.
  - System files (`session.json`, etc.) moved to `system/`.

---

## [1.3.1] — 2026-06-23

### ♻️ Changed

- **Embedding visualizer improvements**
  - Flat colors (removed all neon/glow effects).
  - Hover-only labels.
  - Smart filter system (Words, Numbers, Specials, End-of-word).
  - End-of-word tokens (`</w>`) rendered at 75% of base radius.

---

## [1.3.0] — 2026-06-23

### ✨ Added

- **IndexedDB history** in the chat interface.

### ♻️ Changed

- **Chat interface — complete redesign**
  - Topbar removed, pill input bar.
  - Integrated model selector, "More options" with fade-in.
  - Floating sidebar for history with glassmorphism effect.
  - Violet edge glow background.
  - Improved chat bubbles (animations, copy button, response time).
  - **↺ Regenerate** button.
  - Auto-load on model change (client-side cache).

### 🐛 Fixed

- **Architecture mismatch in `chat_server.py`**: fixed by replacing `build_modele()` with a direct import of `WishAI_BPE` and `ConfigModele`.
- **Missing spaces in generated text**: added `decode_token(id)` to prevent premature `.strip()` on `</w>`.
- **`KeyError: 'hyperparams'`**: backwards compatibility for older checkpoints.

---

## [1.2.0] — 2026-06-21

### ✨ Added

- **Dashboard — complete UI**
  - Animated idle screen with auto-redirect.
  - "Training complete" banner.
  - 4 collapsible sections (Trends, Real performance, Model analysis, Event log).
  - Last generated text display and hyperparameter table.
  - Session tracking via SSE.
- **`quick.py`** — zero-config fast mode.
- **Chat interface** web UI and `serve.py` server.
- **Phase 3 resume loop** in `go.py`.

### 🐛 Fixed

- Duplicate code blocks removed in `library.html`.
- Missing `import sys` in `src/telecharger.py`.

### 📄 Documentation

- Full 16-command menu documented in `README.md`.

---

## [1.1.0] — 2026-06-21

### ♻️ Changed

- **Modernized model architecture**: moved from GPT-2 (2019) to LLaMA/Mistral-style (2024).
  - RMSNorm, RoPE, SwiGLU, all linear layers without bias (`bias=False`).

### ⚡ Improved

- **Dynamic monitor port**: looks for a free TCP port (`monitor_port.json`).
- **Virtualenv warning** in `require.py`.
- **Dashboard SSE**: replaced polling with Server-Sent Events.
- **Multi-model comparison** panel in dashboard.
- **Common Crawl quality filtering**: robust 4-pass cleaning.

### 🐛 Fixed

- **Empty `data/data.txt` blocker**: tokenizer avoids BPE training on empty text.

### 📄 Documentation

- **`CONTRIBUTING.md`** created.

---

## [1.0.0] — 2026-06-21

First stable version. Code review, bug fixes and safety net (tests).

### ✨ Added

- **Apple Silicon (MPS) support**.
- **Mixed precision (AMP)** (autocast bf16/fp16).
- **`torch.compile`** enabled on Linux+CUDA.
- **Smoke tests** (`tests/test_smoke.py`).

### ♻️ Changed

- Model extracted to `src/model.py`.

### 🐛 Fixed

- Stray `shu` line in `nanogpt_bpe.py`.
- `supprimer_donnees()` undefined error.
- Tokenizer not retrained on dataset change (added dataset signature).
- `control.json` non-atomic write issue.
- Dashboard flash at startup.

### 🧹 Cleaned

- Unused imports and dead variables removed.
- Redundant f-strings cleaned up.

### 🗑️ Removed

- `btn_dashboard.py` (floating Tkinter button).

### 📄 Documentation

- `README.md` updated for v1.0.
