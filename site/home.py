"""Le contenu de la page d'accueil du site. Les chiffres viennent du README, de docs/EXPORT.md et des captures."""
import html
import re

# Courbe réelle de l'entraînement montré dans le trailer (étapes 500 à 4 500), en fraction de la hauteur du graphique.
APPRIS = [.072, .416, .587, .684, .764, .820, .872, .918, .934]
NOUVEAU = [.071, .398, .565, .662, .726, .762, .826, .857, .873]
REPERES = ["4,1", "3,6", "3,1", "2,6", "2,2"]
LED = 52   # colonnes d'une barre LED


def accueil(lang, telecharger, copier, copier_vers):
    fr = lang == "fr"
    r = "" if fr else "../"
    d = "French" if fr else "English"
    t = (lambda a, b: a) if fr else (lambda a, b: b)
    copier(f"assets/video/{d}/trailer_wishai.mp4")

    def image(nom, l, h, texte):
        copier_vers(f"site/images/{lang}/{nom}.webp", f"images/{lang}/{nom}.webp")
        return f'<img src="{r}images/{lang}/{nom}.webp" width="{l}" height="{h}" loading="lazy" decoding="async" alt="{html.escape(texte)}">'

    def plus(page, texte):
        return f'<a class="plus" href="{page}.html">{texte} <span aria-hidden="true">→</span></a>'

    def liste(*points):
        return "<ul>" + "".join(f"<li><strong>{a}</strong> <span>{b}</span></li>" for a, b in points) + "</ul>"

    def cote(sens, titre, texte, vue, sortie):
        """Texte d'un côté, carte de l'autre. Le trait passe derrière la carte et ressort à la fraction « sortie »."""
        return (f'<section class="bloc cote {sens}"><div class="propos"><h2>{titre}</h2>{texte}</div>'
                f'<div class="carte-vue" data-carte data-entree=".5" data-sortie="{sortie}">{vue}</div></section>')

    def large(titre, texte, vue, classe="", entree=".93", sortie=".93"):
        tete = f'<div class="propos"><h2>{titre}</h2>{texte}</div>' if titre else ""
        return f'<section class="bloc large-bloc {classe}">{tete}<div class="rangee{" tailles-r" if classe == "tailles" else ""}" data-carte data-entree="{entree}" data-sortie="{sortie}">{vue}</div></section>'

    def fixe(nom, titre, texte, vue):
        """Une scène qui reste à l'écran pendant qu'on défile. Le trait la traverse (site/home.js)."""
        return (f'<section class="bloc scene-fixe {nom}" data-scene="{nom}"><div class="collant"><svg class="trait-local" aria-hidden="true"></svg>'
                f'<div class="cadre"><div class="propos"><h2>{titre}</h2>{texte}</div>{vue}</div></div></section>')

    # ── Les chiffres ──
    chiffres = "".join(f'<div class="tuile chiffre"><strong>{a}</strong><span>{b}</span></div>' for a, b in (
        (t("6 300", "6,300"), t("sources de textes, 80 sélectionnées avec licence connue", "text sources, 80 selected with a known license")),
        ("2 – 43 M", t("de paramètres : tu choisis la taille", "parameters: you choose the size")),
        ("31 min", t("pour entraîner une IA de 21 M sur un portable avec une RTX 3050 Ti *", "to train a 21M AI on a laptop with an RTX 3050 Ti *")),
        ("100 %" if fr else "100%", t("local : tes textes, tes IA et tes discussions restent chez toi", "local: your texts, AIs and chats stay with you")),
    )) + f'<p class="note">{t("* Durée estimée par WishAI, pour 50 Mo de textes.", "* Time estimated by WishAI, for 50 MB of text.")}</p>'

    # ── Les tailles : un carré vaut 500 000 paramètres ──
    def points(n):
        c = "".join(f'<rect x="{(i % 10) * 10}" y="{82 - (i // 10) * 10}" width="7.5" height="7.5" rx="2" style="--i:{i / max(1, n - 1):.3f}" opacity="{.45 + .55 * i / max(1, n - 1):.2f}"/>' for i in range(n))
        return f'<svg viewBox="0 0 98 90" aria-hidden="true">{c}</svg>'
    tailles = "".join(
        f'<div class="tuile taille{" choisie" if defaut else ""}">{points(m * 2)}<strong>{nom}</strong><b><span class="compte">{m}</span> M</b><span>{carte}</span></div>' for nom, m, carte, defaut in (
            (t("Très petite", "Very small"), 2, t("Aucune carte, ou moins de 4 Go", "No graphics card, or under 4\u00a0GB"), 0),
            (t("Petite", "Small"), 7, t("4 à 6 Go de mémoire graphique", "4 to 6 GB of graphics memory"), 0),
            (t("Normale", "Normal"), 21, t("4 à 8 Go. Le choix par défaut", "4 to 8 GB. The default choice"), 1),
            (t("Grande", "Large"), 43, t("6 à 8 Go de mémoire graphique", "6 to 8 GB of graphics memory"), 0),
        )) + f'<p class="note">{t("Un carré vaut 500 000 paramètres.", "One square is 500,000 parameters.")}</p>'
    tailles += (f'<div class="carte-vue creation"><div><h3>{t("Tu choisis, WishAI calcule.", "You choose, WishAI does the math.")}</h3>'
                f'<p>{t("Une taille, un fichier de textes, un nom. La durée estimée et la mémoire nécessaire s’affichent avant de lancer.", "A size, a text file, a name. The estimated time and the memory needed are shown before you start.")}</p>'
                f'<p>{t("Tu veux tout régler toi-même ? Le mode Avancé est là pour ça.", "Want to set everything yourself? That is what Advanced mode is for.")}</p></div>'
                f'{image("create", 595, 550, t("Page de création : taille, textes, durée estimée de 31 minutes", "Creation page: size, texts, estimated time of 31 minutes"))}</div>')

    # ── Les sources : de vraies cartes de la bibliothèque (src/datasets.json et src/licenses.json), avec la teinte de leur logo ──
    def carte_source(i, nom, editeur, logo, h, sat, langue, domaine, licence, texte):
        if logo:
            copier_vers(f"ui/library/logos/{logo}.webp", f"logos/{logo}.webp")
        image_logo = f'<img src="{r}logos/{logo}.webp" width="84" height="84" alt="">' if logo else nom[0]
        return (f'<div class="source" style="--n:{i};--h:{h};--s:{sat}%"><div class="face devant"><span class="logo-source">{image_logo}</span><b>{nom}</b><span>{langue} · {domaine}</span><span>{t("par", "by")} {editeur}</span></div>'
                f'<div class="face dos"><b>{nom}</b><dl><div><dt>{t("Langue", "Language")}</dt><dd>{langue}</dd></div><div><dt>{t("Domaine", "Field")}</dt><dd>{domaine}</dd></div><div><dt>{t("Licence", "License")}</dt><dd>{licence}</dd></div></dl><p>{texte}</p></div></div>')
    francais, anglais, instructions = t("Français", "French"), t("Anglais", "English"), t("Instructions", "Instructions")
    encyclopedie = t("Encyclopédie", "Encyclopedia")
    sources = '<div class="anneau"><i class="fente"></i><div class="roue">' + "".join(carte_source(i, *c) for i, c in enumerate((
        (t("Wikipedia Français", "French Wikipedia"), "Wikimedia", "wikimedia", 200, 95, francais, encyclopedie, "CC-BY-SA-3.0", t("L'encyclopédie complète en français.", "The whole encyclopedia, in French.")),
        ("FineWeb", "Hugging Face", "huggingface", 48, 95, anglais, "Web", "ODC-BY", t("Des pages web triées et nettoyées.", "Web pages, sorted and cleaned.")),
        ("TinyStories", "roneneldan", "", 256, 80, anglais, t("Littérature", "Literature"), "CDLA-SHARING-1.0", t("Des histoires courtes et simples. Idéal pour commencer.", "Short, simple stories. Ideal to start with.")),
        ("Dolly 15k", "Databricks", "databricks", 6, 95, anglais, instructions, "CC-BY-SA-3.0", t("15 000 consignes écrites par des humains.", "15,000 instructions written by people.")),
        (t("mC4 Français", "French mC4"), "Allen Institute for AI", "allenai", 333, 85, francais, "Web", "ODC-BY", t("Du texte web nettoyé, pour un vocabulaire varié.", "Cleaned web text, for a varied vocabulary.")),
        ("Wikitext-103", "Salesforce", "salesforce", 197, 95, anglais, encyclopedie, "CC-BY-SA-3.0", t("Un extrait de Wikipedia très bien formaté.", "A well formatted extract of Wikipedia.")),
        ("OpenAssistant 2", "OpenAssistant", "openassistant", 214, 91, francais, instructions, "APACHE-2.0", t("Des conversations en plusieurs langues, dont le français.", "Conversations in several languages, French included.")),
        ("GSM8K", "OpenAI", "openai", 165, 70, anglais, t("Mathématiques", "Math"), "MIT", t("Des problèmes de calcul résolus étape par étape.", "Math word problems solved step by step.")),
    ))) + "</div></div>"

    # ── Les couleurs d'une IA : les mêmes que dans l'application (ui/common/common.js) ──
    teintes = "".join(f'<span class="couleur" data-teinte="{h}" style="--h:{h}"><i></i><b>{t(a, b)}</b></span>' for h, a, b in (
        (158, "Menthe", "Mint"), (174, "Turquoise", "Turquoise"), (190, "Cyan", "Cyan"), (212, "Azur", "Azure"), (234, "Bleu", "Blue"), (256, "Indigo", "Indigo"),
        (267, "Lavande", "Lavender"), (278, "Violet", "Violet"), (300, "Rose", "Pink"), (318, "Magenta", "Magenta"), (336, "Framboise", "Raspberry")))
    teintes = (f'<div class="apercu" aria-hidden="true"><i>M</i><div><strong>{t("Mon IA", "My AI")}</strong><span class="nom-teinte">{t("Menthe", "Mint")}</span></div><em>{t("Discuter", "Chat")}</em></div>'
               f'<div class="palette">{teintes}</div>')

    # ── Le graphique ──
    xy = lambda v: " ".join(f"{i * 12.5:.1f},{y * 100:.1f}" for i, y in enumerate(v))
    grille = "".join(f'<i style="top:{i * 25}%"><span>{v if fr else v.replace(",", ".")}</span></i>' for i, v in enumerate(REPERES))
    etapes = "".join(f"<span>{n if not fr else n.replace(',', ' ')}</span>" for n in ("500", "1,500", "2,500", "3,500", "4,500"))
    graphe = f"""<div class="graphe tuile" data-appris="{APPRIS}">
<div class="zone">{grille}<svg class="fixes" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline class="nouveau" points="{xy(NOUVEAU)}"/><polyline class="appris" points="{xy(APPRIS)}"/></svg></div>
<div class="axe">{etapes}</div>
<div class="legende"><span class="a">{t("Texte appris", "Text it learned")}</span><span class="n">{t("Texte nouveau", "New text")}</span><em>{t("La courbe du tableau de bord, comme dans le trailer.", "The dashboard curve, as in the trailer.")}</em></div>
<svg class="courbe" aria-hidden="true"></svg></div>"""
    echelle = "".join(f'<div class="tuile gradin"><strong>{a}</strong><span>{b}</span></div>' for a, b in (
        (t("Plus de 5", "Above 5"), t("Elle découvre les lettres et les mots courants.", "It discovers letters and common words.")),
        (t("De 5 à 3", "5 to 3"), t("La grammaire arrive, le sens pas encore.", "Grammar arrives, meaning does not yet.")),
        (t("De 3 à 2", "3 to 2"), t("Les phrases commencent à se tenir.", "Sentences start to hold together.")),
        (t("Moins de 2", "Below 2"), t("Des phrases claires, sur des textes simples.", "Clear sentences, on simple texts.")),
    ))

    # ── Discussion d'exemple, écrite au fil du défilement. En anglais, ce sont les vraies réponses de la capture. ──
    lignes = ((("moi", "Tu peux me dire ce qu'est une fleur ?"), ("ia", "Une fleur est la jolie partie d'une plante."),
               ("moi", "Raconte une histoire avec une grenouille."),
               ("ia", "Il était une fois une grenouille qui vivait près du lac. Elle se sentait seule. Puis elle a rencontré une amie. Depuis ce jour, elles jouaient chaque matin."))
              if fr else
              (("moi", "Can you tell me what a flower is?"), ("ia", "A flower is the pretty part of a plant."), ("moi", "Tell me a story with a frog."),
               ("ia", "Once there was a frog who lived near the lake. It felt lonely. Then it met a new friend. From that day, they played every morning.")))
    dialogue = f'<div class="dialogue" lang="{lang}">' + "".join(f'<p class="{qui}">{texte}</p>' for qui, texte in lignes) + (
        f'<div class="saisie" lang="{lang}"><span>{t("Pose-moi une question…", "Ask me a question…")}</span><i><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/></svg></i></div></div>')

    # ── La protection : seuils du niveau Standard ──
    def led(pct, teinte):
        """La barre LED de l'application (ui/common/led-bar.js) : 3 rangées, presque éteinte au début, vive au bout."""
        plein = round(pct / 100 * LED)
        eteintes = "".join(f"M{x * 8 + 1.5} {y * 8}h3a1.5 1.5 0 0 1 1.5 1.5v3a1.5 1.5 0 0 1 -1.5 1.5h-3a1.5 1.5 0 0 1 -1.5 -1.5v-3a1.5 1.5 0 0 1 1.5 -1.5z" for x in range(LED) for y in range(3))
        c = "".join(f'<rect x="{x * 8}" y="{y * 8}" width="6" height="6" rx="1.5" opacity="{.1 + .9 * (x / (plein - 1)) ** 2 if x < plein else 0:.2f}"/>' for y in range(3) for x in range(LED))
        return f'<svg class="led" data-pct="{pct}" style="--lvl:{teinte}" viewBox="0 0 {LED * 8 - 2} 22" aria-hidden="true"><path d="{eteintes}"/>{c}</svg>'
    pc = " %" if fr else "%"
    phases = '<div class="tuile phases">' + "".join(
        f'<div><p><strong>{nom}</strong><b style="color:{c}"><span class="compte">{pct}</span>{pc}</b></p>{led(pct, c)}<span>{texte}</span></div>' for nom, pct, c, texte in (
            (t("Alerte", "Alert"), 75, "#ffd60a", t("WishAI ralentit un peu entre deux étapes.", "WishAI slows down a little between steps.")),
            (t("Pause", "Pause"), 82, "#ff7a00", t("L'entraînement attend que la mémoire se libère.", "Training waits for memory to free up.")),
            (t("Critique", "Critical"), 92, "#ff3b4a", t("Il sauvegarde, s'arrête, puis repart de lui-même quand tout va bien.", "It saves, stops, then restarts on its own once all is well.")),
        )) + f'<p class="note">{t("Mémoire vive occupée, au niveau Standard (PC de 16 Go).", "Memory in use, at the Standard level (16 GB PC).")}</p></div>'

    # ── L'export ──
    def barres(nom, valeurs):
        return f"<h3>{nom}</h3>" + "".join(
            f'<div class="barre-t"><span>{f}</span><i style="--l:{v / 83 * 100:.0f}%"></i><b>{v} {t("Mo", "MB")}</b></div>' for f, v in zip(("Int4", "Int8", "FP16", "FP32"), valeurs))
    export = ('<div class="tuile poids">' + barres("GGUF", (12, 22, 42, 83)) + barres("ONNX", (19, 21, 42, 83)) +
              f'<p class="note">{t("Tailles mesurées pour une IA de 21 M.", "Sizes measured for a 21M AI.")}</p></div>')

    # ── La comparaison ──
    oui, non = t("Oui", "Yes"), t("Non", "No")
    lignes = (
        (t("Fait pour", "Made for"), t("Apprendre, sur ton PC", "Learning, on your PC"), t("Un petit ChatGPT, par le code", "A small ChatGPT, through code"), t("Affiner des modèles existants", "Fine-tuning existing models")),
        (t("Système", "System"), t("Windows (Linux, macOS en bêta)", "Windows (Linux, macOS in beta)"), "Linux, macOS", t("Linux, macOS, WSL2", "Linux, macOS, WSL2")),
        (t("Tableau de bord", "Dashboard"), t("Intégré", "Built in"), t("Par W&amp;B", "Through W&amp;B"), t("Par W&amp;B", "Through W&amp;B")),
        (t("Textes avec licences", "Texts with licenses"), t("6 300 sources", "6,300 sources"), non, non),
        (t("Mémoire pleine", "Out of memory"), t("Ralentit, puis reprend", "Slows, then resumes"), t("À régler à la main", "Handled by hand"), t("À régler à la main", "Handled by hand")),
        (t("Export GGUF", "GGUF export"), oui, non, oui),
        (t("Plusieurs cartes graphiques", "Multiple GPUs"), non, oui, oui),
    )
    corps = "".join("<tr>" + f'<th scope="row">{l[0]}</th>' + "".join(f'<td{" class=no" if c == non else ""}>{c}</td>' for c in l[1:]) + "</tr>" for l in lignes)
    table = f'<div class="tuile compare" tabindex="0"><table><thead><tr><td></td><th scope="col">WishAI</th><th scope="col">nanochat</th><th scope="col">Axolotl</th></tr></thead><tbody>{corps}</tbody></table></div>'

    # ── Avant d'installer, et questions ──
    besoins = "".join(f'<div class="tuile besoin"><strong>{a}</strong><span>{b}</span></div>' for a, b in (
        ("Windows", t("Le système principal. Linux et macOS sont en bêta. Aucun droit administrateur demandé.", "The main system. Linux and macOS are in beta. No administrator rights needed.")),
        (t("2,5 Go", "2.5 GB"), t("à prévoir avec une carte NVIDIA. L'installateur télécharge tout, Python compris.", "to plan for with an NVIDIA card. The installer downloads everything, Python included.")),
        (t("Carte NVIDIA", "NVIDIA card"), t("conseillée. Sans elle, tout marche sur le processeur, mais lentement.", "recommended. Without one, everything runs on the processor, but slowly.")),
        (t("Pas encore signé", "Not signed yet"), t("Windows peut afficher un avertissement. Une empreinte SHA-256 est publiée pour vérifier le fichier.", "Windows may show a warning. A SHA-256 fingerprint is published so you can check the file.")),
    ))
    questions = "".join(f'<details class="tuile"><summary>{q}</summary><p>{a}</p></details>' for q, a in (
        (t("Est-ce que ça remplace ChatGPT ?", "Does it replace ChatGPT?"),
         t("Non. Ce sont de petits modèles, faits pour comprendre comment une IA apprend et pour en créer une à toi.", "No. These are small models, made to understand how an AI learns and to create one of your own.")),
        (t("Il faut savoir coder ?", "Do I need to code?"),
         t("Non. Tout se fait dans l'application. Le terminal est là pour ceux qui préfèrent.", "No. Everything happens in the app. The terminal is there for those who prefer it.")),
        (t("Et si mon PC s'éteint pendant l'entraînement ?", "What if my PC shuts down during training?"),
         t("WishAI enregistre au moins toutes les 5 minutes. Tu reprends depuis l'accueil.", "WishAI saves at least every 5 minutes. You resume from the home screen.")),
        (t("Au début, mon IA écrit n'importe quoi.", "At first, my AI writes nonsense."),
         t("C'est normal. Tant que l'erreur dépasse 4, elle apprend encore les bases. Laisse-la lire.", "That is normal. While the error is above 4, it is still learning the basics. Let it read.")),
        (t("Je peux vendre une IA que j'ai entraînée ?", "Can I sell an AI I trained?"),
         t("Côté WishAI, oui : sa licence Apache 2.0 autorise l'usage commercial, et le projet ne réclame aucun droit sur tes modèles. Côté textes, ça dépend de ce qu'elle a lu : certaines sources interdisent la vente. Dans la bibliothèque, le filtre « Commercial » les écarte.",
           "On the WishAI side, yes: its Apache 2.0 license allows commercial use, and the project claims no rights over your models. On the text side, it depends on what it read: some sources forbid selling. In the library, the “Commercial” filter leaves them out.")
         + f'</p><p class="liens">{plus("license", t("Lire la licence", "Read the license"))}{plus("datasets", t("Licences des textes", "Licenses of the texts"))}'),
    ))

    sections = [
        large("", "", chiffres, "chiffres"),
        fixe("sources", t("Tout commence par une lecture.", "It all starts with reading."),
             f'<p>{t("Une IA ne sait que ce qu’elle a lu. Choisis ses textes dans une bibliothèque, ou donne-lui les tiens.", "An AI only knows what it has read. Pick its texts from a library, or give it your own.")}</p>' + liste(
                 (t("109 sources choisies", "109 selected sources"), t("pour bien démarrer, et une recherche sur Hugging Face et GitHub.", "to get started, plus Hugging Face and GitHub search.")),
                 (t("La licence d'abord.", "License first."), t("Une source sans licence connue ne se télécharge pas.", "A source without a known license cannot be downloaded.")),
                 (t("Des crédits prêts.", "Credits ready."), t("WishAI les note pour toi au fur et à mesure.", "WishAI writes them down for you as you go."))) +
             plus("datasets", t("Voir les sources", "See the sources")), sources),
        large(t("À la taille de ton PC.", "Sized for your PC."),
              f'<p>{t("Plus une IA est grande, mieux elle écrit, et plus elle demande de mémoire. Avant de commencer, WishAI estime la durée et te dit si ça passe sur ta carte.", "The larger an AI, the better it writes, and the more memory it needs. Before you start, WishAI estimates the time and tells you whether it fits your card.")}</p>',
              tailles, "tailles"),
        large(t("Regarde l'erreur tomber.", "Watch the error fall."),
              f'<p>{t("À chaque étape, ton IA devine la suite d’un texte, puis se corrige. L’erreur dit à quel point elle se trompe. Tout l’entraînement tient dans cette courbe.", "At each step, your AI guesses how a text goes on, then corrects itself. The error says how wrong it is. The whole training run is in this curve.")}</p>',
              graphe, "apprendre").replace("</section>", f'<div class="echelle">{echelle}</div></section>'),
        cote("gauche", t("Tu vois tout, en mots simples.", "You see everything, in plain words."),
             f'<p>{t("Le tableau de bord répond à deux questions : est-ce que tout va bien, et combien de temps reste-t-il ?", "The dashboard answers two questions: is everything fine, and how long is left?")}</p>' + liste(
                 (t("Ce qu'elle écrit en ce moment :", "What it writes right now:"), t("un essai à chaque test, de plus en plus lisible.", "a sample at each test, more and more readable.")),
                 (t("Un bilan clair :", "A clear report:"), t("elle progresse, elle apprend par cœur, ou il lui faut d'autres textes.", "it is improving, it is memorizing, or it needs other texts.")),
                 (t("À la fin,", "At the end,"), t("tu gardes son meilleur moment, le dernier, ou les deux.", "you keep its best moment, the last one, or both."))) +
             plus("guide", t("Lire le guide", "Read the guide")), image("dashboard", 1600, 1031, t("Tableau de bord : 61 %, 11 minutes restantes, aucun problème", "Dashboard: 61%, 11 minutes left, no problem")), ".7"),
        cote("droite", t("Ton PC passe avant.", "Your PC comes first."),
             f'<p>{t("Entraîner une IA fait travailler une machine à fond. WishAI surveille la mémoire et la température, et lève le pied avant que ça coince.", "Training an AI pushes a machine hard. WishAI watches memory and temperature, and eases off before things get stuck.")}</p>'
             f'<p>{t("Tu peux fermer la fenêtre : l’entraînement continue derrière une icône près de l’horloge.", "You can close the window: training continues behind an icon near the clock.")}</p>' +
             plus("settings", t("Tous les réglages", "All settings")), phases, ".3"),
        fixe("couleurs", t("Choisis sa couleur.", "Pick its color."),
              f'<p>{t("Chaque IA a la sienne, parmi onze. Son logo, ses boutons et toute la page la suivent.", "Each AI has its own, out of eleven. Its logo, its buttons and the whole page follow it.")}</p>',
              teintes),
        large(t("Apprends‑lui à répondre.", "Teach it to answer."),
              f'<p>{t("Une IA neuve continue des textes, c’est tout. L’affinage lui montre des questions et des réponses. Ensuite, elle te parle.", "A new AI only continues texts. Fine-tuning shows it questions and answers. Then it talks to you.")}</p>' + plus("sft", t("Comprendre l'affinage", "Understand fine-tuning")),
              f'<figure class="carte-vue">{image("finetune", 1400, 903, t("Page d’affinage : IA de départ, exemples, résumé", "Fine-tuning page: starting AI, examples, summary"))}<figcaption>{t("Tu choisis les exemples, les réglages se font seuls. L’IA de départ n’est pas modifiée.", "You pick the examples, the settings adjust themselves. The original AI is not modified.")}</figcaption></figure>'
              f'<figure class="carte-vue">{dialogue}<figcaption>{t("Exemple de discussion d’une IA de 21 M, affinée sur 250 exemples.", "Real answers from a 21M AI, fine-tuned on 250 examples.")}</figcaption></figure>', "duo", sortie=".7"),
        fixe("mots", t("Entre dans sa tête.", "Step inside its mind."),
             f'<p>{t("Chaque lumière est un mot. Deux mots proches sont deux mots que ton IA trouve semblables. Personne ne lui a appris ces groupes : elle les a formés en lisant.", "Each light is a word. Two words close together are two words your AI finds alike. Nobody taught it these groups: it formed them by reading.")}</p>'
             f'<p class="petit">{t("1 228 mots d’une vraie IA de 21 M, entraînée sur des histoires en anglais.", "1,228 words from a real 21M AI, trained on English stories.")}</p>',
             f'<div class="noms" aria-hidden="true"></div><div class="carte-vue sans-anime">{image("wordmap", 1600, 900, t("Carte de 1 228 mots, colorés par groupe", "Map of 1,228 words, coloured by group"))}</div>'),
        cote("droite", t("Elle est à toi. Emporte‑la.", "It is yours. Take it."),
             f'<p>{t("Exporte ton IA en un fichier que d’autres outils savent lire. Int4 pour le plus léger, FP32 pour la précision d’origine.", "Export your AI to a file other tools can read. Int4 for the lightest, FP32 for the original precision.")}</p>' + liste(
                 ("GGUF :" if fr else "GGUF:", t("un seul fichier, tokenizer compris.", "a single file, tokenizer included.")),
                 ("ONNX :" if fr else "ONNX:", t("pour l'intégrer dans ton propre programme.", "to build it into your own program."))) +
             plus("export", t("Guide de l'export", "Export guide")), export, ".3"),
        cote("gauche", t("Tout, aussi, au clavier.", "All of it, by keyboard too."),
             f'<p>{t("La commande <code>wishai</code> ne pose jamais de question et sait répondre en JSON. Un script ou une autre IA peut donc s’en servir.", "The <code>wishai</code> command never asks a question and can answer in JSON. So a script or another AI can use it.")}</p>'
             f'<pre><code>.\\wishai.bat train {t("mon-ia", "my-ai")} --size MINI\n.\\wishai.bat status\n.\\wishai.bat chat {t("mon-ia", "my-ai")} "{t("Il était une fois", "Once upon a time")}"</code></pre>' +
             plus("cli", t("Toutes les commandes", "All commands")), image("cli", 1600, 852 if fr else 511, t("Terminal avec des commandes wishai", "Terminal running wishai commands")), ".6"),
        large(t("À côté des autres.", "Next to the others."),
              f'<p>{t("Ces outils n’ont pas le même but. WishAI est le plus simple, pas le plus puissant.", "These tools do not share the same goal. WishAI is the simplest, not the most powerful.")}</p>' + plus("comparison", t("La comparaison complète", "The full comparison")),
              table, "comparer", sortie=".2"),
        large(t("Avant d'installer.", "Before you install."), "", besoins, "besoins"),
        large(t("Tu te demandes sûrement…", "You may be wondering…"), "", questions, "faq"),
    ]
    video = f"{r}assets/video/{d}/trailer_wishai.mp4"
    copier_vers(f"site/images/{lang}/home.webp", f"images/{lang}/home.webp")
    boutons = (f'<div class="actions"><a class="btn plein" href="{telecharger}">{t("Télécharger pour Windows", "Download for Windows")}</a>'
               f'<a class="btn voir" href="{video}">{t("Voir le trailer", "Watch the trailer")}</a></div>')
    docs = "".join(f'<a class="carte" href="{p}.html"><strong>{a}</strong><span>{b}</span></a>' for p, a, b in (
        ("guide", t("Guide d'utilisation", "User guide"), t("Installer, créer, suivre, discuter.", "Install, create, follow, chat.")),
        ("tutorials", t("Tutoriels", "Tutorials"), t("Premiers pas, avec des exemples.", "First steps, with examples.")),
        ("faq", t("FAQ", "FAQ"), t("Les questions fréquentes.", "Frequent questions.")),
        ("docs", t("Toute la documentation", "All documentation"), t("Guides, tutoriels et FAQ, en français et en anglais.", "Guides, tutorials and FAQ, in English and French.")),
    ))
    page = f"""<canvas class="lumiere" aria-hidden="true"></canvas>
<svg class="defs" width="0" height="0" aria-hidden="true"><defs><radialGradient id="halo"><stop offset="0" stop-color="#eaf2ff" stop-opacity=".95"/><stop offset=".09" stop-color="#a9ccff" stop-opacity=".85"/><stop offset=".22" stop-color="#6fa8ff" stop-opacity=".56"/><stop offset=".42" stop-color="#4c8dff" stop-opacity=".25"/><stop offset=".68" stop-color="#3a78f5" stop-opacity=".07"/><stop offset="1" stop-color="#2a5fe0" stop-opacity="0"/></radialGradient></defs></svg>
<div class="recit">
<svg class="trait" aria-hidden="true"></svg>
<div class="scene">
  <div class="colle">
    <h1><span data-teintes="#ffffff #cfdcff">{t('Ta propre IA,', 'Your own AI,')}</span> <span data-teintes="#b4ccff #6d9dff">{t('sur ton PC.', 'on your PC.')}</span></h1>
    <svg class="fil" aria-hidden="true"></svg>
    <div class="suite">
      <p class="grand">{t('Regarde‑la apprendre.', 'Watch it learn.')}</p>
      <p>{t('WishAI crée un petit modèle de langage à partir de zéro, te montre chaque étape, puis te laisse discuter avec lui. Gratuit et libre.', 'WishAI creates a small language model from scratch, shows you every step, then lets you chat with it. Free and open source.')}</p>
      {boutons}
    </div>
    <p class="indice">{t('Fais défiler', 'Scroll')}<i aria-hidden="true"></i></p>
  </div>
</div>
{"".join(sections)}
<section class="fin">
  <h2>{t('À ton tour.', 'Your turn.')}</h2>
  <p>{t('Installe WishAI, choisis une taille, donne-lui à lire. Le reste se passe sous tes yeux.', 'Install WishAI, pick a size, give it something to read. The rest happens before your eyes.')}</p>
  {boutons}
  <div class="grille">{docs}</div>
</section>
</div>
<dialog class="trailer" aria-label="{t('Trailer de WishAI', 'WishAI trailer')}">
  <form method="dialog"><button class="btn">{t('Fermer', 'Close')}</button></form>
  <video controls playsinline preload="none" poster="{r}images/{lang}/home.webp"><source src="{video}" type="video/mp4"></video>
</dialog>
<script src="{r}words.js" defer></script>
<script src="{r}vapor.js" defer></script>
<script src="{r}home.js" defer></script>"""
    # Apostrophes typographiques dans le texte, jamais dans les balises ni les commandes
    return re.sub(r"(<pre>.*?</pre>|<[^>]+>)|(?<=\w)'(?=\w)", lambda m: m[1] or "’", page, flags=re.S)
