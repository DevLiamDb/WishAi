<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/CLI.md)

</div>

# 🧰 The WishAI command line

<div align="center">
<img src="../assets/images/English/cli.webp" srcset="../assets/images/English/cli-800.webp 800w, ../assets/images/English/cli.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="511" alt="Windows Terminal running wishai commands" />
</div>

WishAI has **two** commands. When in doubt, use `wishai`.

- **`wishai`**: one action per command, never asks a question. Made for speed, scripts and AI agents.
- **`wish`**: shortcuts that open a page or a menu, guide you, or export an AI. [See below](#wish).

Messages follow the language chosen in the app (French or English). Set `WISHAI_LANG=en` or `WISHAI_LANG=fr` to force one. With `--json`, the keys stay the same in both languages.

**Contents:** [Run it](#run) · [From zero to chat](#path) · [All commands](#commands) · [JSON and exit codes](#json) · [Notifications](#notifications) · [Variables](#variables) · [`wish` shortcuts](#wish) · [Common problems](#problems)

---

<a id="run"></a>
## Run it

Install WishAI first ([3 steps](../README.md#start)), then open a terminal **in the WishAI folder**. By default, in PowerShell:

```powershell
cd "$env:LOCALAPPDATA\Programs\WishAI"
```

| Terminal | Type |
|----------|------|
| PowerShell | `.\wishai.bat list` |
| Command Prompt (cmd) | `wishai.bat list` |
| Git Bash | `./wishai.bat list` |

Keep the `.bat`: without it, Windows opens the app (`wishai.exe`). The examples below are written for PowerShell; in another terminal, change the start as in the table. Titles and sentences say `wishai` for short. If a `.venv` folder exists, it is used automatically.

```powershell
.\wishai.bat --help          # all the help
.\wishai.bat train --help    # help for one command (or: .\wishai.bat help train)
```

Made a typo? WishAI suggests the closest command:

```text
“trian” does not exist. Did you mean “train”?
```

---

<a id="path"></a>
## From zero to chat

```powershell
.\wishai.bat check                                          # 1. will it fit on this PC?
.\wishai.bat data wiki --langue en                          # 2. look for texts
.\wishai.bat download en_wiki --mo 50                       # 3. download 50 MB of one
.\wishai.bat train my-ai --data data/en/data.txt            # 4. train on these texts
.\wishai.bat chat my-ai "Once upon a time"                  # 5. it continues your text
.\wishai.bat sft my-ai --data english_basics.json           # 6. teach it to answer
.\wishai.bat chat my-ai-sft "What is a flower?"             # 7. ask it a question
```

Steps 2 and 3 are optional: if there is no text on the PC, `.\wishai.bat train my-ai` downloads some (stories in English).

Fine-tune in the language your AI has read. The included `english_basics.json` and `stories.json` files are in English.

---

<a id="commands"></a>
## All commands

| Command | What it is for |
|---------|----------------|
| [`wishai`](#c-overview) | See everything at once |
| [`check`](#c-check) | Know whether a training fits on this PC |
| [`data`](#c-data) | Search for text sources |
| [`download`](#c-download) | Download a source |
| [`train`](#c-train) | Create and train an AI |
| [`sft`](#c-sft) | Fine-tune an AI with examples |
| [`status`](#c-status) · [`stop`](#c-status) | Follow or stop the training |
| [`resume`](#c-resume) | Resume an interrupted training |
| [`chat`](#c-chat) | Get one answer from an AI |
| [`list`](#c-list) · [`rename`](#c-list) · [`delete`](#c-list) | Manage your AIs |
| [`bench`](#c-bench) | Measure the speed of the PC |
| `app` | Open the desktop application |
| [`remote`](RASPBERRY_PI.md#control-the-pi-from-your-pc) | See the trainings running on your other machines |
| [`install`](RASPBERRY_PI.md#install-from-your-pc-easiest) | Install WishAI on a Raspberry Pi or a Mac over SSH, from this PC |
| [`info`](#c-more) | See the card of one AI |
| [`doctor`](#c-more) | Check the hardware and the installation |
| [`export`](#c-more) | Export an AI to GGUF or ONNX |
| [`pause`](#c-more) | Pause the training |
| [`logs`](#c-more) | Read the log of a training |
| [`serve`](#c-more) | Serve the pages to a browser |
| [`lang`](#c-more) | Choose the language |
| [`completion`](#c-more) | Completion in bash or zsh |

<a id="c-overview"></a>
### `wishai`: see everything at once

```powershell
.\wishai.bat
```

Shows the current training, the state of the PC, your models, your texts, the number of available sources and the list of commands.

<a id="c-check"></a>
### `wishai check [model]`: will it fit?

```powershell
.\wishai.bat check            # for a new MINI model
.\wishai.bat check my-ai      # to fine-tune this model
```

- 🟢 it fits
- 🟡 it may be tight or slow, with the reason
- 🔴 impossible on this graphics card (exit code 5)

<a id="c-data"></a>
### `wishai data [word]`: search for texts

```powershell
.\wishai.bat data                                      # the first 20 sources
.\wishai.bat data wiki --langue fr                     # containing "wiki", in French
.\wishai.bat data code --usage commercial --limite 0   # all of them, for commercial use
```

| Option | Effect | Default |
|--------|--------|---------|
| `word` | Searches the id and the name | everything |
| `--langue` | Language: `fr`, `en`, `multi`… | all |
| `--usage` | `perso` (personal) or `commercial` | `perso` |
| `--limite` | Number of lines, `0` for all | `20` |
| `--tout` | Also shows sources that cannot be downloaded, with the reason | no |

Each line gives `id | licence | language | remark`. Pass the `id` to `download`. Licenses are declared by the authors; WishAI has not verified them.

<a id="c-download"></a>
### `wishai download <id>`: download a source

```powershell
.\wishai.bat download fr_wiki --mo 50
```

| Option | Effect | Default |
|--------|--------|---------|
| `--mo` | Maximum amount, in MB | `50` |
| `--usage` | `perso` or `commercial` | `perso` |

A source without a known license, or not compatible with your use, is refused. The author's credit is added to `data/CREDITS.md`.

<a id="c-train"></a>
### `wishai train <name>`: create an AI

```powershell
.\wishai.bat train my-ai
.\wishai.bat train storyteller --size SMALL --data data/en/tales.txt
```

| Option | Effect | Default |
|--------|--------|---------|
| `--size` | `NANO` (~2M), `SMALL` (~7M), `MINI` (~21M) or `MEDIUM` (~43M) | `MINI` |
| `--data` | One specific text file | The first texts found in `data/` (manifest first, otherwise every `.txt` of one folder) |

- The command **keeps the terminal busy** until the end. To follow or stop the training, open a second terminal and use `status` or `stop`.
- A download never replaces an existing `data/data.txt`. To train on texts you have just downloaded, name them: `--data data/fr/data.txt` (French), `data/en/data.txt` (English) or `data/multi/data.txt`.
- The time depends on the size, the texts and the PC.
- Names accept letters, digits, spaces, `-` and `_`. A name already in use is refused.
- The result goes to `model/<name>/`.
- The LARGE size is available through `wish go`. Custom settings, through `wish go` or the app's Advanced mode.

<a id="c-sft"></a>
### `wishai sft <base> --data <file>`: teach it to answer

```powershell
.\wishai.bat sft my-ai --data english_basics.json
.\wishai.bat sft my-ai --data C:\texts\my-questions.json --name assistant --steps 2000
```

| Option | Effect | Default |
|--------|--------|---------|
| `--data` | **Required.** A `.json` or `.txt` file: a path, or the name of a file in the `examples/` folder | |
| `--name` | Name of the new AI | `<base>-sft` |
| `--steps` | Number of steps, `0` for automatic | `0` |

The starting AI is not modified. The file is a list of questions and answers:

```json
[
  {"prompt": "What color is the sky?", "response": "The sky is blue."},
  {"prompt": "Say hello.", "response": "Hello!"}
]
```

Learn more: [fine-tuning guide](SFT.md).

<a id="c-status"></a>
### `wishai status` and `wishai stop`: follow and stop

```powershell
.\wishai.bat status
.\wishai.bat stop
```

```text
my-ai: running, step 2400/4000, error 2.13
```

`stop` is clean: the model is saved first.

The **error** (`erreur`) measures how wrong the AI is on new texts: the lower, the better.

<a id="c-resume"></a>
### `wishai resume <name>`: resume

```powershell
.\wishai.bat resume my-ai
```

Resumes an interrupted training or fine-tuning, with the same texts. If the name is wrong, the command lists what can be resumed.

<a id="c-chat"></a>
### `wishai chat <model> "text"`: one answer

```powershell
.\wishai.bat chat my-ai-sft "Tell me a story" --tokens 200 --temperature 0.6
```

| Option | Effect | Default |
|--------|--------|---------|
| `--tokens` | Maximum length of the answer | `100` |
| `--temperature` | Low: predictable. High: surprising | `0.8` |

A fine-tuned AI answers. Any other AI continues your text. Each call is independent: nothing is remembered between messages. For a conversation, run `chat` without a text, or use the app.

<a id="c-list"></a>
### `wishai list`, `rename`, `delete`: manage your AIs

```powershell
.\wishai.bat list
.\wishai.bat rename my-ai storyteller
.\wishai.bat delete storyteller --yes
```

`list` gives the name, type, number of parameters, size and error. `delete` moves the AI to the **Recycle Bin** and requires `--yes`, to avoid accidents. It only works on Windows: elsewhere, delete the `model/<name>/` folder yourself.

<a id="c-bench"></a>
### `wishai bench`: how fast is your PC?

```powershell
.\wishai.bat bench --pas 100
```

Briefly trains a model of about 10M parameters, then throws it away. `--pas` is the number of steps. Nothing is written to `model/`. You need some texts in `data/` first.

---

<a id="json"></a>
<a id="c-more"></a>
## More commands

```powershell
.\wishai.bat info my-ai                                   # architecture, size, loss
.\wishai.bat doctor                                       # hardware, dependencies, temperature
.\wishai.bat export my-ai --format gguf-q4_0 --ollama     # GGUF or ONNX, see EXPORT.md
.\wishai.bat pause                                        # pause; "pause --off" to go on
.\wishai.bat logs -f                                      # follow live; -n 50, --errors
.\wishai.bat serve --open                                 # pages in the browser; --chat, --port, --background, --stop
.\wishai.bat lang en                                      # en or fr
```

`wishai completion bash` or `zsh` writes the completion script (Linux and macOS).

More options for `train`: `--steps N` (exact number of steps), `--arch v2` (GQA architecture), `--eco-vram` (less graphics memory, slower), `--no-compile`, `--device cuda|rocm|xpu|mps|cpu`. For `chat`: with no text, a conversation opens in the terminal; `--engine onnx`, `--no-stream`.

Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly.

## JSON and exit codes

Add `--json` to any command. Standard output then holds **a single JSON answer**, and everything else goes to standard error.

```powershell
.\wishai.bat status --json
```

```json
{"code": 0, "en_cours": false, "modele": "my-ai", "statut": "termine", "etape": 4000, "etapes": 4000, "erreur": 1.94}
```

When a command fails, the message is in `erreur`:

```json
{"code": 1, "erreur": "Model not found: ghost. See: wishai list"}
```

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Error, explained in the message |
| `2` | Badly written command: the message is plain text, **even with `--json`**. Or a training that became unstable (the error blew up) |
| `3` | Paused: memory or temperature |
| `4` | Stopped |
| `5` | Impossible on this PC |

Careful: with `status`, `train`, `sft` and `resume`, the `erreur` field can be a **number** (the model's error) or `null`, even when the training failed. Always read `code` first.

PowerShell example:

```powershell
$r = .\wishai.bat train my-ai --json | ConvertFrom-Json
if ($r.code -eq 0) { .\wishai.bat chat my-ai "Once upon a time" }
```

---

<a id="notifications"></a>
## Notifications

`train`, `sft` and `resume` send a system notification at the end, and when something goes wrong: not enough memory, graphics card at 83 °C or more, an AI that memorizes or no longer improves.

To turn them off in PowerShell:

```powershell
$env:WISHAI_SANS_NOTIF = "1"
```

---

<a id="variables"></a>
## Useful variables

| Variable | Effect |
|----------|--------|
| `WISHAI_LANG=en` or `fr` | Forces the language of the messages |
| `WISHAI_SANS_NOTIF=1` | Turns notifications off |
| `WISHAI_PROTECTION` | Forces the protection level: `minim`, `standard`, `protection` or `max` |
| `WISHAI_FORCE=1` | Starts despite a 🔴 verdict. You may run out of memory |
| `WISHAI_TORCH_INDEX=cu126` | Forces a PyTorch build at installation |
| `HF_TOKEN` | Your Hugging Face token, for sources that require it |
| `WISHAI_UNSAFE_LOAD=<path>` | Accepts that one old `.pt` file. **Only if it is yours**: a malicious file could run code |

In PowerShell, set them before the command: `$env:WISHAI_SANS_NOTIF=1; .\wishai.bat train my-ai`.

---

<a id="wish"></a>
## The `wish` shortcuts

Run them from the same folder: `.\wish` in PowerShell, `wish` in cmd, `./wish.bat` in Git Bash.

| Command | What it does |
|---------|--------------|
| `wish go` | Guided training: texts, size, time, dashboard |
| `wish quick` | ~21M model, no questions, 30 minutes at most |
| `wish chat` | Opens the chat in the browser |
| `wish chat --terminal` | Chat in the terminal (`t=0.8`: temperature, `n=300`: length) |
| `wish sft` | Guided fine-tuning, question by question |
| `wish export <name> [format ...]` | Exports to GGUF or ONNX: `gguf-q4_0`, `gguf-q8_0`, `gguf-f16`, `gguf-f32`, `onnx-int4`, `onnx-int8`, `onnx-fp16`, `onnx-fp32`. You can pass several formats. Without a format you get `gguf-f32` and `onnx-fp32`. `wishai` has no export command. [Export guide](EXPORT.md) |
| `wish serve` | Opens the app in the browser |
| `wish serve library` | Opens the text library |
| `wish visual` | Opens the word map |
| `wish config` | Menu to manage models, data and system |
| `wish token` | Deletes then retrains the tokenizer. `wish token reset` only deletes it |
| `wish repair` | Checks and repairs the dependencies |
| `wish logs` | Latest messages. `wish logs erreurs`: errors only |

> ⚠️ `wish token` only resets the shared tokenizer. The tokenizers stored with your AIs are kept: an AI cannot be read without its own.

To fine-tune with options, prefer `.\wishai.bat sft`. `wish` collects all remaining arguments after the shortcut name.

---

<a id="problems"></a>
## Common problems

**"wishai is not recognized"**

Open the terminal in the WishAI folder. In PowerShell, type `.\wishai.bat`.

**"ModuleNotFoundError" or a missing dependency**

Installed version: run the installer again. From the source code: `python src/require.py`, or open `Start WishAI.bat` once.

**"is unfinished" when I run `train`**

That name has an interrupted training: resume it with `.\wishai.bat resume <name>`, or pick another name.

**The answers make no sense**

Look at the error with `.\wishai.bat list`. Above 4, the AI is still a beginner: give it more texts or more time.

## Other machines (Raspberry Pi, Mac)

`wishai install user@host --follow` installs WishAI on another machine and lets this PC control it.

| Command | What it does |
|---|---|
| `wishai train NAME --on user@host --data FILE` | train on that machine |
| `wishai sft BASE --on user@host --data FILE` | fine-tune on that machine |
| `wishai train NAME --on user@host --there --data FILE` | use a text already on that machine |
| `wishai train NAME --on user@host --keep …` | also keep the model on that machine once it is back (`sft` too) |
| `wishai remote data user@host` | list the texts on that machine |
| `wishai remote download user@host ID [--mo N]` | download a catalog source onto that machine |
| `wishai remote` | state of each registered machine |
| `wishai remote pause\|unpause\|stop user@host` | control its training |
| `wishai remote resume\|fetch user@host NAME` | resume a training, or copy a finished model here |
| `wishai remote find` | machines with SSH on your local network |
| `wishai remote add\|forget user@host` | register or forget a machine |
| `wishai remote wifi user@host` | make a Pi reconnect to Wi-Fi on its own (asks its administrator password) |

`install` also takes `--model NAME` (send a model too, repeatable). `install` and `remote` take `--key FILE` to choose the SSH key.

See [RASPBERRY_PI.md](RASPBERRY_PI.md).
