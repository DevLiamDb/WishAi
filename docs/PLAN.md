# Plan des prochaines améliorations

La plupart des points sont faits. Ce qui reste est marqué « Reste ».

## 0. Reprendre un entraînement interrompu (priorité)
Fait : « À reprendre » sur l'accueil, `wishai resume <nom>`, sauvegarde au moins toutes les 5 minutes.
Fermer la fenêtre laisse déjà l'entraînement continuer.

## 1. Bug du titre au lancement
Fait.

## 2. Une seule création à la fois
Fait : bouton grisé, raison écrite.

## 3. Accueil pendant une création
Fait : bandeau d'état, barre, étape, temps restant, température, dernière phrase.

## 4. Bilan : toutes les phrases écrites
Fait.

## 5. Animation de création
Fait : la barre en LED a été choisie, et l'atome de l'accueil prend la couleur de l'IA.

## Barre d'avancement à la couleur du cadre
Fait.

## Écran d'affinage à part
Fait : `chatting/affiner.html` lance l'affinage, puis le tableau de bord d'entraînement le suit en direct
(réponses d'essai, vitesse, temps restant, machine). À la fin : garder le meilleur moment, la fin (`dernier.pt`)
ou les deux (`<nom>-fin`). Une IA déjà affinée n'est plus proposée à l'affinage.

## Garder le meilleur moment
Fait : l'état gardé est écrit à la fin, et l'affinage automatique s'arrête quand l'erreur ne baisse plus.

## Notifications en ligne de commande
Fait : `scripts/notifications.py` (`WISHAI_SANS_NOTIF=1` pour couper).

## 6. Données SFT
Fait : « Copier le prompt », « Voir le format », fichier importé vérifié avec la ligne ou l'exemple fautif.
Reste : proposer des jeux existants (téléchargement à valider). Licences vérifiées sur Hugging Face :
`databricks/databricks-dolly-15k` (CC BY-SA 3.0), `OpenAssistant/oasst2` (Apache 2.0),
`tatsu-lab/alpaca` (CC BY-NC 4.0, non commercial). Ne garder que les réponses courtes, dans la langue que
l'IA connaît.
