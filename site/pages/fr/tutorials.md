# Tutoriels

Des parcours courts, avec les commandes à copier. Le détail est dans le [guide](../../../docs/fr/README.md).

- **Première IA** Dans l'application, sans terminal.
- **Affinage** Pour que l'IA réponde.
- **Terminal** De zéro au chat avec `wishai`.
- **Export** Un fichier GGUF ou ONNX.

## Créer une première IA

1. [Télécharge](download.md) et ouvre WishAI.
2. Clique sur **Nouvelle IA**.
3. Choisis **MINI**, environ 21 M de paramètres.
4. Prends TinyStories, ou tes propres textes.
5. Lance l'entraînement et suis le tableau de bord.

Quand c'est fini, ouvre le chat. Une IA neuve continue ton texte. Pour qu'elle réponde, passe à l'affinage.

## Lui apprendre à répondre

1. Ouvre l'IA terminée, puis **Affiner**.
2. Choisis `english_basics.json` si elle a lu de l'anglais.
3. Lance l'affinage. L'IA de départ n'est pas modifiée.
4. Discute avec la nouvelle IA, dont le nom finit par `-sft`.

Le [guide d'affinage](../../../docs/fr/SFT.md) explique les fichiers d'exemples.

## Tout faire au terminal

Dans PowerShell, depuis le dossier de WishAI :

```powershell
.\wishai.bat check
.\wishai.bat download fr_wiki --mo 50
.\wishai.bat train mon-ia --size MINI --data data/fr/data.txt
.\wishai.bat chat mon-ia "Il était une fois"
```

Toutes les commandes sont sur la page [Ligne de commande](../../../docs/fr/CLI.md).

## Emporter l'IA

Dans l'application, ouvre l'IA et clique sur **Exporter**. Choisis GGUF pour llama.cpp ou Ollama, ONNX pour ton propre programme. Les tailles sont dans le [guide de l'export](../../../docs/fr/EXPORT.md).
