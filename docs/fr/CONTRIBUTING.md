<div align="right">

[🇬🇧 English](../CONTRIBUTING.md) | 🇫🇷 Français

</div>

# Contribuer à WishAI

Merci de vouloir améliorer WishAI ! Ce guide explique comment contribuer de manière efficace.

---

## Structure du projet

```
WishAi/
├── Start WishAI.bat   ← COMMENCE ICI (Windows : double-clic)
├── ui/                 ← ce que tu vois : les pages de l'application
│   ├── index.html      ← accueil et entraînement
│   ├── finetune/       ← affinage (SFT)
│   ├── chat/           ← discuter avec ton IA
│   ├── words/          ← carte des mots
│   ├── library/        ← bibliothèque de textes
│   ├── devices/        ← tes machines
│   ├── settings/       ← réglages
│   ├── home/           ← liste de tes IA
│   └── common/         ← couleurs, icônes, polices, animations
├── src/                ← le moteur en Python (entraînement, affinage, serveurs)
│   ├── core/           ← presets, protection, checkpoints, sécurité
│   └── languages/      ← traductions anglaises
├── app/                ← la fenêtre de bureau (Tauri)
├── installer/          ← construit WishAI-Setup
├── tools/              ← scripts internes, absents de WishAI-Setup
├── examples/           ← exemples de questions/réponses pour l'affinage
├── data/               ← tes textes d'entraînement (.txt)
├── model/              ← tes IA
├── wishai, wishai.bat  ← ligne de commande principale (docs/fr/CLI.md)
├── wish, wish.bat      ← raccourcis interactifs
├── scripts/            ← commandes du terminal
├── tests/              ← vérifications automatiques
├── docs/               ← documentation (version française : docs/fr/)
├── site/               ← site web, construit à partir de README.md et docs/
└── system/             ← fichiers créés pendant l'exécution, ne pas modifier
```

---

## Avant de coder

1. **Fork** le dépôt et clone ta fork localement.
2. Crée un **virtualenv** :
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # Linux, macOS
   ```
3. Installe les dépendances :
   ```bash
   python src/require.py
   ```
4. Crée une **branche** dédiée :
   ```bash
   git checkout -b fix/nom-du-bug
   # ou
   git checkout -b feat/nom-de-la-fonctionnalite
   ```

---

## Standards de code

- **Langue** : commentaires et noms de variables en **français** (convention du projet). Les pages visibles et la commande `wishai` suivent la langue choisie dans l'application. Les traductions sont dans `src/languages/`. Les messages d'erreur critiques peuvent être en anglais.
- **Encodage** : UTF-8 partout. Évite les emojis dans les f-strings et les dicts Python (risque de troncature par certains éditeurs).
- **Imports** : pas de dépendances externes non listées dans `require.py`. Si tu en ajoutes une, mets-la à jour. Ajoute-la aussi à `requirements.txt` et `installer/versions.txt`.
- **Style** : pas de linter imposé, mais reste cohérent avec le code existant (4 espaces, pas de trailing whitespace).
- **Checkpoints** : un entraînement est sauvegardé au moins toutes les 5 minutes pour pouvoir être repris. Le modèle terminé est `modele.safetensors`.

---

## Zones sensibles

| Fichier | Attention |
|---|---|
| `model.py` | Tout changement d'architecture **casse la compatibilité** avec les modèles existants. Documente clairement. Renommer une couche casse aussi la table des noms GGUF dans `exporter.py`. |
| `tokenizer.py` | Le BPE doit rester reproductible (même seed → même vocab). |
| `train.py` / `core/*.py` | Les sections Unicode (em dash, emojis) peuvent tronquer le fichier avec certains outils. Utilise du bash/heredoc pour les éditer. La boucle d'entraînement vit dans `train.py` ; la logique matériel/config/données/checkpoint vit dans `core/` — vérifie les deux avant de supposer où se trouve quelque chose. |
| `monitor.py` | Le port est désormais dynamique (`system/monitor_port.json`). Ne hardcode plus de port. |
| `require.py` | La détection de venv et le lock file sont intentionnels. |
| `system/` | Les fichiers de ce dossier sont créés pendant l'exécution. Ne les modifie pas à la main. |

---

## Faire une Pull Request

1. Lance les tests :
   ```bash
   python -m unittest discover -s tests
   ```
2. Lance un entraînement rapide pour vérifier que rien ne casse :
   ```bash
   python scripts/quick.py
   ```
3. Décris dans la PR :
   - **Quoi** : ce que tu changes
   - **Pourquoi** : le problème que ça résout
   - **Comment tester** : les étapes pour vérifier que ça marche

Sur GitHub, chaque pull request relance aussi les tests unitaires. Un changement du moteur, de la ligne de commande ou de l'installateur lance un test complet Linux et macOS, et un essai d'installation sur 8 distributions Linux (`tests/distro_linux.sh`).

---

## Publier une version (responsable du projet)

1. Mets la même version dans `app/Cargo.toml` et `app/tauri.conf.json`, et écris sa section dans les deux changelogs.
2. Fusionne dans `main`, puis pousse le tag :
   ```bash
   git tag vX.Y.Z
   git push origin vX.Y.Z
   ```
3. GitHub lance les tests, construit `WishAI-Setup`, l'essaie, et prépare un **brouillon** dans Releases. Relis-le, puis appuie sur **Publish**.

Pour construire l'installateur sur ton PC ([NSIS 3](https://nsis.sourceforge.io) et [uv](https://docs.astral.sh/uv/) nécessaires) : `cargo build --release` dans `app/`, puis `python installer/build_installer.py --uv chemin/vers/uv.exe`. Le résultat va dans `dist/`.

---

## Idées de contributions bienvenues

- Nouveaux presets GPU pour les cartes Windows (RTX 4090, et d'autres)
- Support multi-GPU (`torch.nn.DataParallel`)
- Export Hugging Face (config.json + tokenizer HF)
- Essayer la bêta Linux et macOS, surtout sur un vrai Mac
- Garder la documentation française et anglaise alignée

---

## Questions ?

Ouvre une **issue** avant de commencer un gros chantier. Ça évite les doublons et permet de s'aligner sur la direction du projet.
