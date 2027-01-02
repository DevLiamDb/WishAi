<div align="right">

[🇬🇧 English](../COMPARISON.md) | 🇫🇷 Français

</div>

# 📊 Comparaison avec les alternatives

Vérifié en décembre 2026 (autres machines : janvier 2027), dans la documentation et le code de chaque projet. Ces outils n'ont pas tous le même but : WishAI est le plus simple, pas le plus puissant.

| Fonctionnalité | 🧠 WishAI | [nanoGPT](https://github.com/karpathy/nanoGPT) | [nanochat](https://github.com/karpathy/nanochat) | [LitGPT](https://github.com/Lightning-AI/litgpt) | [GPT-NeoX](https://github.com/EleutherAI/gpt-neox) | [Axolotl](https://github.com/axolotl-ai-cloud/axolotl) | [DeepSpeed](https://github.com/deepspeedai/DeepSpeed) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **But** | Apprendre sur ton PC | Apprendre par le code | Un petit ChatGPT, de A à Z | Recettes pour plus de 20 LLM | Milliards de paramètres | Affiner des LLM existants | Bibliothèque pour l'entraînement à grande échelle |
| **Systèmes** | Windows, Linux (bêta), macOS (bêta) | Linux, macOS | Linux, macOS | Linux, macOS, Windows | Linux (clusters) | Linux, macOS, Windows via WSL2 | Linux, Windows (en partie) |
| **État** | Actif | ⚠️ Obsolète, remplacé par nanochat | Actif | Actif | Actif | Actif | Actif |
| **Niveau** | Débutant | Développeur | Développeur | Ingénieur ML | Labo de recherche | Praticien ML | Ingénieur ML |
| **Tableau de bord d'entraînement** | ✅ Intégré | ⚠️ W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B | ⚠️ TensorBoard, W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B |
| **Page de chat** | ✅ | ❌ | ✅ | ❌ Terminal, API | ❌ Terminal | ⚠️ En option (Gradio) | ❌ |
| **Bibliothèque de textes** | ✅ 6 300 sources, 80 sélectionnées avec licence connue | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Si la mémoire manque** | ✅ Ralentit, met en pause, reprend | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ Offload à configurer |
| **Arrêt automatique (early stopping)** | ⚠️ Mode auto de `go.py` et affinage | ❌ | ❌ | ❌ | ❌ | ⚠️ En option | ❌ |
| **Affinage** | ✅ SFT | ⚠️ Basique | ✅ SFT, RL | ✅ SFT, LoRA | ✅ SFT, DPO | ✅ LoRA, DPO, RL | ⚠️ Avec ton propre code |
| **Export** | ✅ ONNX, GGUF (Int4 → FP32) | ❌ | ❌ | ⚠️ Hugging Face | ⚠️ Hugging Face | ✅ GGUF | ❌ |
| **Entraîner sur tes autres machines** | ✅ Bêta : Pi, Linux ou Mac, depuis ton PC par SSH | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ Clusters | ⚠️ À la main | ⚠️ Clusters |
| **Plusieurs GPU** | ❌ | ✅ | ✅ Une machine | ✅ | ✅ | ✅ | ✅ |
| **Entraînement en 4 ou 8 bits** | ❌ | ❌ | ⚠️ FP8 | ✅ | ⚠️ FP8 | ✅ | ✅ |

WishAI entraîne en précision mixte sur carte graphique (`bfloat16` ou `float16`) et en `float32` sur processeur, pas en 4 ou 8 bits. L'export en Int4 ou Int8 est décrit dans le [guide de l'export](EXPORT.md).

WishAI s'inspire beaucoup du moteur de **nanoGPT**.
