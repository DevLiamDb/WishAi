# Security

**Supported version:** the latest release only.

## Report a vulnerability

Please do not open a public issue. Use **Report a vulnerability** in the [Security tab](https://github.com/DevLiamDb/WishAi/security) of this repository: only the maintainer can read it. Say what you did, what happened, and which version you use.

## What WishAI does

- Its servers listen on `localhost` only, and refuse requests from other sites or other local servers.
- Your texts, conversations and AIs stay on your PC. The Internet is used to install components and to browse and download from the text library.
- Checkpoints (`.pt`) are loaded without running the code they may contain. Do not set `WISHAI_UNSAFE_LOAD=1` for a file you received.

---

# Sécurité

**Version suivie :** la dernière uniquement.

## Signaler une faille

N'ouvre pas de ticket public. Utilise **Report a vulnerability** dans l'[onglet Security](https://github.com/DevLiamDb/WishAi/security) de ce dépôt : seul le responsable du projet peut le lire. Dis ce que tu as fait, ce qui s'est passé et ta version.

## Ce que fait WishAI

- Ses serveurs n'écoutent que sur `localhost`, et refusent les requêtes d'autres sites ou d'autres serveurs du PC.
- Tes textes, tes conversations et tes IA restent sur ton PC. Internet sert à installer les composants, et à parcourir et télécharger la bibliothèque de textes.
- Les checkpoints (`.pt`) sont chargés sans exécuter le code qu'ils peuvent contenir. N'utilise pas `WISHAI_UNSAFE_LOAD=1` pour un fichier reçu.
