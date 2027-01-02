# Security

How WishAI protects your PC, and how to report a flaw without making it public.

Last updated: 1 January 2027

- **localhost** No other device can connect to WishAI.
- **Safe loading** A `.pt` file is read without running the code it contains.
- **Public code** Anyone can read what the software does.
- **Latest version** The only one that receives fixes.

## Report a vulnerability

**Do not open a public issue**: anyone could use the flaw before it is fixed.

- In the repository's [Security tab](https://github.com/DevLiamDb/WishAi/security), choose **Report a vulnerability**. Only the maintainer can read it.
- You need a free GitHub account. If you do not have one, ask for a private contact from [devliam.com](https://devliam.com), without giving details in the first message.

Give your version, what you did, what happened and what an attacker could do with it. Do not send any token or password.

Test on your own PC only, and allow time for a fix before you talk about it publicly. WishAI is a personal project: there is no bounty and no guaranteed deadline.

## What WishAI protects

- **Its servers** listen on `localhost` only. They refuse requests from another website or another server on the PC.
- **Your other machines**: if you add one, the PC talks to it over SSH, with a key that can only drive WishAI. The texts and models to train travel to it.
- **Its files**: only a precise list is served to the interface. Your token and the code are not on it.
- **Its pages** cannot run any script hidden in a text, and only contact Hugging Face and GitHub.
- **Checkpoints** (`.pt`) are loaded without running the code they may contain.

## What depends on you

- **Download WishAI** only from the [releases page](https://github.com/DevLiamDb/WishAi/releases/latest). GitHub shows the SHA-256 fingerprint of each file there.
- **Never point** `WISHAI_UNSAFE_LOAD` at a file you received: it could take control of your PC.
- **Protect your Hugging Face token**: read access is enough. It is stored as plain text on your PC.
- **Do not make** WishAI's servers reachable from the Internet: they have no password.
- **Keep WishAI up to date**: only the latest version is supported.

## Check the installer

In PowerShell, open the download folder and compare the result with the fingerprint shown by GitHub:

```powershell
Get-FileHash .\WishAI-Setup*.exe
```

If they differ, do not run the file and download it again.

The installer is not signed yet: Windows may show "Windows protected your PC". Check the fingerprint before you go on.

## Known limits

No software is free of flaws. WishAI does not protect against malware already on your PC, or against someone who has access to your Windows session. Your texts, AIs and conversations are not encrypted by WishAI.
