<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/COMPARISON.md)

</div>

# 📊 Comparison with alternatives

Checked in December 2026, from each project's own documentation and code. These tools do not all have the same goal: WishAI is the simplest, not the most powerful.

| Feature | 🧠 WishAI | [nanoGPT](https://github.com/karpathy/nanoGPT) | [nanochat](https://github.com/karpathy/nanochat) | [LitGPT](https://github.com/Lightning-AI/litgpt) | [GPT-NeoX](https://github.com/EleutherAI/gpt-neox) | [Axolotl](https://github.com/axolotl-ai-cloud/axolotl) | [DeepSpeed](https://github.com/deepspeedai/DeepSpeed) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Goal** | Learn on your PC | Learn from the code | Small ChatGPT, end to end | Recipes for 20+ LLMs | Billions of parameters | Fine-tune existing LLMs | Library for large-scale training |
| **Systems** | Windows, Linux (beta), macOS (beta) | Linux, macOS | Linux, macOS | Linux, macOS, Windows | Linux (clusters) | Linux, macOS, Windows via WSL2 | Linux, Windows (partial) |
| **State** | Active | ⚠️ Deprecated, replaced by nanochat | Active | Active | Active | Active | Active |
| **Level** | Beginner | Developer | Developer | ML engineer | Research lab | ML practitioner | ML engineer |
| **Training dashboard** | ✅ Built in | ⚠️ W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B | ⚠️ TensorBoard, W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B |
| **Chat page** | ✅ | ❌ | ✅ | ❌ Terminal, API | ❌ Terminal | ⚠️ Option (Gradio) | ❌ |
| **Text library** | ✅ 6,300 sources, 80 selected with a known license | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **If memory runs short** | ✅ Slows, pauses, resumes | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ By hand | ⚠️ Offload to set up |
| **Early stopping** | ⚠️ `go.py` auto mode and fine-tuning | ❌ | ❌ | ❌ | ❌ | ⚠️ Option | ❌ |
| **Fine-tuning** | ✅ SFT | ⚠️ Basic | ✅ SFT, RL | ✅ SFT, LoRA | ✅ SFT, DPO | ✅ LoRA, DPO, RL | ⚠️ With your own code |
| **Export** | ✅ ONNX, GGUF (Int4 → FP32) | ❌ | ❌ | ⚠️ Hugging Face | ⚠️ Hugging Face | ✅ GGUF | ❌ |
| **Several GPUs** | ❌ | ✅ | ✅ One machine | ✅ | ✅ | ✅ | ✅ |
| **4 or 8-bit training** | ❌ | ❌ | ⚠️ FP8 | ✅ | ⚠️ FP8 | ✅ | ✅ |

WishAI trains in full precision. Export to Int4 or Int8 is described in the [export guide](EXPORT.md).

WishAI is inspired a lot by the **nanoGPT** engine.
