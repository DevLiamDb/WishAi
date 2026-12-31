"""Le haut de la page « Ligne de commande ». Les commandes viennent de docs/CLI.md ; les réponses montrées sont de vraies sorties."""
import html
import re


def guide_cli(lang, telecharger, ouverture, sections, reference):
    fr = lang == "fr"
    t = (lambda a, b: a) if fr else (lambda a, b: b)
    e = lambda x: html.escape(x, quote=False)

    # Une fois WishAI installé, « wishai » seul ouvre wishai.exe, l'application : la commande est wishai.bat.
    def complete(commande):
        return re.sub(r"^wishai(?= |$)", lambda m: ".\\wishai.bat", commande, flags=re.M)

    def bloc(commande):
        return f"<pre><code>{e(complete(commande))}</code></pre>"

    def titre(ancre, texte):
        return f'<h2 id="{ancre}">{texte}</h2>'

    # ── Le terminal : sorties recopiées telles quelles, dans la langue de la page. ──
    def ligne(commande, *reponses):
        return (f'<p class="tape"><i>&gt;</i> <b>{e(complete(commande))}</b></p>'
                + "".join(f'<p class="sort"{langue}>{e(texte)}</p>' for texte, langue in reponses))
    f, a = "", (' lang="en"' if fr else "")
    terminal = ('<div class="terminal" data-terminal>'
                + ligne("wishai list", (t("quick-sft                assistant    20.8 M     85.8 Mo  erreur 0.41", "quick-sft                assistant    20.8 M     85.8 MB  error 0.41"), f))
                + ligne('wishai chat quick-sft "Can you tell me what a flower is?"', ("A flower is the pretty part of a plant.", a))
                + ligne("wishai trian", (t("« trian » n'existe pas. Tu voulais dire « train » ?", '“trian” does not exist. Did you mean “train”?'), f), (t("Aide : wishai --help", "Help: wishai --help"), f))
                + "</div>")
    haut = ouverture(t("Tout en une ligne.", "All in one line."),
                     t("L'essentiel de l'application, tapé dans un terminal. Pratique pour aller vite, automatiser, ou laisser une autre IA piloter WishAI.",
                       "The essentials of the application, typed in a terminal. Handy to go fast, automate, or let another AI drive WishAI."),
                     dessous=f'<div class="actions"><a class="btn plein" href="#{t("lancer", "run")}">{t("Commencer", "Get started")}</a>'
                             f'<a class="btn" href="#{t("commandes", "commands")}">{t("Toutes les commandes", "All commands")}</a></div>')

    # ── Comment ça marche ──
    morceaux = ((".\\wishai.bat", t("le programme", "the program")), ("train", t("l'action", "the action")),
                (t("mon-ia", "my-ai"), t("le nom de ton IA", "your AI's name")), ("--size SMALL", t("une option", "an option")))
    anatomie = '<div class="tuile anatomie">' + "".join(f'<span><code>{m}</code><em>{n}</em></span>' for m, n in morceaux) + "</div>"
    deux = '<div class="paire">' + "".join(f'<div class="tuile point"><strong><code>{n}</code></strong><span>{x}</span></div>' for n, x in (
        ("wishai", t("Une action par commande, sans jamais poser de question. Dans le doute, prends celle-ci.", "One action per command, never a question. If in doubt, use this one.")),
        ("wish", t("Des raccourcis qui ouvrent une page ou un menu, et qui te guident.", "Shortcuts that open a page or a menu, and guide you.")))) + "</div>"
    marche = (titre(t("fonctionnement", "how-it-works"), t("Comment ça marche", "How it works"))
              + f'<p>{t("Tu écris une phrase courte, WishAI fait une chose, puis te rend la main.", "You write a short sentence, WishAI does one thing, then hands back control.")}</p>{anatomie}'
              + f'<p>{t("La commande et l’application utilisent les mêmes dossiers : une IA créée ici apparaît dans l’application, et inversement. Tout se passe sur ton PC.", "The command and the application use the same folders: an AI created here appears in the application, and the other way round. Everything happens on your PC.")}</p>'
              + f'<p>{t("Il y a deux commandes :", "There are two commands:")}</p>{deux}'
              + f'<p>{t("<code>wishai</code> répond dans la langue de l’application ; <code>WISHAI_LANG=en</code> ou <code>fr</code> en impose une.", "<code>wishai</code> answers in the language of the application; <code>WISHAI_LANG=en</code> or <code>fr</code> forces one.")}</p>')

    # ── L'ouvrir ──
    ouvrir = '<div class="trio">' + "".join(f'<div class="tuile point"><span>{n}</span>{bloc(c)}</div>' for n, c in (
        ("PowerShell", r".\wishai.bat list"), (t("Invite de commandes (cmd)", "Command Prompt (cmd)"), "wishai.bat list"), ("Git Bash", "./wishai.bat list"))) + "</div>"
    lancer = (titre(t("lancer", "run"), t("Lancer la commande", "Run it"))
              + f'<p>{t("Installe", "Install")} <a href="{telecharger}">WishAI</a>{t(", puis ouvre un terminal <strong>dans son dossier</strong>. Si tu as gardé le dossier proposé à l’installation, tape ceci dans PowerShell :", ", then open a terminal <strong>in its folder</strong>. If you kept the folder suggested during installation, type this in PowerShell:")}</p>'
              + bloc(r'cd "$env:LOCALAPPDATA\Programs\WishAI"')
              + f'<p>{t("Ensuite, le début change selon ton terminal :", "Then the start depends on your terminal:")}</p>{ouvrir}'
              + f'<p>{t("<strong>N’oublie pas <code>.bat</code>.</strong> Sans lui, Windows ouvre l’application. Dans les phrases de cette page, on écrit <code>wishai</code> pour faire court ; les commandes à copier sont complètes, pour PowerShell.", "<strong>Do not forget <code>.bat</code>.</strong> Without it, Windows opens the application. In the sentences of this page, we write <code>wishai</code> for short; the commands to copy are complete, for PowerShell.")}</p>'
              + f'<p>{t("Pour l’aide d’une commande :", "For help with one command:")}</p>'
              + bloc("wishai train --help"))

    # ── De zéro au chat ──
    etapes = "".join(f'<li><strong>{n}</strong><span>{x}</span>{bloc(c)}</li>' for n, x, c in (
        (t("Vérifie ton PC", "Check your PC"), t("Vert, ça passe. Jaune, ce sera juste ou lent. Rouge, impossible sur cette carte.", "Green, it fits. Yellow, tight or slow. Red, impossible on this card."), "wishai check"),
        (t("Cherche des textes", "Look for texts"), t("Chaque ligne commence par l’identifiant à recopier à l’étape suivante.", "Each line starts with the identifier to copy into the next step."), t("wishai data wiki --langue fr", "wishai data wiki --langue en")),
        (t("Télécharge", "Download"), t("Ici, 50 Mo de Wikipédia.", "Here, 50 MB of Wikipedia."), t("wishai download fr_wiki --mo 50", "wishai download en_wiki --mo 50")),
        (t("Entraîne", "Train"), t("Le terminal reste occupé jusqu’à la fin. La durée dépend de ton PC.", "The terminal stays busy until the end. The time depends on your PC."), t("wishai train mon-ia --data data/fr/data.txt", "wishai train my-ai --data data/en/data.txt")),
        (t("Fais-la écrire", "Make it write"), t("À ce stade, elle continue ton texte.", "At this stage, it continues your text."), t('wishai chat mon-ia "Il était une fois"', 'wishai chat my-ai "Once upon a time"')),
        (t("Apprends-lui à répondre", "Teach it to answer"), t("Avec un fichier de questions et de réponses, dans la langue qu’elle a lue.", "With a file of questions and answers, in the language it has read."), t("wishai sft mon-ia --data mes-questions.json", "wishai sft my-ai --data english_basics.json")),
        (t("Discute", "Chat"), t("L’IA affinée porte le même nom, avec <code>-sft</code> à la fin.", "The fine-tuned AI has the same name, with <code>-sft</code> at the end."), t('wishai chat mon-ia-sft "Qu\'est-ce qu\'une fleur ?"', 'wishai chat my-ai-sft "What is a flower?"')),
    ))
    parcours = titre(t("parcours", "path"), t("De zéro au chat", "From zero to chat")) + f'<ol class="etapes">{etapes}</ol>'

    # ── Bien l'utiliser ──
    habitudes = "".join(f"<li><strong>{n}</strong>{t(' : ', ': ')}{x}</li>" for n, x in (
        (t("Garde un deuxième terminal", "Keep a second terminal"), t("<code>wishai status</code> suit l’entraînement, <code>wishai stop</code> l’arrête en sauvegardant. Ne ferme pas la fenêtre pour arrêter.", "<code>wishai status</code> follows the training, <code>wishai stop</code> stops it and saves first. Do not close the window to stop.")),
        (t("Reprends au lieu de recommencer", "Resume instead of starting over"), t("après une coupure, <code>wishai resume mon-ia</code> continue avec les mêmes textes.", "after an interruption, <code>wishai resume my-ai</code> continues with the same texts.")),
        (t("Mets les phrases entre guillemets", "Put sentences in quotes"), t("sinon le terminal les coupe à chaque espace.", "otherwise the terminal cuts them at each space.")),
        (t("Indique tes textes", "Name your texts"), t("ajoute <code>--data</code> pour être sûr du fichier utilisé.", "add <code>--data</code> to be sure which file is used.")),
        (t("Pense à la licence", "Mind the license"), t("pour un projet vendu, cherche avec <code>--usage commercial</code>, puis lis la licence de la source.", "for a product you sell, search with <code>--usage commercial</code>, then read the source’s license.")),
        (t("Relis avant d’effacer", "Read twice before you delete"), t("<code>delete</code> met l’IA à la Corbeille, et demande <code>--yes</code>.", "<code>delete</code> moves the AI to the Recycle Bin, and requires <code>--yes</code>.")),
        (t("Ne partage pas ton jeton", "Do not share your token"), t("ni dans un script, ni dans un ticket. Voir <a href=\"security.html\">Sécurité</a>.", "neither in a script nor in an issue. See <a href=\"security.html\">Security</a>.")),
    ))
    bien = titre(t("bien-utiliser", "good-habits"), t("Bien l’utiliser", "Use it well")) + f"<ul>{habitudes}</ul>"

    guide = sections(marche + lancer + parcours + bien)
    # Ces deux chapitres sont déjà expliqués au-dessus : la référence commence à la liste des commandes.
    ancre_cmd = f'<a id="{t("commandes", "commands")}"></a>'
    marque = f"<p>{ancre_cmd}</p>"
    reference = reference[reference.index(marque if marque in reference else ancre_cmd):]
    reference = re.sub(r"<pre>.*?</pre>", lambda m: re.sub(r"(^|<code[^>]*>|= |\{ )(?:\.\\)?wishai(?= |$|<)", lambda n: n[1] + ".\\wishai.bat", m[0], flags=re.M), reference, flags=re.S)
    return (haut + f'<div class="suivi"><svg class="trait-page" aria-hidden="true"></svg>{terminal}{guide}'
            + sections(reference.replace("<hr />", ""), "reference") + "</div>")
