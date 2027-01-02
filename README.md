<div align="right">

🇬🇧 English | [🇫🇷 Français](docs/fr/README.md)

</div>

<div align="center">

<img src="assets/banner.png" alt="WishAI" width="100%" />

<h3>Train, fine-tune and chat with your own AI. On your PC.</h3>

[![Version](https://img.shields.io/badge/Version-1.7.1-368AFD)](docs/CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-31210/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.10%2B-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/get-started/locally/)
![GPU](https://img.shields.io/badge/GPU-CUDA%20%7C%20ROCm%20%7C%20XPU%20%7C%20MPS%20%7C%20CPU-76b900)
![OS](https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20(beta)%20%7C%20macOS%20(beta)-0078D4)
[![Tests](https://img.shields.io/badge/Tests-279_passing-brightgreen)](tests/)
[![License](https://img.shields.io/badge/License-Apache%202.0-8b5cf6)](LICENSE)

**nanochat is great. But its main recipe needs 8 big GPUs, you train from the terminal, and you adjust the memory by hand.**

**WishAI runs on your PC, with a live dashboard and automatic protection.**

<p>
  <a href="#start">Start</a> •
  <a href="#compatibility">Compatibility</a> •
  <a href="#create">Create</a> •
  <a href="#dashboard">Dashboard</a> •
  <a href="#sft">Fine-tune & chat</a> •
  <a href="#map">Word map</a> •
  <a href="#library">Library</a> •
  <a href="#cli">Command line</a> •
  <a href="docs/ARCHITECTURE.md">Architecture</a> •
  <a href="#faq">FAQ</a>
</p>

<a href="assets/video/English/trailer_wishai.mp4"><img src="assets/video/English/trailer_preview.webp" alt="Preview of the WishAI trailer" width="100%" /></a>

**[▶ Watch the WishAI trailer](assets/video/English/trailer_wishai.mp4)** (1 min, 1080p, with music)

*Built by Liam — with the help of AI.*

</div>

---

> **WishAI** is a local app to **create** a small language model from scratch, **watch it learn**, **teach it to answer**, **chat with it** and **export it** (ONNX / GGUF). Your models, texts and conversations stay on your machine.

<div align="center">
<table>
<tr>
<td align="center" width="16.6%"><b>🖥️ Desktop app</b><br><sub>One double-click<br>on Windows</sub></td>
<td align="center" width="16.6%"><b>📊 Live dashboard</b><br><sub>Progress, health<br>and a clear report</sub></td>
<td align="center" width="16.6%"><b>🛡️ Auto protection</b><br><sub>RAM, VRAM, heat<br>and auto-resume</sub></td>
<td align="center" width="16.6%"><b>📚 Text library</b><br><sub>6,300 sources<br>80 selected with a known license</sub></td>
<td align="center" width="16.6%"><b>🎓 Fine-tuning</b><br><sub>Turn a model into<br>an assistant (SFT)</sub></td>
<td align="center" width="16.6%"><b>🧰 Command line</b><br><sub>Scriptable<br>with <code>wishai</code></sub></td>
</tr>
</table>
</div>

> **Two commands, two uses:** `wishai` does one action and never asks questions; `wish` opens menus and pages and guides you. The app needs neither.

<a id="start"></a>
## 🚀 Start in 3 steps (Windows)

1. Download **`WishAI-Setup`** from the [latest release](https://github.com/DevLiamDb/WishAi/releases/latest).
2. Open it and choose **English** or **French**. It installs everything, Python included, without administrator rights.
3. Open **WishAI** from the Start menu.

The installer downloads its components: plan for about 2.5 GB with an NVIDIA card. It is not signed yet, so Windows may show "Windows protected your PC". Before going on, check the file: its SHA-256 fingerprint must match the one in `WishAI-Setup-<version>.exe.sha256`, published with the release.

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

If it matches: **More info**, then **Run anyway**. If not, delete the file.

Then press **New AI** to create your first model. The interface is in English or French: the installer asks you. To change it later, run the installer again, or type `.\wishai.bat lang en` (or `fr`) in the WishAI folder.

<div align="center">
<img src="assets/images/English/screenshot_home.webp" srcset="assets/images/English/screenshot_home-800.webp 800w, assets/images/English/screenshot_home.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="WishAI home screen: every AI in a coloured square" />
<br>
<sub><i>Home: all your AIs in one place. The names shown are examples.</i></sub>
</div>

<details>
<summary><b>Windows, without the installer</b></summary>
<br>

1. Install [Python 3.12](https://www.python.org/downloads/release/python-31210/) and tick **Add python.exe to PATH**.
2. Download WishAI: green **Code** button, then **Download ZIP**, and unzip it.
3. Double-click **`Start WishAI.bat`**. The first launch installs what is missing.

</details>

<details>
<summary><b>Windows, from a terminal</b></summary>
<br>

You need **Python 3.11 or 3.12**, **pip** and **git**. WishAI is mostly used on Windows. Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly.

```bat
git clone https://github.com/DevLiamDb/WishAi
cd WishAi
python -m venv .venv
.venv\Scripts\activate
python go.py
```

`go.py` installs the dependencies, prepares the tokenizer, opens the dashboard and starts training. It asks you a few questions first, in French or English. To skip them all and train a ~21M model on TinyStories, use `python scripts/quick.py`.

**GPU:** with an NVIDIA card, `src/require.py` picks the right PyTorch build (override it with `WISHAI_TORCH_INDEX=cu126`). Without a GPU, WishAI runs on the CPU, slowly: choose the smallest size.

</details>

---

<a id="compatibility"></a>
## 💻 Compatibility

| System | Status | How it was checked |
|--------|--------|--------------------|
| **Windows 10 / 11**, 64-bit | Supported | Used on a real Windows 11 PC. Unit tests on Windows at every push |
| **Linux** x86_64 | Beta | Automated tests: 8 distributions, and a full run on Ubuntu 22.04 |
| **Linux** arm64, Raspberry Pi | Beta | Tried on a real Raspberry Pi 4, and automated tests on arm64. Pi 5 not tried |
| **macOS** Apple Silicon | Beta | Automated tests on a virtual machine only, not yet on a physical Mac |
| Intel Mac, Alpine and other musl systems, 32-bit | Not supported | |

**Linux distributions tested automatically:** Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Rocky Linux 9, Arch Linux and openSUSE Tumbleweed. Each one starts empty, installs WishAI, trains a tiny model for a few steps and gets an answer. This runs on the processor, from the command line: it does not check a graphics card or the desktop window.

| Graphics card | Status |
|---------------|--------|
| **NVIDIA** (CUDA) | Measured on an RTX 3050 Ti 4 GB (Windows, and Linux through WSL2) |
| **AMD** (ROCm, Linux only) | In the code, not tested. In 1.7.0, `install.sh` installs the processor version; fixed in 1.7.1 |
| **Intel Arc / Core Ultra** (XPU) | In the code (`--backend xpu`), not tested |
| **Apple Silicon** (MPS) | In the code, not tested on a physical Mac |
| No graphics card (CPU) | Tested, but slow |

### Linux and macOS (beta)

Linux and macOS are not finished yet, and some things may not work perfectly. The archives come with version 1.7 and later, in the [releases](https://github.com/DevLiamDb/WishAi/releases). The command line comes first; the desktop window is optional and has not been tried.

```bash
sha256sum -c WishAI-*.tar.gz.sha256        # on macOS: shasum -a 256 -c WishAI-*.tar.gz.sha256
tar -xzf WishAI-*.tar.gz
cd WishAI-*/
./installer/install.sh
wishai doctor
```

No administrator rights are needed: `install.sh` brings its own Python 3.12. It needs `curl` and `tar`. For a Raspberry Pi, see the **[dedicated guide](docs/RASPBERRY_PI.md)**.

**Update:** extract the new archive over your WishAI folder, so your models and texts stay (replace `~/WishAI` with your folder):

```bash
tar -xzf WishAI-*.tar.gz --strip-components=1 --exclude='*/src/custom_sources.json' -C ~/WishAI
~/WishAI/installer/install.sh --update
```

---

<a id="create"></a>
## 🧠 Create your AI

<table>
<tr>
<td width="46%" valign="top">

Press **New AI**, then choose:

- **a size**, from 2 to 43 million parameters
- **the texts** it will read
- **a color and a name**

WishAI estimates the training time on **your** PC, and tells you before you start whether it fits your graphics card: 🟢 fine, 🟡 tight, 🔴 impossible.

The **Advanced** mode opens every setting: layers, width, heads, context, batch, dropout, learning rate and number of reads.

You can **pause**, close the window and come back: training continues behind an icon near the clock. An interrupted training can be resumed.

From the home screen you can also **rename**, **duplicate**, **delete** (to the Recycle Bin) or **export** each AI.

</td>
<td width="54%" valign="middle" align="center">
<img src="assets/images/English/screenshot_create.webp" srcset="assets/images/English/screenshot_create-800.webp 800w, assets/images/English/screenshot_create.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="902" alt="Creating a new AI: size, texts, estimated time, color and name" />
</td>
</tr>
</table>

---

<a id="dashboard"></a>
## 📊 Watch it learn

<div align="center">
<img src="assets/images/English/screenshot_dashboard.webp" srcset="assets/images/English/screenshot_dashboard-800.webp 800w, assets/images/English/screenshot_dashboard.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="1031" alt="WishAI dashboard during training" />
<br>
<sub><i>Example of a training run, on a laptop with an RTX 3050 Ti</i></sub>
</div>

- **One clear status**: is everything fine, and how long is left?
- **What it writes right now**: a sample at each test, more readable as it learns.
- **A report in plain words**: is it learning well, is it memorizing, what should you do?
- **The details if you want them**: loss curves, model comparison, speed, memory, temperature and event log.
- **Automatic protection**: if the PC runs short of memory or gets too hot, WishAI slows down, pauses, or saves and resumes later.

At the end, you choose which state to keep: the best moment, the final one, or both.

---

<a id="sft"></a>
## 🎓 Fine-tune, then chat

A new model only continues texts. **Fine-tuning (SFT)** shows it questions and answers, so that it learns to reply.

<table>
<tr>
<td width="50%" valign="top" align="center">
<img src="assets/images/English/screenshot_finetune.webp" srcset="assets/images/English/screenshot_finetune-800.webp 800w, assets/images/English/screenshot_finetune.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="904" alt="Fine-tuning page: starting AI, examples and summary" />
<sub><b>Fine-tune</b>: pick an AI, pick examples, start. The original AI is not modified.</sub>
</td>
<td width="50%" valign="top" align="center">
<img src="assets/images/English/screenshot_chat.webp" srcset="assets/images/English/screenshot_chat-800.webp 800w, assets/images/English/screenshot_chat.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Local chat with a fine-tuned model" />
<sub><b>Chat</b>: real answers from a 21M model fine-tuned on 250 examples.</sub>
</td>
</tr>
</table>

- **Your examples**: use the files in [`examples/`](examples/), import a `.json` or `.txt`, or write them in the page.
- **Automatic settings**: number of steps and batch adapt to your examples and graphics card.
- **Chat**: answers appear as they are written, history stays in your browser, and you can copy, regenerate or switch model.

These are small models: they are great for learning how an AI works, not for replacing ChatGPT.

---

<a id="map"></a>
## ✨ See the words it knows

<div align="center">
<img src="assets/images/English/screenshot_wordmap.webp" srcset="assets/images/English/screenshot_wordmap-800.webp 800w, assets/images/English/screenshot_wordmap.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="900" alt="Word map: each point of light is a word, coloured by group" />
</div>

Each light is a word. The closer two words are, the more similar the AI finds them. Zoom, search and filter, or click a word to see its neighbors. No Internet needed.

---

<a id="library"></a>
## 📚 Choose what it reads

<table>
<tr>
<td width="54%" valign="middle" align="center">
<img src="assets/images/English/screenshot_library.webp" srcset="assets/images/English/screenshot_library-800.webp 800w, assets/images/English/screenshot_library.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Text library with source cards and filters" />
</td>
<td width="46%" valign="top">

- **A catalog of 6,300 sources**, including **[109 selected ones](docs/DATASETS.md)** (80 with a known license)
- **Hugging Face and GitHub search**
- **Filters** by field, language, publisher and use (personal or commercial)
- **Licenses shown**: a source without a known license cannot be downloaded, and credits are written for you in `data/CREDITS.md`
- **Your own texts**: add `.txt` files or write them in the app, or put UTF-8 files in `data/en/` or `data/fr/`

Licenses are the ones declared by the authors. Check them before you publish or sell a model.

</td>
</tr>
</table>

---

<a id="machines"></a>
## 🍓 Your other machines

A **Raspberry Pi** (64-bit), a Linux box or a **Mac** can train for you. Install WishAI there from your PC:

```powershell
.\wishai.bat install user@192.168.1.20 --follow
```

- **Train and fine-tune** there from the app, follow it live, and the finished model comes back to your PC by itself.
- **My devices**: this PC and your machines, the largest model each can train, their texts, adding or forgetting one.
- `--follow` gives your PC an SSH key that can only drive WishAI.
- The texts you train on are sent to that machine.

Guide: **[Raspberry Pi and other machines](docs/RASPBERRY_PI.md)** (beta).

Each AI also keeps a card, `model/<name>/wishai.json` (date, data, credits), and an **Open folder** button. WishAI never deletes a model folder it did not create.

---

<a id="cli"></a>
## 🧰 From the command line

<div align="center">
<img src="assets/images/English/cli.webp" srcset="assets/images/English/cli-800.webp 800w, assets/images/English/cli.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="511" alt="Windows Terminal running wishai commands" />
<br>
<sub><i>Real commands on a real model. The command line answers in English or French, following the app.</i></sub>
</div>

<br>

```powershell
.\wishai.bat                                              # overview: PC, models, texts
.\wishai.bat train my-ai --size MINI                      # create and train
.\wishai.bat sft my-ai --data english_basics.json         # teach it to answer
.\wishai.bat chat my-ai-sft "What is a flower?"           # ask it something
.\wishai.bat status                                       # where is the training?
```

`wishai` never asks a question and speaks JSON with `--json`, so scripts and AI agents can use it too. Open the terminal in the WishAI folder (by default `$env:LOCALAPPDATA\Programs\WishAI`), then type `.\wishai.bat` in PowerShell, `wishai.bat` in cmd or `./wishai.bat` in Git Bash. Keep the `.bat`: without it, Windows opens the app (`wishai.exe`).

👉 **[Full command-line guide](docs/CLI.md)**: every command, option, exit code and the interactive `wish` shortcuts.

---

## 📦 Export (ONNX & GGUF)

```bash
.\wish export <model_name> gguf-q4_0 onnx-int8
.\wishai.bat export <model_name> --format gguf-q4_0 --ollama   # one format, with an Ollama Modelfile
```

Or in the app: open an AI and click **Export**. Formats: GGUF and ONNX, each in Int4, Int8, FP16 or FP32. 👉 **[Export guide](docs/EXPORT.md)**: sizes, files created, limits.

---

<a id="sizes"></a>
## 📏 Sizes and loss

### Sizes

| Size | Name in the app | Parameters | Suggested graphics card |
|------|-----------------|------------|-------------------------|
| **NANO** | Very small | ~2M | None, or less than 4 GB |
| **SMALL** | Small | ~7M | 4–6 GB |
| **MINI** | Normal *(default)* | ~21M | 4–8 GB |
| **MEDIUM** | Large | ~43M | 6–8 GB |
| **LARGE** | `.\wish go` only | ~119M | 12 GB or more |

Counted with a 4,000-token vocabulary. **MINI** is the default in the app and in `wishai`. `wish go` does not list it because it is reserved for `wish quick`, which trains it without any question; `wish go` offers NANO, SMALL, MEDIUM, LARGE and a custom size.

### Real benchmarks

Measured on a laptop with an **NVIDIA RTX 3050 Ti (4 GB VRAM)**, Windows 11, PyTorch 2.10 (`bfloat16`), 4,000-token vocabulary, default preset settings:

| Size | Parameters | Before (1.6.3) | After (1.7) | Gain | Chat generation | Peak VRAM (1.6.3 → 1.7) |
|------|------------|----------------|-------------|------|-----------------|-------------------------|
| **NANO** | 1.9M | 20.7 it/s | **38.7 it/s** | **+87%** | 297 tok/s | 134 → 129 MB |
| **SMALL** | 6.9M | 6.6 it/s | **14.0 it/s** | **+112%** | 248 tok/s | 286 → 273 MB |
| **MINI** *(default)* | 20.8M | 5.6 it/s | **7.7 it/s** | **+38%** | 159 tok/s | 688 → 656 MB |
| **MEDIUM** | 42.6M | 3.7 it/s | **4.7 it/s** | **+26%** | 122 tok/s | 1,230 → 1,178 MB |

> Run `.\wishai.bat bench` (or `python scripts/bench.py`) to measure your own PC. Set `WISHAI_ECO_VRAM=1` to enable low-VRAM mode (gradient checkpointing). These numbers depend on your hardware and may evolve in upcoming versions.

### Reading the validation loss

| Val Loss | Perplexity | What it means |
|----------|------------|---------------|
| `> 5.0` | `> 148` | Learning basic token frequencies |
| `3.0 – 5.0` | `20 – 148` | Picking up grammar & phrasing |
| `2.0 – 3.0` | `7 – 20` | Coherent sentences start emerging |
| `< 2.0` | `< 7` | Clear sentences on simple texts |

> Compare these values only between models trained with the same tokenizer and the same kind of texts. They cannot be compared with GPT-2 or other projects.
>
> If `val_loss` climbs while `train_loss` keeps dropping, that's **overfitting** — raise `dropout` or add more data. See the **[Full Parameter Guide](docs/PARAMETERS.md)**.

---

## 🧪 Tests

```bash
python -m unittest discover -s tests
```

**279 tests**, on the CPU, without downloads. They cover the tokenizer, the model, fine-tuning, the command line, local server security, hardware protection and resume. They also run on GitHub at every push and pull request ([`tests.yml`](.github/workflows/tests.yml)).

---

<details>
<summary><b>🛡️ Automatic protections — 4 levels, 3 phases</b></summary>
<br>

The protection level is selected **automatically from your total RAM** (≥ 30 GB → Minim, ≥ 15 GB → Standard, ≥ 7.5 GB → Protection, otherwise Max). Override with `WISHAI_PROTECTION` (`minim`, `standard`, `protection`, `max`) or `system/protection.json` (`{"niveau": "protection"}`). In the app, choose it in **Settings**, where you can also save your Hugging Face token.

| Level | Target machine | RAM alert | RAM pause | Critical RAM / °C |
|-------|----------------|-----------|-----------|-------------------|
| **Minim** | Powerful PC (≥ 30 GB) | 85% | 90% | 95% / 90°C |
| **Standard** *(default)* | 16–32 GB | 75% | 82% | 92% / 90°C |
| **Protection** | Laptop / 8–16 GB | 70% | 78% | 85% / 90°C |
| **Max** | Limited PC (< 8 GB) | 60% | 70% | 80% / 89°C |

| Phase | Trigger | Action |
|-------|---------|--------|
| **1 — Alert** | RAM ≥ alert | Console warning + automatic slowdown between steps |
| **2 — Pause** | RAM ≥ pause | Pauses in memory until `monitor.py` signals safe RAM |
| **3 — Critical** | RAM or temperature goes past the critical threshold | Checkpoint saved, clean stop (exit code 3). `monitor.py` watches RAM and temperature and writes `reprendre` once it is safe; `go.py` (or `quick.py`) waits, then restarts with `--resume` from the checkpoint (8 automatic restarts max). Fine-tuning does not restart by itself: resume it yourself |

**Other protections that stay on**

| Situation | What happens |
|-----------|----------------|
| VRAM > 85% | Clean stop + save |
| Ctrl+C | Clean stop + save |
| PC shuts down | Checkpoint at least every 5 minutes, to resume afterwards |

</details>

<details>
<summary><b>🔒 Security</b></summary>
<br>

- **Localhost-only hardened servers** (`dashboard`, `monitor`, `chat`): refuse non-local `Host`/`Origin` headers (blocks CSRF & DNS rebinding), only answer the user account that started them (Windows, Linux and macOS), enforce a strict static file whitelist (never serving tokens, source code or checkpoints; from `system/`, only `session.json`), cap request bodies at 1 MB, and send `nosniff` / `X-Frame-Options: DENY` / `Referrer-Policy: no-referrer`.
- **Safe checkpoint loading**: every `.pt` file is loaded with `weights_only=True` via `src/core/safe_load.py`. Never load untrusted `.pt` files; legacy personal checkpoints can opt in, one file at a time, with `WISHAI_UNSAFE_LOAD=<path of the file>`.
- **Local secrets**: Hugging Face tokens stay in `system/hf_token.txt` (gitignored and never served).

</details>

<a id="faq"></a>
<details>
<summary><b>❓ FAQ</b></summary>
<br>

**Training stopped on its own — is it broken?**

No. In the automatic mode of `python go.py`, early stopping triggers when `val_loss` stops improving for 5 consecutive evaluations. Fine-tuning without a step count uses the same patience, after the smaller of 200 steps and a quarter of the planned steps.

**How do I resume a stopped run?**

From the home screen, or with `.\wishai.bat resume <name>`.

**The generated text looks random at first.**

Normal when `val_loss > 4`. Let training run longer or use a slightly larger dataset/preset.

**Can I add my own text data?**

Yes. In the app, open the text library to add `.txt` files or write your own. You can also place UTF-8 `.txt` files inside `data/en/` or `data/fr/`. Then pick them when you create an AI. The tokenizer retrains itself when the texts change.

**How do I change the protection level?**

It is automatic, based on your RAM. To force one: `WISHAI_PROTECTION=max` (or `minim` / `standard` / `protection`), or create `system/protection.json` with `{"niveau": "max"}`. In the app: **Settings**.

**Do I need to retrain the tokenizer when I change my data?**

No. WishAI detects the change automatically (via a signature in `tokenizer.json`) and retrains it at the next training.

**I want to download a Hugging Face dataset that is not in the list.**

Open the library (**Data** in the app), choose **Hugging Face** and type a keyword.

**Can I sell or publish models I train with WishAI?**

WishAI claims no rights over your models. The datasets you train on keep their own licenses, so check them before you publish or sell a model.

</details>

---

## 📖 Documentation

- [Command line](docs/CLI.md)
- [Training settings explained](docs/PARAMETERS.md)
- [Fine-tuning (SFT)](docs/SFT.md)
- [Export to GGUF or ONNX](docs/EXPORT.md)
- [Raspberry Pi and other machines](docs/RASPBERRY_PI.md) (beta)
- [The 109 selected datasets](docs/DATASETS.md)
- [Changelog](docs/CHANGELOG.md)
- [Contributing](docs/CONTRIBUTING.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Comparison with alternatives](docs/COMPARISON.md)

## 📄 License

WishAI is released under the **Apache License 2.0**. You can use, modify, share, and sell it, including commercially. If you redistribute it, keep the license and copyright notices, include the [NOTICE](NOTICE) file, and state which files you changed.

See [LICENSE](LICENSE) for full terms.

---

<div align="center">

Built by Liam — with the help of AI.

</div>
