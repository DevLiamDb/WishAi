# Download WishAI

The Windows installer, the SmartScreen warning, and how to check the file.

- **Windows** The only system tested so far.
- **2.5 GB** To plan for with an NVIDIA card.
- **SHA-256** A fingerprint is published with each release.
- **Guide** Then follow the [3 steps](../../../README.md).

## Get the installer

Download `WishAI-Setup` from the [latest release](https://github.com/DevLiamDb/WishAi/releases/latest). Also take the `WishAI-Setup-<version>.exe.sha256` file published next to it.

The installer does not need administrator rights. It installs Python and the components, about 2.5 GB with an NVIDIA card.

## Windows protected your PC

The installer is not signed yet, so Windows may show this warning. That is not proof that the file is dangerous, but you should check it before you continue.

1. Compute the fingerprint of the downloaded file:

```powershell
Get-FileHash .\WishAI-Setup-*.exe -Algorithm SHA256
```

2. Compare it with the `.sha256` file from the same release.
3. If it matches: **More info**, then **Run anyway**.
4. If it does not match: delete the file and download it again.

## Next

Open WishAI, then follow the [user guide](../../../README.md). The [tutorials](tutorials.md) show a first training run, a fine-tune and an export.
