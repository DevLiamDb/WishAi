# Sécurité

Comment WishAI protège ton PC, et comment signaler une faille sans la rendre publique.

Dernière mise à jour : 1 janvier 2027

- **localhost** Aucun autre appareil ne peut se connecter à WishAI.
- **Chargement sûr** Un fichier `.pt` est lu sans exécuter le code qu'il contient.
- **Code public** Chacun peut lire ce que fait le logiciel.
- **Dernière version** C'est la seule qui reçoit des corrections.

## Signaler une faille

**N'ouvre pas de ticket public** : tout le monde pourrait s'en servir avant la correction.

- Dans l'[onglet Security](https://github.com/DevLiamDb/WishAi/security) du dépôt, choisis **Report a vulnerability**. Seul le responsable du projet peut le lire.
- Il faut un compte GitHub gratuit. Si tu n'en as pas, demande un contact privé depuis [devliam.com](https://devliam.com), sans donner les détails dans le premier message.

Indique ta version, ce que tu as fait, ce qui s'est passé et ce qu'une personne malveillante pourrait en faire. N'envoie ni jeton, ni mot de passe.

Teste seulement sur ton propre PC, et laisse le temps de corriger avant d'en parler en public. WishAI est un projet personnel : il n'y a ni prime, ni délai garanti.

## Ce que WishAI protège

- **Ses serveurs** n'écoutent que sur `localhost`. Ils refusent les requêtes venues d'un autre site ou d'un autre serveur du PC.
- **Tes autres machines** : si tu en ajoutes une, le PC lui parle par SSH, avec une clé qui ne peut que piloter WishAI. Les textes et les modèles à entraîner y sont envoyés.
- **Ses fichiers** : seule une liste précise est servie à l'interface. Ton jeton et le code n'en font pas partie.
- **Ses pages** ne peuvent exécuter aucun script ajouté dans un texte, et ne contactent que Hugging Face et GitHub.
- **Les checkpoints** (`.pt`) sont chargés sans exécuter le code qu'ils peuvent contenir.

## Ce qui dépend de toi

- **Télécharge WishAI** seulement depuis la [page des versions](https://github.com/DevLiamDb/WishAi/releases/latest). GitHub y affiche l'empreinte SHA-256 de chaque fichier.
- **Ne désigne jamais** avec `WISHAI_UNSAFE_LOAD` un fichier reçu : il pourrait prendre le contrôle de ton PC.
- **Protège ton jeton Hugging Face** : un accès en lecture suffit. Il est enregistré en clair sur ton PC.
- **Ne rends pas** les serveurs de WishAI accessibles depuis Internet : ils n'ont pas de mot de passe.
- **Mets WishAI à jour** : seule la dernière version est suivie.

## Vérifier l'installateur

Dans PowerShell, ouvre le dossier du téléchargement et compare le résultat à l'empreinte affichée par GitHub :

```powershell
Get-FileHash .\WishAI-Setup*.exe
```

Si les deux sont différentes, ne lance pas le fichier et télécharge-le de nouveau.

L'installateur n'est pas encore signé : Windows peut afficher « Windows a protégé votre ordinateur ». Vérifie l'empreinte avant de continuer.

## Limites connues

Aucun logiciel n'est sans faille. WishAI ne protège pas contre un programme malveillant déjà présent sur ton PC, ni contre une personne qui a accès à ta session Windows. Tes textes, tes IA et tes conversations ne sont pas chiffrés par WishAI.
