<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/ARCHITECTURE.md)

</div>

# 🔬 Architecture

<div align="center">
<img src="../assets/images/English/architecture.png" alt="How WishAI works: texts, tokenizer, training, fine-tuning, your AI" width="100%" />
</div>

## 🔬 Transformer architecture

```
[Input tokens]
       ↓
 Token Embedding  (+ RoPE applied inside attention)
       ↓
┌──────────────────────────────────────┐
│  × N layers (4 to 16 by preset)      │
│                                      │
│  RMSNorm → Multi-Head Attention      │  ← RoPE rotates Q and K by position
│          + residual connection       │
│                                      │
│  RMSNorm → SwiGLU Feed-Forward (8/3×)│  ← SiLU(gate) × up → down
│          + residual connection       │
└──────────────────────────────────────┘
       ↓
  RMSNorm → Linear → Softmax → Predicted token
```

LLaMA/Mistral style architecture (RoPE + RMSNorm + SwiGLU). The code is commented line by line.

## ⚙️ How the parts talk to each other

When you run `python go.py`, three processes start (plus `estimates.jl` if Julia is installed, which `require.py` offers to install):

```
go.py (orchestrator)
  ├── monitor.py        → automatic port  (live system metrics)
  ├── dashboard.py      → automatic port  (serves the ui/ pages + REST API)
  └── nanogpt_bpe.py    → terminal        (the training itself)
```

**`dashboard.py`: the HTTP server**

| Route | Method | Description |
|-------|--------|-------------|
| `/ui/index.html` | GET | Home and dashboard |
| `/ui/library/library.html` | GET | Text library |
| `/api/ping` | GET | Checks that the server is up |
| `/api/events` | GET | SSE stream: training logs, session, system metrics |
| `/api/models` | GET | History of all models, for comparison |
| `/api/downloads` | GET | Status of running downloads |
| `/api/download` | POST | Starts a background download |
| `/api/app/…` | GET, POST | App actions: create, fine-tune, pause, resume, rename, duplicate, delete, export, own texts, settings, word map |

**`system/control.json`: communication between processes**

```json
{"commande": "pause", "raison": "RAM 82%", "timestamp": 1718700000.0}
```

The training checks memory and temperature every 5 seconds at most, and reads this file while it is paused. Pause and stop requests from the app use `system/pause` and `system/stop`. `monitor.py` writes it when it is safe to resume. `go.py` reads it after each run to decide whether to restart.

Export is separate: the app runs `src/exporter.py`, which writes [GGUF or ONNX files](EXPORT.md).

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
│   ├── home/           ← list of your AIs
│   └── common/         ← colours, icons, fonts, animations
├── src/                ← the Python engine (training, fine-tuning, servers)
├── app/                ← desktop window (Tauri)
├── installer/       ← builds WishAI-Setup
├── tools/             ← maintainer scripts, not in WishAI-Setup
├── examples/           ← question/answer examples for fine-tuning
├── data/               ← your training texts (.txt)
├── model/              ← your AIs
├── wishai, wishai.bat  ← main command line (docs/CLI.md)
├── wish, wish.bat      ← interactive shortcuts
├── scripts/            ← terminal commands
├── tests/              ← automated checks
├── docs/               ← documentation (French: docs/fr/)
└── system/             ← runtime files, do not edit
```
