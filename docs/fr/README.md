<div align="right">

[🇬🇧 English](../../README.md) | 🇫🇷 Français

</div>

<div align="center">

<img src="../../assets/banner.png" alt="WishAI" width="100%" />

<h3>Crée, entraîne et affine ta propre IA. Sur ton PC.</h3>

[![Version](https://img.shields.io/badge/Version-1.7.1-368AFD)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-31210/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.10%2B-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/get-started/locally/)
![GPU](https://img.shields.io/badge/GPU-CUDA%20%7C%20ROCm%20%7C%20XPU%20%7C%20MPS%20%7C%20CPU-76b900)
![OS](https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20(b%C3%AAta)%20%7C%20macOS%20(b%C3%AAta)-0078D4)
[![Tests](https://img.shields.io/badge/Tests-279_r%C3%A9ussis-brightgreen)](../../tests/)
[![Licence](https://img.shields.io/badge/Licence-Apache%202.0-8b5cf6)](../../LICENSE)

**nanochat, c'est bien. Mais sa recette principale demande 8 gros GPU, tu entraînes depuis le terminal, et tu règles la mémoire à la main.**

**WishAI tourne sur ton PC, avec un tableau de bord en direct et une protection automatique.**

<p>
  <a href="#demarrer">Démarrer</a> •
  <a href="#compatibilite">Compatibilité</a> •
  <a href="#creer">Créer</a> •
  <a href="#tableau">Tableau de bord</a> •
  <a href="#sft">Affiner et discuter</a> •
  <a href="#carte">Carte des mots</a> •
  <a href="#bibliotheque">Bibliothèque</a> •
  <a href="#cli">Ligne de commande</a> •
  <a href="ARCHITECTURE.md">Architecture</a> •
  <a href="#faq">FAQ</a>
</p>

<a href="../../assets/video/French/trailer_wishai.mp4"><img src="../../assets/video/French/trailer_preview.webp" alt="Aperçu du trailer de WishAI" width="100%" /></a>

**[▶ Regarder le trailer de WishAI](../../assets/video/French/trailer_wishai.mp4)** (1 min, 1080p, avec musique)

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
<td align="center" width="16.6%"><b>📚 Bibliothèque</b><br><sub>6 300 sources<br>80 sélectionnées avec licence connue</sub></td>
<td align="center" width="16.6%"><b>🎓 Affinage</b><br><sub>Fais d'un modèle<br>un assistant (SFT)</sub></td>
<td align="center" width="16.6%"><b>🧰 Terminal</b><br><sub>Scriptable avec<br>la commande <code>wishai</code></sub></td>
</tr>
</table>
</div>

> **Deux commandes, deux usages :** `wishai` fait une action sans jamais poser de question ; `wish` ouvre des menus et des pages et te guide. L'application n'a besoin d'aucune des deux.

<a id="demarrer"></a>
## 🚀 Démarrer en 3 étapes (Windows)

1. Télécharge **`WishAI-Setup`** depuis la [dernière version](https://github.com/DevLiamDb/WishAi/releases/latest).
2. Ouvre-le et choisis **français** ou **anglais**. Il installe tout, Python compris, sans droits administrateur.
3. Ouvre **WishAI** depuis le menu Démarrer.

L'installateur télécharge ses composants : prévois environ 2,5 Go avec une carte NVIDIA. Il n'est pas encore signé, donc Windows peut afficher « Windows a protégé votre ordinateur ». Avant de continuer, vérifie le fichier : son empreinte SHA-256 doit être celle de `WishAI-Setup-<version>.exe.sha256`, publié avec la version.

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

Si elle correspond : **Informations complémentaires**, puis **Exécuter quand même**. Sinon, supprime le fichier.

Appuie ensuite sur **Nouvelle IA** pour créer ton premier modèle. L'interface est en français ou en anglais : l'installateur te le demande. Pour la changer ensuite, relance l'installateur, ou tape `.\wishai.bat lang fr` (ou `en`) dans le dossier WishAI.

<div align="center">
<img src="../../assets/images/French/screenshot_home.webp" srcset="../../assets/images/French/screenshot_home-800.webp 800w, ../../assets/images/French/screenshot_home.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Accueil de WishAI : chaque IA dans un carré de couleur" />
<br>
<sub><i>L'accueil : toutes tes IA au même endroit. Les noms affichés sont des exemples.</i></sub>
</div>

<details>
<summary><b>Windows, sans l'installateur</b></summary>
<br>

1. Installe [Python 3.12](https://www.python.org/downloads/release/python-31210/) en cochant **Add python.exe to PATH**.
2. Télécharge WishAI : bouton vert **Code**, puis **Download ZIP**, et décompresse le dossier.
3. Double-clique sur **`Start WishAI.bat`**. Le premier lancement installe ce qui manque.

</details>

<details>
<summary><b>Windows, depuis un terminal</b></summary>
<br>

Il te faut **Python 3.11 ou 3.12**, **pip** et **git**. WishAI sert surtout sous Windows. Linux et macOS sont en bêta : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites.

```bat
git clone https://github.com/DevLiamDb/WishAi
cd WishAi
python -m venv .venv
.venv\Scripts\activate
python go.py
```

`go.py` installe les dépendances, prépare le tokenizer, ouvre le tableau de bord et lance l'entraînement, après quelques questions, en français ou en anglais. Pour n'en avoir aucune et entraîner un modèle d'environ 21 M sur TinyStories, utilise `python scripts/quick.py`.

**GPU :** avec une carte NVIDIA, `src/require.py` choisit la bonne version de PyTorch (pour l'imposer : `WISHAI_TORCH_INDEX=cu126`). Sans GPU, WishAI tourne sur le processeur, lentement : choisis la plus petite taille.

</details>

---

<a id="compatibilite"></a>
## 💻 Compatibilité

| Système | État | Comment c'est vérifié |
|---------|------|-----------------------|
| **Windows 10 / 11**, 64 bits | Pris en charge | Utilisé sur un vrai PC Windows 11. Tests unitaires sous Windows à chaque push |
| **Linux** x86_64 | Bêta | Tests automatiques : 8 distributions, et un parcours complet sur Ubuntu 22.04 |
| **Linux** arm64, Raspberry Pi | Bêta | Essayé sur un vrai Raspberry Pi 4, et tests automatiques sur arm64. Pi 5 non essayé |
| **macOS** Apple Silicon | Bêta | Tests automatiques sur machine virtuelle seulement, pas encore sur un vrai Mac |
| Mac Intel, Alpine et autres systèmes musl, 32 bits | Non pris en charge | |

**Distributions Linux testées automatiquement :** Ubuntu 22.04 et 24.04, Debian 12 et 13, Fedora, Rocky Linux 9, Arch Linux et openSUSE Tumbleweed. Chacune part de zéro, installe WishAI, entraîne un très petit modèle sur quelques étapes et obtient une réponse. Le test tourne sur le processeur, en ligne de commande : il ne vérifie ni carte graphique ni fenêtre de bureau.

| Carte graphique | État |
|-----------------|------|
| **NVIDIA** (CUDA) | Mesurée sur une RTX 3050 Ti 4 Go (Windows, et Linux via WSL2) |
| **AMD** (ROCm, Linux seulement) | Prévue dans le code, non testée. En 1.7.0, `install.sh` installe la version processeur ; corrigé en 1.7.1 |
| **Intel Arc / Core Ultra** (XPU) | Prévue dans le code (`--backend xpu`), non testée |
| **Apple Silicon** (MPS) | Prévue dans le code, non testée sur un vrai Mac |
| Sans carte graphique (processeur) | Testé, mais lent |

### Linux et macOS (bêta)

Linux et macOS ne sont pas encore terminés et certaines choses peuvent être imparfaites. Les archives arrivent avec la version 1.7, dans les [versions publiées](https://github.com/DevLiamDb/WishAi/releases). La ligne de commande passe en premier ; la fenêtre de bureau est optionnelle et n'a pas été essayée.

```bash
sha256sum -c WishAI-*.tar.gz.sha256        # sur macOS : shasum -a 256 -c WishAI-*.tar.gz.sha256
tar -xzf WishAI-*.tar.gz
cd WishAI-*/
./installer/install.sh --lang fr
wishai doctor
```

Aucun droit administrateur n'est demandé : `install.sh` apporte son propre Python 3.12. Il a besoin de `curl` et `tar`. Pour un Raspberry Pi, voir le **[guide dédié](RASPBERRY_PI.md)**.

**Mise à jour :** extrais la nouvelle archive par-dessus ton dossier WishAI, pour garder tes modèles et tes textes (remplace `~/WishAI` par ton dossier) :

```bash
tar -xzf WishAI-*.tar.gz --strip-components=1 --exclude='*/src/custom_sources.json' -C ~/WishAI
~/WishAI/installer/install.sh --update
```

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

Depuis l'accueil, tu peux aussi **renommer**, **dupliquer**, **supprimer** (vers la Corbeille) ou **exporter** chaque IA.

</td>
<td width="54%" valign="middle" align="center">
<img src="../../assets/images/French/screenshot_create.webp" srcset="../../assets/images/French/screenshot_create-800.webp 800w, ../../assets/images/French/screenshot_create.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="902" alt="Création d'une IA : taille, textes, durée estimée, couleur et nom" />
</td>
</tr>
</table>

---

<a id="tableau"></a>
## 📊 Regarde-la apprendre

<div align="center">
<img src="../../assets/images/French/screenshot_dashboard.webp" srcset="../../assets/images/French/screenshot_dashboard-800.webp 800w, ../../assets/images/French/screenshot_dashboard.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="1031" alt="Tableau de bord de WishAI pendant un entraînement" />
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
<img src="../../assets/images/French/screenshot_finetune.webp" srcset="../../assets/images/French/screenshot_finetune-800.webp 800w, ../../assets/images/French/screenshot_finetune.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Page d'affinage : IA de départ, exemples et résumé" />
<sub><b>Affiner</b> : choisis une IA, des exemples, et lance. L'IA de départ n'est pas modifiée.</sub>
</td>
<td width="50%" valign="top" align="center">
<img src="../../assets/images/French/screenshot_chat.webp" srcset="../../assets/images/French/screenshot_chat-800.webp 800w, ../../assets/images/French/screenshot_chat.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Chat local avec un modèle affiné" />
<sub><b>Discuter</b> : vraies réponses d'un modèle de 21 M affiné sur 250 exemples.</sub>
</td>
</tr>
</table>

- **Tes exemples** : prends ceux du dossier [`examples/`](../../examples/), importe un `.json` ou un `.txt`, ou écris-les dans la page.
- **Réglages automatiques** : le nombre d'étapes et le batch s'adaptent à tes exemples et à ta carte graphique.
- **Chat** : la réponse s'affiche au fur et à mesure, l'historique reste dans ton navigateur, et tu peux copier, régénérer ou changer de modèle.

Ce sont de petits modèles : parfaits pour comprendre comment une IA fonctionne, pas pour remplacer ChatGPT.

---

<a id="carte"></a>
## ✨ Vois les mots qu'elle connaît

<div align="center">
<img src="../../assets/images/French/screenshot_wordmap.webp" srcset="../../assets/images/French/screenshot_wordmap-800.webp 800w, ../../assets/images/French/screenshot_wordmap.webp 1600w" sizes="(max-width: 800px) 100vw, 800px" width="1600" height="900" alt="Carte des mots : chaque point de lumière est un mot, coloré par groupe" />
</div>

Chaque lumière est un mot. Plus deux mots sont proches, plus l'IA les trouve semblables. Zoome, cherche, filtre, ou clique sur un mot pour voir ses voisins. Pas besoin d'Internet.

---

<a id="bibliotheque"></a>
## 📚 Choisis ce qu'elle lit

<table>
<tr>
<td width="54%" valign="middle" align="center">
<img src="../../assets/images/French/screenshot_library.webp" srcset="../../assets/images/French/screenshot_library-800.webp 800w, ../../assets/images/French/screenshot_library.webp 1400w" sizes="(max-width: 800px) 100vw, 800px" width="1400" height="903" alt="Bibliothèque de textes, avec cartes et filtres" />
</td>
<td width="46%" valign="top">

- **Un catalogue de 6 300 sources**, dont **[109 sélectionnées](DATASETS.md)** (80 avec une licence connue)
- **La recherche HuggingFace et GitHub**
- **Des filtres** par domaine, langue, éditeur et usage (personnel ou commercial)
- **La licence affichée** : une source sans licence connue ne se télécharge pas, et les crédits sont notés pour toi dans `data/CREDITS.md`
- **Tes propres textes** : ajoute des `.txt` ou écris-les dans l'application, ou mets des fichiers UTF-8 dans `data/en/` ou `data/fr/`

Les licences sont celles déclarées par les auteurs. Vérifie-les avant de publier ou de vendre un modèle.

</td>
</tr>
</table>

---

<a id="machines"></a>
## 🍓 Tes autres machines

Un **Raspberry Pi** (64 bits), une machine Linux ou un **Mac** peuvent s'entraîner pour toi. Installe WishAI dessus depuis ton PC :

```powershell
.\wishai.bat install utilisateur@192.168.1.20 --follow
```

- **Entraîne et affine** là-bas depuis l'application, suis l'avancement en direct : le modèle fini revient tout seul sur ton PC.
- **Mes appareils** : ce PC et tes machines, le plus gros modèle que chacun peut entraîner, leurs textes, en ajouter ou en oublier une.
- `--follow` donne à ton PC une clé SSH qui ne sait que piloter WishAI.
- Les textes que tu apprends à l'IA sont envoyés à cette machine.

Guide : **[Raspberry Pi et autres machines](RASPBERRY_PI.md)** (bêta).

Chaque IA garde aussi une fiche, `model/<nom>/wishai.json` (date, données, crédits), et un bouton **Ouvrir le dossier**. WishAI ne supprime jamais un dossier de modèle qu'il n'a pas créé.

---

<a id="cli"></a>
## 🧰 Depuis le terminal

<div align="center">
<img src="../../assets/images/French/cli.webp" srcset="../../assets/images/French/cli-800.webp 800w, ../../assets/images/French/cli.webp 2552w" sizes="(max-width: 800px) 100vw, 800px" width="2552" height="1359" alt="Terminal Windows avec des commandes wishai" />
<br>
<sub><i>De vraies commandes, sur un vrai modèle.</i></sub>
</div>

<br>

```powershell
.\wishai.bat                                              # tout voir : PC, modèles, textes
.\wishai.bat train mon-ia --size MINI                     # créer et entraîner
.\wishai.bat sft mon-ia --data english_basics.json        # lui apprendre à répondre
.\wishai.bat chat mon-ia-sft "What is a flower?"          # lui poser une question
.\wishai.bat status                                       # où en est l'entraînement ?
```

`wishai` ne pose jamais de question et répond en JSON avec `--json` : un script ou une IA peut donc s'en servir. Ouvre le terminal dans le dossier de WishAI (par défaut `$env:LOCALAPPDATA\Programs\WishAI`), puis tape `.\wishai.bat` dans PowerShell, `wishai.bat` dans cmd ou `./wishai.bat` dans Git Bash. Garde le `.bat` : sans lui, Windows ouvre l'application (`wishai.exe`).

👉 **[Guide complet de la ligne de commande](CLI.md)** : chaque commande, chaque option, les codes de sortie et les raccourcis interactifs `wish`.

---

## 📦 Exporter (ONNX et GGUF)

```bash
.\wish export <nom_du_modele> gguf-q4_0 onnx-int8
.\wishai.bat export <nom_du_modele> --format gguf-q4_0 --ollama   # un format, avec un Modelfile Ollama
```

Ou dans l'application : ouvre une IA et clique sur **Exporter**. Formats : GGUF et ONNX, chacun en Int4, Int8, FP16 ou FP32. 👉 **[Guide de l'export](EXPORT.md)** : tailles, fichiers créés, limites.

---

<a id="sizes"></a>
## 📏 Tailles et erreur

### Les tailles

| Taille | Nom dans l'application | Paramètres | Carte graphique conseillée |
|--------|------------------------|------------|----------------------------|
| **NANO** | Très petite | ~2 M | Aucune, ou moins de 4 Go |
| **SMALL** | Petite | ~7 M | 4 à 6 Go |
| **MINI** | Normale *(par défaut)* | ~21 M | 4 à 8 Go |
| **MEDIUM** | Grande | ~43 M | 6 à 8 Go |
| **LARGE** | `.\wish go` seulement | ~119 M | 12 Go ou plus |

Compté avec un vocabulaire de 4 000 tokens. **MINI** est la taille par défaut de l'application et de `wishai`. `wish go` ne la liste pas parce qu'elle est réservée à `wish quick`, qui l'entraîne sans aucune question ; `wish go` propose NANO, SMALL, MEDIUM, LARGE et une taille sur mesure.

### Benchmarks réels

Mesurés sur un PC portable avec **NVIDIA RTX 3050 Ti (4 Go VRAM)**, Windows 11, PyTorch 2.10 (`bfloat16`), vocabulaire de 4 000 tokens, réglages par défaut des presets :

| Taille | Paramètres | Avant (1.6.3) | Après (1.7) | Gain | Génération (chat) | Pic VRAM (1.6.3 → 1.7) |
|--------|------------|---------------|-------------|------|-------------------|------------------------|
| **NANO** | 1,9 M | 20,7 it/s | **38,7 it/s** | **+87 %** | 297 tok/s | 134 → 129 Mo |
| **SMALL** | 6,9 M | 6,6 it/s | **14,0 it/s** | **+112 %** | 248 tok/s | 286 → 273 Mo |
| **MINI** *(défaut)* | 20,8 M | 5,6 it/s | **7,7 it/s** | **+38 %** | 159 tok/s | 688 → 656 Mo |
| **MEDIUM** | 42,6 M | 3,7 it/s | **4,7 it/s** | **+26 %** | 122 tok/s | 1 230 → 1 178 Mo |

> Lance `.\wishai.bat bench` (ou `python scripts/bench.py`) pour mesurer sur ton propre PC. Utilise `WISHAI_ECO_VRAM=1` pour activer le mode Éco VRAM (*gradient checkpointing*). Ces chiffres varient selon ton matériel et pourront encore évoluer dans les prochaines versions.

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

👉 **[Guide complet des paramètres](PARAMETERS.md)**

---

## 🧪 Tests

```bash
python -m unittest discover -s tests
```

**279 tests**, sur le processeur et sans téléchargement. Ils couvrent le tokenizer, le modèle, l'affinage, la ligne de commande, la sécurité des serveurs locaux, la protection du matériel et la reprise. GitHub les relance à chaque push et pull request ([`tests.yml`](../../.github/workflows/tests.yml)).

---

<details>
<summary><b>🛡️ Protections automatiques — 4 niveaux, 3 phases</b></summary>
<br>

Ces protections réduisent les risques pour ton PC, sans les supprimer. Le niveau de protection est choisi **automatiquement selon ta RAM totale** (≥ 30 Go → Minim, ≥ 15 Go → Standard, ≥ 7,5 Go → Protection, sinon Max). Pour le forcer : variable d'environnement `WISHAI_PROTECTION` (`minim`, `standard`, `protection`, `max`) ou fichier `system/protection.json` contenant `{"niveau": "protection"}`. Dans l'application, il se choisit dans **Réglages**, où tu peux aussi enregistrer ton jeton HuggingFace.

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
| **3 — Critique** | RAM ou température dépasse le seuil critique | Checkpoint sauvegardé, arrêt propre (code de sortie 3). `monitor.py` surveille RAM/température et écrit `reprendre` dès que c'est sûr ; `go.py` (ou `quick.py`) l'attend, puis relance avec `--resume` depuis le checkpoint (8 relances automatiques max). Un affinage ne se relance pas seul : reprends-le toi-même |

**Autres protections toujours actives**

| Situation | Ce qui se passe |
|-----------|----------------|
| VRAM > 85% | Arrêt propre + sauvegarde |
| Ctrl+C | Arrêt propre + sauvegarde |
| PC qui s'éteint | Checkpoint au moins toutes les 5 minutes, à reprendre ensuite |

Pour changer de niveau : définis `WISHAI_PROTECTION` ou édite `system/protection.json` (supprime le fichier pour revenir à l'automatique).

</details>

<details>
<summary><b>🔒 Sécurité</b></summary>
<br>

- Le dashboard, le monitor et le serveur de chat n'écoutent que sur **localhost** et refusent toute requête dont le `Host` ou l'`Origin` n'est pas local (protège contre les pages web malveillantes et le DNS rebinding). Ils ne répondent qu'au compte utilisateur qui les a lancés (Windows, Linux et macOS). Ils ne servent qu'une liste blanche de fichiers — jamais les tokens, le code source ou les checkpoints (de `system/`, seul `session.json`) — et n'envoient aucun en-tête CORS.
- Les checkpoints (`.pt`) sont toujours chargés avec `weights_only=True` : un `.pt` malveillant ne peut pas exécuter de code. **N'ouvre jamais un `.pt` en qui tu n'as pas confiance.** Si un ancien checkpoint à toi est refusé, donne son chemin dans `WISHAI_UNSAFE_LOAD` pour ce lancement uniquement.
- Ton token Hugging Face reste dans `system/hf_token.txt` (local, jamais servi, jamais commité).

</details>

<a id="faq"></a>
<details>
<summary><b>❓ FAQ</b></summary>
<br>

**L'entraînement s'arrête tout seul, c'est cassé ?**

Non. En mode automatique de `python go.py`, il s'arrête quand la val_loss ne bouge plus depuis 5 évaluations. C'est la convergence. L'affinage sans nombre d'étapes utilise la même patience, après le plus petit des deux nombres : 200 étapes, ou un quart des étapes prévues.

**Je veux reprendre un entraînement arrêté.**

Depuis l'accueil, ou avec `.\wishai.bat resume <nom>`.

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
- [Les réglages d'entraînement expliqués](PARAMETERS.md)
- [Affinage (SFT)](SFT.md)
- [Exporter en GGUF ou ONNX](EXPORT.md)
- [Raspberry Pi et autres machines](RASPBERRY_PI.md) (bêta)
- [Les 109 sources sélectionnées](DATASETS.md)
- [Notes de version](CHANGELOG.md)
- [Contribuer](CONTRIBUTING.md)
- [Architecture](ARCHITECTURE.md)
- [Comparaison avec les alternatives](COMPARISON.md)

## 📄 Licence

WishAI est distribué sous la **licence Apache 2.0**. Tu peux l'utiliser, le modifier, le partager et le vendre, même dans un produit commercial. Si tu le redistribues, garde la licence et les mentions de copyright, joins le fichier [NOTICE](../../NOTICE) et signale les fichiers modifiés.

Voir [LICENSE.md](LICENSE.md) pour le résumé en français, et [LICENSE](../../LICENSE) pour le texte officiel.

---

<div align="center">

Construit par Liam — avec l'aide de l'IA.

</div>
