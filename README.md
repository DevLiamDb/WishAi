<div align="right">

🇬🇧 English | [🇫🇷 Français](docs/fr/README.md)

</div>

<div align="center">

<img src="assets/banner.png" alt="WishAI" width="100%" />

<h3>Train, fine-tune and chat with your own AI. On your PC.</h3>

[![Version](https://img.shields.io/badge/Version-1.6.0-368AFD)](docs/CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-31210/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/get-started/locally/)
![GPU](https://img.shields.io/badge/GPU-CUDA%20%7C%20CPU-76b900?logo=nvidia&logoColor=white)
![OS](https://img.shields.io/badge/OS-Windows-0078D4)
[![Tests](https://img.shields.io/badge/Tests-184_passing-brightgreen)](tests/)
[![License](https://img.shields.io/badge/License-Apache%202.0-8b5cf6)](LICENSE)

**nanochat is great. But its main recipe needs 8 big GPUs, you train from the terminal, and you adjust the memory by hand.**

**WishAI runs on your PC, with a live dashboard and automatic protection.**

<p>
  <a href="#start">Start</a> •
  <a href="#create">Create</a> •
  <a href="#dashboard">Dashboard</a> •
  <a href="#sft">Fine-tune & chat</a> •
  <a href="#map">Word map</a> •
  <a href="#library">Library</a> •
  <a href="#cli">Command line</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#faq">FAQ</a>
</p>

<a href="assets/video/English/trailer_wishai.mp4"><img src="assets/video/English/trailer_apercu.webp" alt="Preview of the WishAI trailer" width="100%" /></a>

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
<td align="center" width="16.6%"><b>📚 Text library</b><br><sub>6,000+ sources<br>with their licence</sub></td>
<td align="center" width="16.6%"><b>🎓 Fine-tuning</b><br><sub>Turn a model into<br>an assistant (SFT)</sub></td>
<td align="center" width="16.6%"><b>🧰 Command line</b><br><sub>Everything, scriptable<br>with <code>wishai</code></sub></td>
</tr>
</table>
</div>

<a id="start"></a>
## 🚀 Start in 3 steps (Windows)

1. Download **`WishAI-Setup`** from the [latest release](https://github.com/DevLiamDb/WishAi/releases/latest).
2. Open it and choose **English** or **French**. It installs everything, Python included, without administrator rights.
3. Open **WishAI** from the Start menu.

The installer downloads its components: allow about 2.5 GB with an NVIDIA card. It is not signed yet, so Windows may show "Windows protected your PC": **More info**, then **Run anyway**.

Then press **New AI** to create your first model. The interface is in English or French: the installer asks you, and **FR / EN** at the top of the home screen changes it.

<div align="center">
<img src="assets/images/English/screenshot_home.png" alt="WishAI home screen: every AI in a coloured square" width="92%" />
<br>
<sub><i>Home: all your AIs in one place. The names shown are examples.</i></sub>
</div>

<details>
<summary><b>Windows, without the installer</b></summary>
<br>

1. Install [Python 3.12](https://www.python.org/downloads/release/python-31210/) and tick **Add python.exe to PATH**.
2. Download WishAI: green **Code** button, then **Download ZIP**, and unzip it.
3. Double-click **`Lancer WishAI.bat`**. The first launch installs what is missing.

</details>

<details>
<summary><b>Windows, from a terminal</b></summary>
<br>

You need **Python 3.11 or 3.12**, **pip** and **git**. WishAI is only tested on Windows for now.

```bash
git clone https://github.com/DevLiamDb/WishAi
cd WishAi
python go.py
```

`go.py` installs the dependencies, prepares the tokenizer, opens the dashboard and starts training. It asks you a few questions first. To skip them all and train a ~20M model on TinyStories, use `python scripts/quick.py`.

**GPU:** with an NVIDIA card, `src/require.py` picks the right PyTorch build (override it with `WISHAI_TORCH_INDEX=cu126`). Without a GPU, WishAI runs on the CPU, slowly: choose the smallest size.

</details>

---

<a id="create"></a>
## 🧠 Create your AI

<table>
<tr>
<td width="46%" valign="top">

Press **New AI**, then choose:

- **a size**, from 2 to 43 million parameters
- **the texts** it will read
- **a colour and a name**

WishAI estimates the training time on **your** PC, and tells you before you start whether it fits your graphics card: 🟢 fine, 🟡 tight, 🔴 impossible.

The **Advanced** mode opens every setting: layers, width, heads, context, batch, dropout, learning rate and number of reads.

You can **pause**, close the window and come back: training continues behind an icon near the clock. An interrupted training can be resumed.

</td>
<td width="54%" valign="middle" align="center">
<img src="assets/images/English/screenshot_create.png" alt="Creating a new AI: size, texts, estimated time, colour and name" width="100%" />
</td>
</tr>
</table>

---

<a id="dashboard"></a>
## 📊 Watch it learn

<div align="center">
<img src="assets/images/English/screenshot_dashboard.png" alt="WishAI dashboard during training" width="92%" />
<br>
<sub><i>Example of a training run, on a laptop with an RTX 3050 Ti</i></sub>
</div>

- **One clear status**: is everything fine, and how long is left?
- **What it writes right now**: a sample at each test, more readable as it learns.
- **A report in plain words**: is it learning well, is it memorising, what should you do?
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
<img src="assets/images/English/screenshot_finetune.png" alt="Fine-tuning page: starting AI, examples and summary" width="100%" />
<sub><b>Fine-tune</b>: pick an AI, pick examples, start. The original AI is not modified.</sub>
</td>
<td width="50%" valign="top" align="center">
<img src="assets/images/English/screenshot_chat.png" alt="Local chat with a fine-tuned model" width="100%" />
<sub><b>Chat</b>: real answers from a 20M model fine-tuned on 250 examples.</sub>
</td>
</tr>
</table>

- **Your examples**: use the files in [`exemples/`](exemples/), import a `.json` or `.txt`, or write them in the page.
- **Automatic settings**: number of steps and batch adapt to your examples and graphics card.
- **Chat**: answers appear as they are written, history stays in your browser, and you can copy, regenerate or switch model.

These are small models: they are great for learning how an AI works, not for replacing ChatGPT.

---

<a id="map"></a>
## ✨ See the words it knows

<div align="center">
<img src="assets/images/English/screenshot_wordmap.png" alt="Word map: each point of light is a word, coloured by group" width="100%" />
</div>

Each light is a word. The closer two words are, the more similar the AI finds them. Zoom, search and filter, or click a word to see its neighbours. No Internet needed.

---

<a id="library"></a>
## 📚 Choose what it reads

<table>
<tr>
<td width="54%" valign="middle" align="center">
<img src="assets/images/English/screenshot_library.png" alt="Text library with source cards and filters" width="100%" />
</td>
<td width="46%" valign="top">

- **A catalogue of 6,000+ sources**, including **[109 selected ones](docs/DATASETS.md)**
- **HuggingFace and GitHub search**
- **Filters** by field, language, publisher and use (personal or commercial)
- **Licences shown**: a source without a known licence cannot be downloaded, and credits are written for you in `data/CREDITS.md`
- **Your own texts**: add `.txt` files or write them in the app, or put UTF-8 files in `data/en/` or `data/fr/`

Licences are the ones declared by the authors. Check them before you publish or sell a model.

</td>
</tr>
</table>

---

<a id="cli"></a>
## 🧰 Everything from the command line

<div align="center">
<img src="assets/images/English/cli.png" alt="Windows Terminal running wishai commands" width="92%" />
<br>
<sub><i>Real commands on a real model. The terminal messages are in French for now.</i></sub>
</div>

<br>

```bash
wishai                                              # overview: PC, models, texts
wishai train my-ai --size MINI                      # create and train
wishai sft my-ai --data english_basics.json         # teach it to answer
wishai chat my-ai-sft "What is a flower?"           # ask it something
wishai status                                       # where is the training?
```

`wishai` never asks a question and speaks JSON with `--json`, so scripts and AI agents can use it too. From the WishAI folder, type `.\wishai` in PowerShell or `wishai` in cmd.

👉 **[Full command-line guide](docs/CLI.md)**: every command, option, exit code and the interactive `wish` shortcuts.

---

## 📦 Export (ONNX & GGUF)

```bash
.\wish export <model_name> gguf-q4_0 onnx-int8
```

In the app, open an AI and click **Export**. Formats: GGUF and ONNX, each in Int4, Int8, FP16 or FP32. Files go to `model/<model_name>/export/`. llama.cpp and Ollama split your prompt a little differently than WishAI does, so answers from the GGUF file may be worse. Every training also saves `modele.pt` and `modele.safetensors`.

---

<a id="architecture"></a>
## 🔬 Architecture

<div align="center">
<img src="assets/images/English/architecture.png" alt="How WishAI works: texts, tokenizer, training, fine-tuning, your AI" width="100%" />
</div>

<br>

### Sizes

| Size | Name in the app | Parameters | Suggested graphics card |
|------|-----------------|------------|-------------------------|
| **NANO** | Very small | ~2M | None, or less than 4 GB |
| **SMALL** | Small | ~7M | 4–6 GB |
| **MINI** | Normal *(default)* | ~21M | 4–8 GB |
| **MEDIUM** | Large | ~43M | 6–8 GB |
| **LARGE** | `.\wish go` only | ~119M | 12 GB or more |

Counted with a vocabulary of 4,000 tokens. `.\wish go` offers NANO, SMALL, MEDIUM, LARGE and a custom size.

### Reading the validation loss

| Val Loss | Perplexity | What it means |
|----------|------------|---------------|
| `> 5.0` | `> 148` | Learning basic token frequencies |
| `3.0 – 5.0` | `20 – 148` | Picking up grammar & phrasing |
| `2.0 – 3.0` | `7 – 20` | Coherent sentences start emerging |
| `< 2.0` | `< 7` | Clear sentences on simple texts |

> Compare these values only between models trained with the same tokenizer and the same kind of texts. They cannot be compared with GPT-2 or other projects.
>
> If `val_loss` climbs while `train_loss` keeps dropping, that's **overfitting** — raise `dropout` or add more data. See the **[Full Parameter Guide](docs/PARAMETRES.md)**.

---

## 🧪 Tests

```bash
python -m unittest discover -s tests
```

**184 tests**, on the CPU, without downloads. They cover the tokenizer, the model, fine-tuning, the command line, local server security, hardware protection and resume. They also run on GitHub at every push and pull request ([`tests.yml`](.github/workflows/tests.yml)).

---

<details>
<summary><b>📊 Comparison with alternatives</b></summary>
<br>

Checked in December 2026, from each project's own documentation and code. These tools do not all have the same goal: WishAI is the simplest, not the most powerful.

| Feature | 🧠 WishAI | [nanoGPT](https://github.com/karpathy/nanoGPT) | [nanochat](https://github.com/karpathy/nanochat) | [LitGPT](https://github.com/Lightning-AI/litgpt) | [GPT-NeoX](https://github.com/EleutherAI/gpt-neox) | [Axolotl](https://github.com/axolotl-ai-cloud/axolotl) | [DeepSpeed](https://github.com/deepspeedai/DeepSpeed) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Goal** | Learn on your PC | Learn from the code | Small ChatGPT, end to end | Recipes for 20+ LLMs | Billions of parameters | Fine-tune existing LLMs | Library for large-scale training |
| **State** | Active | ⚠️ Deprecated, replaced by nanochat | Active | Active | Active | Active | Active |
| **Level** | Beginner | Developer | Developer | ML engineer | Research lab | ML practitioner | ML engineer |
| **Training dashboard** | ✅ Built in | ⚠️ W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B | ⚠️ TensorBoard, W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B |
| **Chat page** | ✅ | ❌ | ✅ | ❌ Terminal, API | ❌ Terminal | ⚠️ Option (Gradio) | ❌ |
| **Text library** | ✅ 6,000+ with licences | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **If memory runs short** | ✅ Slows, pauses, resumes | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ Offload to set up |
| **Early stopping** | ✅ Automatic | ❌ | ❌ | ❌ | ❌ | ⚠️ Option | ❌ |
| **Fine-tuning** | ✅ SFT | ⚠️ Basic | ✅ SFT, RL | ✅ SFT, LoRA | ✅ SFT, DPO | ✅ LoRA, DPO, RL | ⚠️ With your own code |
| **Export** | ✅ ONNX, GGUF | ❌ | ❌ | ⚠️ Hugging Face | ⚠️ Hugging Face | ✅ GGUF | ❌ |
| **Several GPUs** | ❌ | ✅ | ✅ One machine | ✅ | ✅ | ✅ | ✅ |
| **4 or 8-bit** | ❌ | ❌ | ⚠️ FP8 | ✅ | ⚠️ FP8 | ✅ | ✅ |

</details>

<details>
<summary><b>🛡️ Automatic protections — 4 levels, 3 phases</b></summary>
<br>

The protection level is selected **automatically from your total RAM** (≥ 30 GB → Minim, ≥ 15 GB → Standard, ≥ 7.5 GB → Protection, otherwise Max). Override with `WISHAI_PROTECTION` (`minim`, `standard`, `protection`, `max`) or `system/protection.json` (`{"niveau": "protection"}`). In the app, choose it in **Settings**, where you can also save your HuggingFace token.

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
| **3 — Critical** | RAM, VRAM > 85%, or GPU temp critical | Saves checkpoint, exits cleanly (code 3), waits for `monitor.py` `reprendre`, and auto-restarts with `--resume` (up to 8 restarts) |

</details>

<details>
<summary><b>🗂️ Project structure</b></summary>
<br>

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
├── wishai, wishai.bat  ← main command line (docs/CLI.md)
├── wish, wish.bat      ← interactive shortcuts
├── scripts/            ← terminal commands
├── tests/              ← automated checks
├── docs/               ← documentation (French: docs/fr/)
└── system/             ← runtime files, do not edit
```

</details>

<details>
<summary><b>🔒 Security</b></summary>
<br>

- **Localhost-only hardened servers** (`dashboard`, `monitor`, `chat`): refuse non-local `Host`/`Origin` headers (blocks CSRF & DNS rebinding), enforce a strict static file whitelist (never serving `system/`, tokens, source code, or checkpoints), cap request bodies at 1 MB, and send `nosniff` / `X-Frame-Options: DENY` / `Referrer-Policy: no-referrer`.
- **Safe checkpoint loading**: every `.pt` file is loaded with `weights_only=True` via `src/core/safe_load.py`. Never load untrusted `.pt` files; legacy personal checkpoints can opt in with `WISHAI_UNSAFE_LOAD=1`.
- **Local secrets**: Hugging Face tokens stay in `system/hf_token.txt` (gitignored and never served).

</details>

<a id="faq"></a>
<details>
<summary><b>❓ FAQ</b></summary>
<br>

**Training stopped on its own — is it broken?**

No. In auto duration mode, early stopping triggers when `val_loss` stops improving for 5 consecutive evaluations.

**How do I resume a stopped run?**

From the home screen, or with `wishai resume <name>`.

**The generated text looks random at first.**

Normal when `val_loss > 4`. Let training run longer or use a slightly larger dataset/preset.

**Can I add my own text data?**

Yes. In the app, open the text library to add `.txt` files or write your own. You can also place UTF-8 `.txt` files inside `data/en/` or `data/fr/`. Then pick them when you create an AI. The tokenizer retrains itself when the texts change.

**Can I sell or publish models I train with WishAI?**

WishAI claims no rights over your models. The datasets you train on keep their own licenses, so check them before you publish or sell a model.

</details>

---

## 📖 Documentation

- [Command line](docs/CLI.md)
- [Training settings explained](docs/PARAMETRES.md)
- [Fine-tuning (SFT)](docs/SFT.md)
- [The 109 selected datasets](docs/DATASETS.md)
- [Changelog](docs/CHANGELOG.md)
- [Contributing](docs/CONTRIBUTING.md)

## 📄 License

WishAI is released under the **Apache License 2.0**. You can use, modify, share, and sell it, including commercially. If you redistribute it, keep the license and copyright notices, include the [NOTICE](NOTICE) file, and state which files you changed.

See [LICENSE](LICENSE) for full terms.

---

<div align="center">

Built by Liam — with the help of AI.

</div>
