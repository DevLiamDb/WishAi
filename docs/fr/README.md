<div align="right">

[🇬🇧 English](../../README.md) | 🇫🇷 Français

</div>

<div align="center">

<img src="../../assets/banner.png" alt="WishAI" width="100%" />

<h3>Crée, entraîne et affine ta propre IA. Sur ton PC.</h3>

[![Version](https://img.shields.io/badge/Version-1.6.0-368AFD)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-31210/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/get-started/locally/)
![GPU](https://img.shields.io/badge/GPU-CUDA%20%7C%20CPU-76b900?logo=nvidia&logoColor=white)
![OS](https://img.shields.io/badge/OS-Windows-0078D4)
[![Tests](https://img.shields.io/badge/Tests-184_r%C3%A9ussis-brightgreen)](../../tests/)
[![Licence](https://img.shields.io/badge/Licence-Apache%202.0-8b5cf6)](../../LICENSE)

**nanochat, c'est bien. Mais sa recette principale demande 8 gros GPU, tu entraînes depuis le terminal, et tu règles la mémoire à la main.**

**WishAI tourne sur ton PC, avec un tableau de bord en direct et une protection automatique.**

<p>
  <a href="#demarrer">Démarrer</a> •
  <a href="#creer">Créer</a> •
  <a href="#tableau">Tableau de bord</a> •
  <a href="#sft">Affiner et discuter</a> •
  <a href="#carte">Carte des mots</a> •
  <a href="#bibliotheque">Bibliothèque</a> •
  <a href="#cli">Ligne de commande</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#faq">FAQ</a>
</p>

<a href="../../assets/video/Francais/trailer_wishai.mp4"><img src="../../assets/video/Francais/trailer_apercu.webp" alt="Aperçu du trailer de WishAI" width="100%" /></a>

**[▶ Regarder le trailer de WishAI](../../assets/video/Francais/trailer_wishai.mp4)** (1 min, 1080p, avec musique)

*Construit par Liam — avec l'aide de l'IA.*

</div>

---

> **WishAI** est une application locale pour **créer** un petit modèle de langage à partir de zéro, **le regarder apprendre**, **lui apprendre à répondre**, **discuter avec lui** et **l'exporter** (ONNX / GGUF). Tes modèles, tes textes et tes conversations restent sur ta machine.

<div align="center">
<table>
<tr>
<td align="center" width="16.6%"><b>🖥️ Application</b><br><sub>Un double-clic<br>sous Windows</sub></td>
<td align="center" width="16.6%"><b>📊 Suivi en direct</b><br><sub>Progression, santé<br>et bilan clair</sub></td>
<td align="center" width="16.6%"><b>🛡️ Protection auto</b><br><sub>RAM, VRAM, chaleur<br>et reprise seule</sub></td>
<td align="center" width="16.6%"><b>📚 Bibliothèque</b><br><sub>Plus de 6 000 sources<br>avec leur licence</sub></td>
<td align="center" width="16.6%"><b>🎓 Affinage</b><br><sub>Fais d'un modèle<br>un assistant (SFT)</sub></td>
<td align="center" width="16.6%"><b>🧰 Terminal</b><br><sub>Tout faire avec<br>la commande <code>wishai</code></sub></td>
</tr>
</table>
</div>

<a id="demarrer"></a>
## 🚀 Démarrer en 3 étapes (Windows)

1. Télécharge **`WishAI-Setup`** depuis la [dernière version](https://github.com/DevLiamDb/WishAi/releases/latest).
2. Ouvre-le et choisis **français** ou **anglais**. Il installe tout, Python compris, sans droits administrateur.
3. Ouvre **WishAI** depuis le menu Démarrer.

L'installateur télécharge ses composants : prévois environ 2,5 Go avec une carte NVIDIA. Il n'est pas encore signé, donc Windows peut afficher « Windows a protégé votre ordinateur » : **Informations complémentaires**, puis **Exécuter quand même**.

Appuie ensuite sur **Nouvelle IA** pour créer ton premier modèle. L'interface est en français ou en anglais : l'installateur te le demande, et **FR / EN** en haut de l'accueil la change.

<div align="center">
<img src="../../assets/images/Francais/screenshot_home.png" alt="Accueil de WishAI : chaque IA dans un carré de couleur" width="92%" />
<br>
<sub><i>L'accueil : toutes tes IA au même endroit. Les noms affichés sont des exemples.</i></sub>
</div>

<details>
<summary><b>Windows, sans l'installateur</b></summary>
<br>

1. Installe [Python 3.12](https://www.python.org/downloads/release/python-31210/) en cochant **Add python.exe to PATH**.
2. Télécharge WishAI : bouton vert **Code**, puis **Download ZIP**, et décompresse le dossier.
3. Double-clique sur **`Lancer WishAI.bat`**. Le premier lancement installe ce qui manque.

</details>

<details>
<summary><b>Windows, depuis un terminal</b></summary>
<br>

Il te faut **Python 3.11 ou 3.12**, **pip** et **git**. WishAI n'est testé que sur Windows pour l'instant.

```bash
git clone https://github.com/DevLiamDb/WishAi
cd WishAi
python go.py
```

`go.py` installe les dépendances, prépare le tokenizer, ouvre le tableau de bord et lance l'entraînement, après quelques questions. Pour n'en avoir aucune et entraîner un modèle d'environ 20 M sur TinyStories, utilise `python scripts/quick.py`.

**GPU :** avec une carte NVIDIA, `src/require.py` choisit la bonne version de PyTorch (pour l'imposer : `WISHAI_TORCH_INDEX=cu126`). Sans GPU, WishAI tourne sur le processeur, lentement : choisis la plus petite taille.

</details>

---

<a id="creer"></a>
## 🧠 Crée ton IA

<table>
<tr>
<td width="46%" valign="top">

Appuie sur **Nouvelle IA**, puis choisis :

- **sa taille**, de 2 à 43 millions de paramètres
- **les textes** qu'elle va lire
- **sa couleur et son nom**

WishAI estime la durée sur **ton** PC et te dit avant de commencer si ça passe sur ta carte graphique : 🟢 ça passe, 🟡 c'est juste, 🔴 impossible.

Le mode **Avancé** ouvre tous les réglages : couches, largeur, têtes, contexte, batch, dropout, vitesse d'apprentissage et nombre de lectures.

Tu peux mettre en **pause**, fermer la fenêtre et revenir : l'entraînement continue derrière une icône près de l'horloge. Un entraînement interrompu peut être repris.

</td>
<td width="54%" valign="middle" align="center">
<img src="../../assets/images/Francais/screenshot_create.png" alt="Création d'une IA : taille, textes, durée estimée, couleur et nom" width="100%" />
</td>
</tr>
</table>

---

<a id="tableau"></a>
## 📊 Regarde-la apprendre

<div align="center">
<img src="../../assets/images/Francais/screenshot_dashboard.png" alt="Tableau de bord de WishAI pendant un entraînement" width="92%" />
<br>
<sub><i>Exemple d'entraînement, sur un portable avec une RTX 3050 Ti</i></sub>
</div>

- **Un état clair** : est-ce que tout va bien, et combien de temps reste-t-il ?
- **Ce qu'elle écrit en ce moment** : un essai à chaque test, de plus en plus lisible.
- **Un bilan en mots simples** : apprend-elle bien, apprend-elle par cœur, que faire ?
- **Le détail si tu le veux** : courbes d'erreur, comparaison des modèles, vitesse, mémoire, température et journal.
- **Une protection automatique** : si le PC manque de mémoire ou chauffe trop, WishAI ralentit, se met en pause, ou sauvegarde puis reprend plus tard.

À la fin, tu choisis l'état à garder : le meilleur moment, la fin, ou les deux.

---

<a id="sft"></a>
## 🎓 Affine-la, puis discute

Une IA neuve ne fait que continuer des textes. **L'affinage (SFT)** lui montre des questions et des réponses, pour qu'elle apprenne à répondre.

<table>
<tr>
<td width="50%" valign="top" align="center">
<img src="../../assets/images/Francais/screenshot_finetune.png" alt="Page d'affinage : IA de départ, exemples et résumé" width="100%" />
<sub><b>Affiner</b> : choisis une IA, des exemples, et lance. L'IA de départ n'est pas modifiée.</sub>
</td>
<td width="50%" valign="top" align="center">
<img src="../../assets/images/Francais/screenshot_chat.png" alt="Chat local avec un modèle affiné" width="100%" />
<sub><b>Discuter</b> : vraies réponses d'un modèle de 20 M affiné sur 250 exemples.</sub>
</td>
</tr>
</table>

- **Tes exemples** : prends ceux du dossier [`exemples/`](../../exemples/), importe un `.json` ou un `.txt`, ou écris-les dans la page.
- **Réglages automatiques** : le nombre d'étapes et le batch s'adaptent à tes exemples et à ta carte graphique.
- **Chat** : la réponse s'affiche au fur et à mesure, l'historique reste dans ton navigateur, et tu peux copier, régénérer ou changer de modèle.

Ce sont de petits modèles : parfaits pour comprendre comment une IA fonctionne, pas pour remplacer ChatGPT.

---

<a id="carte"></a>
## ✨ Vois les mots qu'elle connaît

<div align="center">
<img src="../../assets/images/Francais/screenshot_wordmap.png" alt="Carte des mots : chaque point de lumière est un mot, coloré par groupe" width="100%" />
</div>

Chaque lumière est un mot. Plus deux mots sont proches, plus l'IA les trouve semblables. Zoome, cherche, filtre, ou clique sur un mot pour voir ses voisins. Pas besoin d'Internet.

---

<a id="bibliotheque"></a>
## 📚 Choisis ce qu'elle lit

<table>
<tr>
<td width="54%" valign="middle" align="center">
<img src="../../assets/images/Francais/screenshot_library.png" alt="Bibliothèque de textes, avec cartes et filtres" width="100%" />
</td>
<td width="46%" valign="top">

- **Un catalogue de plus de 6 000 sources**, dont **[109 sélectionnées](DATASETS.md)**
- **La recherche HuggingFace et GitHub**
- **Des filtres** par domaine, langue, éditeur et usage (personnel ou commercial)
- **La licence affichée** : une source sans licence connue ne se télécharge pas, et les crédits sont notés pour toi dans `data/CREDITS.md`
- **Tes propres textes** : ajoute des `.txt` ou écris-les dans l'application, ou mets des fichiers UTF-8 dans `data/en/` ou `data/fr/`

Les licences sont celles déclarées par les auteurs. Vérifie-les avant de publier ou de vendre un modèle.

</td>
</tr>
</table>

---

<a id="cli"></a>
## 🧰 Tout faire depuis le terminal

<div align="center">
<img src="../../assets/images/Francais/cli.png" alt="Terminal Windows avec des commandes wishai" width="92%" />
<br>
<sub><i>De vraies commandes, sur un vrai modèle.</i></sub>
</div>

<br>

```bash
wishai                                              # tout voir : PC, modèles, textes
wishai train mon-ia --size MINI                     # créer et entraîner
wishai sft mon-ia --data english_basics.json        # lui apprendre à répondre
wishai chat mon-ia-sft "What is a flower?"          # lui poser une question
wishai status                                       # où en est l'entraînement ?
```

`wishai` ne pose jamais de question et répond en JSON avec `--json` : un script ou une IA peut donc s'en servir. Depuis le dossier de WishAI, tape `.\wishai` dans PowerShell ou `wishai` dans cmd.

👉 **[Guide complet de la ligne de commande](CLI.md)** : chaque commande, chaque option, les codes de sortie et les raccourcis interactifs `wish`.

---

## 📦 Exporter (ONNX et GGUF)

```bash
.\wish export <nom_du_modele> gguf-q4_0 onnx-int8
```

Dans l'application, ouvre une IA et clique sur **Exporter**. Formats : GGUF et ONNX, chacun en Int4, Int8, FP16 ou FP32. Les fichiers vont dans `model/<nom_du_modele>/export/`. llama.cpp et Ollama découpent ta question un peu autrement que WishAI : les réponses du GGUF peuvent donc être moins bonnes. Chaque entraînement enregistre aussi `modele.pt` et `modele.safetensors`.

---

<a id="architecture"></a>
## 🔬 Architecture

<div align="center">
<img src="../../assets/images/Francais/architecture.png" alt="Les étapes de WishAI, des textes à l'export" width="100%" />
</div>

<br>

### Les tailles

| Taille | Nom dans l'application | Paramètres | Carte graphique conseillée |
|--------|------------------------|------------|----------------------------|
| **NANO** | Très petite | ~2 M | Aucune, ou moins de 4 Go |
| **SMALL** | Petite | ~7 M | 4 à 6 Go |
| **MINI** | Normale *(par défaut)* | ~21 M | 4 à 8 Go |
| **MEDIUM** | Grande | ~43 M | 6 à 8 Go |
| **LARGE** | `.\wish go` seulement | ~119 M | 12 Go ou plus |

Compté avec un vocabulaire de 4 000 tokens. `.\wish go` propose NANO, SMALL, MEDIUM, LARGE et une taille sur mesure.

### Lire l'erreur (val loss)

| Val Loss | Perplexité | Ce que ça veut dire |
|----------|-----------|---------------------|
| > 5.0 | > 148 | L'IA apprend les bases |
| 3.0 – 5.0 | 20 – 148 | Ça progresse |
| 2.0 – 3.0 | 7 – 20 | Le texte commence à être cohérent |
| < 2.0 | < 7 | Phrases claires sur des textes simples |

> Compare ces valeurs seulement entre des modèles qui ont le même tokenizer et le même genre de textes. Elles ne se comparent pas à GPT-2 ni à d'autres projets.
>
> Si `val_loss` monte alors que `train_loss` descend : **overfitting** — l'IA mémorise au lieu de comprendre. Solution : augmente `dropout` ou ajoute des données.

👉 **[Guide complet des paramètres](PARAMETRES.md)**

---

## 🧪 Tests

```bash
python -m unittest discover -s tests
```

**184 tests**, sur le processeur et sans téléchargement. Ils couvrent le tokenizer, le modèle, l'affinage, la ligne de commande, la sécurité des serveurs locaux, la protection du matériel et la reprise. GitHub les relance à chaque push et pull request ([`tests.yml`](../../.github/workflows/tests.yml)).

---

<details>
<summary><b>📊 Comparaison avec les alternatives</b></summary>
<br>

Vérifié en décembre 2026, dans la documentation et le code de chaque projet. Ces outils n'ont pas tous le même but : WishAI est le plus simple, pas le plus puissant.

| Fonctionnalité | 🧠 WishAI | [nanoGPT](https://github.com/karpathy/nanoGPT) | [nanochat](https://github.com/karpathy/nanochat) | [LitGPT](https://github.com/Lightning-AI/litgpt) | [GPT-NeoX](https://github.com/EleutherAI/gpt-neox) | [Axolotl](https://github.com/axolotl-ai-cloud/axolotl) | [DeepSpeed](https://github.com/deepspeedai/DeepSpeed) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **But** | Apprendre sur ton PC | Apprendre par le code | Un petit ChatGPT, de A à Z | Recettes pour plus de 20 LLM | Milliards de paramètres | Affiner des LLM existants | Bibliothèque pour l'entraînement à grande échelle |
| **État** | Actif | ⚠️ Obsolète, remplacé par nanochat | Actif | Actif | Actif | Actif | Actif |
| **Niveau** | Débutant | Développeur | Développeur | Ingénieur ML | Labo de recherche | Praticien ML | Ingénieur ML |
| **Tableau de bord d'entraînement** | ✅ Intégré | ⚠️ W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B | ⚠️ TensorBoard, W&B | ⚠️ W&B | ⚠️ TensorBoard, W&B |
| **Page de chat** | ✅ | ❌ | ✅ | ❌ Terminal, API | ❌ Terminal | ⚠️ En option (Gradio) | ❌ |
| **Bibliothèque de textes** | ✅ Plus de 6 000, avec licences | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Si la mémoire manque** | ✅ Ralentit, met en pause, reprend | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ À la main | ⚠️ Offload à configurer |
| **Arrêt automatique (early stopping)** | ✅ Automatique | ❌ | ❌ | ❌ | ❌ | ⚠️ En option | ❌ |
| **Affinage** | ✅ SFT | ⚠️ Basique | ✅ SFT, RL | ✅ SFT, LoRA | ✅ SFT, DPO | ✅ LoRA, DPO, RL | ⚠️ Avec ton propre code |
| **Export** | ✅ ONNX, GGUF | ❌ | ❌ | ⚠️ Hugging Face | ⚠️ Hugging Face | ✅ GGUF | ❌ |
| **Plusieurs GPU** | ❌ | ✅ | ✅ Une machine | ✅ | ✅ | ✅ | ✅ |
| **4 ou 8 bits** | ❌ | ❌ | ⚠️ FP8 | ✅ | ⚠️ FP8 | ✅ | ✅ |

WishAI s'inspire beaucoup du moteur de **nanoGPT**.

</details>

<details>
<summary><b>🛡️ Protections automatiques — la feature que personne n'a</b></summary>
<br>

Ton PC ne peut pas mourir pendant l'entraînement. Le niveau de protection est choisi **automatiquement selon ta RAM totale** (≥ 30 Go → Minim, ≥ 15 Go → Standard, ≥ 7,5 Go → Protection, sinon Max). Pour le forcer : variable d'environnement `WISHAI_PROTECTION` (`minim`, `standard`, `protection`, `max`) ou fichier `system/protection.json` contenant `{"niveau": "protection"}`. Dans l'application, il se choisit dans **Réglages**, où tu peux aussi enregistrer ton jeton HuggingFace.

**4 niveaux disponibles**

| Niveau | Pour qui | Alerte RAM | Pause RAM | Critique RAM / °C |
|--------|----------|-----------|-----------|-------------------|
| **Minim** | Machine puissante (≥ 30 Go) | 85% | 90% | 95% / 90°C |
| **Standard** ← défaut | 16–32 Go | 75% | 82% | 92% / 90°C |
| **Protection** | PC moyen ou laptop (8–16 Go) | 70% | 78% | 85% / 90°C |
| **Max** | PC ancien ou très limité (< 8 Go) | 60% | 70% | 80% / 89°C |

**3 phases par niveau**

| Phase | Déclencheur | Ce qui se passe |
|-------|------------|-----------------|
| **1 — Alerte** | RAM dépasse le seuil alerte | Message console + ralentissement automatique entre chaque itération |
| **2 — Pause** | RAM dépasse le seuil pause | L'entraînement se met en pause et attend en mémoire. `monitor.py` surveille et envoie le signal de reprise dès que la RAM redescend |
| **3 — Critique** | RAM ou température dépasse le seuil critique | Checkpoint sauvegardé, arrêt propre (code de sortie 3). `monitor.py` surveille RAM/température et écrit `reprendre` dès que c'est sûr ; `go.py` (ou `quick.py`) l'attend, puis relance avec `--resume` depuis le checkpoint (8 relances automatiques max) |

**Autres protections toujours actives**

| Situation | Ce qui se passe |
|-----------|----------------|
| VRAM > 85% | Arrêt propre + sauvegarde |
| Ctrl+C | Arrêt propre + sauvegarde |
| PC qui s'éteint | Checkpoint au moins toutes les 5 minutes, à reprendre ensuite |

Pour changer de niveau : définis `WISHAI_PROTECTION` ou édite `system/protection.json` (supprime le fichier pour revenir à l'automatique).

</details>

<details>
<summary><b>🔬 Architecture Transformer</b></summary>
<br>

```
[Tokens d'entrée]
       ↓
 Token Embedding  (+ RoPE appliqué dans l'attention)
       ↓
┌──────────────────────────────────────┐
│  × N couches (4 à 16 selon preset)   │
│                                      │
│  RMSNorm → Multi-Head Attention      │  ← RoPE fait tourner Q et K par position
│          + connexion résiduelle      │
│                                      │
│  RMSNorm → SwiGLU Feed-Forward (8/3×)│  ← SiLU(gate) × up → down
│          + connexion résiduelle      │
└──────────────────────────────────────┘
       ↓
  RMSNorm → Linear → Softmax → Token prédit
```

Architecture style LLaMA/Mistral (RoPE + RMSNorm + SwiGLU). Tout est commenté ligne par ligne dans le code.

</details>

<details>
<summary><b>🗂️ Structure des fichiers</b></summary>
<br>

```
WishAi/
├── Lancer WishAI.bat   ← COMMENCE ICI (Windows : double-clic)
├── ui/                 ← ce que tu vois : les pages de l'application
│   ├── index.html      ← accueil et entraînement
│   ├── affiner/        ← affinage (SFT)
│   ├── chat/           ← discuter avec ton IA
│   ├── mots/           ← carte des mots
│   ├── donnees/        ← bibliothèque de textes
│   ├── accueil/        ← liste de tes IA
│   └── commun/         ← couleurs, icônes, polices, animations
├── src/                ← le moteur en Python (entraînement, affinage, serveurs)
├── app/                ← la fenêtre de bureau (Tauri)
├── installateur/       ← construit WishAI-Setup
├── outils/             ← scripts internes, absents de WishAI-Setup
├── exemples/           ← exemples de questions/réponses pour l'affinage
├── data/               ← tes textes d'entraînement (.txt)
├── model/              ← tes IA
├── wishai, wishai.bat  ← ligne de commande principale (docs/fr/CLI.md)
├── wish, wish.bat      ← raccourcis interactifs
├── scripts/            ← commandes du terminal
├── tests/              ← vérifications automatiques
├── docs/               ← documentation (version française : docs/fr/)
└── system/             ← fichiers créés pendant l'exécution, ne pas modifier
```

</details>

<details>
<summary><b>⚙️ Architecture interne — comment les composants communiquent</b></summary>
<br>

Quand tu lances `python go.py`, trois processus démarrent :

```
go.py (chef d'orchestre)
  ├── monitor.py        → port auto  (métriques système en temps réel)
  ├── dashboard.py      → port auto  (sert les pages de ui/ + API REST)
  └── nanogpt_bpe.py   → terminal   (l'entraînement lui-même)
```

**`dashboard.py` — serveur HTTP complet**

| Route | Méthode | Description |
|-------|---------|-------------|
| `/ui/index.html` | GET | Accueil et tableau de bord |
| `/ui/donnees/library.html` | GET | Bibliothèque de textes |
| `/api/ping` | GET | Vérifie que le serveur est en ligne |
| `/api/events` | GET | Flux SSE — logs d'entraînement + session + métriques système |
| `/api/models` | GET | Historiques de tous les modèles pour la comparaison |
| `/api/downloads` | GET | Statut de tous les téléchargements en cours |
| `/api/download` | POST | Lance un téléchargement en arrière-plan |
| `/api/app/…` | GET, POST | Actions de l'application : créer, affiner, pause, reprise, renommer, supprimer |

**`system/control.json` — communication inter-processus**

```json
{"commande": "pause", "raison": "RAM 82%", "timestamp": 1718700000.0}
```

`nanogpt_bpe.py` lit ce fichier à chaque itération. `monitor.py` l'écrit quand les conditions de reprise sont réunies. `go.py` le lit après chaque run pour décider de relancer ou non.

</details>

<details>
<summary><b>🔒 Sécurité</b></summary>
<br>

- Le dashboard, le monitor et le serveur de chat n'écoutent que sur **localhost** et refusent toute requête dont le `Host` ou l'`Origin` n'est pas local (protège contre les pages web malveillantes et le DNS rebinding). Ils ne servent qu'une liste blanche de fichiers — jamais `system/`, les tokens, le code source ou les checkpoints — et n'envoient aucun en-tête CORS.
- Les checkpoints (`.pt`) sont toujours chargés avec `weights_only=True` : un `.pt` malveillant ne peut pas exécuter de code. **N'ouvre jamais un `.pt` en qui tu n'as pas confiance.** Si un ancien checkpoint à toi est refusé, définis `WISHAI_UNSAFE_LOAD=1` pour ce lancement uniquement.
- Ton token Hugging Face reste dans `system/hf_token.txt` (local, jamais servi, jamais commité).

</details>

<a id="faq"></a>
<details>
<summary><b>❓ FAQ</b></summary>
<br>

**L'entraînement s'arrête tout seul, c'est cassé ?**

Non. En mode automatique, il s'arrête quand la val_loss ne bouge plus depuis 5 évaluations. C'est la convergence.

**Je veux reprendre un entraînement arrêté.**

Depuis l'accueil, ou avec `wishai resume <nom>`.

**Le texte généré est du charabia.**

C'est normal au début. Avec val_loss > 4, l'IA apprend encore les structures de base. Laisse tourner.

**Je peux ajouter mes propres données ?**

Oui. Dans l'application, ouvre la bibliothèque de textes pour ajouter des `.txt` ou écrire les tiens. Tu peux aussi mettre des fichiers `.txt` UTF-8 dans `data/en/` ou `data/fr/`, puis les choisir à la création.

**Je veux changer le niveau de protection.**

C'est automatique (selon ta RAM). Pour en forcer un : `WISHAI_PROTECTION=max` (ou `minim` / `standard` / `protection`), ou crée `system/protection.json` avec `{"niveau": "max"}`. Dans l'application : **Réglages**.

**Dois-je réentraîner le tokenizer quand je change mes données ?**

Non. WishAI détecte le changement automatiquement (via une signature dans `tokenizer.json`) et le réentraîne au prochain entraînement.

**Je veux télécharger un dataset HuggingFace que je ne trouve pas dans la liste.**

Ouvre la bibliothèque (**Données** dans l'application), choisis **HuggingFace** et tape un mot-clé.

**Est-ce que je peux vendre le modèle que j'ai entraîné ?**

WishAI ne revendique aucun droit sur tes modèles. Les données d'entraînement gardent leur propre licence : vérifie-la avant de publier ou de vendre un modèle.

</details>

---

## 📖 Documentation

- [Ligne de commande](CLI.md)
- [Les réglages d'entraînement expliqués](PARAMETRES.md)
- [Affinage (SFT)](SFT.md)
- [Les 109 sources sélectionnées](DATASETS.md)
- [Notes de version](CHANGELOG.md)
- [Contribuer](CONTRIBUTING.md)

## 📄 Licence

WishAI est distribué sous la **licence Apache 2.0**. Tu peux l'utiliser, le modifier, le partager et le vendre, même dans un produit commercial. Si tu le redistribues, garde la licence et les mentions de copyright, joins le fichier [NOTICE](../../NOTICE) et signale les fichiers modifiés.

Voir [LICENSE.md](LICENSE.md) pour le résumé en français, et [LICENSE](../../LICENSE) pour le texte officiel.

---

<div align="center">

Construit par Liam — avec l'aide de l'IA.

</div>
