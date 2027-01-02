# Frequently asked questions

Short answers, before you open an issue.

- **Training** It can stop by itself: that is often normal.
- **Resume** A checkpoint lets you continue.
- **Texts** You can add your own.
- **Windows** The installer is not signed yet.

## Do Linux and macOS work?

Linux and macOS are in beta: they are not finished yet, and some things may not work perfectly. Windows is the most tried system. The Mac version is tested automatically on a virtual machine, not yet on a physical Mac.

## Which Linux distributions work?

Automated tests cover Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Rocky Linux 9, Arch Linux and openSUSE Tumbleweed, on the processor and from the command line. Graphics cards under Linux are not part of that test. Alpine is not supported.

## Training stopped on its own. Is it broken?

No. In the automatic mode of `python go.py`, it stops when the error has not fallen for 5 evaluations. Fine-tuning without a step count uses the same patience, after the smaller of 200 steps and a quarter of the planned steps.

## I want to resume a stopped run

From the home screen, or with `.\wishai.bat resume <name>`. See also the [guide](../../../README.md).

## The generated text looks random

That is normal at first. While the error is above 4, the AI is still learning the basics. Let it read longer, or give it more text.

## Can I add my own data?

Yes. In the app, open the text library to add `.txt` files or write your own. You can also place UTF-8 files in `data/en/` or `data/fr/`.

## I want to change the protection level

It is automatic, based on your RAM. To force one: `WISHAI_PROTECTION=max`, or `system/protection.json`. In the app: **Settings**. The [guide](../../../README.md) lists the 4 levels.

## Do I need to retrain the tokenizer?

No. WishAI detects the change and retrains it at the next training.

## Windows shows a warning

The installer is not signed yet. Check the SHA-256 fingerprint before you continue. The [Download](download.md) page gives the steps.

## Can I sell a model I trained?

On the WishAI side, yes: the Apache 2.0 license allows it. On the text side, it depends on what the AI read. Check the [source licenses](../../../docs/DATASETS.md).
