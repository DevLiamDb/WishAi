# SFT — Supervised Fine-Tuning

Transforme un modèle WishAI déjà pré-entraîné (qui complète du texte)
en modèle qui répond à des instructions.

Complètement séparé du pretraining : rien ici ne modifie
`src/nanogpt_bpe.py` ni le flux `./wish go` habituel.

## Utilisation

```bash
./wish sft
```

Le script te demande, dans l'ordre :
1. Quel modèle déjà entraîné utiliser comme base (`model/*/modele.pt`)
2. Quel dataset d'instructions utiliser (`SFT/datasets/*.json`)
3. Le nom du modèle final, le nombre d'étapes, le batch size, le learning rate

Résultat : `model/<nom>-sft/modele.pt` (+ `.safetensors`), utilisable
ensuite avec `./wish chat`.

## Format du dataset

Un fichier JSON, liste de paires prompt/réponse :

```json
[
  {"prompt": "Explique la photosynthèse en une phrase.",
   "response": "La photosynthèse transforme la lumière, l'eau et le CO2 en sucre et en oxygène."}
]
```

Mets ton propre fichier dans `SFT/datasets/` — `exemple.json` sert de modèle
et de test rapide pour vérifier que tout fonctionne.

## Comment ça marche techniquement

- 4 tokens spéciaux sont ajoutés au tokenizer s'ils n'existent pas déjà :
  `<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>` (ajoutés après le
  vocab BPE existant — n'affecte pas le pretraining).
- Si le vocabulaire s'agrandit, le modèle est reconstruit avec les
  nouvelles lignes d'embedding/sortie initialisées au hasard ; le reste
  des poids pré-entraînés est copié tel quel.
- Chaque exemple est encodé en séquence complète (pas de fenêtre
  aléatoire comme en pretraining) et complété par du padding jusqu'à
  `block_size`.
- La loss n'est calculée que sur la réponse : le prompt est masqué
  avec `ignore_index=-100` (voir `model.py`).
- Les mêmes protections RAM/VRAM/température qu'en pretraining
  s'appliquent (`core/protection_runtime.py`), avec reprise automatique
  sur checkpoint en cas d'arrêt.

## Ce qui n'est pas fait (pour plus tard)

- Pas de wizard interactif avancé (reprise de session, presets) —
  juste les questions essentielles.
- Pas de DPO / RLHF — uniquement du SFT pour l'instant.
- Pas d'exemple de texte pendant l'affinage : le tableau de bord (`index.html`)
  montre la progression et les courbes, mais pas ce que le modèle écrit.
