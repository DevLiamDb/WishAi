<div align="right">

[🇬🇧 English](../EXPORT.md) | 🇫🇷 Français

</div>

# 📦 Exporter ton IA (GGUF et ONNX)

Transforme une IA en un fichier que d'autres outils savent lire. WishAI n'en a pas besoin : son chat lit l'IA directement.

## Comment faire

- **Dans l'application :** ouvre une IA, clique sur **Exporter**, choisis un format. **Ouvrir le dossier** montre le fichier.
- **Dans un terminal**, depuis le dossier WishAI :

```powershell
.\wish export <nom_du_modele> gguf-q4_0 onnx-int8
```

Tu peux passer plusieurs formats. Sans format, tu obtiens `gguf-f32` et `onnx-fp32`. `wishai export <nom_du_modele> --format gguf-q4_0` fait de même pour un format (`--ollama` écrit aussi un Modelfile Ollama).

## Les formats

| Format | Précision | Taille pour MINI (~21M) | En bref |
|--------|-----------|-------------------------|---------|
| `gguf-q4_0` | GGUF Int4 | 12 Mo | Le plus léger |
| `gguf-q8_0` | GGUF Int8 | 22 Mo | Léger, proche de l'original |
| `gguf-f16` | GGUF FP16 | 42 Mo | Moitié moins lourd, sans perte visible |
| `gguf-f32` | GGUF FP32 | 83 Mo | Précision d'origine |
| `onnx-int4` | ONNX Int4 | 19 Mo | Le plus léger |
| `onnx-int8` | ONNX Int8 | 21 Mo | Léger, proche de l'original |
| `onnx-fp16` | ONNX FP16 | 42 Mo | Moitié moins lourd, sans perte visible |
| `onnx-fp32` | ONNX FP32 | 83 Mo | Précision d'origine |

Mesurées sur un modèle MINI avec un vocabulaire de 4 000 jetons. Avant l'export, l'application affiche une estimation.

**GGUF Int4 et Int8** demandent une largeur (`n_embd`) multiple de 32. Toutes les tailles proposées conviennent. Avec une autre largeur choisie en mode Avancé, prends `gguf-f16`.

## Ce que tu obtiens

Les fichiers vont dans `model/<nom_du_modele>/export/`, sous le nom `<nom_du_modele>-<précision>.gguf` ou `.onnx`.

- **GGUF** : un seul fichier, tokenizer compris.
- **ONNX** : le modèle, avec `tokenizer.json` à côté. Il reçoit `input_ids` et rend `logits` : la boucle qui écrit le texte est à faire dans ton programme.

## À savoir

- llama.cpp et Ollama découpent ta question un peu autrement que WishAI, les réponses du fichier GGUF peuvent donc être moins bonnes.
- Une IA affinée attend cette suite de jetons, sans espace ni retour à la ligne ajouté : `<|prompt|>`, ta question, `<|response|>`. Elle finit sa réponse par `<|end|>`. Aucun modèle de conversation n'est écrit dans le fichier : ton outil doit construire cette suite.
- Un message de module manquant signale une installation incomplète : relance l'installateur (depuis le code source : `python src/require.py`).
