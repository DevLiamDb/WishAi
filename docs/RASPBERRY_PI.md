# WishAI on a Raspberry Pi (beta)

> Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly.

[🇫🇷 Français](fr/RASPBERRY_PI.md)

The Raspberry Pi runs the command line: chat, small trainings and a chat page that stays on. Train large models on a PC, then copy the model folder to the Pi.

## What you need

- A Raspberry Pi with a 64-bit processor (Pi 4 or 5; 4 GB of RAM or more is recommended)
- **Raspberry Pi OS Lite (64-bit)**, with SSH enabled in Raspberry Pi Imager
- A `WishAI-Linux-arm64-<version>.tar.gz` archive

## Control the Pi from your PC

Add `--follow` to the install command. It creates a key on your PC (`~/.ssh/wishai_suivi`) that can only call WishAI on the Pi. It gives no terminal and no other command. With this key, your PC can:

- read the status and the specs of the Pi;
- train or fine-tune there (the texts, and the base model if needed, are sent from the PC);
- pause, stop and resume;
- list the Pi's texts and start a catalog download on the Pi;
- copy a model back, and delete from the Pi the models it launched, with the texts it sent.

If you already used `--follow` with an older version, run it again.

Restart the app (`wishai app`):

- the home screen shows the Pi's training on the same card as a training on the PC, checked every 30 seconds, with Pause and Stop buttons;
- the **Devices** page shows its specs and the largest model it can train, with Resume, texts, adding and forgetting a machine;
- **Watch it**, on the Pi card, opens the same page as for a training on your PC (progress, speed, temperature, curves, generated text, parameter count), refreshed about every 10 seconds;
- when you create or fine-tune an AI, **Where to train it** offers the Pi. It has no graphics card, so it is much slower: start with the smallest size. No duration is estimated;
- **Machine texts** lists the texts on the Pi and downloads new ones straight to it;
- **Add a machine** searches your network and installs WishAI there; you type the password in a separate window.
- **Wi-Fi: reconnect automatically**, on the Pi in the **Devices** page (or `wishai remote wifi user@raspberrypi.local`), makes the Pi keep retrying your Wi-Fi and turns Wi-Fi power saving off. It needs the Pi's administrator password and does not cut the current connection.

### Where the finished model goes

A model launched from your PC comes back by itself once finished, then is deleted from the Pi, so its weights stay only on your PC. This happens while the app's home page is open, or when you run `wishai remote` or `wishai status`. Tick **Also keep the model on the machine** (or add `--keep`) to keep both. A training you stop comes back the same way, as it is. An interrupted one (crash, power cut) stays on the Pi until you resume it. Models you created on the Pi itself are never deleted.

The same from the command line:

```
wishai train my-model --on user@raspberrypi.local --data my_texts.txt --size NANO
wishai sft my-model --on user@raspberrypi.local --data examples.json
wishai remote
wishai remote pause user@raspberrypi.local
wishai remote stop user@raspberrypi.local
wishai remote data user@raspberrypi.local
wishai remote download user@raspberrypi.local fr_wiki --mo 200
wishai train other --on user@raspberrypi.local --there --data data/file_on_the_pi.txt
wishai remote fetch user@raspberrypi.local my-model
wishai remote find
```

`--there` uses a text already on the Pi (the path shown by `remote data`). `--arch`, `--eco-vram` and `--device` are not available with `--on`. `wishai` and `wishai status` also show your registered machines. `wishai remote find` scans your local network for machines with SSH. A Mac with Apple Silicon works the same way (tested automatically on a virtual macOS machine, not yet on a physical Mac). The step shown is the last one the Pi wrote down, not a live count. To stop following, run `wishai remote forget user@raspberrypi.local` and remove the `wishai-suivi` line from `~/.ssh/authorized_keys` on the Pi.

## Install from your PC (easiest)

With WishAI installed on Windows, one command sends it to the Pi over SSH and installs it:

```powershell
& "$env:LOCALAPPDATA\Programs\WishAI\wishai.bat" install user@raspberrypi.local
```

Add `--model my-ai` to send a model too (a different model with the same name on the Pi is never replaced). Run it again to update: models and texts already on the Pi are kept. The same command works for a Mac with Apple Silicon (turn on Remote Login).

## Install

```bash
sha256sum -c WishAI-Linux-arm64-*.tar.gz.sha256
tar -xzf WishAI-Linux-arm64-*.tar.gz
cd WishAI-Linux-arm64-*/
./installer/install.sh --backend cpu --cli-only
wishai doctor
```

Everything is in English by default. For French: add `--lang fr` to `install.sh`, or run `wishai lang fr` later.

## Chat with a model from your PC

Copy the model folder (`model/my-ai`) into the `model/` folder of WishAI on the Pi, then:

```bash
wishai chat my-ai
```

### Light engine (ONNX, without PyTorch)

Export once, on the Pi or on the PC:

```bash
wishai export my-ai --format onnx-int8
wishai chat my-ai --engine onnx
```

It starts faster. The ONNX export keeps no cache, so it is fast for short questions and gets slower than the normal engine as the conversation grows. Export again after each new training.

Measured on a Pi 4 (8 GB) with a 20 M model:

| Text length (tokens) | PyTorch | ONNX int8 |
|---|---:|---:|
| 20 | 8.5 tok/s | 36 tok/s |
| 100 | 8.5 tok/s | 9 tok/s |
| 220 | 7.7 tok/s | 4 tok/s |

## Keep the chat page on

```bash
mkdir -p ~/.config/systemd/user
cp scripts/wishai-chat.service ~/.config/systemd/user/
systemctl --user enable --now wishai-chat
sudo loginctl enable-linger "$USER"
```

The page only listens on the Pi itself. From your PC, open an SSH tunnel with the same user name, then go to <http://localhost:8764/ui/chat/index.html>:

```bash
ssh -L 8764:localhost:8764 user@raspberrypi.local
```

## Temperature

`wishai doctor` shows the processor temperature, and the training protection uses it. The Pi also slows itself down around 80 °C: a fan or a heat sink is strongly advised for trainings (without one, our Pi 4 reached 84 °C and slowed down).
