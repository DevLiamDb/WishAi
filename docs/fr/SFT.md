<div align="right">

[🇬🇧 English](../SFT.md) | 🇫🇷 Français

</div>

# 🎓 Affinage (SFT)

Une IA neuve ne fait que continuer des textes. **L'affinage** lui montre des exemples, le plus souvent des questions et des réponses, pour qu'elle apprenne à répondre. Il crée une nouvelle IA : celle de départ n'est pas modifiée. L'application ne propose pas d'affiner une IA déjà affinée.

## Lancer un affinage

- **Dans l'application** : ouvre **Affiner**, choisis l'IA de départ et les exemples (fournis, importés ou écrits dans la page), puis lance. Le tableau de bord suit l'entraînement, avec des réponses d'essai.
- **En une commande** : `.\wishai.bat sft mon-ia --data english_basics.json` ([détails](CLI.md#c-sft)).
- **Guidé dans le terminal** : `wish sft`.

Le résultat est rangé dans `model/<nom>/` (par défaut `<base>-sft`).

## Les fichiers d'exemples

Un fichier `.json` contenant une liste de questions et de réponses :

```json
[
  {"prompt": "Quelle est la couleur du ciel ?", "response": "Le ciel est bleu."},
  {"prompt": "Dis bonjour.", "response": "Bonjour !"}
]
```

Les noms `instruction` / `output`, `question` / `answer` et `input` / `output` sont aussi acceptés.

Un fichier sans questions fonctionne aussi : une liste de textes en `.json`, ou un `.txt` dont les textes sont séparés par une ligne vide. L'IA apprend alors ce style d'écriture, pas à répondre.

Affine dans la langue que ton IA a lue. Les fichiers du dossier [`examples/`](../../examples/) `english_basics.json` et `stories.json` sont en anglais.

## Les réglages automatiques

- **Étapes** : environ 8 passages sur les exemples, entre 100 et 2 000.
- **Batch** : 16 ou 8 si ta carte graphique le permet largement, sinon 4.
- **Vitesse d'apprentissage** : `1e-4`.
- **Arrêt** : en nombre d'étapes automatique, l'affinage s'arrête quand la val_loss ne s'améliore plus pendant 5 évaluations, après le plus petit des deux nombres : 200 étapes, ou un quart des étapes prévues.

## Pendant et après

- Les protections mémoire et température sont les mêmes qu'à l'entraînement, sauf qu'un arrêt critique ne relance pas tout seul : reprends depuis l'accueil ou avec `.\wishai.bat resume <nom>`.
- Un affinage interrompu se reprend depuis l'accueil, ou avec `.\wishai.bat resume <nom>`.
- À la fin, l'IA garde son meilleur moment. Si la fin est différente, tu choisis : le meilleur moment, la fin, ou les deux.

## Comment ça marche

- Des tokens spéciaux (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`) sont ajoutés au vocabulaire. Les poids déjà appris sont conservés.
- Questions et réponses : chaque exemple est lu seul et l'erreur ne compte que sur la réponse. Un exemple plus long que le contexte est coupé, ou ignoré si la question le remplit à elle seule.
- Texte seul : il est découpé en blocs de la taille du contexte, sans les tokens de question et réponse, et l'erreur compte sur tout le texte.

Pas de DPO ni de RLHF : seulement du SFT.

## Exporter l'IA affinée

Voir le [guide de l'export](EXPORT.md), qui donne aussi le format attendu par les autres outils.
