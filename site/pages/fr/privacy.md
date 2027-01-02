# Confidentialité

WishAI n'a ni compte, ni publicité, ni mesure d'audience. Tes textes et tes IA restent sur ton PC.

Dernière mise à jour : 1er janvier 2027

- **0 compte** Rien à créer pour utiliser WishAI ou lire ce site.
- **0 cookie** Le site n'enregistre rien dans ton navigateur.
- **100 % local** Entraînement et discussions se font sur ton PC.
- **0 envoi au projet** Le logiciel ne transmet rien à son auteur.

## Ce qui reste sur ton PC

Le projet n'a pas de serveur : il ne peut ni voir, ni récupérer, ni effacer ces données. Toi seul le peux.

| Données | Où elles sont |
|---|---|
| Tes textes et la liste de tes sources | Dossier `data` de WishAI |
| Tes IA | Dossier `model` |
| Tes exemples d'affinage | Dossier `examples` ; le brouillon en cours, dans le stockage local de l'application |
| Tes réglages et les journaux | Dossier `system` |
| Tes conversations et les réglages du chat | Le stockage local de l'application, ou celui de ton navigateur si tu y ouvres le chat |
| Fichiers de travail des téléchargements | Dossier `.cache\huggingface` de ton compte Windows |

Les serveurs de WishAI n'écoutent que sur `localhost` : un autre appareil ne peut pas s'y connecter.

## Quand WishAI utilise Internet

Ces connexions vont directement de ton PC au service concerné, sans passer par le projet.

| Action | Services contactés | Ce qui leur est envoyé |
|---|---|---|
| Installer ou réparer | GitHub, PyPI, PyTorch, Microsoft | La demande de téléchargement |
| Parcourir la bibliothèque de textes | Hugging Face, GitHub | Tes mots de recherche, les noms des sources affichées |
| Télécharger des textes | Hugging Face, Common Crawl | La source choisie, les versions des bibliothèques Python utilisées, et ton jeton Hugging Face si tu en as ajouté un |

Comme tout service en ligne, ils reçoivent aussi ton adresse IP. Chacun applique sa propre politique : [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement), [Hugging Face](https://huggingface.co/privacy), [Microsoft](https://privacy.microsoft.com/privacystatement).

**La fenêtre de l'application** utilise WebView2, un composant de Microsoft. Il peut envoyer à Microsoft des données de diagnostic et des rapports de plantage. Une partie dépend de ton choix dans Windows : *Paramètres, Confidentialité et sécurité, Diagnostics et commentaires*. Le détail est dans la [documentation de WebView2](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/data-privacy).

## Ton jeton Hugging Face

Il est facultatif. S'il est ajouté, il est enregistré **en clair** dans le fichier `system/hf_token.txt` : une personne qui a accès à ton PC peut le lire. Il n'est envoyé qu'à Hugging Face.

Pour l'effacer, choisis **Retirer** dans les réglages. WishAI utilise aussi un jeton déjà présent sur ton PC : la variable d'environnement `HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN` ou `HUGGINGFACE_HUB_TOKEN`, ou celui enregistré par `hf auth login`. **Retirer** ne touche pas à ceux-là.

## Tes autres machines

Si tu entraînes sur un Raspberry Pi, une machine Linux ou un Mac que tu as ajouté, WishAI lui envoie par SSH les textes ou les exemples à apprendre (et le modèle à affiner). Ils restent sur cette machine jusqu'à ce que tu les effaces. Ton jeton Hugging Face n'est pas envoyé.

## Effacer tes données

- **Une conversation** : supprime-la dans l'application.
- **Une IA** : supprime-la dans l'application, puis vide la Corbeille de Windows.
- **Tout** : désinstalle WishAI et réponds **Oui** quand le désinstallateur propose de supprimer tes IA, tes textes et tes conversations. C'est définitif.
- **Si tu réponds Non**, tes IA, tes textes et tes exemples restent dans le dossier de WishAI ; le jeton Hugging Face est toujours supprimé à la désinstallation.
- **Si tu ouvrais le chat dans ton navigateur**, efface aussi les données de `localhost` dans ce navigateur : le désinstallateur n'y a pas accès.
- **Le dossier `.cache\huggingface`** n'est pas supprimé non plus, car d'autres logiciels peuvent s'en servir. Tu peux l'effacer toi-même.

## Ce site

Il ne dépose aucun cookie, n'utilise aucun outil de mesure et ne charge rien depuis un autre serveur.

Son hébergeur, GitHub Pages, enregistre l'adresse IP des visiteurs pour des raisons de sécurité. L'auteur de WishAI n'y a pas accès. GitHub peut traiter ces données aux États-Unis ; sa [déclaration de confidentialité](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) explique comment ces transferts sont encadrés.

Le bouton **Télécharger** et les liens externes ouvrent d'autres sites, avec leurs propres règles.

## Quand tu écris au projet

Un ticket GitHub est **public** : ton pseudo et ton message sont visibles par tous. Un message envoyé depuis [devliam.com](https://devliam.com) est lu par l'auteur, qui s'en sert seulement pour te répondre et corriger WishAI.

Avant de joindre un journal ou une capture d'écran, retire ce qui est personnel : un chemin de dossier peut contenir ton nom.

## Tes droits

Selon la loi de ton pays, tu peux demander à consulter, corriger ou effacer les données qui te concernent, ou t'opposer à leur utilisation.

- **Tes échanges avec le projet** : écris depuis [devliam.com](https://devliam.com). Tu peux aussi modifier ou supprimer toi-même tes messages sur GitHub.
- **Les données de GitHub, Hugging Face ou Microsoft** : adresse-toi à eux, le projet n'y a pas accès.
- **En cas de désaccord** : tu peux saisir l'autorité de protection des données de ton pays. En France, c'est la [CNIL](https://www.cnil.fr).

## Changements

Si WishAI ou ce site change sa façon de traiter des données, cette page sera mise à jour, avec une nouvelle date.
