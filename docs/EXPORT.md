<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/EXPORT.md)

</div>

# 📦 Export your AI (GGUF and ONNX)

Turn an AI into a file that other tools can read. WishAI itself does not need it: its chat reads the AI directly.

## How

- **In the app:** open an AI, click **Export**, choose a format. **Open folder** shows the file.
- **In a terminal**, from the WishAI folder:

```powershell
.\wish export <model_name> gguf-q4_0 onnx-int8
```

You can pass several formats. With no format, you get `gguf-f32` and `onnx-fp32`. `wishai export <model_name> --format gguf-q4_0` does the same for one format (`--ollama` also writes an Ollama Modelfile).

## Formats

| Format | Precision | Size for MINI (~21M) | In short |
|--------|-----------|----------------------|----------|
| `gguf-q4_0` | GGUF Int4 | 12 MB | The lightest |
| `gguf-q8_0` | GGUF Int8 | 22 MB | Light, close to the original |
| `gguf-f16` | GGUF FP16 | 42 MB | Half the weight, no visible loss |
| `gguf-f32` | GGUF FP32 | 83 MB | Original precision |
| `onnx-int4` | ONNX Int4 | 19 MB | The lightest |
| `onnx-int8` | ONNX Int8 | 21 MB | Light, close to the original |
| `onnx-fp16` | ONNX FP16 | 42 MB | Half the weight, no visible loss |
| `onnx-fp32` | ONNX FP32 | 83 MB | Original precision |

Measured on a MINI model with a 4,000-token vocabulary. Before the export, the app shows an estimate.

**GGUF Int4 and Int8** need a width (`n_embd`) that is a multiple of 32. Every preset fits. With another width chosen in Advanced mode, use `gguf-f16`.

## What you get

Files go to `model/<model_name>/export/`, named `<model_name>-<precision>.gguf` or `.onnx`.

- **GGUF**: one file, tokenizer included.
- **ONNX**: the model, plus `tokenizer.json` next to it. It takes `input_ids` and returns `logits`: the loop that writes the text is up to your program.

## Good to know

- llama.cpp and Ollama split your prompt a little differently than WishAI does, so answers from the GGUF file may be worse.
- A fine-tuned AI expects this sequence of tokens, without added spaces or line breaks: `<|prompt|>`, your question, `<|response|>`. It ends its answer with `<|end|>`. No chat template is written in the file: your tool must build this sequence.
- A missing module message means an incomplete installation: run the installer again (from the source code: `python src/require.py`).
