# WishAI sur un Raspberry Pi (bêta)

> Linux et macOS sont en bêta : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites.

[🇬🇧 English](../RASPBERRY_PI.md)

Le Raspberry Pi fait tourner la ligne de commande : le chat, de petits entraînements et une page de chat toujours allumée. Entraîne les gros modèles sur un PC, puis copie le dossier du modèle sur le Pi.

## Ce qu'il faut

- Un Raspberry Pi à processeur 64 bits (Pi 4 ou 5 ; 4 Go de RAM ou plus conseillés)
- **Raspberry Pi OS Lite (64-bit)**, avec SSH activé dans Raspberry Pi Imager
- Une archive `WishAI-Linux-arm64-<version>.tar.gz`

## Piloter le Pi depuis ton PC

Ajoute `--follow` à la commande d'installation. Elle crée sur ton PC une clé (`~/.ssh/wishai_suivi`) qui ne peut appeler que WishAI sur le Pi. Elle ne donne ni terminal ni autre commande. Avec cette clé, ton PC peut :

- lire l'état et la fiche du Pi ;
- y lancer un entraînement ou un affinage (les textes, et le modèle de base s'il le faut, partent du PC) ;
- mettre en pause, arrêter et reprendre ;
- lister les textes du Pi et y lancer un téléchargement du catalogue ;
- recopier un modèle, et supprimer du Pi les modèles qu'il y a lancés, avec les textes qu'il a envoyés.

Si tu avais déjà utilisé `--follow` avec une version plus ancienne, relance-la.

Relance l'application (`wishai app`) :

- l'accueil montre l'entraînement du Pi sur la même carte qu'un entraînement du PC, vérifié toutes les 30 secondes, avec les boutons Pause et Arrêter ;
- la page **Appareils** montre sa fiche et le plus gros modèle qu'il peut entraîner, avec Reprendre, les textes, l'ajout et l'oubli d'une machine ;
- **Voir le suivi**, sur la carte du Pi, ouvre la même page que pour un entraînement sur ton PC (progression, vitesse, température, courbes, textes écrits, nombre de paramètres), rafraîchie toutes les 10 secondes environ ;
- à la création ou à l'affinage d'une IA, **Où l'entraîner** propose le Pi. Sans carte graphique, il est beaucoup plus lent : commence par la plus petite taille. Aucune durée n'est estimée ;
- **Textes de la machine** liste les textes du Pi et en télécharge directement dessus ;
- **Ajouter une machine** cherche sur ton réseau et y installe WishAI ; tu tapes le mot de passe dans une fenêtre à part.
- **Wi-Fi : reconnexion automatique**, sur le Pi dans la page **Appareils** (ou `wishai remote wifi utilisateur@raspberrypi.local`), fait réessayer le Wi-Fi sans limite et coupe son économie d'énergie. Il faut le mot de passe administrateur du Pi ; la connexion en cours n'est pas coupée.

### Où va le modèle terminé

Un modèle lancé depuis ton PC revient tout seul une fois terminé, puis est supprimé du Pi : ses poids ne restent que sur ton PC. Cela se fait tant que l'accueil de l'application est ouvert, ou quand tu tapes `wishai remote` ou `wishai status`. Coche **Laisser aussi le modèle sur la machine** (ou ajoute `--keep`) pour garder les deux. Un entraînement que tu arrêtes revient de la même façon, tel quel. Un entraînement interrompu (plantage, coupure) reste sur le Pi jusqu'à ce que tu le reprennes. Les modèles créés sur le Pi lui-même ne sont jamais supprimés.

La même chose en ligne de commande :

```
wishai train mon-modele --on utilisateur@raspberrypi.local --data mes_textes.txt --size NANO
wishai sft mon-modele --on utilisateur@raspberrypi.local --data exemples.json
wishai remote
wishai remote pause utilisateur@raspberrypi.local
wishai remote stop utilisateur@raspberrypi.local
wishai remote data utilisateur@raspberrypi.local
wishai remote download utilisateur@raspberrypi.local fr_wiki --mo 200
wishai train autre --on utilisateur@raspberrypi.local --there --data data/fichier_du_pi.txt
wishai remote fetch utilisateur@raspberrypi.local mon-modele
wishai remote find
```

`--there` utilise un texte déjà présent sur le Pi (le chemin donné par `remote data`). `--arch`, `--eco-vram` et `--device` ne sont pas disponibles avec `--on`. `wishai` et `wishai status` montrent aussi tes machines enregistrées. `wishai remote find` cherche sur ton réseau local les machines avec SSH. Un Mac Apple Silicon marche pareil (testé automatiquement sur une machine virtuelle macOS, pas encore sur un vrai Mac). L'étape affichée est la dernière notée par le Pi, pas un compteur en direct. Pour arrêter le suivi, tape `wishai remote forget utilisateur@raspberrypi.local` et retire la ligne `wishai-suivi` de `~/.ssh/authorized_keys` sur le Pi.

## Installer depuis ton PC (le plus simple)

Avec WishAI installé sous Windows, une seule commande l'envoie au Pi par SSH et l'installe :

```powershell
& "$env:LOCALAPPDATA\Programs\WishAI\wishai.bat" install utilisateur@raspberrypi.local
```

Ajoute `--model mon-ia` pour envoyer aussi un modèle (un modèle différent du même nom sur le Pi n'est jamais remplacé). Relance-la pour mettre à jour : les modèles et les textes déjà sur le Pi sont gardés. La même commande sert pour un Mac Apple Silicon (active « Connexion à distance »).

## Installer

```bash
sha256sum -c WishAI-Linux-arm64-*.tar.gz.sha256
tar -xzf WishAI-Linux-arm64-*.tar.gz
cd WishAI-Linux-arm64-*/
./installer/install.sh --backend cpu --cli-only
wishai doctor
```

Tout est en anglais par défaut. Pour le français : ajoute `--lang fr` à `install.sh`, ou tape `wishai lang fr` plus tard.

## Discuter avec un modèle venu de ton PC

Copie le dossier du modèle (`model/mon-ia`) dans le dossier `model/` de WishAI sur le Pi, puis :

```bash
wishai chat mon-ia
```

### Moteur léger (ONNX, sans PyTorch)

Exporte une fois, sur le Pi ou sur le PC :

```bash
wishai export mon-ia --format onnx-int8
wishai chat mon-ia --engine onnx
```

Il démarre plus vite. L'export ONNX ne garde pas de cache : il est rapide pour les questions courtes et devient plus lent que le moteur normal quand la conversation s'allonge. Refais l'export après chaque nouvel entraînement.

Mesuré sur un Pi 4 (8 Go) avec un modèle de 20 M :

| Longueur du texte (tokens) | PyTorch | ONNX int8 |
|---|---:|---:|
| 20 | 8,5 tok/s | 36 tok/s |
| 100 | 8,5 tok/s | 9 tok/s |
| 220 | 7,7 tok/s | 4 tok/s |

## Garder la page de chat allumée

```bash
mkdir -p ~/.config/systemd/user
cp scripts/wishai-chat.service ~/.config/systemd/user/
systemctl --user enable --now wishai-chat
sudo loginctl enable-linger "$USER"
```

La page n'écoute que sur le Pi lui-même. Depuis ton PC, ouvre un tunnel SSH avec le même nom d'utilisateur, puis va sur <http://localhost:8764/ui/chat/index.html> :

```bash
ssh -L 8764:localhost:8764 utilisateur@raspberrypi.local
```

## Température

`wishai doctor` affiche la température du processeur, et la protection de l'entraînement s'en sert. Le Pi ralentit aussi de lui-même vers 80 °C : un ventilateur ou un radiateur est vivement conseillé pour les entraînements (sans, notre Pi 4 est monté à 84 °C et a ralenti).
