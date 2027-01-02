<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/ARCHITECTURE.md)

</div>

# 🔬 Architecture

<div align="center">
    <img src="../assets/images/English/architecture.webp" srcset="../assets/images/English/architecture-800.webp 800w, ../assets/images/English/architecture.webp 2800w" sizes="(max-width: 800px) 100vw, 800px" width="2800" height="1530" alt="How WishAI works: texts, tokenizer, training, fine-tuning, your AI" />
</div>

WishAI is mainly a Windows app. Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly. There, the command line comes first. The usual path is the desktop window. The same engine can also be started from the terminal with `python go.py`, `wishai` or `wish`.

## 🔬 Transformer architecture

```
[Input tokens]
       ↓
 Token Embedding  (+ RoPE applied inside attention)
       ↓
┌──────────────────────────────────────┐
│  × N layers (4 to 16 by preset;      │
│    1 to 48 in Advanced mode)         │
│                                      │
│  RMSNorm → Multi-Head Attention      │  ← RoPE rotates Q and K by position
│          + residual connection       │     PyTorch SDPA computes the attention
│                                      │
│  RMSNorm → SwiGLU Feed-Forward (8/3×)│  ← SiLU(gate) × up → down
│          + residual connection       │
└──────────────────────────────────────┘
       ↓
  RMSNorm → Linear → Softmax → Predicted token
```

LLaMA/Mistral style architecture (RoPE + RMSNorm + SwiGLU, no bias on linear layers). Sizes, counted with a 4,000-token vocabulary:

| Size | Parameters | Layers | Width | Heads | Context |
|------|------------|--------|-------|-------|---------|
| NANO | ~2M | 4 | 128 | 4 | 256 |
| SMALL | ~7M | 6 | 256 | 4 | 256 |
| MINI *(default)* | ~21M | 10 | 384 | 6 | 256 |
| MEDIUM | ~43M | 12 | 512 | 8 | 256 |
| LARGE (`wish go` only) | ~119M | 16 | 768 | 12 | 512 |

`n_embd` must be divisible by `2 × n_head`. Details: [training settings](PARAMETERS.md).

## 🖥️ Desktop app

```
WishAI window (app/, Tauri)
  └── dashboard.py          → localhost, automatic port
        ├── ui/ pages
        ├── /api/…          → training, library, settings
        └── chat_server.py  → started when you open Chat
```

Closing the window during training does **not** stop the run: the window and the chat leave memory, and an icon stays near the clock. Training, fine-tuning, pause, resume, export and the word map go through `src/app_api.py`.

The app starts **one training at a time**, whether it begins in the window or on the command line.

## ⚙️ Terminal path (`python go.py`)

When you run `python go.py`, three processes start (plus `src/estimates.jl` if Julia is installed, which `require.py` offers to install):

```
go.py (orchestrator)
  ├── monitor.py        → automatic port  (live system metrics)
  ├── dashboard.py      → automatic port  (serves the ui/ pages + REST API)
  └── train.py          → terminal        (the training itself)
```

`wishai train` and the app use the same training script. `wishai` never asks a question. `wish` opens menus.

## 🌐 Local servers

All three listen on **localhost** only, refuse a non-local `Host` or `Origin`, and only answer the user account that started them (Windows, Linux and macOS). Details: [SECURITY.md](../SECURITY.md).

**`dashboard.py`**

| Route | Method | Description |
|-------|--------|-------------|
| `/ui/index.html` | GET | Home and dashboard |
| `/ui/library/library.html` | GET | Text library |
| `/ui/finetune/index.html` | GET | Fine-tuning |
| `/ui/chat/index.html` | GET | Chat page (talks to `chat_server.py`) |
| `/ui/words/index.html` | GET | Word map |
| `/ui/devices/index.html` | GET | Devices page |
| `/ui/settings/index.html` | GET | Settings page |
| `/api/ping` | GET | Checks that the server is up |
| `/api/events` | GET | SSE stream: training logs, session, system metrics |
| `/api/models` | GET | History of all models, for comparison |
| `/api/downloads` | GET | Status of running downloads |
| `/api/download` | POST | Starts a background download |
| `/api/app/…` | GET, POST | App actions: create, fine-tune, pause, resume, rename, duplicate, delete, export, own texts, settings, word map, language |

**`chat_server.py`**: `/api/models`, `/api/status`, `/api/load`, `/api/chat`.

**`monitor.py`**: live RAM, VRAM and temperature, used by the dashboard and by the protection loop.

## 🍓 Other machines

`wishai install` puts WishAI on a Raspberry Pi, a Linux box or a Mac. The PC then drives it over SSH (`src/core/distant.py`) with a key that can only run `wishai agent` (`scripts/agent.py`). See the [guide](RASPBERRY_PI.md) (beta).

## 📁 Files that processes share

**`system/control.json`**

```json
{"commande": "pause", "raison": "RAM 82%", "timestamp": 1718700000.0}
```

The training checks memory and temperature every 5 seconds at most, and reads this file while it is paused. Pause and stop requests from the app use `system/pause` and `system/stop`. `monitor.py` writes `control.json` when it is safe to resume. `go.py` reads it after each run to decide whether to restart.

Each finished AI lives in `model/<name>/`: `modele.safetensors`, its own `tokenizer.json`, `log_active.json` and its card `wishai.json` (older AIs with `modele.pt` still load). Export is separate: the app, `wishai export` or `wish export` runs `src/exporter.py`, which writes [GGUF or ONNX files](EXPORT.md).

## 🗂️ Project structure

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
