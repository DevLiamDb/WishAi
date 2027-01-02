# Security

**Supported version:** the latest release only.

## Report a vulnerability

Please do not open a public issue. Use **Report a vulnerability** in the [Security tab](https://github.com/DevLiamDb/WishAi/security) of this repository: only the maintainer can read it. Say what you did, what happened, and which version you use.

## What WishAI does

- Its servers listen on `localhost` only, and refuse requests from other sites or other local servers.
- Your texts, conversations and AIs stay on your PC, unless you train on another machine of yours: the texts and the model then travel to it over SSH. The Internet is used to install components and to browse and download from the text library.
- Each release installer carries a build attestation: `gh attestation verify WishAI-Setup-x.y.z.exe --repo DevLiamDb/WishAi` checks it really comes from this repository (the installer is not code-signed).
- The local servers only answer the user account that started them (Windows, Linux and macOS).
- Checkpoints (`.pt`) are loaded without running the code they may contain. Do not point `WISHAI_UNSAFE_LOAD` at a file you received.

---

# Sécurité

**Version suivie :** la dernière uniquement.

## Signaler une faille

N'ouvre pas de ticket public. Utilise **Report a vulnerability** dans l'[onglet Security](https://github.com/DevLiamDb/WishAi/security) de ce dépôt : seul le responsable du projet peut le lire. Dis ce que tu as fait, ce qui s'est passé et ta version.

## Ce que fait WishAI

- Ses serveurs n'écoutent que sur `localhost`, et refusent les requêtes d'autres sites ou d'autres serveurs du PC.
- Tes textes, tes conversations et tes IA restent sur ton PC, sauf si tu entraînes sur une autre de tes machines : les textes et le modèle y voyagent alors par SSH. Internet sert à installer les composants, et à parcourir et télécharger la bibliothèque de textes.
- Chaque installateur publié porte une attestation de construction : `gh attestation verify WishAI-Setup-x.y.z.exe --repo DevLiamDb/WishAi` vérifie qu'il vient bien de ce dépôt (il n'est pas signé avec un certificat).
- Les serveurs locaux ne répondent qu'au compte utilisateur qui les a lancés (Windows, Linux et macOS).
- Les checkpoints (`.pt`) sont chargés sans exécuter le code qu'ils peuvent contenir. Ne désigne jamais un fichier reçu avec `WISHAI_UNSAFE_LOAD`.
