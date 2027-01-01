# Télécharger WishAI

Installe WishAI sur Windows, Linux (bêta) ou macOS Apple Silicon (bêta), et vérifie l'empreinte du fichier.

- **Windows** Installateur complet (Python et composants inclus).
- **Linux & macOS** Archives `.tar.gz` + script `install.sh` basé sur `uv` (bêta 1.7).
- **SHA-256** Une empreinte est publiée avec chaque version.
- **Guide** Ensuite, suis les [3 étapes](../../../docs/fr/README.md).

## Windows — Installateur

Télécharge `WishAI-Setup` depuis la [dernière version](https://github.com/DevLiamDb/WishAi/releases/latest). Prends aussi le fichier `WishAI-Setup-<version>.exe.sha256` publié à côté.

L'installateur n'a pas besoin des droits administrateur. Il installe Python et les composants, environ 2,5 Go avec une carte NVIDIA.

### Windows a protégé votre ordinateur

L'installateur n'est pas encore signé. Windows peut donc afficher cet avertissement. Ce n'est pas une preuve que le fichier est dangereux, mais tu dois le vérifier avant de continuer.

1. Calcule l'empreinte du fichier téléchargé :

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

2. Compare-la avec celle du fichier `.sha256` de la même version.
3. Si elle correspond : **Informations complémentaires**, puis **Exécuter quand même**.
4. Si elle ne correspond pas : supprime le fichier et télécharge-le à nouveau.

## Linux (x86_64) & macOS Apple Silicon (arm64) — Bêta

Télécharge `WishAI-Linux-x86_64-<version>.tar.gz` ou `WishAI-macOS-arm64-<version>.tar.gz` (ainsi que son `.sha256`) depuis la [dernière version](https://github.com/DevLiamDb/WishAi/releases/latest), puis lance :

```bash
sha256sum -c WishAI-*.tar.gz.sha256        # sur macOS : shasum -a 256 -c WishAI-*.tar.gz.sha256
tar -xzf WishAI-*.tar.gz
cd WishAI-*
./installer/install.sh
```

`install.sh` installe `uv`, crée un `.venv` Python 3.12 isolé et choisit automatiquement PyTorch (**NVIDIA CUDA**, **AMD ROCm**, **Apple Silicon MPS** ou **CPU** ; ajoute `--backend xpu` pour Intel Arc / Core Ultra).

## Ensuite

Ouvre WishAI, puis suis le [guide d'utilisation](../../../docs/fr/README.md). Les [tutoriels](tutorials.md) montrent un premier entraînement, un affinage et un export.
