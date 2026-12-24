# Changelog

Toutes les corrections et améliorations notables de WishAI.

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/). Heures en heure américaine (ET).

---

## [1.6.0] - 2026-12-23

### 📁 Plus simple à lancer et à parcourir

- **Un double-clic pour démarrer** (Windows) : `Lancer WishAI.bat` installe ce qui manque, puis ouvre WishAI. Les deux README commencent par ces trois étapes.
- **Fichiers réorganisés** : toutes les pages dans `ui/`, le moteur Python (affinage compris) dans `src/`, les jeux d'exemples dans `exemples/`, la documentation dans `docs/` (français dans `docs/fr/`). L'ancienne adresse `/index.html` redirige vers la nouvelle page.

### ⏯️ Reprendre, suivre et garder le meilleur

- **Reprendre un entraînement ou un affinage interrompu**, depuis l'accueil ou avec `wishai resume`.
- **L'affinage se suit sur le tableau de bord**, avec ses propres chiffres et des réponses d'essai ; il s'arrête tout seul, et la ligne de commande envoie une notification.
- **À la fin, garder le meilleur moment, la fin, ou les deux** ; l'état non choisi est supprimé, et la copie `best_model.pt` disparaît une fois l'IA enregistrée (environ 80 Mo de moins par IA).
- **Prompt détaillé par catégorie** pour faire écrire tes exemples par une IA.
- Barre d'avancement en LED ; une réponse régénérée dans le chat s'efface en fondu au lieu de se vaporiser ; le bouton « Effets » est retiré.

### 🎨 Apparence

- Nouvelle icône d'application ; les titres « WishAI » ramènent à l'accueil ; les IA non affinées sont marquées « Remplisseur ».
- Le chat prend la couleur de l'IA chargée et a les liens Accueil, Données et Affiner. Le réglage « Thème clair », sans effet, est retiré.

### 🔒 Sécurité et corrections

- Une page servie par un autre serveur du même ordinateur ne peut plus piloter WishAI (`Origin` doit avoir le même port que `Host`).
- **Corrigé** : quand plusieurs IA sont demandées de suite, c'est bien la dernière qui est chargée.
- **Corrigé** : avec deux tableaux de bord ouverts, les liens du chat ramènent à celui qui l'a ouvert.

### 🪟 Page d'affinage et première IA

- **L'affinage a sa propre page** (`ui/affiner/`) : IA de départ, exemples (fichier existant, import ou éditeur intégré), nom, étapes, progression en direct, arrêt et résultat. Elle remplace le petit formulaire de l'accueil et l'ancienne page `sft.html`.
- **Créer une IA depuis l'accueil**, avec le nom de ton choix, même quand tu en as déjà. Un écran de bienvenue s'affiche quand il n'y en a pas encore.
- **Choisis sa couleur** quand tu crées ou affines une IA (six au choix). Elle est gardée quand tu changes son nom.
- **La lumière de l'accueil suit tes IA** : survole ou ouvre une IA et le fond, le logo, les boutons et leurs lueurs prennent sa couleur. Les écrans d'affinage et d'entraînement font pareil.
- **L'entraînement continue quand tu fermes l'application** : la fenêtre et le chat sont retirés de la mémoire, il ne reste qu'une icône près de l'horloge. Clique dessus, ou rouvre WishAI, pour retrouver le même entraînement. Une notification te prévient quand l'IA est prête. « Arrêter et quitter », dans le menu de l'icône, enregistre d'abord l'IA.
- **Un vrai bilan à la fin de l'entraînement** : courbe de progression, meilleur et pire moment, plus grand bond, premiers et derniers textes. Il s'ouvre pour chaque IA depuis sa carte. « Discuter avec lui » et « L'affiner (SFT) » sont juste à côté.
- **Taille et textes au choix pour une nouvelle IA** : quatre tailles, n'importe quel fichier de `data/`. La durée est estimée pour ton PC et remplace les 30 minutes fixes.
- **Modes simple et avancé** pour créer une IA : en avancé, tu règles couches, largeur, têtes, contexte, lot, dropout, vitesse d'apprentissage et nombre de lectures.
- **Téléchargements de la bibliothèque réparés** : une deuxième source ne fait plus planter la combinaison, la page affiche le vrai résultat, et ton `data/data.txt` n'est plus écrasé.
- **CLI** : `download`, `train --size/--data`, `help`, erreurs et statut plus clairs. Les sources ni françaises ni anglaises ne sont plus refusées au téléchargement.
- **CLI** : `wishai` seul (tout voir, l'essentiel d'abord) et `wishai data` (liste et recherche des sources).
- **Catalogue** : la bibliothèque affiche aussi les sources de texte trouvées par `src/chercher_sources.py` (licences déclarées, non vérifiées).
- **Filtres** : filtre par source et bouton « Tout » qui affiche les 109 jeux sans filtre.
- **Licences** : seules les sources à licence connue se téléchargent ; le non commercial est réservé à l'usage personnel. Les crédits sont notés dans `data/CREDITS.md`. La plupart des sources de la bibliothèque se téléchargent enfin (elles étaient toutes refusées).
- **Tout télécharger** : chaque carte affiche la taille et le nombre de mots maximum, avec un bouton pour tout prendre. Les lueurs suivent la couleur du logo.
- **Logos des éditeurs** sur les cartes de la bibliothèque, redessinées comme le panneau d'une IA.
- **Cartes qui se retournent** dans la bibliothèque : touche-en une pour savoir ce que c'est et ce que ton IA y apprend.
- **Bibliothèque refaite** : même design que l'appli, état du téléchargement sur chaque carte, et un onglet « Mes textes » pour voir et supprimer tes fichiers.
- **Bouton pause**, dans l'application et dans le menu de l'icône. La pause ne compte pas dans les 30 minutes.
- **Menu de l'icône plus complet** : progression en direct, pause, arrêt, garder le PC éveillé ; puis bilan et chat quand l'IA est prête.
- **Serveur de l'application plus léger** : environ 35 Mo de RAM au lieu de 480, car il ne charge plus PyTorch.
- **Carte des mots** (`ui/mots/`) refaite en plein écran : chaque mot entier que ton IA connaît est un point lumineux, placé près des mots qu'elle trouve proches. Zoom, déplacement, recherche, groupes en six couleurs, filtres par famille et par fréquence, liens entre les mots et fiche pour chaque mot. Elle s'ouvre depuis chaque IA, marche pour les modèles affinés et n'a pas besoin d'Internet. Elle remplace l'ancien nuage de points ; l'entraînement n'écrit plus `embeddings.json`.
- La page d'accueil s'appelle maintenant `ui/index.html` (`/dashboard.html` y redirige toujours).
- Quand WishAI est fermé, les pages le disent et se reconnectent toutes seules, au lieu d'afficher « Failed to fetch ».
- **Corrigé** : le tableau de bord restait à 0 % pour les modèles affinés ; une pause mémoire s'affichait comme un entraînement bloqué.
- **Corrigé** : dans l'application, « Arrêter » faisait perdre l'IA en cours de création et laissait jusqu'à 250 Mo de fichiers cachés. Elle est maintenant enregistrée d'abord ; s'il n'y a encore rien à enregistrer, les restes vont à la Corbeille.
- **Corrigé** : l'écran d'entraînement n'avançait qu'à chaque test. L'avancement, la vitesse et les pauses s'affichent maintenant en direct, un arrêt de sécurité est présenté comme une pause avec ce qu'il faut faire, et le temps restant ne commence plus à « 1s ».
- **Corrigé** : après une fermeture de l'application en plein démarrage, l'ouverture suivante affichait « Préparation des données » alors que rien ne tournait.
- **Corrigé** : un arrêt demandé pendant le chargement d'un affinage était ignoré.
- **Corrigé** : le chat pouvait s'ouvrir à moitié chargé (« Aucun modèle chargé », mise en page cassée) pendant le chargement de l'IA.

### 🟪 Les modèles en carrés

- Accueil : un carré coloré par modèle, avec des animations d'apparition.
- **Réglages du SFT** : lots jusqu'à 16 selon la carte graphique, taux d'apprentissage 1e-4, nombre d'étapes choisi selon le nombre d'exemples ; validation mélangée et complète.
- Nouveau fichier d'exemples `english_basics.json` (250 questions et réponses simples).

### 💬 Réponses du chat

- **Moins de répétitions** : le chat utilise maintenant top-p (0,9) et une légère pénalité de répétition (1,1).
- **Cache KV** pendant la génération : environ 3 fois plus rapide sur processeur, pas de gain mesurable sur carte graphique pour les tailles de modèles actuelles.

### 🧰 Ligne de commande `wishai`

- **Une seule commande pour tout** : `wishai list | check | train | sft | chat | status | stop | rename | delete | bench`. `--json` et des codes de sortie fixes pour les scripts et les IA.
- **Verdict avant entraînement** (🟢 🟡 🔴) : dit si ça passe sur ta carte graphique, dans la commande, `go.py`, le SFT et l'application.
- **Attention plus rapide** (SDPA de PyTorch) : sur un modèle de 10 M (RTX 3050 Ti), environ 13 % d'étapes d'entraînement en plus par seconde et 14 % de mémoire graphique en moins.
- Chaque modèle garde maintenant son propre tokenizer.

### 📄 Licence et dépôt

- **Nouvelle licence : Apache 2.0**, qui remplace l'ancienne licence WishAI. WishAI peut maintenant être utilisé, modifié, partagé et vendu selon les termes du fichier `LICENSE`. Un fichier `NOTICE` a été ajouté.
- Dépôt déplacé vers `github.com/DevLiamDb/WishAi` (URL de clone mise à jour dans les deux README).

### 🖥️ Application de bureau (Tauri 2)

- **Nouvelle application WishAI** (`app/`, Windows) : le dashboard s'ouvre dans sa propre fenêtre, sans navigateur. Compilation avec `cargo build --release` dans `app/` ; l'exécutable doit rester dans le dossier WishAI. Python et ses modules restent nécessaires.
- **Liste des modèles** sur l'accueil : discuter, affiner (SFT), renommer (met à jour le dossier et les fichiers du modèle) et supprimer (vers la Corbeille). Un bouton crée le premier modèle.
- **SFT sans commande** : on choisit ou on ajoute un fichier d'exemples, puis on lance. Avec des questions et réponses, le modèle apprend à répondre ; avec du texte seul, il s'affine sur ce texte.

### 🎨 Nouveau design

- **Nouvelle police : Geist** (SIL OFL), incluse, fonctionne hors ligne.
- **Interface du chat refaite** (thème sombre uniquement) : nouvelle zone de message, menu des modèles, fenêtre de recherche, barre latérale repliable et icônes SVG. Le texte supprimé se dissout en brume de particules.
- **Dashboard refait dans le même design** : un état principal, les mesures, et un bilan qui explique l'état du modèle et quoi faire, sous forme de questions et réponses simples. Sans entraînement en cours, un écran d'accueil donne accès au dashboard, à la bibliothèque, au chat et à la page des effets.
- **Une seule règle de couleurs** : vert = tout va bien, jaune = à surveiller, orange = agir bientôt, rouge = arrêt, bleu = information. Une lueur douce met en avant ce qui demande de l'attention.
- **États animés de l'IA** : un atome pendant la réflexion, un réseau pendant le chargement du modèle, un thermomètre quand le GPU atteint 80 °C.
- Les animations sont plus douces quand le système demande moins de mouvement.
- **Trailer du design** : `assets/trailer_design.mp4` (16 s, sans son).

### 🔒 Sécurité

- **Serveurs locaux durcis** (dashboard, monitor, chat, visual) : ils restent sur localhost (`./wish visual` passe maintenant par `dashboard.py` au lieu de `python -m http.server`) et refusent toute requête dont le `Host` ou l'`Origin` n'est pas local (CSRF / DNS rebinding), n'envoient plus `Access-Control-Allow-Origin: *`, ne servent qu'une liste blanche de fichiers (jamais `system/`, les tokens, les sources ou les checkpoints), valident les noms de modèles / chemins / ids de datasets (traversée de chemin de `/api/load` corrigée, injection d'arguments du téléchargeur corrigée), limitent les corps de requête à 1 Mo et ajoutent les en-têtes `nosniff` / `X-Frame-Options` / `Referrer-Policy`. Nouveau module `src/core/web_security.py`.
- **Chargement sûr des checkpoints** : tout `.pt` est chargé avec `weights_only=True` via `src/core/safe_load.py` ; un checkpoint malveillant ne peut plus exécuter de code. Les anciens checkpoints qui exigent le mode non sûr peuvent l'activer avec `WISHAI_UNSAFE_LOAD=1`.
- **XSS corrigées** dans la bibliothèque de datasets, le journal/les paramètres du dashboard et l'infobulle du visualiseur (tout texte externe est échappé ; liens validés ; `rel="noopener noreferrer"`).
- L'installation optionnelle de Julia et la création d'un environnement virtuel demandent maintenant une confirmation explicite (en mode non interactif, la réponse est « non »).

### 🐛 Corrigé

- **La reprise automatique après un arrêt critique ne marchait jamais** : `go.py` lisait `control.json` une seule fois, avant que le moniteur ait pu écrire `reprendre`. L'entraînement se termine maintenant avec le code 3, le lanceur attend (`src/core/reprise.py`), puis relance avec `--resume` (8 relances max). Même logique dans `quick.py`, qui repart de zéro.
- La bibliothèque affichait toujours le bandeau « Serveur Python non actif », même quand le serveur tournait.
- Le chat pouvait rester bloqué sur « Préparation… ». Les erreurs du chat disent maintenant ce qui s'est passé et quoi faire.
- **Les niveaux de protection étaient ignorés** : le niveau est maintenant choisi selon la RAM totale, ou forcé avec `WISHAI_PROTECTION` / `system/protection.json`. Un dépassement de VRAM déclenche un vrai arrêt critique, et la protection est revérifiée toutes les ≥ 5 s.
- **Fiabilité de l'entraînement** : un seul pas d'entraînement partagé (accumulation de gradients, `clip_grad_norm_`, garde NaN/inf, arrêt sur divergence après 20 pas invalides) ; les entraînements chronométrés planifient 90 % de la durée demandée avec une échéance stricte ; `best_model.pt` sauvegardé dans tous les modes et restauré à la fin s'il est meilleur ; écriture atomique des checkpoints ; checkpoints corrompus renommés `.corrompu` au lieu de planter ; découpage train/validation stable quand on ajoute des données ; encodage BPE par morceaux avec avertissement pour les caractères inconnus.
- `go.py` / `quick.py` arrêtent maintenant le dashboard et le monitor qu'ils ont lancés à leur sortie (plus de processus orphelins).
- Liens cassés entre `dashboard.html` et la bibliothèque, mauvais chemin de `session.json`, `import sys` manquant dans `scripts/Config/utils.py`, plantage du serveur de chat quand le client se déconnecte en plein flux, différence d'espaces entre le chat et la tokenisation d'entraînement.
- `require.py` : dépendance de l'export ONNX (`onnxscript`) ajoutée ; build PyTorch CUDA choisi automatiquement (repli CPU, override `WISHAI_TORCH_INDEX`) ; plus de téléchargement de `torchvision` / `torchaudio`.

### ♻️ Modifié

- `/api/status` du serveur de chat renvoie aussi la température du GPU (`temp`).
- **Papers with Code retiré** de la bibliothèque de datasets (le service est fermé) ; la route `/api/pwc` a disparu.

### ✨ Ajouté

- **Supervised Fine-Tuning (`./wish sft`)** : `src/sft_train.py` et `src/sft_pipeline.py` pour affiner un modèle WishAI pré-entraîné sur des datasets JSON prompt/réponse (`exemples/`), avec tokens spéciaux (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`), masquage du prompt et décalage causal, décroissance cosinus du LR, gradient clipping, restauration de `best_model.pt`, et prise en charge automatique du format SFT + arrêt sur `<|end|>` dans le chat web et terminal.
- **Export ONNX/GGUF fiabilisé (`scripts/export.py`)** : lecture de l'architecture directement depuis `modele.pt` (repli sur `log_active.json`), ajout des métadonnées du tokenizer BPE (`tokenizer.ggml.*`) dans les fichiers `.gguf` et validation du nom de modèle.
- **Tests unitaires** : 155 tests dans `tests/`, CPU uniquement, sans téléchargement. Lancement : `python -m unittest discover -s tests`.
- **`README.md` refondu avec visuels et vrai GIF en direct** : nouvelle bannière dark-mode (`assets/banner.png`), GIF animé du workflow terminal (`assets/demo_workflow.gif`), schéma d'architecture (`assets/architecture.png`), mise en page texte + visuels côte à côte, et un **vrai enregistrement en direct de `dashboard.html`** (`assets/dashboard_live.gif`) capturé via Playwright pendant l'entraînement réel d'un mini-modèle `WishAI_BPE` sur GPU.
- **Workflow GitHub Actions** (`.github/workflows/tests.yml`) qui lance la suite de tests à chaque push et pull request.

---

## [1.5.3] — 2026-08-11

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

## [1.5.2] — 2026-06-25 12h10.pm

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

## [1.5.1] — 2026-06-25 9h20.am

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

## [1.5.0] — 2026-06-24 18h13.pm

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

## [1.4.0] — 2026-06-24 9h22.am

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

## [1.3.3] — 2026-06-24 8h26.am

### ✨ Ajouté

- **Système de raccourcis (`wish.bat`)** — point d'entrée unique (`go`, `chat`, `quick`, `config`, `serve`, `visual`).
- **Désinstallation des dépendances** : nouvelle option `[16]` dans `config.py`.

---

## [1.3.2] — 2026-06-24 07:54.am

### ♻️ Modifié

- **Structure du projet**
  - Racine nettoyée (8 fichiers restants).
  - Scripts de lancement dans `scripts/`.
  - Documentation dans `docs/`.
  - Interface web dans `web/`.
  - Fichiers système (`session.json`, etc.) dans `system/`.

---

## [1.3.1] — 2026-06-23 20:07.pm

### ♻️ Modifié

- **Améliorations du visualiseur d'embeddings**
  - Couleurs plates (suppression des effets néon/glow).
  - Labels affichés uniquement au survol.
  - Système de filtres intelligent (Mots, Chiffres, Spéciaux, etc.).
  - Tokens fin-de-mot (`</w>`) réduits visuellement.

---

## [1.3.0] — 2026-06-23 19:34.pm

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

## [1.2.0] — 2026-06-21 18:28.pm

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

## [1.1.0] — 2026-06-21 18:20.pm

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

## [1.0.0] — 2026-06-21 18:20.pm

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
