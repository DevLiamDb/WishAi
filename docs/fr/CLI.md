<div align="right">

[🇬🇧 English](../CLI.md) | 🇫🇷 Français

</div>

# 🧰 La ligne de commande de WishAI

<div align="center">
<img src="../../assets/images/French/cli.webp" srcset="../../assets/images/French/cli-800.webp 800w, ../../assets/images/French/cli.webp 2552w" sizes="(max-width: 800px) 100vw, 800px" width="2552" height="1359" alt="Terminal Windows avec des commandes wishai" />
</div>

WishAI a **deux** commandes. Dans le doute, prends `wishai`.

- **`wishai`** : une action par commande, sans jamais poser de question. Faite pour aller vite, pour les scripts et pour les IA.
- **`wish`** : des raccourcis qui ouvrent une page ou un menu et te guident. [Voir plus bas](#wish).

`wishai` répond dans la langue choisie dans l'application (français ou anglais). `WISHAI_LANG=fr` ou `WISHAI_LANG=en` en impose une. Avec `--json`, les clés restent les mêmes dans les deux langues.

**Sommaire :** [Lancer la commande](#lancer) · [De zéro au chat](#parcours) · [Toutes les commandes](#commandes) · [JSON et codes de sortie](#json) · [Notifications](#notifications) · [Variables](#variables) · [Raccourcis `wish`](#wish) · [Problèmes courants](#problemes)

---

<a id="lancer"></a>
## Lancer la commande

Installe d'abord WishAI ([3 étapes](README.md#demarrer)), puis ouvre un terminal **dans le dossier de WishAI**. Par défaut, dans PowerShell :

```powershell
cd "$env:LOCALAPPDATA\Programs\WishAI"
```

| Terminal | Tape |
|----------|------|
| PowerShell | `.\wishai.bat list` |
| Invite de commandes (cmd) | `wishai.bat list` |
| Git Bash | `./wishai.bat list` |

Garde le `.bat` : sans lui, Windows ouvre l'application (`wishai.exe`). Dans la suite, les exemples sont écrits pour PowerShell ; dans un autre terminal, change le début comme dans le tableau. Les titres et les phrases disent `wishai` pour faire court. Si un dossier `.venv` existe, il est utilisé automatiquement.

```powershell
.\wishai.bat --help          # toute l'aide
.\wishai.bat train --help    # l'aide d'une commande (ou : .\wishai.bat help train)
```

Une faute de frappe ? WishAI propose la commande la plus proche :

```text
« trian » n'existe pas. Tu voulais dire « train » ?
```

---

<a id="parcours"></a>
## De zéro au chat

```powershell
.\wishai.bat check                                            # 1. est-ce que ça passe sur ce PC ?
.\wishai.bat data wiki --langue fr                            # 2. chercher des textes
.\wishai.bat download fr_wiki --mo 50                         # 3. en télécharger 50 Mo
.\wishai.bat train mon-ia --data data/fr/data.txt             # 4. entraîner sur ces textes
.\wishai.bat chat mon-ia "Il était une fois"                  # 5. elle continue ton texte
.\wishai.bat sft mon-ia --data mes-questions.json             # 6. lui apprendre à répondre
.\wishai.bat chat mon-ia-sft "Qu'est-ce qu'une fleur ?"       # 7. lui poser une question
```

Les étapes 2 et 3 sont facultatives : s'il n'y a aucun texte sur le PC, `.\wishai.bat train mon-ia` en télécharge (des histoires en anglais).

Affine dans la langue que ton IA a lue. Les fichiers `english_basics.json` et `stories.json` fournis sont en anglais.

---

<a id="commandes"></a>
## Toutes les commandes

| Commande | À quoi elle sert |
|----------|------------------|
| [`wishai`](#c-vue) | Tout voir d'un coup |
| [`check`](#c-check) | Savoir si un entraînement passe sur ce PC |
| [`data`](#c-data) | Chercher des sources de textes |
| [`download`](#c-download) | Télécharger une source |
| [`train`](#c-train) | Créer et entraîner une IA |
| [`sft`](#c-sft) | Affiner une IA avec des exemples |
| [`status`](#c-status) · [`stop`](#c-status) | Suivre ou arrêter l'entraînement |
| [`resume`](#c-resume) | Reprendre un entraînement interrompu |
| [`chat`](#c-chat) | Obtenir une réponse d'une IA |
| [`list`](#c-list) · [`rename`](#c-list) · [`delete`](#c-list) | Gérer tes IA |
| [`bench`](#c-bench) | Mesurer la vitesse du PC |
| `app` | Ouvrir l'application de bureau |
| [`install`](RASPBERRY_PI.md#installer-depuis-ton-pc-le-plus-simple) | Installer WishAI sur un Raspberry Pi ou un Mac par SSH |
| [`info`](#c-more) | Voir la fiche d'une IA |
| [`doctor`](#c-more) | Vérifier le matériel et l'installation |
| [`export`](#c-more) | Exporter une IA en GGUF ou ONNX |
| [`pause`](#c-more) | Mettre l'entraînement en pause |
| [`logs`](#c-more) | Lire le journal d'un entraînement |
| [`serve`](#c-more) | Servir les pages dans un navigateur |
| [`lang`](#c-more) | Choisir la langue |
| [`completion`](#c-more) | Complétion dans bash ou zsh |
| [`remote`](RASPBERRY_PI.md#piloter-le-pi-depuis-ton-pc) | Voir les entraînements des autres machines |

<a id="c-vue"></a>
### `wishai` : tout voir d'un coup

```powershell
.\wishai.bat
```

Affiche l'entraînement en cours, l'état du PC, tes modèles, tes textes, le nombre de sources disponibles et la liste des commandes.

<a id="c-check"></a>
### `wishai check [modele]` : est-ce que ça passe ?

```powershell
.\wishai.bat check             # pour un nouveau modèle de taille MINI
.\wishai.bat check mon-ia      # pour affiner ce modèle
```

- 🟢 ça passe
- 🟡 ça risque d'être juste ou lent, avec la raison
- 🔴 impossible sur cette carte graphique (code de sortie 5)

<a id="c-data"></a>
### `wishai data [mot]` : chercher des textes

```powershell
.\wishai.bat data                                      # les 20 premières sources
.\wishai.bat data wiki --langue fr                     # contenant « wiki », en français
.\wishai.bat data code --usage commercial --limite 0   # toutes, pour un usage commercial
```

| Option | Effet | Par défaut |
|--------|-------|------------|
| `mot` | Cherche dans l'identifiant et le nom | tout |
| `--langue` | `fr`, `en`, `multi`… | toutes |
| `--usage` | `perso` ou `commercial` | `perso` |
| `--limite` | Nombre de lignes, `0` pour tout | `20` |
| `--tout` | Montre aussi les sources non téléchargeables, avec la raison | non |

Chaque ligne donne `id | licence | langue | remarque`. C'est l'`id` qu'il faut donner à `download`. Les licences sont déclarées par les auteurs, WishAI ne les a pas vérifiées.

<a id="c-download"></a>
### `wishai download <id>` : télécharger une source

```powershell
.\wishai.bat download fr_wiki --mo 50
```

| Option | Effet | Par défaut |
|--------|-------|------------|
| `--mo` | Quantité maximale, en Mo | `50` |
| `--usage` | `perso` ou `commercial` | `perso` |

Une source sans licence connue, ou incompatible avec ton usage, est refusée. Le crédit de l'auteur est ajouté à `data/CREDITS.md`.

<a id="c-train"></a>
### `wishai train <nom>` : créer une IA

```powershell
.\wishai.bat train mon-ia
.\wishai.bat train conteur --size SMALL --data data/fr/contes.txt
```

| Option | Effet | Par défaut |
|--------|-------|------------|
| `--size` | `NANO` (~2 M), `SMALL` (~7 M), `MINI` (~21 M) ou `MEDIUM` (~43 M) | `MINI` |
| `--data` | Un fichier de textes précis | Les premiers textes trouvés dans `data/` (manifeste d'abord, sinon tous les `.txt` d'un dossier) |

- La commande **occupe le terminal** jusqu'à la fin. Pour suivre ou arrêter l'entraînement, ouvre un deuxième terminal et utilise `status` ou `stop`.
- Un téléchargement ne remplace jamais un `data/data.txt` existant. Pour apprendre des textes que tu viens de télécharger, indique-les : `--data data/fr/data.txt` (français), `data/en/data.txt` (anglais) ou `data/multi/data.txt`.
- La durée dépend de la taille, des textes et du PC.
- Le nom accepte les lettres, les chiffres, les espaces, `-` et `_`. Un nom déjà pris est refusé.
- Le résultat est rangé dans `model/<nom>/`.
- La taille LARGE passe par `wish go`. Les réglages sur mesure, par `wish go` ou le mode Avancé de l'application.

<a id="c-sft"></a>
### `wishai sft <base> --data <fichier>` : lui apprendre à répondre

```powershell
.\wishai.bat sft mon-ia --data english_basics.json
.\wishai.bat sft mon-ia --data C:\textes\mes-questions.json --name assistant --steps 2000
```

| Option | Effet | Par défaut |
|--------|-------|------------|
| `--data` | **Obligatoire.** Un fichier `.json` ou `.txt` : un chemin, ou le nom d'un fichier du dossier `examples/` | |
| `--name` | Nom de la nouvelle IA | `<base>-sft` |
| `--steps` | Nombre d'étapes, `0` pour automatique | `0` |

L'IA de départ n'est pas modifiée. Le fichier contient une liste de questions et de réponses :

```json
[
  {"prompt": "Quelle est la couleur du ciel ?", "response": "Le ciel est bleu."},
  {"prompt": "Dis bonjour.", "response": "Bonjour !"}
]
```

Pour en savoir plus : [guide de l'affinage](SFT.md).

<a id="c-status"></a>
### `wishai status` et `wishai stop` : suivre et arrêter

```powershell
.\wishai.bat status
.\wishai.bat stop
```

```text
mon-ia : en cours, étape 2400/4000, erreur 2.13
```

`stop` arrête proprement : le modèle est sauvegardé avant.

L'**erreur** mesure à quel point l'IA se trompe sur des textes nouveaux : plus elle est basse, mieux c'est.

<a id="c-resume"></a>
### `wishai resume <nom>` : reprendre

```powershell
.\wishai.bat resume mon-ia
```

Reprend un entraînement ou un affinage interrompu, avec les mêmes textes. Si le nom n'est pas bon, la commande affiche la liste de ce qui peut être repris.

<a id="c-chat"></a>
### `wishai chat <modele> "texte"` : une réponse

```powershell
.\wishai.bat chat mon-ia-sft "Raconte une histoire" --tokens 200 --temperature 0.6
```

| Option | Effet | Par défaut |
|--------|-------|------------|
| `--tokens` | Longueur maximale de la réponse | `100` |
| `--temperature` | Bas : prévisible. Haut : surprenant | `0.8` |

Une IA affinée répond. Une IA non affinée continue ton texte. Chaque appel est indépendant : rien n'est retenu d'un message à l'autre. Pour une conversation, lance `chat` sans texte, ou utilise l'application.

<a id="c-list"></a>
### `wishai list`, `rename`, `delete` : gérer tes IA

```powershell
.\wishai.bat list
.\wishai.bat rename mon-ia conteur
.\wishai.bat delete conteur --yes
```

`list` donne le nom, le type, le nombre de paramètres, la taille et l'erreur. `delete` met l'IA à la **Corbeille** et demande `--yes`, pour éviter un accident. Elle ne marche que sous Windows : ailleurs, supprime toi-même le dossier `model/<nom>/`.

<a id="c-bench"></a>
### `wishai bench` : la vitesse de ton PC

```powershell
.\wishai.bat bench --pas 100
```

Entraîne quelques instants un modèle d'environ 10 M, puis le jette. Rien n'est écrit dans `model/`. Il faut déjà avoir des textes dans `data/`.

---

<a id="json"></a>
<a id="c-more"></a>
## Autres commandes

```powershell
.\wishai.bat info mon-ia                                  # architecture, taille, erreur
.\wishai.bat doctor                                       # matériel, dépendances, température
.\wishai.bat export mon-ia --format gguf-q4_0 --ollama    # GGUF ou ONNX, voir EXPORT.md
.\wishai.bat pause                                        # pause ; « pause --off » pour reprendre
.\wishai.bat logs -f                                      # suivre en direct ; -n 50, --errors
.\wishai.bat serve --open                                 # pages dans le navigateur ; --chat, --port, --background, --stop
.\wishai.bat lang fr                                      # fr ou en
```

`wishai completion bash` ou `zsh` écrit le script de complétion (Linux et macOS).

Options en plus pour `train` : `--steps N` (nombre exact d'étapes), `--arch v2` (architecture GQA), `--eco-vram` (moins de mémoire graphique, plus lent), `--no-compile`, `--device cuda|rocm|xpu|mps|cpu`. Pour `chat` : sans texte, une discussion s'ouvre dans le terminal ; `--engine onnx`, `--no-stream`.

Linux et macOS sont en bêta : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites.

## JSON et codes de sortie

Ajoute `--json` à n'importe quelle commande. La sortie standard contient alors **une seule réponse JSON**, et tout le reste part sur la sortie d'erreur.

```powershell
.\wishai.bat status --json
```

```json
{"code": 0, "en_cours": false, "modele": "mon-ia", "statut": "termine", "etape": 4000, "etapes": 4000, "erreur": 1.94}
```

En cas d'échec, le message est dans `erreur` :

```json
{"code": 1, "erreur": "Modèle introuvable : truc. Voir : wishai list"}
```

| Code | Signification |
|------|---------------|
| `0` | Réussi |
| `1` | Erreur, expliquée dans le message |
| `2` | Commande mal écrite : le message est en texte simple, **même avec `--json`**. Ou entraînement devenu instable (l'erreur s'est envolée) |
| `3` | En pause : mémoire ou température |
| `4` | Arrêté |
| `5` | Impossible sur ce PC |

Attention : avec `status`, `train`, `sft` et `resume`, le champ `erreur` peut être un **nombre** (l'erreur du modèle) ou `null`, même quand l'entraînement a échoué. Regarde donc toujours `code` en premier.

Exemple en PowerShell :

```powershell
$r = .\wishai.bat train mon-ia --json | ConvertFrom-Json
if ($r.code -eq 0) { .\wishai.bat chat mon-ia "Il était une fois" }
```

---

<a id="notifications"></a>
## Notifications

`train`, `sft` et `resume` envoient une notification du système à la fin, et en cas de problème : mémoire insuffisante, carte graphique à 83 °C ou plus, IA qui apprend par cœur ou qui ne progresse plus.

Pour les couper dans PowerShell :

```powershell
$env:WISHAI_SANS_NOTIF = "1"
```

---

<a id="variables"></a>
## Variables utiles

| Variable | Effet |
|----------|-------|
| `WISHAI_LANG=fr` ou `en` | Impose la langue des messages |
| `WISHAI_SANS_NOTIF=1` | Coupe les notifications |
| `WISHAI_PROTECTION` | Force le niveau de protection : `minim`, `standard`, `protection` ou `max` |
| `WISHAI_FORCE=1` | Lance malgré un verdict 🔴. Risque de manque de mémoire |
| `WISHAI_TORCH_INDEX=cu126` | Impose une version de PyTorch à l'installation |
| `HF_TOKEN` | Ton jeton HuggingFace, pour les sources qui le demandent |
| `WISHAI_UNSAFE_LOAD=<chemin>` | Accepte cet ancien fichier `.pt`, lui seul. **Seulement s'il vient de toi** : un fichier piégé pourrait exécuter du code |

Dans PowerShell, écris-les avant la commande : `$env:WISHAI_SANS_NOTIF=1; .\wishai.bat train mon-ia`.

---

<a id="wish"></a>
## Les raccourcis `wish`

Lance-les depuis le même dossier : `.\wish` dans PowerShell, `wish` dans cmd, `./wish.bat` dans Git Bash.

| Commande | Ce qu'elle fait |
|----------|-----------------|
| `wish go` | Entraînement guidé : textes, taille, durée, tableau de bord |
| `wish quick` | Modèle d'environ 21 M, sans question, 30 minutes au plus |
| `wish chat` | Ouvre le chat dans le navigateur |
| `wish chat --terminal` | Discute dans le terminal (`t=0.8` : température, `n=300` : longueur) |
| `wish sft` | Affinage guidé, question par question |
| `wish export <nom> [format ...]` | Exporte en GGUF ou ONNX : `gguf-q4_0`, `gguf-q8_0`, `gguf-f16`, `gguf-f32`, `onnx-int4`, `onnx-int8`, `onnx-fp16`, `onnx-fp32`. Tu peux passer plusieurs formats. Sans format, tu obtiens `gguf-f32` et `onnx-fp32`. `wishai` n'a pas de commande d'export. [Guide de l'export](EXPORT.md) |
| `wish serve` | Ouvre l'application dans le navigateur |
| `wish serve library` | Ouvre la bibliothèque de textes |
| `wish visual` | Ouvre la carte des mots |
| `wish config` | Menu pour gérer modèles, données et système |
| `wish token` | Efface puis réentraîne le tokenizer. `wish token reset` l'efface seulement |
| `wish repair` | Vérifie et répare les dépendances |
| `wish logs` | Derniers messages. `wish logs erreurs` : seulement les erreurs |

> ⚠️ `wish token` ne réinitialise que le tokenizer commun. Ceux rangés avec tes IA sont gardés : une IA ne peut pas être lue sans le sien.

Pour affiner avec des options, préfère `.\wishai.bat sft`. `wish` transmet tous les arguments restants après le nom du raccourci.

---

<a id="problemes"></a>
## Problèmes courants

**« wishai n'est pas reconnu »**

Ouvre le terminal dans le dossier de WishAI. Dans PowerShell, écris `.\wishai.bat`.

**« ModuleNotFoundError » ou une dépendance manque**

Version installée : relance l'installateur. Depuis le code source : `python src/require.py`, ou ouvre une première fois `Start WishAI.bat`.

**« est inachevée » quand je lance `train`**

Ce nom a un entraînement interrompu : reprends-le avec `.\wishai.bat resume <nom>`, ou choisis un autre nom.

**Les réponses n'ont pas de sens**

Regarde l'erreur avec `.\wishai.bat list`. Au-dessus de 4, l'IA débute encore : donne-lui plus de textes ou plus de temps.

## Autres machines (Raspberry Pi, Mac)

`wishai install utilisateur@machine --follow` installe WishAI sur une autre machine et permet à ce PC de la piloter.

| Commande | Ce qu'elle fait |
|---|---|
| `wishai train NOM --on utilisateur@machine --data FICHIER` | entraîner sur cette machine |
| `wishai sft BASE --on utilisateur@machine --data FICHIER` | affiner sur cette machine |
| `wishai train NOM --on utilisateur@machine --there --data FICHIER` | utiliser un texte déjà sur cette machine |
| `wishai train NOM --on utilisateur@machine --keep …` | garder aussi le modèle sur cette machine une fois revenu (`sft` aussi) |
| `wishai remote data utilisateur@machine` | lister les textes de cette machine |
| `wishai remote download utilisateur@machine ID [--mo N]` | télécharger une source du catalogue sur cette machine |
| `wishai remote` | état de chaque machine enregistrée |
| `wishai remote pause\|unpause\|stop utilisateur@machine` | piloter son entraînement |
| `wishai remote resume\|fetch utilisateur@machine NOM` | reprendre un entraînement, ou recopier ici un modèle terminé |
| `wishai remote find` | machines avec SSH sur ton réseau local |
| `wishai remote add\|forget utilisateur@machine` | enregistrer ou oublier une machine |
| `wishai remote wifi utilisateur@machine` | faire revenir seul le Pi sur le Wi-Fi (demande son mot de passe administrateur) |

`install` accepte aussi `--model NOM` (envoyer un modèle, répétable). `install` et `remote` acceptent `--key FICHIER` pour choisir la clé SSH.

Voir [RASPBERRY_PI.md](RASPBERRY_PI.md).
