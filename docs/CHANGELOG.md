# Changelog

All notable changes and improvements to WishAI.

Format inspired by [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

[🇫🇷 Français](fr/CHANGELOG.md)

---

## [1.7.1] - 2027-01-02

### ⭐ Highlights

- **AMD cards on Linux**: `install.sh` now takes PyTorch from the ROCm 7.2 or 7.1 index. The 6.x indexes it used have no PyTorch 2.10, so 1.7.0 installed the processor version. Running the script again now replaces it. Not tested on an AMD card.
- **`wishai install user@machine`**: `installer/versions.txt` is now sent to the other machine. Without it, 1.7.0 fails while installing the libraries.
- **`go.py` with an AMD card**: it looks for PyTorch in the same ROCm 7.2 and 7.1 indexes.
- **Linux and macOS**: `./wish repair` works again (`pip` was missing from the environment), and the README explains how to update without losing your models.

---

## [1.7.0] - 2027-01-01

### ⭐ Highlights

- **Linux and macOS (beta)**: they are not finished yet, and some things may not work perfectly.
- **Security**: another account on the PC can no longer pose as WishAI or reach its servers (`::1`, Linux and macOS account check), and a model log can no longer make WishAI open a network share.
- **Your other machines**: train and fine-tune on a **Raspberry Pi** or a **Mac** from your PC, with a **My devices** page and a card for each AI.
- **Significantly faster training**: **+26% to +112%** faster depending on preset (`+38%` on `MINI` ~21M, **2.1× faster** on `SMALL` ~7M) and **2.3× faster** evaluations on an RTX 3050 Ti (PyTorch 2.10), while staying 100% compatible with existing `modele.pt` checkpoints.
- **Faster, lighter chat**: **+22% to +38%** faster generation (`124 → 159 tok/s` on `MINI`, `88 → 122 tok/s` on `MEDIUM`), **-50% VRAM** in GPU chat (`bfloat16`/`float16`) and **2–4 s faster** chat server startup (lazy PyTorch import).
- **Universal hardware layer (`src/core/hardware.py`)**: unified support path for **NVIDIA CUDA**, **AMD ROCm** (Linux), **Intel XPU** (Arc / Core Ultra), **Apple Silicon MPS** and **CPU**.
- **Much smaller disk & RAM footprint**: single `modele.safetensors` format in `bfloat16` (**-75% disk space per AI**, pickle-free, 100% backward-compatible with legacy `modele.pt`), zero-copy `VueBlocs` split over `mmap` (no full dataset RAM copy), zero-byte hardlinks in `data/` (**-50% to -66%** fewer duplicates), automatic chat server idle shutdown after 10 min, and pure-NumPy `bf16` reader in `word_map` (no `torch` import).

### 🍓 Raspberry Pi and other machines

- Fixes: a downloaded source could be emptied when combining texts; a failed save no longer cuts an example file; a training that dies on another machine is reported and frees its name; a dropped connection no longer blocks the machine; chat, Devices page and AI card buttons.
- Updating no longer offers to create the desktop icon: it stays as you left it.
- Each AI gets a "Created with WishAI" card (`model/<name>/wishai.json`: name, date, data, credits) and an **Open folder** button. WishAI never deletes a model folder it did not create.
- A Hugging Face token already on the PC (environment variable or `hf auth login`) is found and used.
- The window no longer keeps a page from another WishAI version.
- WishAI runs on a **Raspberry Pi** (64-bit): ONNX chat without PyTorch, processor temperature, optional chat service, dedicated guide (`docs/RASPBERRY_PI.md`). `wishai install user@host` sends it there from your PC.
- **Train and fine-tune on another machine** (Raspberry Pi or Mac) from the app or `wishai train/sft --on`, with a restricted SSH key. Finished models come back to the PC by themselves.
- **Same training card** on the home screen for this PC and other devices, with the device name, and a follow page with curves, generated text and parameter count.
- **My devices** page: this PC and your machines, specs, largest model each can train, texts, adding or forgetting a machine, and automatic Wi-Fi reconnection for the Pi (`wishai remote wifi`).
- **Settings** have their own page, opened by the button at the top right.
- A device that is off is shown as "Off or offline".
- The language is chosen at installation (run the installer again to change it; `wishai lang` on the command line). The **FR / EN** buttons are gone.

### ⚡ Performance & PyTorch engine

- `RMSNorm` now uses PyTorch's fused `F.rms_norm` kernel (with automatic fallback during ONNX opset 17 export).
- Fixed an implicit FP32 upcast in RoPE (`appliquer_rope`) under `bfloat16`/`float16` AMP.
- `AdamW` enables `fused=True` on CUDA/XPU and excludes 1D normalization weights (`RMSNorm`) from `weight_decay` for cleaner convergence. Resuming an older 1.6.3 single-group checkpoint is handled gracefully.
- Faster inference: pre-allocated static KV-cache (`CacheKV`), on-the-fly Q/K/V and FFN `w1`/`w2` fusion in `eval()` (without changing `state_dict`), last-token-only `tete_lm` during prefill, sorted top-p sampling without a second `softmax`, and native `bf16`/`fp16` GPU inference weights.
- Enabled TF32 (`set_float32_matmul_precision("high")`), OS-specific `PYTORCH_ALLOC_CONF`, AMP inside pretraining `estimer_perte()`, `@torch.inference_mode()`, single `T + 1` `int16` gather in `get_batch()`, and cached batched `nvidia-smi` polling (`lire_nvidia_sante`).
- SFT: moved `zero_grad()` before forward (**-10% to -20%** peak VRAM), removed redundant `isfinite(perte)` sync, keep small datasets (< 50 MB) on GPU, streaming validation batches, and `torch.compile` support on Linux+GPU.
- Low-VRAM mode (`WISHAI_ECO_VRAM=1`, up to **-42%** VRAM), CPU-staged loading (`assign=True`, eliminates 2×–3× VRAM spikes and fixes an SFT VRAM leak), `int16` + `mmap` BPE cache, `int16` SFT datasets (**-75%** RAM), and `--no-cache-dir` in `pip` (**2.5–7.5 GB** saved on CLI installs).
- Cleanup: renamed `src/nanogpt_bpe.py` to `src/train.py`, `hashlib.file_digest` in `estimation.py`, removed unused packages (`gputil`, `nvidia-ml-py`, `onnxscript`), LTO size optimization for the Tauri binary (`app/Cargo.toml`), and unified hardware routing (`bench.py`, `require.py`, `presets.py`, `protection_runtime.py`, `chat_server.py`, `chat.py`, `cli.py`).
- **Linux & macOS Apple Silicon CLI-first beta**: full zero-GUI-dependency `wishai` CLI (`doctor`, `info`, `export` GGUF/ONNX/Ollama, streaming interactive `chat` + `stdin` pipe, headless `serve`, `pause`, `logs -f`, `completion bash|zsh`, `train --steps/--arch v2/--eco-vram/--no-compile/--device`), `NO_COLOR`-aware terminal styling, `uv`-based `installer/install.sh` (off-`tmpfs` `TMPDIR`, `--cli-only`, `--update`), `installer/build_unix.py`, optional desktop GUI (`wishai-app`), and CI builds on `ubuntu-22.04` + `macos-15`.
- **Opt-in v2 model architecture (`WISHAI_ARCH=v2` / `--arch v2`)**: native **GQA** (`enable_gqa=True`, -50% KV cache), **weight tying** (`tete_lm.weight = token_embedding.weight`), **QK-Norm**, and no dead `masque_causal` buffer — 100% backward-compatible with all v1 models.
- Linux is tested automatically on **8 distributions** (Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Rocky Linux 9, Arch, openSUSE Tumbleweed): install, short training and answer, on the processor.
- `install.sh` downloads a fixed version of `uv`, checks its SHA-256 before running it, and installs the same library versions as Windows.
- New unit tests in `tests/test_hardware_optim.py`, `tests/test_v2_and_unix.py`, and `tests/test_cli_complete.py`.

### 📊 Real benchmarks (RTX 3050 Ti Laptop 4 GB, bfloat16)

| Size | Parameters | Win 1.6.3 (before) | Win 1.7 | Linux 1.7 + `torch.compile` | Chat (Win → Linux) | Peak VRAM |
|------|------------|--------------------|---------|-----------------------------|--------------------|-----------|
| **NANO** | 1.9M | 20.7 it/s | **38.7 it/s** (+87%) | — | 297 tok/s | 129 MB |
| **SMALL** | 6.9M | 6.6 it/s | **14.0 it/s** (+112%) | — | 248 tok/s | 273 MB |
| **MINI** *(default)* | 20.8M | 5.6 it/s | **7.7 it/s** (+38%) | **12.16 it/s** (**2.17×**) | 159 → **228 tok/s** | **579 MB** |
| **MINI v2** *(GQA)* | 17.8M | — | — | **12.29 it/s** (**2.19×**) | — | **529 MB** |
| **MEDIUM** | 42.6M | 3.7 it/s | **4.7 it/s** (+26%) | — | 122 tok/s | 1,178 MB |

Peak VRAM is the Windows value, except for **MINI** (579 MB, and 529 MB for v2), measured on Linux with `torch.compile`.

> *Indicative numbers measured on an RTX 3050 Ti Laptop 4 GB; real results depend on your hardware and may continue to evolve in upcoming WishAI releases.*

---

## [1.6.3] - 2026-12-31

### ⭐ Highlights

- **The guides now match the code**: MINI **~21M**, MEDIUM **~43M**.
- **The text library and the dataset list use the same categories**.
- **Fine-tuning can stop by itself**, and a periodic checkpoint no longer skips the step that was just trained. Resume keeps the early-stop count.
- **The local servers refuse a connection when they cannot prove it comes from the same Windows account**.
- **Chat waits until training is finished**, and starting a training closes the chat.
- **Resume no longer skips an unfinished step**, a crash no longer throws the checkpoint away, and chat now sends the conversation history.

### 📚 Text library

- CNN/DailyMail is under News. ArXiv full papers are under Science.
- The two OpenHermes sources have distinct names. Both say that WishAI does not download them, because their license is unknown.
- MADLAD-400 is marked as needing a Hugging Face account. A download request without a usage now defaults to personal use. A custom Hugging Face source still needs a known license.

### 🏷️ Names shown

- `wish quick`, the MINI preset and the model comment now say **~21M**. The MEDIUM preset says **~43M**.
- The comment on attention heads now says that `n_embd` must be divisible by `2 × n_head`.

### 🤖 Models and training

- Automatic fine-tuning stops after 5 evaluations without progress, once at least the smaller of 200 steps and a quarter of the planned steps is done. A 2,000-step run can stop at step 200. A short run can stop after a quarter of its budget. The old floor of 200 steps made that stop almost impossible on short runs.
- A periodic checkpoint is saved after the training step, so resume no longer skips that step.
- Resume keeps the early-stop count, the fine-tuning evaluation interval, and the remaining time of a timed or quick run.
- The custom wizard now requires an even attention-head size, the same rule as Advanced mode.
- Chat refuses to start while a training is running, and a new training closes an open chat.
- A critical stop during evaluation saves the last finished step, so resume does not skip the unfinished one. The same rule applies to fine-tuning at step 0.
- A `--quick` run that finds a checkpoint resumes it instead of deleting it. An automatic resume with an unreadable checkpoint stops instead of starting from zero.
- fp16 steps with a non-finite gradient count as invalid, so repeated NaNs can stop the run.
- The expert wizard asks again when a stored head count is invalid, instead of looping.
- Chat sends the conversation history. A text file attached to a message is included. A text fine-tune is no longer treated as an assistant. The chat server now supports switching the app language (`/api/app/lang`).
- Chat from the command line refuses to start while training is running (web and terminal modes).
- GGUF export of a base model appends a dedicated `<|endoftext|>` control token so `eos_token_id` stays in range and is not the comma token.
- NANO now uses a context of 256 tokens, so short stories are no longer cut almost every time.
- Downloads refuse a gated source unless a Hugging Face token is saved. Cleaning keeps letters from every writing system along with useful code and math symbols.
- `wish.bat` and `go.py` now return the real exit code (with safe argument forwarding in `wish.bat`). `wishai --version` prints the current version, and `wishai data` notes gated sources.
- Hardening: model names cannot start with `-`, the saved Hugging Face token file uses restrictive permissions (`0600` on POSIX), and Windows loopback SID lookup checks `127.0.0.1` addresses explicitly.

### 📄 Documentation

- The README badges and the test section say **220 tests**. The chat caption and `wish quick` say a **~21M** model.
- The English guide now has the same FAQ and the same protection table as the French guide.
- The website now has a FAQ, a download page, tutorials, a search box on Datasets and Changelog, and the full WishAI `dossier` design across every documentation page (`docs`, guides, changelog, comparison, datasets, 404). Guide screenshots are WebP and source PNGs are compressed. `go.py`, `wish` and `wish quick` follow the app language.
- Architecture describes the desktop app, the local servers, the current routes and the current folders.
- The fine-tuning guide states the real stop rule: 5 evaluations without progress, after the smaller of 200 steps and a quarter of the planned steps. Automatic `go.py` stops after 5 evaluations without progress, with no step floor.
- The README FAQ, the parameter guide and the comparison mention early stopping for the automatic mode of `go.py`, and for fine-tuning with an automatic step count.
- The comparison table says **4 or 8-bit training**. WishAI trains in full precision; Int4 and Int8 are export formats.
- Contributing lists `src/core/`, `src/languages/`, `wishai`, `wish` and the website. Contribution ideas match Windows, and ask to keep the French and English guides in sync.
- Translation files are in `src/languages/`. Older notes still mention `src/langues/`, `Lancer WishAI.bat`, `exemples/`, `telecharger.py`, that `wishai` stays in French, and that every source has a license. Today the launcher is `Start WishAI.bat`, the examples folder is `examples/`, downloads live in `src/downloader.py`, `wishai` follows the app language, and 80 of the 109 selected sources have a known license.
- `wish export` can take several formats in one command. `wish` passes every remaining argument. The command runs `scripts/export.py`, which uses `src/exporter.py`.
- A stuck training now tells you to check the log, not a terminal.

---

## [1.6.2] - 2026-12-26

### ⭐ Highlights

- **Security fixes**: update as soon as you can. The local pages no longer let a crafted address read files they should not.
- **Your AIs are better protected**: an export, a token reset or a fine-tune can no longer overwrite a tokenizer or an existing AI.
- **Dataset names match what is downloaded**, and sources without a clear license are no longer downloaded.

### 🔒 Security

- The local servers refuse ambiguous file addresses and cross-site requests, and on Windows only answer the account that started them.
- PyTorch 2.10 or newer is now required: older versions have known security flaws. `datasets` 5.0.1 or newer is too. WishAI updates them at the next launch.
- Loading an older, unsafe model file must now name that exact file in `WISHAI_UNSAFE_LOAD`.
- Uninstalling removes the saved Hugging Face token.
- `SECURITY.md` explains how to check where a downloaded installer comes from.

### 🤖 Models and training

- One training at a time, whether it starts from the application or the command line.
- Fine-tuning refuses a name already used, and `wish token` keeps the tokenizers stored with your AIs.
- `wish quick` accepts any `.txt` in `data/` and never replaces an existing AI.
- A protective stop for graphics memory waits for enough free memory before resuming.
- Resume keeps the original texts and settings, and renaming only the letter case works.
- Deleting a model from the model menu goes to the Recycle Bin, and `wish.bat` passes all its arguments.
- Installing from the source code accepts “oui” or “yes”, and stops cleanly if you cancel.
- Several smaller fixes: status, memory display, downloads, and the dashboard when the error is not a number.

### 🖥️ Application and website

- The temperature messages now describe what really happens: a protective stop around 90 °C.
- The error chart can be read with the keyboard, and two gray texts are easier to read.
- Website: English and French examples, better mobile and keyboard navigation, list titles shown on phones, sitemap and link previews, and the animation rests after 20 seconds without activity.

### 📄 Documentation

- Installation in a virtual environment, automatic stopping, fine-tuning restarts and the command line have been corrected.

---

## [1.6.1] - 2026-12-26

### ⭐ Highlights

- **Downloads are complete**: "Download all" takes the whole dataset, and an interrupted download no longer saves an incomplete file.
- **A website** in French and English.
- **The program's file and folder names are in English**. Your AIs, texts and examples are kept.

### 📚 Text library

- **"Download all" really takes everything**: the size shown is only an estimate, and the download could stop before the end of the dataset.
- **All or nothing**: an interrupted download is reported, and no longer saves an incomplete file. Your previous file is kept.
- A spinner shows that a download is running, and a failure that happened while you were on another page is shown when you come back.

### 🔒 Security

- **Reporting a vulnerability in private works**: the "Report a vulnerability" button announced in `SECURITY.md` was not enabled on GitHub.

### 📄 Documentation and license

- **Commands corrected**: once WishAI is installed, `.\wishai` opened the app. The documentation now gives `.\wishai.bat`, with the installation folder.
- **Third-party licenses**: the installer now contains `THIRD-PARTY-LICENSES.txt`, with the license of every library in `wishai.exe`.
- **Trailer music**: it was made with OpenArt and is for non-commercial use only. `NOTICE` states that it is not under the Apache License 2.0.
- **PC protections**: the French README no longer promises that a PC "cannot die". They reduce the risks, without removing them.
- **Website** in French and English (`site/`): presentation, documentation, command-line guide and legal pages.

### 🧰 `wishai` command line

- **In English or French**: it follows the language chosen in the app, training and downloads included. `WISHAI_LANG=en` or `fr` forces one. The help titles are now in French too.

### ♻️ Changed

- **The program's file and folder names in English**: for example `exemples/` is now `examples/`, and `Lancer WishAI.bat` is now `Start WishAI.bat`. When updating from 1.6.0, your own examples are moved to `examples/`, without overwriting anything.

---

## [1.6.0] - 2026-12-24

🎬 **[WishAI trailer](../assets/video/English/trailer_wishai.mp4)** (1 min, 1080p, with music)

### ⭐ Highlights

- **WishAI is now a real Windows app**, with an installer in English and French that takes care of everything, Python included.
- **Create, train and fine-tune your AIs without commands**, with pause, resume and a report at the end.
- **The app speaks English and French**, chosen in the installer and on the home screen.
- **Everything has been redesigned**: home, dashboard, chat, library and word map.
- **A much larger text library**, with the license of every source.
- **Less repetitive answers**, about 3x faster on CPU.
- **Safer and more open**: protected local servers and the Apache 2.0 license.
- **Export your AIs** to GGUF or ONNX (Int4, Int8, FP16, FP32), add your own texts, and pick any model size your PC can handle.

### 🖥️ App and startup

- **`WishAI-Setup` installer**: English or French, no administrator rights, Python and PyTorch included and matched to your graphics card. Run again, it checks the files and repairs missing or damaged ones, without touching your AIs or texts. At the end, you can open WishAI right away. Uninstalling asks before deleting your AIs and texts.
- **New desktop app** (`app/`, Tauri 2, Windows): WishAI opens in its own window, no browser needed. Build with `cargo build --release` in `app/`; keep the executable inside the WishAI folder. It uses the Python installed with WishAI, otherwise the one on your PC.
- **Without the installer**: `Lancer WishAI.bat` installs what is missing, then opens WishAI (Python required).
- **Training goes on when you close the app**: the window and the chat are removed from memory, only an icon near the clock stays. Click it, or open WishAI again, to come back to the same training. A notification tells you when the AI is ready.
- **English and French**: every page, the icon menu, the notifications and the error messages. The first launch follows the language of Windows, then **FR / EN** at the top of the home screen changes it. The translations (`src/langues/en.json`) are included and work offline. The `wishai` command stays in French.
- **Icon menu**: live progress, pause, stop, keep the PC awake, then report and chat once the AI is ready. "Stop and quit" saves the AI first.
- **Light server**: about 35 MB of RAM instead of 480, because it no longer loads PyTorch.
- When WishAI is not running, the pages say so and reconnect on their own, instead of showing "Failed to fetch".
- **The server restarts by itself** if it crashes, instead of leaving "localhost refused to connect". Its errors are kept in `system/serveur.log`, and it stops with the app.
- Closing the window during an export or a download lets it finish, with a notification at the end.
- GPU readings use `nvidia-ml-py` instead of the deprecated `pynvml` package.

### 🏠 Home and look

- **All your AIs on the home screen**, each in a colored square: chat, fine-tune, rename (the folder and files follow) and delete (to the Recycle Bin). A welcome screen appears when there is none yet.
- **One color per AI**, picked from eleven when you create or fine-tune it, and kept when you rename it. The background, the logo, the buttons and their glow follow it, and so do the training and fine-tuning screens.
- **Dashboard rebuilt**: one main status, the metrics, an LED progress bar, and a report that explains the state of the model and what to do in plain questions and answers.
- **One color rule**: green = all good, yellow = watch, orange = act soon, red = stop, blue = information.
- **Animated AI states**: an atom while the model thinks, a network while it loads, and a thermometer when the GPU reaches 80 °C. Animations are gentler when the system asks for reduced motion.
- New application icon and new font, Geist (SIL OFL), bundled and usable offline. The "WishAI" titles lead back home, and AIs without fine-tuning are labelled "Writer".
- **Duplicate an AI** under another name.
- **Settings**: PC protection level and Hugging Face token, with the steps to follow.

### 🧠 Create and train

- **Create an AI from the home screen**, with the name, size (four choices) and texts you want (any file in `data/`). The training time is estimated for your PC and replaces the fixed 30 minutes.
- **Simple and advanced modes**: advanced lets you set layers, width, heads, context, batch, dropout, learning rate and number of reads.
- **Verdict before you start** (🟢 🟡 🔴): tells whether it fits your graphics card, in the app, the command line, `go.py` and fine-tuning.
- **Pause and resume**: pause from the app or the icon (the pause does not count in the training time), and resume an interrupted training or fine-tuning from the home screen or with `wishai resume`.
- **At the end, keep the best moment, the end, or both**; the state you do not pick is deleted, and the `best_model.pt` copy goes away once the AI is saved (about 80 MB less per AI).
- **A real report**: progress curve, best and worst moment, biggest leap, first and last texts. Open it for any AI from its card, with "Discuter avec lui" and "L'affiner (SFT)" right there.
- **Faster attention** (PyTorch SDPA): on a 10 M model (RTX 3050 Ti), about 13% more training steps per second and 14% less GPU memory.
- Each model now keeps its own tokenizer.
- **Any size**: in advanced mode the numbers are free; the check refuses what the PC cannot run.
- **Export** from the app or with `wish export`: GGUF and ONNX, in Int4, Int8, FP16 or FP32. llama.cpp and Ollama split the prompt a little differently, so answers may be worse. [Export guide](EXPORT.md).
- **Cut-off training** (power cut, crash): when you come back, WishAI says so and offers to resume.

### 🎯 Fine-tuning (SFT)

- **Teach an AI to answer**: question/answer files teach it to answer; plain text files fine-tune on the text only. It all happens in the `ui/affiner/` page, or with `./wish sft` (`src/sft_train.py`, `src/sft_pipeline.py`).
- **A complete page**: starting AI, examples (existing file, import or built-in editor), name, steps, stop and result.
- **Followed on the dashboard**, with its own figures and trial answers. Fine-tuning stops on its own, and the command line sends a notification.
- **Detailed prompt by category** to have an AI write your examples.
- **Two example files in English**: `english_basics.json` (250 simple questions and answers) and `histoires.json` (5,250 story requests with their answers).
- **Automatic settings**: batch up to 16 depending on the graphics card, learning rate 1e-4 with cosine decay, number of steps chosen from the number of examples, shuffled and complete validation, best model restored at the end.
- Technical format: special tokens (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`), prompt-masked loss, gradient clipping. The web and terminal chats recognize these models and stop on `<|end|>`.

### 📚 Text library

- **Library redesigned**: publisher logos, live download state on each card, and a "My texts" tab to see and delete your files. Tap a card to flip it and read what your AI learns from it.
- **More sources**: it also lists those found by `outils/chercher_sources.py` (declared licenses, unverified). Filter by publisher, or use the "All" button to see the whole library.
- **Licenses**: only sources with a known license can be downloaded; non-commercial ones are offered for personal use only. Credits are written to `data/CREDITS.md`.
- **Download everything**: each card shows the maximum size and word count, with a "download all" button.
- **Papers with Code removed** (the service was shut down); the `/api/pwc` route is gone.
- **Your own texts**: add `.txt` files or write information, then add them to an AI's training.
- The catalog shows the maximum size of each source.
- After a network drop, a download resumes without duplicating text.

### 💬 Chat

- **Interface redesigned** (dark theme only): new message box, model menu, search window, collapsible sidebar and SVG icons. The chat takes the color of the loaded AI and links to Home, Data and Fine-tune.
- **Fewer repetitions**: top-p (0.9) and a light repetition penalty (1.1).
- **KV cache**: about 3x faster on CPU, no measurable gain on GPU for current model sizes.
- Deleted text dissolves into a mist of particles; a regenerated answer fades out.
- Removed: the "Effets" button, and the "light theme" setting, which did nothing.
- `/api/status` now also returns the GPU temperature (`temp`).
- **Chat effects are not a setting**: text dissolves everywhere, at 50% speed and 100% intensity.
- **Chat loading is visible**: the **Chat** buttons show a spinner while it opens.

### ✨ Word map

- **Rebuilt as a full-screen page** (`ui/mots/`): every whole word your AI knows is a point of light, close to the words the AI finds similar.
- Zoom, drag, search, groups in six colors, filters by family and by how common a word is, links between words, and a card for each word.
- Opens from each AI, works for fine-tuned models and needs no Internet. It replaces the old point cloud; training no longer writes `embeddings.json`.

### 🧰 `wishai` command line

- **One command for everything**: `wishai` alone shows the essentials, then `list | check | train | resume | sft | chat | status | stop | rename | delete | bench | data | download | help`.
- `wishai data` lists and searches sources, `download` fetches them, and `train --size/--data` picks the size and texts.
- `--json` and fixed exit codes for scripts and AI agents. Errors and status are clearer.

### 🔒 Security

- **Local servers hardened** (`src/core/web_security.py`): they stay on localhost and refuse any request whose `Host` or `Origin` is not local (CSRF / DNS rebinding). A page served by another server on the same computer cannot drive WishAI either (`Origin` must use the same port as `Host`).
- **Limited access**: no more `Access-Control-Allow-Origin: *`, a static whitelist of files (never `system/`, tokens, sources or checkpoints), request bodies limited to 1 MB, and `nosniff` / `X-Frame-Options` / `Referrer-Policy` headers. `./wish visual` goes through `dashboard.py` instead of `python -m http.server`.
- **Checked inputs**: model names, paths and dataset ids are validated (path traversal in `/api/load` and argument injection in the downloader fixed).
- **Safe checkpoint loading**: every `.pt` is loaded with `weights_only=True` through `src/core/safe_load.py`, so a malicious checkpoint can no longer execute code. Old checkpoints that need the unsafe mode can opt in with `WISHAI_UNSAFE_LOAD=1`.
- **XSS fixed** in the library, the dashboard event log and parameters, and the visualizer tooltip (external text escaped, links validated, `rel="noopener noreferrer"`).
- **Stricter pages**: a Content-Security-Policy blocks any script written inside a page and limits connections to this server, Hugging Face and GitHub. Every command sent to the servers must be JSON.
- **Dependencies**: `datasets` 5.0.1 or later (older versions could read files outside the dataset). The installer uses fixed versions.
- **`SECURITY.md`**: how to report a vulnerability privately.
- Optional Julia install and virtual-env creation now require explicit confirmation (non-interactive runs answer "no").

### 🐛 Fixed

**Training**

- **Automatic resume after a critical stop never worked**: `go.py` read `control.json` once, before the monitor could write `reprendre`. Training now exits with code 3, the launcher waits (`src/core/reprise.py`), then relaunches with `--resume` (max 8 restarts). Same logic in `quick.py`, which restarts from scratch.
- **Protection levels were ignored**: the level is now chosen from total RAM, or forced with `WISHAI_PROTECTION` / `system/protection.json`. VRAM overflow now triggers a real critical stop, and protection is re-checked every ≥ 5 s.
- **More reliable steps**: single shared training step (gradient accumulation, `clip_grad_norm_`, NaN/inf guard, divergence exit after 20 invalid steps); stable train/validation split when data is appended; chunked BPE encoding with a warning for unknown characters.
- **More reliable saves**: atomic checkpoint writes; corrupt checkpoints renamed `.corrompu` instead of crashing; best model saved in every mode and restored at the end if better. Timed runs plan 90% of the requested duration, with a hard deadline.
- **Live tracking**: progress, speed and pauses only moved at each test. A safety stop is shown as a pause with what to do, and the remaining time no longer starts at "1s".
- The dashboard stayed at 0% for fine-tuned models; a memory pause was shown as a frozen training.
- "Stop" lost the AI being created and left up to 250 MB of hidden files. It now saves the AI first; if there is nothing to save yet, the leftovers go to the Recycle Bin.
- A stop asked while a fine-tuning was still loading was ignored; after closing during a start, the next launch showed "Preparing data" although nothing was running.
- `go.py` / `quick.py` now stop the dashboard and monitor they started (no orphan processes).

**Chat**

- When several AIs are requested in a row, the last one is now the one loaded.
- With two dashboards open, the chat's links lead back to the one that opened it.
- The chat could stay stuck on "Préparation…" or open half loaded ("No model loaded"). Its errors now say what happened and what to do.
- Server crash when the client disconnects mid-stream; whitespace mismatch between chat and training tokenization.

**Library and installation**

- Most sources can finally be downloaded (they were rejected), including those in languages other than French and English.
- A second source no longer crashes the merge, the page shows the real result, and your `data/data.txt` is no longer overwritten.
- The library always showed "Python server not running", even when the server was running; its links with the dashboard were broken.
- `require.py`: ONNX export dependency (`onnxscript`) added; PyTorch CUDA build picked automatically (with CPU fallback, `WISHAI_TORCH_INDEX` override); no more `torchvision` / `torchaudio` download.
- Wrong `session.json` path; missing `import sys` in `scripts/Config/utils.py`.
- Fine-tuning no longer crashes when the page reads its log while it is being written (Windows).
- An AI accepted by the check no longer stops in a loop for lack of graphics memory, and a text that is too short gives a clear message.
- The chat keeps the same address from one launch to the next, so it keeps its history.
- The dashboard says when WishAI stops answering, instead of staying on "running".
- A pause for memory no longer makes training look stopped.

### 📦 License, repository and tools

- **New license: Apache License 2.0**, which replaces the previous WishAI license. WishAI can now be used, modified, shared, and sold under the terms of `LICENSE`. A `NOTICE` file was added.
- **Repository moved** to `github.com/DevLiamDb/WishAi` (clone URL updated in both READMEs).
- **Files reorganised**: all pages in `ui/` (the home page is `ui/index.html`), the Python engine in `src/` (fine-tuning included), example datasets in `exemples/`, documentation in `docs/` (French in `docs/fr/`). The old addresses `/index.html` and `/dashboard.html` redirect there.
- **Improved ONNX/GGUF export** (`scripts/export.py`): architecture read directly from `modele.pt` (fallback to `log_active.json`), BPE tokenizer metadata (`tokenizer.ggml.*`) in `.gguf` files, model names validated.
- **Tests**: 184 tests in `tests/`, on CPU and without download (`python -m unittest discover -s tests`), run by GitHub Actions on every push and pull request.
- **Automatic releases**: a `v*` tag runs the tests, builds and tries the installer, then prepares a draft release with its SHA256 and proof of origin.
- **READMEs redone**, in English and French: new banner, trailer preview, screenshots of the current app and up-to-date figures.
- **Command-line guide**: [`docs/CLI.md`](CLI.md), with every command, option and exit code.

---

## [1.5.3] - 2026-08-11

Internal refactor, security hardening, and dataset library fixes.

### 📚 Dataset library

- **Fixed raw Hugging Face downloads**: `--is_raw_hf` was never a recognized argument in `telecharger.py`, silently breaking 99 of the 135 curated sources (73% of the library) regardless of whether the underlying Hugging Face dataset was valid. `telecharger.py` now auto-detects the HF config, split, and text field from the `raw_id`, so these sources work again.
- **Removed 26 non-working sources**: 18 dead Hugging Face identifiers (confirmed via search — renamed, removed, or never valid) and 8 gated datasets (require an HF account + license acceptance) removed from `datasets.json`, `library.html`, and `DATASETS.md` (EN+FR). Library goes from 135 to 109 sources — all verified as existing and accessible without extra manual steps.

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

## [1.5.2] - 2026-06-25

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

## [1.5.1] - 2026-06-25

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

## [1.5.0] - 2026-06-24

### ✨ Added

- **Download bot — real sizes & custom sources**
  - **Real Hugging Face dataset sizes** — `obtenir_taille_hf()` queries the Hugging Face API for actual dataset sizes.
  - **Size display in source menu** — each source now shows its max and typical size.
  - **Custom sources** (`src/custom_sources.json`) — add your own Hugging Face datasets without touching the Python code.
  - **Language filter on Hugging Face datasets** — new `langue_cible` field on sources that mix multiple languages.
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

## [1.4.0] - 2026-06-24

### ✨ Added

- **Auto-bot & data download**
  - **Auto-bot** (`[a]` in the library) — intelligent download system detecting free disk space (Preset or Custom mode).
  - **Hugging Face retry** — up to 4 attempts with exponential backoff on connection reset.
- **Logging & auto-repair**
  - **`src/bot_logger.py`** — logging system for the bot.
  - **Auto-repair** — automatically uninstalls and reinstalls missing or corrupted dependencies via pip.
  - **`tests/test_sources.py`** — sends a request to every Hugging Face source and reports speed/status.
- **New commands**
  - `./wish token`, `./wish repair`, `./wish logs`, `./wish chat --terminal`

### ♻️ Changed

- **Tokenizer**: **Dynamic sample size** — BPE training now uses 15% of the data file (min 5 MB, max 50 MB) instead of a fixed 5 MB.

### 🐛 Fixed

- **Library menu**: empty input or invalid choice no longer exits; loops until a valid selection is made.

---

## [1.3.3] - 2026-06-24

### ✨ Added

- **Launcher system (`wish.bat`)** — single entry point for all commands (`go`, `chat`, `quick`, `config`, `serve`, `visual`).
- **Uninstall dependencies**: new option `[16]` in `config.py`.

---

## [1.3.2] - 2026-06-24

### ♻️ Changed

- **Project structure**
  - Root cleanup (only 8 files remain).
  - Launcher scripts moved to `scripts/`.
  - Documentation moved to `docs/`.
  - Interface HTML moved to `web/`.
  - System files (`session.json`, etc.) moved to `system/`.

---

## [1.3.1] - 2026-06-23

### ♻️ Changed

- **Embedding visualizer improvements**
  - Flat colors (removed all neon/glow effects).
  - Hover-only labels.
  - Smart filter system (Words, Numbers, Specials, End-of-word).
  - End-of-word tokens (`</w>`) rendered at 75% of base radius.

---

## [1.3.0] - 2026-06-23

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

## [1.2.0] - 2026-06-21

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

## [1.1.0] - 2026-06-21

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

## [1.0.0] - 2026-06-21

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
