# Privacy

WishAI has no account, no advertising and no analytics. Your texts and AIs stay on your PC.

Last updated: 1 January 2027

- **0 accounts** Nothing to create to use WishAI or read this website.
- **0 cookies** The website stores nothing in your browser.
- **100% local** Training and chats happen on your PC.
- **0 data sent to us** The software sends nothing to its author.

## What stays on your PC

The project has no server: it cannot see, recover or erase this data. Only you can.

| Data | Where it is |
|---|---|
| Your texts and the list of your sources | The `data` folder of WishAI |
| Your AIs | The `model` folder |
| Your fine-tuning examples | The `examples` folder; the current draft, in the application's local storage |
| Your settings and the logs | The `system` folder |
| Your conversations and chat settings | The application's local storage, or your browser's if you open the chat there |
| Working files of downloads | The `.cache\huggingface` folder of your Windows account |

WishAI's servers listen on `localhost` only: another device cannot connect to them.

## When WishAI uses the Internet

These connections go straight from your PC to the service concerned, without going through the project.

| Action | Services contacted | What they receive |
|---|---|---|
| Install or repair | GitHub, PyPI, PyTorch, Microsoft | The download request |
| Browse the text library | Hugging Face, GitHub | Your search words, the names of the sources shown |
| Download texts | Hugging Face, Common Crawl | The chosen source, the versions of the Python libraries used, and your Hugging Face token if WishAI has one |

Like any online service, they also receive your IP address. Each applies its own policy: [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement), [Hugging Face](https://huggingface.co/privacy), [Microsoft](https://privacy.microsoft.com/privacystatement).

**The application window** uses WebView2, a Microsoft component. It may send diagnostic data and crash reports to Microsoft. Part of this depends on your choice in Windows: *Settings, Privacy & security, Diagnostics & feedback*. Details are in the [WebView2 documentation](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/data-privacy).

## Your Hugging Face token

It is optional. If you add one, it is stored **as plain text** in the `system/hf_token.txt` file: anyone with access to your PC can read it. It is sent to Hugging Face only.

To erase it, choose **Remove** in the settings. WishAI also uses a token already on your PC: the `HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN` or `HUGGINGFACE_HUB_TOKEN` environment variable, or the one saved by `hf auth login`. **Remove** does not affect those.

## Your other machines

If you train on a Raspberry Pi, a Linux box or a Mac that you added, WishAI sends it over SSH the texts or examples to learn (and the model to fine-tune). They stay on that machine until you erase them. Your Hugging Face token is not sent.

## Erase your data

- **One conversation**: delete it in the application.
- **One AI**: delete it in the application, then empty the Windows Recycle Bin.
- **Everything**: uninstall WishAI and answer **Yes** when the uninstaller offers to delete your AIs, texts and conversations. This cannot be undone.
- **If you answer No**, your AIs, texts and examples stay in the WishAI folder; the Hugging Face token is always deleted on uninstall.
- **If you opened the chat in your browser**, also clear the data for `localhost` in that browser: the uninstaller cannot reach it.
- **The `.cache\huggingface` folder** is not deleted either, because other software may use it. You can erase it yourself.

## This website

It sets no cookie, uses no analytics and loads nothing from another server.

Its host, GitHub Pages, logs visitors' IP addresses for security reasons. WishAI's author has no access to them. GitHub may process this data in the United States; its [privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) explains how these transfers are covered.

The **Download** button and external links open other websites, with their own rules.

## When you write to the project

A GitHub issue is **public**: everyone can see your username and your message. A message sent from [devliam.com](https://devliam.com) is read by the author, who uses it only to answer you and fix WishAI.

Before you attach a log or a screenshot, remove anything personal: a folder path can contain your name.

## Your rights

Depending on the law where you live, you can ask to see, correct or erase data about you, or object to its use.

- **Your exchanges with the project**: write from [devliam.com](https://devliam.com). You can also edit or delete your own messages on GitHub.
- **Data held by GitHub, Hugging Face or Microsoft**: contact them, the project has no access to it.
- **If you disagree with an answer**: you can contact the data protection authority of your country. In France, it is the [CNIL](https://www.cnil.fr).

## Changes

If WishAI or this website changes how it handles data, this page will be updated, with a new date.
