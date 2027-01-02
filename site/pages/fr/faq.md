# Questions fréquentes

Les réponses courtes, avant d'ouvrir un ticket.

- **Entraînement** Il peut s'arrêter tout seul : c'est souvent normal.
- **Reprise** Un checkpoint permet de continuer.
- **Textes** Tu peux ajouter les tiens.
- **Windows** L'installateur n'est pas encore signé.

## Linux et macOS fonctionnent-ils ?

Linux et macOS sont en bêta : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites. Windows est le système le plus essayé. La version Mac est testée automatiquement sur une machine virtuelle, pas encore sur un vrai Mac.

## Quelles distributions Linux fonctionnent ?

Des tests automatiques couvrent Ubuntu 22.04 et 24.04, Debian 12 et 13, Fedora, Rocky Linux 9, Arch Linux et openSUSE Tumbleweed, sur le processeur et en ligne de commande. Les cartes graphiques sous Linux ne font pas partie de ce test. Alpine n'est pas pris en charge.

## L'entraînement s'arrête tout seul, c'est cassé ?

Non. En mode automatique de `python go.py`, il s'arrête quand l'erreur ne baisse plus depuis 5 évaluations. L'affinage sans nombre d'étapes utilise la même patience, après le plus petit des deux nombres : 200 étapes, ou un quart des étapes prévues.

## Je veux reprendre un entraînement arrêté

Depuis l'accueil, ou avec `.\wishai.bat resume <nom>`. Lis aussi le [guide](../../../docs/fr/README.md).

## Le texte généré est du charabia

C'est normal au début. Tant que l'erreur dépasse 4, l'IA apprend encore les bases. Laisse-la lire plus longtemps, ou donne-lui plus de textes.

## Je peux ajouter mes propres données ?

Oui. Dans l'application, ouvre la bibliothèque de textes pour ajouter des `.txt` ou écrire les tiens. Tu peux aussi mettre des fichiers UTF-8 dans `data/en/` ou `data/fr/`.

## Je veux changer le niveau de protection

C'est automatique, selon ta RAM. Pour en forcer un : `WISHAI_PROTECTION=max`, ou `system/protection.json`. Dans l'application : **Réglages**. Le [guide](../../../docs/fr/README.md) détaille les 4 niveaux.

## Dois-je réentraîner le tokenizer ?

Non. WishAI le détecte et le réentraîne au prochain entraînement.

## Windows affiche un avertissement

L'installateur n'est pas encore signé. Vérifie l'empreinte SHA-256 avant de continuer. La page [Télécharger](download.md) donne les étapes.

## Puis-je vendre un modèle que j'ai entraîné ?

Côté WishAI, oui : la licence Apache 2.0 l'autorise. Côté textes, ça dépend de ce que l'IA a lu. Vérifie les [licences des sources](../../../docs/fr/DATASETS.md).
