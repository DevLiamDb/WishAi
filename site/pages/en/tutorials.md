# Tutorials

Short paths, with commands to copy. The details are in the [guide](../../../README.md).

- **First AI** In the app, without a terminal.
- **Fine-tuning** So the AI answers.
- **Terminal** From zero to chat with `wishai`.
- **Export** A GGUF or ONNX file.

## Create a first AI

1. [Download](download.md) and open WishAI.
2. Click **New AI**.
3. Choose **MINI**, about 21M parameters.
4. Pick TinyStories, or your own texts.
5. Start training and follow the dashboard.

When it finishes, open the chat. A new AI continues your text. To make it answer, go on to fine-tuning.

## Teach it to answer

1. Open the finished AI, then **Fine-tune**.
2. Choose `english_basics.json` if it read English.
3. Start fine-tuning. The original AI is not modified.
4. Chat with the new AI, whose name ends with `-sft`.

The [fine-tuning guide](../../../docs/SFT.md) explains the example files.

## Do it all in the terminal

In PowerShell, from the WishAI folder:

```powershell
.\wishai.bat check
.\wishai.bat download en_wiki --mo 50
.\wishai.bat train my-ai --size MINI
.\wishai.bat chat my-ai "Once upon a time"
```

Every command is on the [Command line](../../../docs/CLI.md) page.

## Take the AI with you

In the app, open the AI and click **Export**. Choose GGUF for llama.cpp or Ollama, ONNX for your own program. Sizes are in the [export guide](../../../docs/EXPORT.md).
