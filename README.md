<div align="right">

🇬🇧 English | [🇫🇷 Français](FR/README.md)

</div>

<div align="center">

<img src="assets/banner.png" alt="WishAI — Train, Fine-Tune & Chat with Your Own Local LLM" width="100%" />

<br><br>

<!-- Stack & Compatibility -->
[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-31210/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/get-started/locally/)
![GPU](https://img.shields.io/badge/GPU-CUDA%20%7C%20MPS%20%7C%20CPU-76b900?logo=nvidia&logoColor=white)
![Cross-Platform](https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20%7C%20macOS-0078D4)

[![HuggingFace](https://img.shields.io/badge/%F0%9F%A4%97_HuggingFace-API_Ready-FFD21E)](https://huggingface.co/)
[![Datasets](https://img.shields.io/badge/Datasets-109_curated_%2B_100k%2B-blue)](DATASETS.md)
[![Safetensors](https://img.shields.io/badge/Save-Safetensors_%7C_ONNX_%7C_GGUF-green)](https://huggingface.co/docs/safetensors/index)
[![Tests](https://img.shields.io/badge/Tests-100_passing-brightgreen)](tests/)
[![License](https://img.shields.io/badge/License-Apache%202.0-8b5cf6)](LICENSE)

<br>

**nanoGPT is great. But you get no dashboard, no VRAM protection, and your PC can die in 4 minutes.**

**WishAI fixes that.**

<p>
  <a href="#-quickstart">Quickstart</a> •
  <a href="#-real-time-dashboard--auto-protection">Dashboard</a> •
  <a href="#-sft--local-chat">SFT & Chat</a> •
  <a href="#-dataset-library">Datasets</a> •
  <a href="#-export-onnx--gguf">Export</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-faq">FAQ</a>
</p>

*Built by Liam — with the help of AI.*

</div>

---

> **WishAI** lets you **pretrain**, **instruction fine-tune (SFT)**, **chat with**, and **export (ONNX / GGUF)** a modern LLaMA-style Transformer on your own machine — 100% locally, with automatic hardware protection and a real-time web dashboard.

<div align="center">
<table>
<tr>
<td align="center" width="16.6%"><b>📊 Live Dashboard</b><br><sub>SSE real-time UI<br>~60 MB RAM</sub></td>
<td align="center" width="16.6%"><b>🛡️ Auto Protection</b><br><sub>RAM, VRAM & Temp<br>auto-resume</sub></td>
<td align="center" width="16.6%"><b>📚 109+ Datasets</b><br><sub>Curated + 100k+<br>HF & GitHub</sub></td>
<td align="center" width="16.6%"><b>🎓 Built-in SFT</b><br><sub>Turn base models<br>into chat assistants</sub></td>
<td align="center" width="16.6%"><b>💬 Local Chat</b><br><sub>Web & Terminal<br>SSE streaming</sub></td>
<td align="center" width="16.6%"><b>📦 Export Ready</b><br><sub>Safetensors, ONNX<br>& GGUF + tokenizer</sub></td>
</tr>
</table>
</div>

---

## ⚡ Quickstart

> Requirements: **Python 3.8+**, **pip**, **git**

<table>
<tr>
<td width="48%" valign="top">

### One command to start everything

```bash
git clone https://github.com/DevLiamDb/WishAi
cd WishAi
./wish go
```

`go.py` automatically installs dependencies (matching your CUDA GPU or Apple Silicon MPS), trains the BPE tokenizer, opens the live dashboard, starts the hardware watchdog, and launches training.

**Just want to test with zero configuration?**

```bash
./wish quick
```

Downloads **TinyStories**, trains the tokenizer, opens the dashboard, and starts a ~20M parameter model — no questions asked.

</td>
<td width="52%" valign="middle" align="center">

<img src="assets/demo_workflow.gif" alt="WishAI Terminal Workflow — Pretrain, SFT, Chat" width="100%" />
<sub><i>From zero to a fine-tuned local assistant in 3 commands: <code>./wish quick</code> → <code>./wish sft</code> → <code>./wish chat</code></i></sub>

</td>
</tr>
</table>

### All `./wish` shortcuts

| Command | What it does |
|---------|--------------|
| `./wish go` | Full interactive launcher (data, tokenizer, dashboard, monitor, training) |
| `./wish quick` | Zero-config fast training on TinyStories |
| `./wish sft` | Supervised Fine-Tuning on prompt/response JSON datasets (`SFT/datasets/`) |
| `./wish chat` | Local web chat UI (`--terminal` for CLI mode) |
| `./wish export <name>` | Export a trained model to **ONNX** and **GGUF** (with BPE tokenizer) |
| `./wish serve [library\|visual]` | Start the local server for the dashboard, dataset library, or visualizer |
| `./wish visual` | Launch the 2D embedding visualizer on the hardened local server |
| `./wish config` | Interactive model, dataset, cache & GPU manager |
| `./wish token` / `repair` / `logs` | Reset tokenizer / verify dependencies / inspect recent bot logs |

> **GPU support:** On NVIDIA GPUs, `src/require.py` detects your card and installs the right PyTorch CUDA wheel automatically (override with `WISHAI_TORCH_INDEX=cu126`). On **Apple Silicon (M1–M4)**, MPS is enabled automatically. Without a GPU, WishAI still runs smoothly on CPU (`NANO` preset).

---

## 📊 Real-Time Dashboard & Auto Protection

<table>
<tr>
<td width="52%" valign="middle" align="center">

<img src="assets/dashboard_live.gif" alt="WishAI Real Live Dashboard Recording" width="100%" />
<sub><i>Real WishAI dashboard recorded live while training a tiny <code>WishAI_BPE</code> model on GPU</i></sub>

</td>
<td width="48%" valign="top">

The dashboard opens automatically with `./wish go` and streams metrics in real time via **Server-Sent Events** (zero polling):

- **Live loss curves** (`train_loss` & `val_loss`) + multi-model overlay (**📊 Compare models**)
- **System telemetry** — RAM, VRAM, GPU temperature & CPU usage
- **Julia analytics** — exponential convergence plateau & Chinchilla overfitting risk
- **3-phase hardware shield** — alerts & slows down, pauses safely, or saves a checkpoint and **auto-resumes** once your PC cools down

**4 collapsible panels:** Trends & Convergence • Real Performance (tokens/s, MB processed) • Model Analysis • Event Log.

</td>
</tr>
</table>

<div align="center">
<img src="assets/screenshot_dashboard.png" alt="WishAI Dashboard Real Screenshot" width="92%" />
<br>
<sub><i>Actual WishAI dashboard running locally in the browser</i></sub>
</div>

---

## 🎓 SFT & Local Chat

<table>
<tr>
<td width="48%" valign="top">

### 1. Turn a base model into an assistant (`./wish sft`)

Pretrained models complete text. **Supervised Fine-Tuning** teaches them to follow instructions using simple JSON pairs (`SFT/datasets/exemple.json`):

```bash
./wish sft
```

- Automatically adds `<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>` and expands embeddings while preserving pretrained weights
- Masks the prompt (`ignore_index=-100`) with proper causal next-token shifting
- Includes cosine LR schedule, gradient clipping, NaN guard, hardware protection & `best_model.pt` restoration

### 2. Chat locally (`./wish chat`)

```bash
./wish chat              # Modern web interface (streaming SSE)
./wish chat --terminal   # Fast interactive CLI
```

- **Auto-detects SFT models**, formats prompts with `<|prompt|>...<|response|>`, and stops cleanly on `<|end|>`
- Persistent conversation history in **IndexedDB**, in-bar model switcher with **✓ Cached** indicator, live temperature & max-token controls, copy & regenerate buttons

</td>
<td width="52%" valign="middle" align="center">

<img src="assets/screenshot_chat.png" alt="WishAI Web Chat Interface" width="100%" />
<sub><i>WishAI local web chat with SSE streaming, model selector & IndexedDB history</i></sub>

</td>
</tr>
</table>

---

## 📚 Dataset Library

```bash
./wish serve library
```

Or click **📚 Open Library** in the dashboard. Filter in real time across **3 unified sources**:

- **📌 Curated Selection** — **109 verified datasets** across 19 domains (Encyclopedias in 29 languages, Web, Literature, Instructions, Code, Math, Science, Medicine, Law, Finance, Dialogues, etc.)
- **🤗 HuggingFace Hub** — live search across **150,000+ datasets** with automatic config/split/text-column detection
- **🐙 GitHub** — search public dataset repositories sorted by stars

Downloads run **in the background** without blocking training, and you can always drop your own UTF-8 `.txt` files into `data/en/` or `data/fr/`.

👉 **[Browse all 109 curated datasets](DATASETS.md)**

---

## 📦 Export (ONNX & GGUF)

Every training run saves both `modele.pt` and `modele.safetensors`. To run your model in external runtimes (`llama.cpp`, Ollama, ONNX Runtime):

```bash
./wish export <model_name>
```

Generates `modele.onnx` and `modele.gguf` directly inside `model/<model_name>/` — including embedded **BPE tokenizer metadata** (`tokenizer.ggml.tokens`, `merges`, `eos`/`pad` IDs) so the GGUF file is self-contained.

---

## 🔬 Architecture

<div align="center">
<img src="assets/architecture.png" alt="WishAI End-to-End Pipeline and Runtime Layer" width="100%" />
</div>

<br>

### Hardware presets (`./wish go`)

| Preset | GPU required | Parameters | Recommended for |
|--------|--------------|------------|-----------------|
| 🐢 **NANO** | CPU or < 4 GB | ~2M | Quick tests & CPU-only machines |
| 🚀 **SMALL** | 4–6 GB | ~10M | Balanced speed & quality |
| ⚡ **MEDIUM** | 6–8 GB | ~40M | Best quality / time ratio |
| 🧠 **LARGE** | 12+ GB | ~85M | Longer runs & richer datasets |
| 🔧 **CUSTOM** | Any | Your choice | Full control with inline explanations |

### Interpreting your validation loss

| Val Loss | Perplexity | What it means |
|----------|------------|---------------|
| `> 5.0` | `> 148` | Learning basic token frequencies |
| `3.0 – 5.0` | `20 – 148` | Picking up grammar & phrasing |
| `2.0 – 3.0` | `7 – 20` | Coherent sentences start emerging |
| `< 2.0` | `< 7` | Strong convergence (GPT-2 117M sits around ~3.1) |

> If `val_loss` climbs while `train_loss` keeps dropping, that's **overfitting** — raise `dropout` or add more data. See the **[Full Parameter Guide](docs/PARAMETRES.md)**.

---

## 🧪 Tests & CI

Run the full CPU-only unit test suite (**100 tests**, no downloads required):

```bash
python -m unittest discover -s tests -v
```

Covers the BPE tokenizer, dataset change detection, Transformer forward/causality/generation, SFT causal shift & prompt masking, local server security (`Host`/`Origin`, static whitelist, anti-path-traversal), safe `.pt` loading, hardware protection levels, and auto-resume. Runs automatically on every push & PR via [`.github/workflows/tests.yml`](.github/workflows/tests.yml).

---

<details>
<summary><b>📊 Comparison with alternatives</b></summary>
<br>

| Feature | 🧠 WishAI | nanoGPT | nanochat | LitGPT | GPT-NeoX | Axolotl | DeepSpeed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Goal** | Learning + Local UI | Educational | Edu / Full-stack | Engineering | Industrial scale | LoRA fine-tuning | Distributed Multi-GPU |
| **Real-time dashboard** | ✅ Local SSE | ❌ Terminal | ⚠️ Basic UI | ⚠️ Paid cloud | ❌ | ❌ External W&B | ❌ External W&B |
| **Dataset library** | ✅ 109 curated + 100k+ | ❌ | ❌ | ❌ | ❌ | ⚠️ Manual | ❌ |
| **VRAM & OOM protection** | ✅ Auto + Resume | ❌ Crash | ❌ Crash | ✅ CLI | ❌ | ⚠️ Manual | ⚠️ Manual |
| **Background downloads** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Early stopping** | ✅ Auto | ❌ Fixed time | ❌ Fixed time | ❌ Manual | ❌ | ⚠️ YAML config | ❌ |
| **Fine-tuning (SFT)** | ✅ Built-in (`./wish sft`) | ⚠️ Basic | ✅ Yes | ✅ Yes | ❌ | ✅ QLoRA | ✅ Yes |
| **Model Export (GGUF/ONNX)** | ✅ ONNX & GGUF | ⚠️ Custom scripts | ❌ | ✅ Yes | ❌ | ✅ Yes | ❌ |
| **Required level** | Beginners | Developers | Developers | ML Engineers | Research labs | ML practitioners | Researchers |
| **Multi-GPU / Cluster** | ❌ Single GPU | ✅ Basic (DDP) | ❌ Single node | ✅ FSDP/DDP | ✅ Megatron | ✅ FSDP | ✅ Native |
| **Quantization (4/8-bit)** | ❌ FP16/BF16 | ❌ FP16/BF16 | ❌ FP16/BF16 | ✅ Yes | ❌ | ✅ Yes | ✅ Yes |
| **Custom Architectures** | ❌ Fixed (LLaMA-style) | ✅ Hackable | ✅ Hackable | ✅ Modular | ✅ Modular | ❌ YAML Config | ✅ Flexible |

</details>

<details>
<summary><b>🛡️ Automatic protections — 4 levels, 3 phases</b></summary>
<br>

The protection level is selected **automatically from your total RAM** (≥ 30 GB → Minim, ≥ 15 GB → Standard, ≥ 7.5 GB → Protection, otherwise Max). Override with `WISHAI_PROTECTION` (`minim`, `standard`, `protection`, `max`) or `system/protection.json` (`{"niveau": "protection"}`).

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
wishai/
├── go.py                    ← main launcher (./wish go)
├── wish / wish.bat          ← CLI shortcuts (Linux/macOS & Windows)
├── dashboard.html           ← real-time monitoring dashboard
├── requirements.txt
├── DATASETS.md              ← full curated dataset catalog
├── CONTRIBUTING.md
├── .github/workflows/       ← CI running all 100 unit tests
├── scripts/                 ← secondary launchers (chat, quick, serve, config, export, logs)
├── SFT/                     ← supervised fine-tuning (sft_train.py, sft_pipeline.py, datasets/)
├── src/
│   ├── nanogpt_bpe.py       ← training orchestrator
│   ├── core/                ← presets, protection_runtime, config_wizard, data_pipeline,
│   │                          checkpoints, safe_load, web_security, reprise
│   ├── model.py             ← Transformer (RoPE + RMSNorm + SwiGLU)
│   ├── tokenizer.py         ← BPE tokenizer from scratch
│   ├── chat_server.py       ← local SSE chat server (base + SFT)
│   ├── dashboard.py         ← hardened local HTTP + SSE server
│   ├── monitor.py           ← system metrics server + watchdog
│   ├── telecharger.py       ← background dataset downloader
│   ├── estimations.jl       ← optional Julia convergence & Chinchilla engine
│   └── require.py           ← automatic dependency & CUDA installer
├── chatting/                ← web chat frontend
├── web/library.html         ← dataset library UI
├── visual/                  ← 2D embedding visualizer
├── tests/                   ← 100 CPU-only unit tests
├── assets/                  ← banner, animated GIFs & screenshots
├── docs/PARAMETRES.md       ← expert parameter guide
├── FR/                      ← French documentation
└── model/<name>/            ← modele.pt, modele.safetensors, .onnx, .gguf, tokenizer.json
```

</details>

<details>
<summary><b>🔒 Security</b></summary>
<br>

- **Localhost-only hardened servers** (`dashboard`, `monitor`, `chat`, `visual`): refuse non-local `Host`/`Origin` headers (blocks CSRF & DNS rebinding), enforce a strict static file whitelist (never serving `system/`, tokens, source code, or checkpoints), cap request bodies at 1 MB, and send `nosniff` / `X-Frame-Options: DENY` / `Referrer-Policy: no-referrer`.
- **Safe checkpoint loading**: every `.pt` file is loaded with `weights_only=True` via `src/core/safe_load.py`. Never load untrusted `.pt` files; legacy personal checkpoints can opt in with `WISHAI_UNSAFE_LOAD=1`.
- **Local secrets**: Hugging Face tokens stay in `system/hf_token.txt` (gitignored and never served).

</details>

<details>
<summary><b>❓ FAQ</b></summary>
<br>

**Training stopped on its own — is it broken?**
No. In auto duration mode, early stopping triggers when `val_loss` stops improving for 5 consecutive evaluations.

**How do I resume a stopped run?**
Run `./wish go` with the same model name — the checkpoint is detected automatically.

**The generated text looks random at first.**
Normal when `val_loss > 4`. Let training run longer or use a slightly larger dataset/preset.

**Can I add my own text data?**
Yes — place any UTF-8 `.txt` file inside `data/en/` or `data/fr/`. The BPE tokenizer detects dataset changes automatically and retrains itself.

**Can I sell or publish models I train with WishAI?**
WishAI claims no rights over your models. The datasets you train on keep their own licenses, so check them before you publish or sell a model.

</details>

---

## 📄 License

WishAI is released under the **Apache License 2.0**. You can use, modify, share, and sell it, including commercially. If you redistribute it, keep the license and copyright notices, include the [NOTICE](NOTICE) file, and state which files you changed.

See [LICENSE](LICENSE) for full terms.

---

<div align="center">

Built by Liam — with the help of AI.

</div>
