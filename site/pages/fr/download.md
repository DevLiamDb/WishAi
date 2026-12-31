# Télécharger WishAI

L'installateur Windows, l'avertissement SmartScreen, et comment vérifier le fichier.

- **Windows** Le seul système testé pour l'instant.
- **2,5 Go** À prévoir avec une carte NVIDIA.
- **SHA-256** Une empreinte est publiée avec chaque version.
- **Guide** Ensuite, suis les [3 étapes](../../../docs/fr/README.md).

## Prendre l'installateur

Télécharge `WishAI-Setup` depuis la [dernière version](https://github.com/DevLiamDb/WishAi/releases/latest). Prends aussi le fichier `WishAI-Setup-<version>.exe.sha256` publié à côté.

L'installateur n'a pas besoin des droits administrateur. Il installe Python et les composants, environ 2,5 Go avec une carte NVIDIA.

## Windows a protégé votre ordinateur

L'installateur n'est pas encore signé. Windows peut donc afficher cet avertissement. Ce n'est pas une preuve que le fichier est dangereux, mais tu dois le vérifier avant de continuer.

1. Calcule l'empreinte du fichier téléchargé :

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

2. Compare-la avec celle du fichier `.sha256` de la même version.
3. Si elle correspond : **Informations complémentaires**, puis **Exécuter quand même**.
4. Si elle ne correspond pas : supprime le fichier et télécharge-le à nouveau.

## Ensuite

Ouvre WishAI, puis suis le [guide d'utilisation](../../../docs/fr/README.md). Les [tutoriels](tutorials.md) montrent un premier entraînement, un affinage et un export.
