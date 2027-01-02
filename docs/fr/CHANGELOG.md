<div align="right">

[🇬🇧 English](../CHANGELOG.md) | 🇫🇷 Français

</div>

# Nouveautés

Toutes les corrections et améliorations notables de WishAI.

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/).

---

## [1.7.1] - 2027-01-02

### ⭐ À retenir

- **Cartes AMD sous Linux** : `install.sh` prend maintenant PyTorch dans l'index ROCm 7.2 ou 7.1. Les index 6.x utilisés avant n'ont pas PyTorch 2.10 : la 1.7.0 installait donc la version processeur. Relancer le script la remplace maintenant. Non testé sur une carte AMD.
- **`wishai install utilisateur@machine`** : `installer/versions.txt` est maintenant envoyé à l'autre machine. Sans lui, la 1.7.0 échoue à l'installation des bibliothèques.
- **`go.py` avec une carte AMD** : il cherche PyTorch dans les mêmes index ROCm 7.2 et 7.1.
- **Linux et macOS** : `./wish repair` refonctionne (`pip` manquait dans l'environnement), et le README explique comment mettre à jour sans perdre ses modèles.

---

## [1.7.0] - 2027-01-01

### ⭐ À retenir

- **Linux et macOS (bêta)** : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites.
- **Sécurité** : un autre compte du PC ne peut plus se faire passer pour WishAI ni atteindre ses serveurs (`::1`, contrôle de compte sous Linux et macOS), et le journal d'un modèle ne peut plus faire ouvrir un partage réseau.
- **Tes autres machines** : entraîne et affine sur un **Raspberry Pi** ou un **Mac** depuis ton PC, avec une page **Mes appareils** et une fiche pour chaque IA.
- **Entraînement nettement plus rapide** : **+26 % à +112 %** selon la taille (`+38 %` sur `MINI` ~21 M, **2,1× plus rapide** sur `SMALL` ~7 M) et évaluations **2,3× plus rapides** sur RTX 3050 Ti (PyTorch 2.10), sans aucun changement de format de modèle (`modele.pt` 100 % rétrocompatible).
- **Chat plus rapide et plus léger** : **+22 % à +38 %** de tokens/s en génération (`124 → 159 tok/s` sur `MINI`, `88 → 122 tok/s` sur `MEDIUM`), **-50 % de VRAM** en chat GPU (`bfloat16`/`float16`) et ouverture du serveur de chat **2 à 4 s plus rapide** (import paresseux de PyTorch).
- **Socle matériel universel (`src/core/hardware.py`)** : préparation native de **NVIDIA CUDA**, **AMD ROCm** (Linux), **Intel XPU** (Arc / Core Ultra), **Apple Silicon MPS** et **CPU** dans un seul module.
- **Stockage & mémoire massivement allégés** : format unique `modele.safetensors` en `bfloat16` (**-75 % d'espace disque par IA**, sans pickle, 100 % rétrocompatible avec les anciens `modele.pt`), vue `VueBlocs` zéro-copie sur `mmap` (ne copie plus le dataset en RAM), liens matériels sans copie dans `data/` (**-50 à -66 %** sur les doublons), fermeture automatique du serveur de chat après 10 min d'inactivité et `word_map` `bf16` en pur NumPy (sans `torch`).

### 🍓 Raspberry Pi et autres machines

- Corrections : une source téléchargée pouvait être vidée en combinant les textes ; un enregistrement raté ne coupe plus un fichier d'exemples ; un entraînement mort sur une autre machine est signalé et libère son nom ; une coupure ne bloque plus la machine ; chat, page Appareils et boutons de la carte d'une IA.
- Une mise à jour ne propose plus de créer l'icône du bureau : elle reste comme tu l'as laissée.
- Chaque IA reçoit une fiche « Créé avec WishAI » (`model/<nom>/wishai.json` : nom, date, données, crédits) et un bouton **Ouvrir le dossier**. WishAI ne supprime jamais un dossier de modèle qu'il n'a pas créé.
- Un jeton Hugging Face déjà présent sur le PC (variable d'environnement ou `hf auth login`) est trouvé et utilisé.
- La fenêtre ne garde plus la page d'une autre version de WishAI.
- WishAI tourne sur **Raspberry Pi** (64 bits) : chat ONNX sans PyTorch, température du processeur, service de chat facultatif, guide dédié (`docs/fr/RASPBERRY_PI.md`). `wishai install utilisateur@machine` l'installe depuis ton PC.
- **Entraîner et affiner sur une autre machine** (Raspberry Pi ou Mac) depuis l'application ou `wishai train/sft --on`, avec une clé SSH limitée. Les modèles terminés reviennent seuls sur le PC.
- **La même carte d'entraînement** sur l'accueil pour ce PC et les autres appareils, avec le nom de l'appareil, et une page de suivi (courbes, textes écrits, nombre de paramètres).
- Page **Mes appareils** : ce PC et tes machines, caractéristiques, plus gros modèle que chacune peut entraîner, textes, ajout ou oubli d'une machine, reconnexion Wi-Fi automatique du Pi (`wishai remote wifi`).
- Les **Réglages** ont leur propre page, ouverte par le bouton en haut à droite.
- Un appareil éteint est affiché « Éteint ou hors ligne ».
- La langue se choisit à l'installation (relance l'installateur pour la changer ; `wishai lang` en ligne de commande). Les boutons **FR / EN** disparaissent.

### ⚡ Performances et moteur PyTorch

- `RMSNorm` utilise désormais le noyau fusionné `F.rms_norm` de PyTorch (avec repli automatique pendant l'export ONNX opset 17).
- Correction d'un upcast implicite FP32 dans RoPE (`appliquer_rope`) sous AMP `bfloat16`/`float16`.
- `AdamW` passe en mode fusionné (`fused=True` sur CUDA/XPU) et n'applique plus de `weight_decay` sur les poids 1D (`RMSNorm`), pour une convergence plus stable. La reprise d'un ancien checkpoint 1.6.3 (1 groupe de paramètres) reste gérée proprement.
- Inférence optimisée : cache KV pré-alloué statique (`CacheKV`), fusion Q/K/V et FFN `w1`/`w2` à la volée en `eval()` (sans changer `state_dict`), calcul de `tete_lm` uniquement sur le dernier token au prefill, échantillonnage top-p trié sans double `softmax`, et poids GPU en `bf16`/`fp16`.
- Activation de TF32 (`set_float32_matmul_precision("high")`), de `PYTORCH_ALLOC_CONF` adapté à l'OS, de l'AMP dans `estimer_perte()`, de `@torch.inference_mode()`, d'un seul gather `T + 1` en `int16` dans `get_batch()`, et d'un appel `nvidia-smi` regroupé et mis en cache (`lire_nvidia_sante`).
- SFT : `zero_grad()` déplacé avant le forward (**-10 à -20 %** de pic VRAM), suppression du check `isfinite(perte)` redondant, petits datasets (< 50 Mo) gardés sur GPU, évaluation en flux et support `torch.compile` sous Linux+GPU.
- **Mode Éco VRAM & pics mémoire maîtrisés** : *gradient checkpointing* (`WISHAI_ECO_VRAM=1`, jusqu'à **-42 %** de VRAM), chargement sur CPU (`assign=True`, fin des pics 2×–3× VRAM au chargement/changement d'IA et correction d'une fuite VRAM en SFT), cache BPE en `int16` + `mmap`, datasets SFT en `int16` (**-75 %** RAM) et `--no-cache-dir` sur `pip` (**2,5–7,5 Go** économisés à l'installation CLI).
- Nettoyage : `src/nanogpt_bpe.py` renommé en `src/train.py`, `hashlib.file_digest` dans `estimation.py`, retrait des paquets inutilisés (`gputil`, `nvidia-ml-py`, `onnxscript`), optimisation LTO du binaire Tauri (`app/Cargo.toml`), et branchement unifié via `src/core/hardware.py` (`bench.py`, `require.py`, `presets.py`, `protection_runtime.py`, `chat_server.py`, `chat.py`, `cli.py`).
- **Support Linux & macOS Apple Silicon (bêta CLI-first)** : CLI `wishai` complet sans dépendance graphique (`doctor`, `info`, `export` GGUF/ONNX/Ollama, `chat` interactif en streaming + pipe `stdin`, `serve` headless, `pause`, `logs -f`, `completion bash|zsh`, `train --steps/--arch v2/--eco-vram/--no-compile/--device`), couleurs ANSI respectant `NO_COLOR`, `installer/install.sh` (`uv`, `TMPDIR` hors `tmpfs`, `--cli-only`, `--update`), `installer/build_unix.py`, intégration bureau optionnelle (`wishai-app`), et builds CI `ubuntu-22.04` + `macos-15`.
- **Architecture modèle v2 optionnelle (`WISHAI_ARCH=v2` / `--arch v2`)** : **GQA** natif (`enable_gqa=True`, -50 % cache KV), **Weight tying** (`tete_lm.weight = token_embedding.weight`), **QK-Norm** et suppression du buffer mort `masque_causal` — 100 % rétrocompatible avec tous les modèles v1.
- Linux est testé automatiquement sur **8 distributions** (Ubuntu 22.04 et 24.04, Debian 12 et 13, Fedora, Rocky Linux 9, Arch, openSUSE Tumbleweed) : installation, court entraînement et réponse, sur processeur.
- `install.sh` télécharge une version fixe de `uv`, vérifie son empreinte SHA-256 avant de la lancer, et installe les mêmes versions de bibliothèques que sous Windows.
- Nouveaux tests unitaires dans `tests/test_hardware_optim.py`, `tests/test_v2_and_unix.py` et `tests/test_cli_complete.py`.

### 📊 Benchmarks réels (RTX 3050 Ti Laptop 4 Go, bfloat16)

| Taille | Paramètres | Win 1.6.3 (avant) | Win 1.7 | Linux 1.7 + `torch.compile` | Génération (Win → Linux) | Pic VRAM |
|--------|------------|-------------------|---------|-----------------------------|--------------------------|----------|
| **NANO** | 1,9 M | 20,7 it/s | **38,7 it/s** (+87 %) | — | 297 tok/s | 129 Mo |
| **SMALL** | 6,9 M | 6,6 it/s | **14,0 it/s** (+112 %) | — | 248 tok/s | 273 Mo |
| **MINI** *(défaut)* | 20,8 M | 5,6 it/s | **7,7 it/s** (+38 %) | **12,16 it/s** (**×2,17**) | 159 → **228 tok/s** | **579 Mo** |
| **MINI v2** *(GQA)* | 17,8 M | — | — | **12,29 it/s** (**×2,19**) | — | **529 Mo** |
| **MEDIUM** | 42,6 M | 3,7 it/s | **4,7 it/s** (+26 %) | — | 122 tok/s | 1 178 Mo |

La VRAM maximale est la valeur Windows, sauf pour **MINI** (579 Mo, et 529 Mo en v2), mesurée sous Linux avec `torch.compile`.

> *Chiffres indicatifs mesurés sur une RTX 3050 Ti Laptop 4 Go ; ils varient selon ton matériel et pourront encore évoluer dans les prochaines versions de WishAI.*

---

## [1.6.3] - 2026-12-31

### ⭐ À retenir

- **Les guides disent maintenant la même chose que le code** : MINI **~21 M**, MEDIUM **~43 M**.
- **La bibliothèque de textes et la liste des sources utilisent les mêmes catégories**.
- **L'affinage peut s'arrêter tout seul**, et un checkpoint périodique ne saute plus l'étape qui vient d'être faite. La reprise garde le compteur d'arrêt automatique.
- **Les serveurs locaux refusent une connexion s'ils ne peuvent pas prouver qu'elle vient du même compte Windows**.
- **Le chat attend la fin de l'entraînement**, et lancer un entraînement ferme le chat.
- **La reprise ne saute plus une étape inachevée**, un crash n'efface plus le checkpoint, et le chat envoie l'historique de la conversation.

### 📚 Bibliothèque de textes

- CNN/DailyMail est dans Actualités. ArXiv (articles complets) est dans Science.
- Les deux sources OpenHermes ont des noms distincts. Les deux disent que WishAI ne les télécharge pas, faute de licence connue.
- MADLAD-400 est marquée comme demandant un compte Hugging Face. Un téléchargement sans usage part maintenant de l'usage personnel. Une source Hugging Face perso a toujours besoin d'une licence connue.

### 🏷️ Noms affichés

- `wish quick`, le preset MINI et le commentaire du modèle disent maintenant **~21 M**. Le preset MEDIUM dit **~43 M**.
- Le commentaire sur les têtes d'attention dit maintenant que `n_embd` doit être divisible par `2 × n_head`.

### 🤖 Modèles et entraînement

- L'affinage automatique s'arrête après 5 évaluations sans progrès, une fois atteint le plus petit des deux nombres : 200 étapes, ou un quart des étapes prévues. Un run de 2 000 étapes peut s'arrêter à l'étape 200. Un run court peut s'arrêter après un quart de son budget. L'ancien plancher de 200 étapes rendait cet arrêt presque impossible sur les runs courts.
- Un checkpoint périodique est sauvé après le pas d'entraînement : la reprise ne saute plus cette étape.
- La reprise garde le compteur d'arrêt automatique, l'intervalle d'évaluation de l'affinage, et le temps restant d'un run minuté ou rapide.
- Le wizard custom exige maintenant une taille de tête paire, comme le mode Avancé.
- Le chat refuse de démarrer pendant un entraînement, et un nouvel entraînement ferme un chat ouvert.
- Un arrêt critique pendant l'évaluation sauve la dernière étape terminée : la reprise ne saute plus l'étape inachevée. Même règle pour l'affinage à l'étape 0.
- Un lancement `--quick` qui trouve un checkpoint le reprend au lieu de l'effacer. Une reprise automatique avec un checkpoint illisible s'arrête au lieu de repartir de zéro.
- Les pas fp16 dont le gradient n'est pas fini comptent comme invalides : des NaN répétés peuvent arrêter le run.
- Le wizard expert redemande un nombre de têtes invalide, au lieu de boucler.
- Le chat envoie l'historique. Un fichier texte joint à un message est inclus. Un affinage texte n'est plus traité comme un assistant. Le serveur de chat permet désormais de changer la langue (`/api/app/lang`).
- Le chat en ligne de commande refuse de démarrer pendant un entraînement (modes web et terminal).
- L'export GGUF d'un modèle de base ajoute un token de fin dédié `<|endoftext|>` afin que `eos_token_id` reste valide dans le vocabulaire et ne soit pas la virgule.
- NANO utilise maintenant un contexte de 256 tokens : les histoires courtes ne sont plus coupées presque à chaque fois.
- Un téléchargement refuse une source gated tant qu'aucun jeton Hugging Face n'est enregistré. Le nettoyage garde les lettres de toutes les écritures ainsi que les symboles utiles au code et aux mathématiques.
- `wish.bat` et `go.py` renvoient maintenant le vrai code de sortie (avec transmission sûre des arguments dans `wish.bat`). `wishai --version` affiche la version, et `wishai data` signale les sources demandant un compte Hugging Face.
- Sécurité renforcée : un nom de modèle ne peut plus commencer par `-`, le fichier du jeton Hugging Face est créé avec des droits restreints (`0600` sur POSIX), et le contrôle de compte local Windows vérifie explicitement les adresses `127.0.0.1`.

### 📄 Documentation

- Les badges du README et la section des tests disent **220 tests**. La légende du chat et `wish quick` parlent d'un modèle d'environ **21 M**.
- Le guide anglais a maintenant la même FAQ et le même tableau de protections que le guide français.
- Le site a maintenant une FAQ, une page de téléchargement, des tutoriels, une recherche sur Datasets et Nouveautés, et le design `dossier` WishAI sur toutes les pages de documentation (`docs`, guides, nouveautés, comparaison, datasets, 404). Les captures du guide sont en WebP et les PNG sources sont compressés. `go.py`, `wish` et `wish quick` suivent la langue de l'application.
- L'architecture décrit l'application de bureau, les serveurs locaux, les routes actuelles et les dossiers actuels.
- Le guide d'affinage dit la vraie règle d'arrêt : 5 évaluations sans progrès, après le plus petit des deux nombres : 200 étapes, ou un quart des étapes prévues. Le mode automatique de `go.py` s'arrête après 5 évaluations sans progrès, sans plancher d'étapes.
- La FAQ du README, le guide des paramètres et la comparaison parlent de l'arrêt automatique pour le mode auto de `go.py`, et pour l'affinage avec un nombre d'étapes automatique.
- Le tableau de comparaison dit **entraînement en 4 ou 8 bits**. WishAI entraîne en précision complète ; Int4 et Int8 sont des formats d'export.
- Contribuer liste `src/core/`, `src/languages/`, `wishai`, `wish` et le site. Les idées de contribution collent à Windows, et demandent de garder les guides français et anglais alignés.
- Les fichiers de traduction sont dans `src/languages/`. D'anciennes notes mentionnent encore `src/langues/`, `Lancer WishAI.bat`, `exemples/`, `telecharger.py`, que `wishai` reste en français, et que chaque source a une licence. Aujourd'hui le lanceur est `Start WishAI.bat`, le dossier d'exemples est `examples/`, les téléchargements sont dans `src/downloader.py`, `wishai` suit la langue de l'app, et 80 des 109 sources sélectionnées ont une licence connue.
- `wish export` peut prendre plusieurs formats en une commande. `wish` transmet tous les arguments restants. La commande lance `scripts/export.py`, qui utilise `src/exporter.py`.
- Un entraînement bloqué dit maintenant de regarder le journal, plus le terminal.

---

## [1.6.2] - 2026-12-26

### ⭐ À retenir

- **Des corrections de sécurité** : mets à jour dès que possible. Les pages locales ne permettent plus à une adresse trafiquée de lire des fichiers interdits.
- **Tes IA sont mieux protégées** : un export, une réinitialisation de jeton ou un affinage ne peut plus écraser un tokenizer ou une IA existante.
- **Les noms des jeux de textes disent ce qui est vraiment téléchargé**, et les sources sans licence claire ne sont plus téléchargées.

### 🔒 Sécurité

- Les serveurs locaux refusent les adresses de fichiers ambiguës et les requêtes venues d'un autre site, et sous Windows ne répondent qu'au compte qui les a lancés.
- PyTorch 2.10 ou plus est maintenant demandé : les versions plus anciennes ont des failles connues. `datasets` 5.0.1 ou plus aussi. WishAI les met à jour au prochain lancement.
- Charger un ancien fichier de modèle non sûr demande maintenant de nommer ce fichier précis dans `WISHAI_UNSAFE_LOAD`.
- La désinstallation supprime le jeton Hugging Face enregistré.
- `SECURITY.md` explique comment vérifier la provenance d'un installateur téléchargé.

### 🤖 Modèles et entraînement

- Un seul entraînement à la fois, qu'il parte de l'application ou de la ligne de commande.
- L'affinage refuse un nom déjà pris, et `wish token` garde les tokenizers rangés avec tes IA.
- `wish quick` accepte tout `.txt` de `data/` et ne remplace jamais une IA existante.
- Après un arrêt de protection pour la mémoire graphique, la reprise attend qu'il y en ait assez de libre.
- La reprise garde les textes et réglages d'origine, et renommer en changeant seulement les majuscules fonctionne.
- La suppression de modèles passe par la Corbeille, et `wish.bat` transmet tous ses arguments.
- L'installation depuis le code source accepte « oui » ou « yes », et s'arrête proprement si tu annules.
- Plusieurs petites corrections : état, mémoire affichée, téléchargements, et tableau de bord quand l'erreur n'est pas un nombre.

### 🖥️ Application et site

- Les messages de température décrivent ce qui se passe vraiment : un arrêt de protection vers 90 °C.
- La courbe d'erreur se lit au clavier, et deux textes gris sont plus lisibles.
- Site : exemples en français et en anglais, meilleure navigation au téléphone et au clavier, titres des listes visibles sur téléphone, plan du site et aperçus de liens, et l'animation se repose après 20 secondes sans activité.

### 📄 Documentation

- L'installation dans un environnement virtuel, l'arrêt automatique, la relance de l'affinage et la ligne de commande ont été corrigés.

---

## [1.6.1] - 2026-12-26

### ⭐ À retenir

- **Des téléchargements complets** : « Tout télécharger » prend tout le jeu, et un téléchargement interrompu n'enregistre plus un fichier incomplet.
- **Un site web** en français et en anglais.
- **Les noms des fichiers et dossiers du programme sont en anglais**. Tes IA, tes textes et tes exemples sont gardés.

### 📚 Bibliothèque de textes

- **« Tout télécharger » prend vraiment tout** : la taille affichée n'est qu'une estimation, et le téléchargement pouvait s'arrêter avant la fin du jeu.
- **Tout ou rien** : un téléchargement interrompu est signalé, et n'enregistre plus un fichier incomplet. Ton ancien fichier est gardé.
- Une roue montre qu'un téléchargement est en cours, et un échec survenu pendant que tu étais sur une autre page s'affiche au retour.

### 🔒 Sécurité

- **Signaler une faille en privé fonctionne** : le bouton « Report a vulnerability » annoncé dans `SECURITY.md` n'était pas activé sur GitHub.

### 📄 Documentation et licence

- **Commandes corrigées** : une fois WishAI installé, `.\wishai` ouvrait l'application. La documentation donne maintenant `.\wishai.bat`, avec le dossier d'installation.
- **Licences du code tiers** : l'installateur contient maintenant `THIRD-PARTY-LICENSES.txt`, avec la licence de chaque bibliothèque de `wishai.exe`.
- **Musique du trailer** : elle a été créée avec OpenArt et reste réservée à un usage non commercial. `NOTICE` précise qu'elle n'est pas sous licence Apache 2.0.
- **Protections du PC** : le README ne promet plus qu'un PC « ne peut pas mourir ». Elles réduisent les risques, sans les supprimer.
- **Site web** en français et en anglais (`site/`) : présentation, documentation, guide de la ligne de commande et pages légales.

### 🧰 Ligne de commande `wishai`

- **En français ou en anglais** : elle suit la langue choisie dans l'application, entraînements et téléchargements compris. `WISHAI_LANG=fr` ou `en` en impose une. Les titres de l'aide sont aussi en français.

### ♻️ Modifié

- **Noms des fichiers et dossiers du programme en anglais** : par exemple `exemples/` devient `examples/`, et `Lancer WishAI.bat` devient `Start WishAI.bat`. À la mise à jour depuis la 1.6.0, tes propres exemples sont déplacés dans `examples/`, sans rien écraser.

---

## [1.6.0] - 2026-12-24

🎬 **[Trailer de WishAI](../../assets/video/French/trailer_wishai.mp4)** (1 min, 1080p, avec musique)

### ⭐ À retenir

- **WishAI devient une vraie application Windows**, avec un installateur en français et en anglais qui s'occupe de tout, Python compris.
- **Crée, entraîne et affine tes IA sans commande**, avec pause, reprise et bilan à la fin.
- **L'application parle français et anglais**, au choix dans l'installateur et sur l'accueil.
- **Tout a été redessiné** : accueil, tableau de bord, chat, bibliothèque et carte des mots.
- **Une bibliothèque de textes bien plus grande**, avec la licence de chaque source.
- **Des réponses moins répétitives**, et environ 3 fois plus rapides sur processeur.
- **Plus sûr et plus libre** : serveurs locaux protégés et licence Apache 2.0.
- **Exporte tes IA** en GGUF ou ONNX (Int4, Int8, FP16, FP32), ajoute tes propres textes, et choisis librement la taille de ton IA tant que ton PC suit.

### 🖥️ Application et démarrage

- **Installateur `WishAI-Setup`** : en français ou en anglais, sans droits administrateur, avec Python et la version de PyTorch adaptée à ta carte graphique. Relancé, il vérifie les fichiers et répare ceux qui manquent ou sont abîmés, sans toucher à tes IA ni à tes textes. À la fin, tu peux ouvrir WishAI directement. La désinstallation demande avant de supprimer tes IA et tes textes.
- **Nouvelle application de bureau** (`app/`, Tauri 2, Windows) : WishAI s'ouvre dans sa propre fenêtre, sans navigateur. Compilation avec `cargo build --release` dans `app/` ; l'exécutable doit rester dans le dossier WishAI. Elle utilise le Python installé avec WishAI, sinon celui de ton PC.
- **Sans l'installateur** : `Lancer WishAI.bat` installe ce qui manque, puis ouvre WishAI (Python nécessaire).
- **L'entraînement continue quand tu fermes l'application** : la fenêtre et le chat sont retirés de la mémoire, il ne reste qu'une icône près de l'horloge. Clique dessus, ou rouvre WishAI, pour retrouver le même entraînement. Une notification te prévient quand l'IA est prête.
- **Français et anglais** : toutes les pages, le menu de l'icône, les notifications et les messages d'erreur. Le premier lancement suit la langue de Windows, puis **FR / EN** en haut de l'accueil la change. Les traductions (`src/langues/en.json`) sont incluses et marchent sans Internet. La commande `wishai` reste en français.
- **Menu de l'icône** : progression en direct, pause, arrêt, garder le PC éveillé, puis bilan et chat quand l'IA est prête. « Arrêter et quitter » enregistre d'abord l'IA.
- **Serveur léger** : environ 35 Mo de RAM au lieu de 480, car il ne charge plus PyTorch.
- Quand WishAI est fermé, les pages le disent et se reconnectent toutes seules, au lieu d'afficher « Failed to fetch ».
- **Le serveur est relancé tout seul** s'il plante, au lieu de laisser « localhost a refusé de se connecter ». Ses erreurs sont gardées dans `system/serveur.log`, et il s'arrête avec l'application.
- Fermer la fenêtre pendant un export ou un téléchargement le laisse finir, avec une notification à la fin.
- Les mesures de la carte graphique passent par `nvidia-ml-py`, à la place du paquet abandonné `pynvml`.

### 🏠 Accueil et apparence

- **Toutes tes IA sur l'accueil**, chacune dans un carré de couleur : discuter, affiner, renommer (le dossier et les fichiers suivent) et supprimer (vers la Corbeille). Un écran de bienvenue s'affiche quand il n'y en a pas encore.
- **Une couleur par IA**, à choisir parmi onze quand tu la crées ou l'affines, et gardée si tu la renommes. Le fond, le logo, les boutons et leurs lueurs la suivent, comme les écrans d'entraînement et d'affinage.
- **Tableau de bord refait** : un état principal, les mesures, une barre d'avancement en LED, et un bilan qui explique l'état du modèle et quoi faire, sous forme de questions et réponses simples.
- **Une seule règle de couleurs** : vert = tout va bien, jaune = à surveiller, orange = agir bientôt, rouge = arrêt, bleu = information.
- **États animés de l'IA** : un atome pendant la réflexion, un réseau pendant le chargement du modèle, un thermomètre quand le GPU atteint 80 °C. Les animations sont plus douces quand le système demande moins de mouvement.
- Nouvelle icône d'application et nouvelle police, Geist (SIL OFL), incluse et utilisable hors ligne. Les titres « WishAI » ramènent à l'accueil, et les IA non affinées sont marquées « Remplisseur ».
- **Dupliquer une IA** sous un autre nom.
- **Réglages** : niveau de protection du PC et jeton HuggingFace, avec la marche à suivre.

### 🧠 Créer et entraîner

- **Créer une IA depuis l'accueil**, avec le nom, la taille (quatre au choix) et les textes que tu veux (n'importe quel fichier de `data/`). La durée est estimée pour ton PC et remplace les 30 minutes fixes.
- **Modes simple et avancé** : en avancé, tu règles couches, largeur, têtes, contexte, lot, dropout, vitesse d'apprentissage et nombre de lectures.
- **Verdict avant de lancer** (🟢 🟡 🔴) : dit si ça passe sur ta carte graphique, dans l'application, la ligne de commande, `go.py` et l'affinage.
- **Pause et reprise** : mets en pause depuis l'application ou l'icône (la pause ne compte pas dans la durée), et reprends un entraînement ou un affinage interrompu depuis l'accueil ou avec `wishai resume`.
- **À la fin, garde le meilleur moment, la fin, ou les deux** ; l'état non choisi est supprimé, et la copie `best_model.pt` disparaît une fois l'IA enregistrée (environ 80 Mo de moins par IA).
- **Un vrai bilan** : courbe de progression, meilleur et pire moment, plus grand bond, premiers et derniers textes. Il s'ouvre pour chaque IA depuis sa carte, avec « Discuter avec lui » et « L'affiner (SFT) » juste à côté.
- **Attention plus rapide** (SDPA de PyTorch) : sur un modèle de 10 M (RTX 3050 Ti), environ 13 % d'étapes en plus par seconde et 14 % de mémoire graphique en moins.
- Chaque modèle garde maintenant son propre tokenizer.
- **Toutes les tailles** : en mode avancé, les nombres sont libres ; le verdict refuse ce que le PC ne peut pas faire tourner.
- **Export** depuis l'application ou avec `wish export` : GGUF et ONNX, en Int4, Int8, FP16 ou FP32. Avec llama.cpp et Ollama, la question est découpée un peu autrement, les réponses peuvent être moins bonnes. [Guide de l'export](EXPORT.md).
- **Entraînement coupé** (coupure de courant, plantage) : au retour, WishAI le signale et propose de le reprendre.

### 🎯 Affiner (SFT)

- **Apprendre à une IA à répondre** : avec des questions et réponses, elle apprend à répondre ; avec du texte seul, elle s'affine sur ce texte. Tout se passe dans la page `ui/affiner/`, ou avec `./wish sft` (`src/sft_train.py`, `src/sft_pipeline.py`).
- **Une page complète** : IA de départ, exemples (fichier existant, import ou éditeur intégré), nom, étapes, arrêt et résultat.
- **Suivi sur le tableau de bord**, avec ses propres chiffres et des réponses d'essai. L'affinage s'arrête tout seul, et la ligne de commande envoie une notification.
- **Prompt détaillé par catégorie** pour faire écrire tes exemples par une IA.
- **Deux fichiers d'exemples en anglais** : `english_basics.json` (250 questions et réponses simples) et `histoires.json` (5 250 demandes d'histoires avec leur réponse).
- **Réglages automatiques** : lots jusqu'à 16 selon la carte graphique, taux d'apprentissage 1e-4 avec décroissance cosinus, nombre d'étapes choisi selon le nombre d'exemples, validation mélangée et complète, meilleur modèle restauré à la fin.
- Format technique : tokens spéciaux (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`), prompt masqué dans le calcul de l'erreur, gradient clipping. Le chat web et terminal reconnaît ces modèles et s'arrête sur `<|end|>`.

### 📚 Bibliothèque de textes

- **Bibliothèque refaite** : logos des éditeurs, état du téléchargement sur chaque carte, et un onglet « Mes textes » pour voir et supprimer tes fichiers. Touche une carte pour la retourner et lire ce que ton IA y apprend.
- **Plus de sources** : elle affiche aussi celles trouvées par `outils/chercher_sources.py` (licences déclarées, non vérifiées). Filtre par source, ou bouton « Tout » pour voir toute la bibliothèque.
- **Licences** : seules les sources à licence connue se téléchargent ; le non commercial est réservé à l'usage personnel. Les crédits sont notés dans `data/CREDITS.md`.
- **Tout télécharger** : chaque carte affiche la taille et le nombre de mots maximum, avec un bouton pour tout prendre.
- **Papers with Code retiré** (le service est fermé) ; la route `/api/pwc` a disparu.
- **Tes propres textes** : ajoute des fichiers `.txt` ou écris des informations, puis ajoute-les à l'entraînement d'une IA.
- Le catalogue indique la taille maximale de chaque source.
- Après une coupure internet, un téléchargement reprend sans dupliquer de texte.

### 💬 Chat

- **Interface refaite** (thème sombre uniquement) : nouvelle zone de message, menu des modèles, fenêtre de recherche, barre latérale repliable et icônes SVG. Le chat prend la couleur de l'IA chargée et a les liens Accueil, Données et Affiner.
- **Moins de répétitions** : top-p (0,9) et légère pénalité de répétition (1,1).
- **Cache KV** : environ 3 fois plus rapide sur processeur, pas de gain mesurable sur carte graphique pour les tailles de modèles actuelles.
- Le texte supprimé se dissout en brume de particules ; une réponse régénérée s'efface en fondu.
- Retirés : le bouton « Effets », et le réglage « Thème clair », qui n'avait aucun effet.
- `/api/status` renvoie aussi la température du GPU (`temp`).
- **Les effets du chat ne se règlent pas** : les textes se vaporisent partout, à 50 % de vitesse et 100 % d'intensité.
- **Le chargement du chat se voit** : les boutons **Discuter** montrent une roue pendant l'ouverture.

### ✨ Carte des mots

- **Refaite en plein écran** (`ui/mots/`) : chaque mot entier que ton IA connaît est un point lumineux, placé près des mots qu'elle trouve proches.
- Zoom, déplacement, recherche, groupes en six couleurs, filtres par famille et par fréquence, liens entre les mots et fiche pour chaque mot.
- Elle s'ouvre depuis chaque IA, marche pour les modèles affinés et n'a pas besoin d'Internet. Elle remplace l'ancien nuage de points ; l'entraînement n'écrit plus `embeddings.json`.

### 🧰 Ligne de commande `wishai`

- **Une seule commande pour tout** : `wishai` seul montre l'essentiel, puis `list | check | train | resume | sft | chat | status | stop | rename | delete | bench | data | download | help`.
- `wishai data` liste et cherche les sources, `download` les télécharge, et `train --size/--data` choisit la taille et les textes.
- `--json` et des codes de sortie fixes pour les scripts et les IA. Les erreurs et le statut sont plus clairs.

### 🔒 Sécurité

- **Serveurs locaux durcis** (`src/core/web_security.py`) : ils restent sur localhost et refusent toute requête dont le `Host` ou l'`Origin` n'est pas local (CSRF / DNS rebinding). Une page servie par un autre serveur du même ordinateur ne peut pas non plus piloter WishAI (`Origin` doit avoir le même port que `Host`).
- **Accès limité** : plus d'`Access-Control-Allow-Origin: *`, une liste blanche de fichiers (jamais `system/`, les tokens, les sources ou les checkpoints), des requêtes limitées à 1 Mo, et les en-têtes `nosniff` / `X-Frame-Options` / `Referrer-Policy`. `./wish visual` passe par `dashboard.py` au lieu de `python -m http.server`.
- **Entrées vérifiées** : noms de modèles, chemins et ids de datasets validés (traversée de chemin de `/api/load` et injection d'arguments du téléchargeur corrigées).
- **Chargement sûr des checkpoints** : tout `.pt` est chargé avec `weights_only=True` via `src/core/safe_load.py` ; un checkpoint malveillant ne peut plus exécuter de code. Les anciens qui exigent le mode non sûr peuvent l'activer avec `WISHAI_UNSAFE_LOAD=1`.
- **XSS corrigées** dans la bibliothèque, le journal et les paramètres du tableau de bord, et l'infobulle du visualiseur (texte externe échappé, liens validés, `rel="noopener noreferrer"`).
- **Pages plus strictes** : une Content-Security-Policy bloque tout script écrit dans une page et limite les connexions à ce serveur, Hugging Face et GitHub. Tout ordre envoyé aux serveurs doit être en JSON.
- **Dépendances** : `datasets` 5.0.1 ou plus récent (les versions d'avant pouvaient lire des fichiers hors du jeu téléchargé). L'installateur utilise des versions fixes.
- **`SECURITY.md`** : comment signaler une faille en privé.
- L'installation optionnelle de Julia et la création d'un environnement virtuel demandent maintenant une confirmation explicite (en mode non interactif, la réponse est « non »).

### 🐛 Corrigé

**Entraînement**

- **La reprise automatique après un arrêt critique ne marchait jamais** : `go.py` lisait `control.json` une seule fois, avant que le moniteur ait pu écrire `reprendre`. L'entraînement se termine maintenant avec le code 3, le lanceur attend (`src/core/reprise.py`), puis relance avec `--resume` (8 relances max). Même logique dans `quick.py`, qui repart de zéro.
- **Les niveaux de protection étaient ignorés** : le niveau est maintenant choisi selon la RAM totale, ou forcé avec `WISHAI_PROTECTION` / `system/protection.json`. Un dépassement de VRAM déclenche un vrai arrêt critique, et la protection est revérifiée toutes les ≥ 5 s.
- **Calcul plus fiable** : un seul pas d'entraînement partagé (accumulation de gradients, `clip_grad_norm_`, garde NaN/inf, arrêt sur divergence après 20 pas invalides) ; découpage train/validation stable quand on ajoute des données ; encodage BPE par morceaux avec avertissement pour les caractères inconnus.
- **Sauvegardes plus fiables** : écriture atomique des checkpoints ; checkpoints corrompus renommés `.corrompu` au lieu de planter ; meilleur modèle sauvegardé dans tous les modes et restauré à la fin s'il est meilleur. Les entraînements chronométrés planifient 90 % de la durée demandée, avec une échéance stricte.
- **Suivi en direct** : l'avancement, la vitesse et les pauses ne s'actualisaient qu'à chaque test. Un arrêt de sécurité est présenté comme une pause avec ce qu'il faut faire, et le temps restant ne commence plus à « 1s ».
- Le tableau de bord restait à 0 % pour les modèles affinés ; une pause mémoire s'affichait comme un entraînement bloqué.
- « Arrêter » faisait perdre l'IA en cours de création et laissait jusqu'à 250 Mo de fichiers cachés. Elle est maintenant enregistrée d'abord ; s'il n'y a encore rien à enregistrer, les restes vont à la Corbeille.
- Un arrêt demandé pendant le chargement d'un affinage était ignoré ; après une fermeture en plein démarrage, l'ouverture suivante affichait « Préparation des données » alors que rien ne tournait.
- `go.py` / `quick.py` arrêtent maintenant le tableau de bord et le moniteur qu'ils ont lancés (plus de processus orphelins).

**Chat**

- Quand plusieurs IA sont demandées de suite, c'est bien la dernière qui est chargée.
- Avec deux tableaux de bord ouverts, les liens du chat ramènent à celui qui l'a ouvert.
- Le chat pouvait rester bloqué sur « Préparation… » ou s'ouvrir à moitié chargé (« Aucun modèle chargé »). Ses erreurs disent maintenant ce qui s'est passé et quoi faire.
- Plantage du serveur quand le client se déconnecte en plein flux ; différence d'espaces entre le chat et la tokenisation d'entraînement.

**Bibliothèque et installation**

- La plupart des sources se téléchargent enfin (elles étaient refusées), y compris celles qui ne sont ni en français ni en anglais.
- Une deuxième source ne fait plus planter la combinaison, la page affiche le vrai résultat, et ton `data/data.txt` n'est plus écrasé.
- La bibliothèque affichait toujours « Serveur Python non actif », même quand le serveur tournait ; ses liens avec le tableau de bord étaient cassés.
- `require.py` : dépendance de l'export ONNX (`onnxscript`) ajoutée ; build PyTorch CUDA choisi automatiquement (repli CPU, override `WISHAI_TORCH_INDEX`) ; plus de téléchargement de `torchvision` / `torchaudio`.
- Mauvais chemin de `session.json` ; `import sys` manquant dans `scripts/Config/utils.py`.
- L'affinage ne plante plus quand la page lit son journal au moment où il l'écrit (Windows).
- Une IA acceptée par le verdict ne s'arrête plus en boucle faute de mémoire graphique, et un texte trop court affiche un message clair.
- Le chat garde la même adresse d'un lancement à l'autre, donc son historique.
- Le tableau de bord signale quand WishAI ne répond plus, au lieu de rester sur « en cours ».
- Une pause pour mémoire ne fait plus passer l'entraînement pour arrêté.

### 📦 Licence, dépôt et outils

- **Nouvelle licence : Apache 2.0**, qui remplace l'ancienne licence WishAI. WishAI peut maintenant être utilisé, modifié, partagé et vendu selon les termes du fichier `LICENSE`. Un fichier `NOTICE` a été ajouté.
- **Dépôt déplacé** vers `github.com/DevLiamDb/WishAi` (URL de clone mise à jour dans les deux README).
- **Fichiers réorganisés** : toutes les pages dans `ui/` (l'accueil est `ui/index.html`), le moteur Python dans `src/` (affinage compris), les jeux d'exemples dans `exemples/`, la documentation dans `docs/` (français dans `docs/fr/`). Les anciennes adresses `/index.html` et `/dashboard.html` y redirigent.
- **Export ONNX/GGUF fiabilisé** (`scripts/export.py`) : architecture lue directement depuis `modele.pt` (repli sur `log_active.json`), métadonnées du tokenizer BPE (`tokenizer.ggml.*`) dans les fichiers `.gguf`, nom de modèle validé.
- **Tests** : 184 tests dans `tests/`, sur processeur et sans téléchargement (`python -m unittest discover -s tests`), lancés par GitHub Actions à chaque push et pull request.
- **Releases automatiques** : un tag `v*` lance les tests, construit et essaie l'installateur, puis prépare un brouillon de version avec son SHA256 et sa preuve d'origine.
- **README refaits**, en français et en anglais : nouvelle bannière, aperçu du trailer, captures de l'application actuelle et chiffres à jour.
- **Guide de la ligne de commande** : [`docs/fr/CLI.md`](CLI.md), avec chaque commande, option et code de sortie.

---

## [1.5.3] - 2026-08-11

Refactor interne, durcissement sécurité, et corrections de la bibliothèque de datasets.

### 📚 Bibliothèque de datasets

- **Téléchargements HuggingFace "raw" réparés** : `--is_raw_hf` n'était jamais reconnu comme argument dans `telecharger.py`, ce qui cassait silencieusement 99 des 135 sources curées (73 % de la bibliothèque), indépendamment de la validité du dataset HuggingFace visé. `telecharger.py` devine désormais automatiquement la config HF, le split et le champ texte à partir du `raw_id` — ces sources refonctionnent.
- **Retrait de 26 sources non fonctionnelles** : 18 identifiants HuggingFace morts (confirmés par recherche — renommés, supprimés ou jamais valides) et 8 datasets "gated" (nécessitent un compte HF + acceptation de licence) retirés de `datasets.json`, `library.html` et `DATASETS.md` (EN+FR). La bibliothèque passe de 135 à 109 sources — toutes vérifiées comme existantes et accessibles sans étape manuelle supplémentaire.

### ♻️ Modifié

- **`nanogpt_bpe.py` découpé dans `src/core/`** : le script d'entraînement (1758 lignes) est désormais un orchestrateur d'environ 640 lignes qui délègue à cinq modules dédiés — `presets.py` (presets matériels + détection du PC), `protection_runtime.py` (surveillance RAM/VRAM/température), `config_wizard.py` (assistant de configuration interactif), `data_pipeline.py` (tokenizer + encodage BPE + cache) et `checkpoints.py` (reprise, fine-tuning, sauvegarde).
- **Documentation** : `README.md` / `CONTRIBUTING.md` / `DATASETS.md` (et versions françaises) mis à jour pour refléter la nouvelle structure `src/core/` et la bibliothèque à 109 sources.

### 🔒 Sécurité

- **`torch.load()` durci** : chaque chargement de checkpoint/modèle (7 emplacements) tente désormais `weights_only=True` avant de retomber sur `weights_only=False` uniquement en cas d'échec — réduit le risque d'exécution de code arbitraire via un fichier `.pt` malveillant, sans casser les checkpoints existants.
- **Suppression de `shell=True`** dans `require.py` et de **`os.system()`** dans `monitor.py`, remplacés par des appels `subprocess` directs.

### 🧹 Nettoyé

- Suppression du dossier `tests/` vide.
- Dédoublonnage de lignes répétées dans `.gitignore`.
- Le projet est désormais suivi par git (premier commit).

---

## [1.5.2] - 2026-06-25

Mise à jour majeure améliorant la fiabilité de l'entraînement, les logs, et la structure interne.

### ✨ Ajouté

- **Système de reprise d'entraînement (Recovery)** : L'IA sauvegarde maintenant son état avec robustesse, permettant de reprendre un entraînement exactement là où il s'est arrêté (utile en cas de crash, d'interruption volontaire ou d'erreur humaine).
- **Logs avancés et système temporaire** : Création d'un sous-dossier `TEMP/` dédié avec horodatage précis (date exacte, heures, secondes) pour un historique granulaire des entraînements sans polluer le dossier principal.
- **Enrichissement de `log_active.json`** : Ajout d'informations système cruciales en temps réel :
  - Le statut d'activation d'AMP (Automatic Mixed Precision) et de `torch.compile()`.
  - Le nombre réel de paramètres du modèle.
  - Le statut d'encodage BPE et Tokenisation, incluant le pourcentage de téléchargement des données et les dossiers/fichiers spécifiques utilisés.

### ♻️ Modifié

- **Détection dynamique** : Amélioration de la détection du modèle en cours pour le dashboard (ne dépend plus aveuglément de `active.json`).
- **Expérience Utilisateur (UX) du nuage de mots** : Le nuage de 4 000 tokens a été aplati de force en 2D strict (axe Z fixé à 0) et la rotation 3D a été désactivée, rendant l'interface beaucoup plus lisible.
- **Architecture de configuration modulaire** : `scripts/config.py` a été refactorisé. Au lieu d'avoir tout dans un seul fichier géant, le code est désormais proprement séparé dans un dossier `scripts/Config/` (`donnees.py`, `modeles.py`, `systeme.py`, `utilitaires.py`).
- **Optimisation de l'exportation ONNX/GGUF** : L'export des modèles se fait désormais de manière plus propre, directement dans le répertoire de chaque modèle (`model/<nom_du_modele>/`) avec l'ajout automatique du fichier `tokenizer.json`, au lieu de tout copier de force sur le Bureau.

### 🐛 Corrigé

- **Bug de "Shadowing" (`token.py`)** : Le script `scripts/token.py` créait un conflit avec les paquets Python standards, ce qui réinitialisait inopinément le tokenizer lors de l'exportation. Il a été renommé en `scripts/reset_token.py`.
- **Crash au chargement pour l'exportation** : `export.py` a été modifié pour gérer le chargement correct des modèles à partir des checkpoints d'entraînement (dictionnaires de poids + `log_active.json` pour la configuration) au lieu de supposer que l'objet PyTorch complet était sauvegardé, évitant ainsi le crash `AttributeError: 'dict' object has no attribute 'eval'`.

---

## [1.5.1] - 2026-06-25

### ✨ Ajouté

- **Moteur analytique Julia — Prédictions avancées de convergence**
  - **`src/estimations.jl`** — nouveau processus Julia tournant en arrière-plan aux côtés du script Python d'entraînement. Effectue deux analyses que Python ne peut pas faire efficacement :
    - **Risque d'overfitting Chinchilla** — calcule le ratio paramètres/tokens et classe le risque.
    - **Prédiction de plateau par courbe exponentielle** — ajuste une courbe pour estimer la perte asymptotique.
  - **IPC par fichiers** — Julia lit `model/{nom}/log_active.json` et produit `model/{nom}/insights.json`.
  - **Installation automatique de Julia** — `src/require.py` appelle `check_and_install_julia()` au démarrage.
  - **Dégradation gracieuse** — si Julia est absent, passe le processus sans planter.
- **Sauvegarde du meilleur modèle** : `nanogpt_bpe.py` sauvegarde désormais `best_model.pt` chaque fois que `val_loss` atteint un nouveau record absolu.
- **Tests** : **`tests/test_all.py`** — suite de tests automatisés couvrant toutes les fonctionnalités de la v1.5.1.

### ♻️ Modifié

- **Learning Rate adaptatif (Cosine Decay)**
  - **`get_lr(iteration)`** dans `nanogpt_bpe.py` — remplace le taux d'apprentissage fixe par un planning en deux phases (Warmup puis Cosine decay).
  - Le LR courant est enregistré dans `log_active.json`.
- **Dashboard — Intégration des métriques Julia**
  - **Carte Learning Rate** — nouvelle carte dans la rangée des métriques principales.
  - **Prédiction de plateau (Julia)** — la cellule "Plateau estimé" affiche maintenant le résultat du fit exponentiel de Julia.
  - **Cellule Overfitting Chinchilla** — nouvelle cellule affichant le niveau de risque.

---

## [1.5.0] - 2026-06-24

### ✨ Ajouté

- **Bot de téléchargement — vraies tailles et sources personnalisées**
  - **Vraies tailles de datasets HuggingFace** — `obtenir_taille_hf()` interroge l'API HuggingFace.
  - **Affichage des tailles dans le menu** — chaque source affiche maintenant la taille max et typique.
  - **Sources personnalisées** (`src/custom_sources.json`) — ajout de ses propres datasets sans toucher au code.
  - **Filtre de langue sur les datasets HuggingFace** — champ `langue_cible` ajouté.
  - **Sélection de langue obligatoire** — refuse désormais une entrée vide.
  - **Intégration de `langdetect`** — bibliothèque optionnelle importée au démarrage.
- **Rechargement à chaud et checkpoints pendant l'entraînement**
  - **Hot-reload** — après téléchargement d'une nouvelle source, l'entraînement la prend en compte à chaud via `reload_requested.flag`.
  - **Sauvegarde des checkpoints pendant l'entraînement** — les checkpoints sont sauvegardés toutes les `checkpoint_interval` étapes.

### ♻️ Modifié

- **Système de manifeste — 50% d'espace disque économisé**
  - **`data/{langue}/manifest.json`** remplace la copie dans `data.txt`, lu en streaming.
  - **`telecharger.py`** — écrit le manifeste sans copier aucun fichier.
  - **`tokenizer.py`** et **`nanogpt_bpe.py`** modifiés pour lire via le manifeste.

---

## [1.4.0] - 2026-06-24

### ✨ Ajouté

- **Bot automatique & téléchargement**
  - **Bot automatique** (`[a]` dans la bibliothèque) — système de téléchargement intelligent (Preset ou Personnalisé).
  - **Retry HuggingFace** — jusqu'à 4 tentatives en cas de connexion coupée.
- **Logs & auto-réparation**
  - **`src/bot_logger.py`** — système de logs structuré pour le bot.
  - **Auto-réparation** — désinstalle et réinstalle automatiquement via pip les dépendances corrompues.
  - **`tests/test_sources.py`** — vérifie la rapidité et la validité des sources HF.
- **Nouvelles commandes**
  - `./wish token`, `./wish repair`, `./wish logs`, `./wish chat --terminal`

### ♻️ Modifié

- **Tokenizer** : **Taille d'échantillon dynamique** — utilise 15 % du fichier (min 5 Mo, max 50 Mo) au lieu de 5 Mo fixes.

### 🐛 Corrigé

- **Menu bibliothèque** : une entrée vide ou invalide ne quitte plus le programme.

---

## [1.3.3] - 2026-06-24

### ✨ Ajouté

- **Système de raccourcis (`wish.bat`)** — point d'entrée unique (`go`, `chat`, `quick`, `config`, `serve`, `visual`).
- **Désinstallation des dépendances** : nouvelle option `[16]` dans `config.py`.

---

## [1.3.2] - 2026-06-24

### ♻️ Modifié

- **Structure du projet**
  - Racine nettoyée (8 fichiers restants).
  - Scripts de lancement dans `scripts/`.
  - Documentation dans `docs/`.
  - Interface web dans `web/`.
  - Fichiers système (`session.json`, etc.) dans `system/`.

---

## [1.3.1] - 2026-06-23

### ♻️ Modifié

- **Améliorations du visualiseur d'embeddings**
  - Couleurs plates (suppression des effets néon/glow).
  - Labels affichés uniquement au survol.
  - Système de filtres intelligent (Mots, Chiffres, Spéciaux, etc.).
  - Tokens fin-de-mot (`</w>`) réduits visuellement.

---

## [1.3.0] - 2026-06-23

### ✨ Ajouté

- **Historique IndexedDB** dans l'interface de chat.

### ♻️ Modifié

- **Interface de chat — refonte complète**
  - Suppression de la topbar, input pill arrondi.
  - Sélecteur de modèle intégré, panneau d'options fluide.
  - Sidebar flottante pour l'historique avec effet glassmorphism.
  - Glow violet en fond d'écran.
  - Bulles de chat améliorées (animations, bouton copier, vitesse).
  - Bouton **↺ Régénérer** pour relancer la génération.
  - Chargement automatique au changement de modèle (cache côté client).

### 🐛 Corrigé

- **Mismatch d'architecture dans `chat_server.py`** : correction de l'import pour supporter l'architecture RoPE/SwiGLU.
- **Espaces manquants** : ajout de `decode_token(id)` pour éviter les `strip()` intempestifs sur `</w>`.
- **`KeyError: 'hyperparams'`** : rétrocompatibilité des anciens checkpoints.

---

## [1.2.0] - 2026-06-21

### ✨ Ajouté

- **Dashboard — UI complète**
  - Écran idle animé avec redirection auto.
  - Bannière de fin d'entraînement.
  - 4 sections dépliables (Tendances, Performance, Analyse, Journal).
  - Affichage du dernier texte généré et tableau hyperparamètres.
  - Suivi de session en temps réel.
- **`quick.py`** — mode rapide zéro config.
- **Interface de chat** web et script serveur `serve.py`.
- Boucle de reprise automatique phase 3 dans `go.py`.

### 🐛 Corrigé

- Code dupliqué dans `library.html`.
- Import manquant dans `telecharger.py`.

### 📄 Documentation

- Menu `config.py` documenté dans le README.

---

## [1.1.0] - 2026-06-21

### ♻️ Modifié

- **Architecture modernisée** : passage de GPT-2 (2019) à LLaMA/Mistral (2024).
  - RMSNorm, RoPE, SwiGLU, sans biais (`bias=False`).

### ⚡ Amélioré

- Port monitor dynamique (`monitor_port.json`).
- Avertissement virtualenv.
- **Dashboard SSE** : passage en Server-Sent Events au lieu du polling setInterval.
- Comparaison multi-modèles dans le dashboard.
- Filtrage qualité robuste pour Common Crawl.

### 🐛 Corrigé

- Protection contre le plantage si `data.txt` est vide.

### 📄 Documentation

- **`CONTRIBUTING.md`** créé.

---

## [1.0.0] - 2026-06-21

Première version stable. Passe en revue du code, correction des bugs et ajout d'un filet de sécurité (tests).

### ✨ Ajouté

- **Support Apple Silicon (MPS)**.
- **Précision mixte (AMP)** (autocast bf16/fp16).
- **`torch.compile`** sur Linux+CUDA.
- **Smoke tests** sans dépendances externes.

### ♻️ Modifié

- Modèle extrait dans `src/model.py`.

### 🐛 Corrigé

- Ligne parasite `shu` dans `nanogpt_bpe.py`.
- Erreur `NameError` sur `supprimer_donnees()`.
- Tokenizer non réentraîné silencieusement (ajout de la signature du dataset).
- Écriture de `control.json` rendue atomique.
- Clignotement du dashboard au démarrage.

### 🧹 Nettoyé

- Imports inutilisés et variables mortes retirés.
- Nettoyage des f-strings inutiles.

### 🗑️ Retiré

- `btn_dashboard.py` (bouton flottant).

### 📄 Documentation

- Mise à jour des README.
