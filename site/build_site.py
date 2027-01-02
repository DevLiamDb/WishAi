"""Construit le site de WishAI dans site/dist/ à partir des documents du dépôt.

    python site/build_site.py             construit le site
    python site/build_site.py --verifier  construit puis vérifie liens, ancres et fichiers

Les guides ne sont pas recopiés : ils sont lus dans README.md et docs/.
Seules les pages propres au site (conditions, confidentialité…) sont dans site/pages/.
Demande : pip install markdown-it-py
"""
import hashlib
import html
import posixpath
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from markdown_it import MarkdownIt

from home import accueil
from cli import guide_cli

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
SORTIE = SITE / "dist"
DEPOT = "https://github.com/DevLiamDb/WishAi"
TELECHARGER = DEPOT + "/releases/latest"
BASE = "/"   # seule la page 404 a besoin du chemin complet

# page -> (document anglais, document français, titre anglais, titre français, résumé anglais, résumé français)
GUIDES = {
    "guide": ("README.md", "docs/fr/README.md", "User guide", "Guide d'utilisation",
              "Install, create an AI, follow the training, chat.", "Installer, créer une IA, suivre l'entraînement, discuter."),
    "cli": ("docs/CLI.md", "docs/fr/CLI.md", "Command line", "Ligne de commande",
            "Every command, JSON output, exit codes.", "Toutes les commandes, sorties JSON, codes de retour."),
    "settings": ("docs/PARAMETERS.md", "docs/fr/PARAMETERS.md", "Settings", "Paramètres",
                 "What each training setting changes.", "Ce que change chaque réglage d'entraînement."),
    "sft": ("docs/SFT.md", "docs/fr/SFT.md", "Fine-tuning", "Affinage",
            "Teach your AI to answer.", "Apprendre à ton IA à répondre."),
    "datasets": ("docs/DATASETS.md", "docs/fr/DATASETS.md", "Text library", "Bibliothèque de textes",
                 "Selected sources and their licenses.", "Les sources choisies et leurs licences."),
    "export": ("docs/EXPORT.md", "docs/fr/EXPORT.md", "Export", "Export",
               "GGUF and ONNX, from Int4 to FP32.", "GGUF et ONNX, de Int4 à FP32."),
    "architecture": ("docs/ARCHITECTURE.md", "docs/fr/ARCHITECTURE.md", "Architecture", "Architecture",
                     "How the parts fit together.", "Comment les morceaux s'assemblent."),
    "pi": ("docs/RASPBERRY_PI.md", "docs/fr/RASPBERRY_PI.md", "Raspberry Pi", "Raspberry Pi",
           "Raspberry Pi and other machines (beta).", "Raspberry Pi et autres machines (bêta)."),
    "comparison": ("docs/COMPARISON.md", "docs/fr/COMPARISON.md", "Comparison", "Comparaison",
                   "WishAI next to other tools.", "WishAI à côté d'autres outils."),
    "contributing": ("docs/CONTRIBUTING.md", "docs/fr/CONTRIBUTING.md", "Contributing", "Contribuer",
                     "Report a problem or propose a change.", "Signaler un problème ou proposer un changement."),
    "changelog": ("docs/CHANGELOG.md", "docs/fr/CHANGELOG.md", "Changelog", "Nouveautés",
                  "What changed in each version.", "Ce qui change à chaque version."),
}

# pages écrites pour le site : nom -> (titre anglais, titre français)
PAGES = {
    "license": ("License", "Licence"),
    "terms": ("Terms of use", "Conditions d'utilisation"),
    "privacy": ("Privacy", "Confidentialité"),
    "legal": ("Legal notice", "Mentions légales"),
    "community": ("Community and contact", "Communauté et contact"),
    "security": ("Security", "Sécurité"),
    "faq": ("FAQ", "FAQ"),
    "download": ("Download", "Télécharger"),
    "tutorials": ("Tutorials", "Tutoriels"),
}

LEGALES = ("privacy", "license", "terms", "legal", "security")   # reliées par les onglets

T = {
    "en": {"docs": "Documentation", "cli": "Command line", "news": "Changelog", "community": "Community",
           "download": "Download", "menu": "Main menu", "other": "Français", "copy": "Copy", "copied": "Copied",
           "switch": "Lire cette page en français", "lang": "Language", "skip": "Skip to content", "project": "Project", "legal": "Legal", "contents": "All guides",
           "foot": "Free software under the Apache 2.0 license.", "faq": "FAQ", "tutorials": "Tutorials",
           "filter": "Search this page", "guide": "Read the user guide", "empty": "No results for this search."},
    "fr": {"docs": "Documentation", "cli": "Ligne de commande", "news": "Nouveautés", "community": "Communauté",
           "download": "Télécharger", "menu": "Menu principal", "other": "English", "copy": "Copier", "copied": "Copié",
           "switch": "Read this page in English", "lang": "Langue", "skip": "Aller au contenu", "project": "Projet", "legal": "Informations légales", "contents": "Tous les guides",
           "foot": "Logiciel libre sous licence Apache 2.0.", "faq": "FAQ", "tutorials": "Tutoriels",
           "filter": "Chercher dans cette page", "guide": "Lire le guide d'utilisation", "empty": "Aucun résultat pour cette recherche."},
}

md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])


def lire(chemin):
    return (ROOT / chemin).read_text(encoding="utf-8")


def ancre(texte, vues):
    """La même ancre que GitHub, pour que les liens des documents restent justes."""
    base = re.sub(r"[^\w\- ]", "", html.unescape(re.sub(r"<[^>]+>", "", texte)).strip().lower()).replace(" ", "-")
    n = vues.get(base, 0)
    vues[base] = n + 1
    return f"{base}-{n}" if n else base


def convertir(texte):
    vues = {}
    corps = md.render(texte)
    pris = set(re.findall(r'\bid="([^"]+)"', corps))

    def titre(m):
        ident = ancre(m[2], vues)
        if ident in pris:
            return m[0]
        pris.add(ident)
        return f'<h{m[1]} id="{ident}">{m[2]}</h{m[1]}>'

    corps = re.sub(r"<h([1-6])>(.*?)</h\1>", titre, corps, flags=re.S)
    corps = re.sub(r"<td><code>(--[\w-]+)</code>", r'<td><code class="option">\1</code>', corps)   # jamais coupé après les tirets
    corps = corps.replace("<img ", '<img loading="lazy" decoding="async" ')
    return re.sub(r"<table\b.*?</table>", lambda m: f'<div class="large" tabindex="0">{m[0]}</div>', corps, flags=re.S)


def sans_emoji(texte):
    """Retire les icônes emoji en début de titre pour garder les dégradés propres, sans toucher aux ancres."""
    return re.sub(r"^[\u2600-\u27BF\u2B00-\u2BFF\U0001F300-\U0001FAFF\uFE0F\u200D]+\s*", "", texte)


def sans_entete(chemin, texte):
    """Retire ce qui ne sert que sur GitHub : choix de la langue, bannière, menu et pied du README."""
    if chemin.endswith("README.md"):
        titre = "User guide" if chemin == "README.md" else "Guide d'utilisation"
        corps = texte.split("\n---", 1)[1]
        corps = re.sub(r"\n---\s*<div align=\"center\">\s*(?:Built by|Construit par).*?</div>\s*\Z", "", corps, flags=re.S)
        return f"# {titre}\n\n" + corps
    return re.sub(r'\A\s*<div align="right">.*?</div>', "", texte, flags=re.S)


def sources(lang):
    i = 0 if lang == "en" else 1
    return {v[i]: nom for nom, v in GUIDES.items()}


def copier(chemin):
    cible = SORTIE / chemin
    if not cible.exists():
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / chemin, cible)


def copier_vers(origine, nom):
    cible = SORTIE / nom
    if not cible.exists():
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / origine, cible)


def relier(corps, source, lang):
    """Transforme les liens du dépôt en liens du site. Ce qui n'a pas de page part vers GitHub."""
    racine = "" if lang == "fr" else "../"
    ici, ailleurs = sources(lang), sources("fr" if lang == "en" else "en")
    autre = "en/" if lang == "fr" else "../"

    def vers(url):
        if re.match(r"(https?:|mailto:|#)", url):
            return url
        chemin, diese, frag = url.partition("#")
        cible = posixpath.normpath(posixpath.join(posixpath.dirname(source), chemin))
        if cible in ici:
            neuf = ici[cible] + ".html"
        elif cible in ailleurs:
            neuf = autre + ailleurs[cible] + ".html"
        elif cible.startswith("site/pages/"):   # lien entre deux pages du site
            neuf = posixpath.basename(cible)[:-3] + ".html"
        elif cible in ("LICENSE", "docs/fr/LICENSE.md"):
            neuf = "license.html"
        elif cible == "SECURITY.md":
            neuf = "security.html"
        elif cible.startswith("assets/") and (ROOT / cible).is_file():
            copier(cible)
            neuf = racine + cible
        elif (ROOT / cible).exists():
            neuf = f"{DEPOT}/{'tree' if (ROOT / cible).is_dir() else 'blob'}/main/{cible}"
        else:
            raise SystemExit(f"Lien sans cible dans {source} : {url}")
        return neuf + diese + frag

    def un(m):
        return f'{m[1]}="{html.escape(vers(html.unescape(m[2])))}"'

    def srcset(m):
        morceaux = []
        for part in html.unescape(m[1]).split(","):
            bits = part.split()
            if bits:
                morceaux.append(" ".join([vers(bits[0])] + bits[1:]))
        return f'srcset="{html.escape(", ".join(morceaux), quote=True)}"'

    corps = re.sub(r'\bsrcset="([^"]*)"', srcset, corps)
    return re.sub(r'\b(href|src|poster)="([^"]*)"', un, corps)


ADRESSE = "https://wishai.devliam.com/"


def adresse(lang, nom):
    return ADRESSE + ("" if lang == "fr" else "en/") + ("" if nom == "index" else f"{nom}.html")


def page(lang, nom, titre, corps, classe="", base=None):
    t = T[lang]
    racine = base if base is not None else ("" if lang == "fr" else "../")
    ici = racine + ("" if lang == "fr" else "en/") if base is not None else ""
    autre = racine + ("en/" if lang == "fr" else "") + ("index" if nom == "404" else nom) + ".html"
    actuel = lambda n: ' aria-current="page"' if n == nom else ""
    lien_menu = lambda n, c: f'<a class="lien" href="{ici}{n}.html"{actuel(n)}>{t[c]}</a>'
    guides = "".join(f'<a href="{ici}{n}.html"{actuel(n)}><strong>{v[3 if lang == "fr" else 2]}</strong><span>{html.escape(v[5 if lang == "fr" else 4])}</span></a>'
                     for n, v in GUIDES.items() if n not in ("cli", "changelog"))
    guides += "".join(f'<a href="{ici}{n}.html"{actuel(n)}><strong>{PAGES[n][1 if lang == "fr" else 0]}</strong><span>{html.escape(texte)}</span></a>'
                      for n, texte in (("faq", "Les questions fréquentes, en réponses courtes." if lang == "fr" else "Frequent questions, in short answers."),
                                       ("tutorials", "Premiers pas, avec des exemples à copier." if lang == "fr" else "First steps, with examples to copy.")))
    menu = (f'<div class="sous">{lien_menu("docs", "docs")}<div class="panneau">{guides}</div></div>'
            + "".join(lien_menu(n, c) for n, c in (("cli", "cli"), ("changelog", "news"), ("community", "community"))))
    vers = "fr" if lang == "en" else "en"
    langue = (f'href="{autre}" lang="{vers}" hreflang="{vers}" aria-label="{t["switch"]}">'
              + "".join(f'<span{" class=ici" if c == lang else ""}>{c.upper()}</span>' for c in ("fr", "en")) + "</a>")
    fr = lang == "fr"
    titre_de = lambda n: GUIDES[n][3 if fr else 2]
    lien = lambda n, texte: f'<a href="{ici}{n}.html">{texte}</a>'
    pied_projet = "".join(lien(n, titre_de(n) if n in GUIDES else PAGES[n][1 if fr else 0]) for n in ("guide", "cli", "faq", "tutorials", "download", "changelog", "contributing"))
    pied_legal = "".join(lien(n, PAGES[n][1 if fr else 0]) for n in ("privacy", "license", "terms", "legal", "security"))
    nom_complet = "WishAI" if nom == "index" else f"{titre} · WishAI"
    description = "Train, fine-tune and chat with your own AI, on your PC." if lang == "en" else "Entraîne, affine et discute avec ta propre IA, sur ton PC."
    premier = re.search(r'<p(?: class="?accroche"?)?>(.*?)</p>', corps, flags=re.S)
    if nom != "index" and premier:
        texte = " ".join(html.unescape(re.sub(r"<[^>]+>", "", premier[1])).split())
        if len(texte) > 30:
            description = texte if len(texte) <= 160 else texte[:159].rsplit(" ", 1)[0] + "…"
    description = html.escape(description)
    if nom == "404":
        partage = '<meta name="robots" content="noindex">'
    else:
        url = {l: adresse(l, nom) for l in ("fr", "en")}
        partage = "\n".join([f'<link rel="canonical" href="{url[lang]}">']
                            + [f'<link rel="alternate" hreflang="{l}" href="{url[c]}">' for l, c in (("fr", "fr"), ("en", "en"), ("x-default", "en"))]
                            + [f'<meta property="og:{c}" content="{v}">' for c, v in (
                                ("type", "website"), ("title", html.escape(nom_complet)), ("description", description),
                                ("url", url[lang]), ("image", ADRESSE + "icon.png"))]
                            + ['<meta name="twitter:card" content="summary">'])
    classes = set(classe.split())
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="description" content="{description}">
{partage}
<meta name="color-scheme" content="dark">
<title>{html.escape(nom_complet)}</title>
<link rel="icon" href="{racine}icon.png">
<link rel="icon" href="{racine}favicon.ico" sizes="any">
<link rel="preload" href="{racine}Geist.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{racine}style.css">
<noscript><style>@media (max-width: 800px) {{ header nav {{ position: static; opacity: 1; visibility: visible; translate: 0; width: 100%; order: 9; }} .barre .ouvre {{ display: none; }} }}</style></noscript>
{f'<script src="{racine}start.js"></script>' if classes & {"accueil", "dossier"} else ""}
<script src="{racine}site.js" defer></script>
{f'<script src="{racine}vapor.js" defer></script><script src="{racine}folder.js" defer></script>' if "dossier" in classes else ""}
</head>
<body class="{classe}" data-copy="{t['copy']}" data-copied="{t['copied']}">
<!--email_off--><!-- Cloudflare ne doit pas masquer les adresses des commandes (user@machine) -->
<a class="skip" href="#content">{t['skip']}</a>
<header>
  <div class="barre">
    <a class="logo" href="{ici}index.html"><img src="{racine}icon.png" alt="" width="28" height="28">WishAI</a>
    <nav id="menu" aria-label="{t['menu']}">{menu}<div class="langue-menu"><span>{t['lang']}</span><a class="langue vers-{vers}" {langue}</div></nav>
    <a class="langue vers-{vers}" {langue}
    <a class="btn plein" href="{ici}download.html">{t['download']}</a>
    <button class="ouvre" type="button" aria-label="{t['menu']}" aria-controls="menu" aria-expanded="false"><i></i></button>
  </div>
</header>
<main id="content">
{corps}
</main>
<footer>
  <a class="logo" href="{ici}index.html"><img src="{racine}icon.png" alt="" width="28" height="28">WishAI</a>
  <p class="devise">{'Crée, affine et discute avec ta propre IA. Gratuit, pour Windows (Linux et macOS en bêta). Tout tourne sur ton PC.' if fr else 'Create, fine-tune and chat with your own AI. Free, for Windows (Linux and macOS in beta). Everything runs on your PC.'}</p>
  <div class="colonnes">
    <div><strong>WishAI</strong>{pied_projet}</div>
    <div><strong>{t['legal']}</strong>{pied_legal}</div>
    <div><strong>{'Créé par' if fr else 'Made by'}</strong><a href="https://devliam.com">LiamDB</a><a href="{DEPOT}">GitHub</a>{lien("community", t['community'])}</div>
  </div>
  <p class="marques">{"Microsoft et Windows sont des marques du groupe Microsoft. NVIDIA, Hugging Face, PyTorch et les autres noms cités appartiennent à leurs propriétaires ; WishAI n'est affilié à aucun d'eux." if fr else "Microsoft and Windows are trademarks of the Microsoft group of companies. NVIDIA, Hugging Face, PyTorch and the other names mentioned belong to their owners; WishAI is not affiliated with them."}</p>
  <p class="geant" aria-hidden="true">WishAI</p>
  <div class="bas"><span>© <span class="annee">{date.today().year}</span> LiamDB – WishAI</span><span>{'100 % local · Gratuit' if fr else '100% local · Free'}</span></div>
</footer>
<!--/email_off-->
</body>
</html>
"""


def ouverture(titre, texte, date="", dessous=""):
    """Le haut d'une page : grand titre, phrase d'introduction. Le trait de lumière part d'ici (site/folder.js)."""
    return (f'<canvas class="lumiere" aria-hidden="true"></canvas><section class="ouverture"><h1>{titre}</h1>'
            f'<p class="accroche">{texte}</p>{f"<p class=date>{date}</p>" if date else ""}{dessous}</section>')


def sections(corps, classe=""):
    """Une section par titre de niveau 2 : le titre d'un côté, le texte de l'autre."""
    corps = re.sub(r'<p><a id="([^"]+)"></a></p>\s*<h2 ', r'<h2 data-sec-id="\1" ', corps)
    sortie = ""
    for morceau in re.split(r"(?=<h2 )", corps):
        m = re.match(r'<h2 (?:data-sec-id="([^"]+)" )?(.*?</h2>)(.*)', morceau, flags=re.S)
        if m:
            id_sec = f' id="{m[1]}"' if m[1] else ""
            corps_partie = re.sub(r"\A\s*<hr />\s*|\s*<hr />\s*\Z", "", m[3])
            sortie += f'<section{id_sec} class="partie {classe}"><h2 {m[2]}<div class="doc">{corps_partie}</div></section>'
        else:
            sortie += morceau
    return sortie


def nettoyer_guide(nom, corps):
    """Adapte le HTML issu du Markdown (README, docs/) au design WishAI sans modifier les fichiers source."""
    corps = re.sub(r"(<h[23][^>]*>)(.*?)(</h[23]>)", lambda m: f"{m[1]}{sans_emoji(m[2])}{m[3]}", corps, flags=re.S)
    corps = re.sub(r"(<summary><b>)(.*?)(</b></summary>)", lambda m: f"{m[1]}{sans_emoji(m[2])}{m[3]}", corps, flags=re.S)
    corps = re.sub(r"</summary>\s*<br\s*/?>", "</summary>", corps)
    if nom == "comparison":
        corps = re.sub(r"(<th[^>]*>)[\U0001F300-\U0001FAFF]+\s*(WishAI</th>)", r"\1\2", corps)
    if nom == "settings":
        corps = re.sub(r"(<h2[^>]*>)(.*?)(</h2>)", lambda m: f"{m[1]}{m[2].replace('_', '_<wbr>')}{m[3]}", corps, flags=re.S)
    if nom == "guide":
        # Tableau 6 colonnes d'aperçu du README -> grille de tuiles WishAI
        def atouts(m):
            cellules = re.findall(r"<td[^>]*><b>(.*?)</b><br\s*/?>\s*<sub>(.*?)</sub></td>", m[1], flags=re.S)
            if not cellules:
                return m[0]
            tuiles = "".join(
                f'<div class="tuile point"><strong>{sans_emoji(a)}</strong><span>{b}</span></div>'
                for a, b in cellules
            )
            return f'<div class="points atouts">{tuiles}</div>'
        corps = re.sub(
            r'<div align="center">\s*<div class="large" tabindex="0"><table>\s*<tr>(.*?)</tr>\s*</table></div>\s*</div>',
            atouts, corps, count=1, flags=re.S,
        )
        # Tableaux 2 colonnes de mise en page (texte + capture ou 2 captures) -> grille responsive
        corps = re.sub(
            r'<div class="large" tabindex="0"><table>\s*<tr>\s*<td\b[^>]*width="(?:46|50|54)%"[^>]*>(.*?)</td>\s*<td\b[^>]*width="(?:46|50|54)%"[^>]*>(.*?)</td>\s*</tr>\s*</table></div>',
            r'<div class="cadre-duo"><div>\1</div><div>\2</div></div>',
            corps, flags=re.S,
        )
    if nom == "changelog":
        corps = re.sub(
            r'(<h2 id="[^"]+">)\[([^\]]+)\]\s*-\s*([^<]+)(</h2>)',
            r'\1\2<span class="v-date">\3</span>\4',
            corps,
        )
    return corps


def page_guide(nom, lang, titre, resume, corps):
    """Met en page un guide du dépôt dans le design dossier WishAI : ouverture vapeur, trait lumineux et sections."""
    fr = lang == "fr"
    t = T[lang]
    corps = nettoyer_guide(nom, corps)
    # Retire le H1 Markdown (remplacé par l'ouverture), en gardant son ancre si besoin
    h1 = re.search(r'<h1(?: id="([^"]+)")?[^>]*>.*?</h1>', corps, flags=re.S)
    corps = re.sub(r"<h1[^>]*>.*?</h1>\s*", "", corps, count=1, flags=re.S)
    ancre_h1 = f' id="{h1[1]}"' if h1 and h1[1] else ""

    date_txt = ""
    dessous = f'<div class="retour-ligne"><a class="retour-pilule" href="docs.html">← {t["contents"]}</a></div>'
    if nom == "guide":
        dessous = (f'<div class="actions"><a class="btn plein" href="download.html">{t["download"]}</a>'
                   f'<a class="btn" href="docs.html">← {t["contents"]}</a></div>')
    elif nom == "changelog":
        m_v = re.search(r'<h2 id="([^"]+)">([^<]+)<span class="v-date">([^<]+)</span></h2>', corps)
        if m_v:
            date_txt = (f"Dernière version : {m_v[2]} · {m_v[3]}" if fr else f"Latest release: {m_v[2]} · {m_v[3]}")
            dessous = (f'<div class="actions"><a class="btn plein" href="download.html">{t["download"]} {m_v[2]}</a>'
                       f'<a class="btn" href="docs.html">← {t["contents"]}</a></div>')

    # Barre de recherche et sommaire pour Bibliothèque de textes et Nouveautés
    outils = ""
    if nom in ("datasets", "changelog"):
        titres = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', corps, flags=re.S)

        def etiquette(h2_html):
            if nom == "changelog":
                return re.sub(r"<span class=\"v-date\">.*?</span>", "", h2_html, flags=re.S).strip()
            return sans_emoji(re.sub("<[^>]+>", "", h2_html)).strip()

        liens = "".join(f'<a href="#{ident}">{html.escape(etiquette(txt))}</a>' for ident, txt in titres)
        outils = (f'<div class="outils"><label class="skip" for="filtre">{t["filter"]}</label>'
                  f'<input class="filtre" id="filtre" data-filtre data-vide="{html.escape(t["empty"])}" type="search" placeholder="{t["filter"]}">'
                  f'<nav class="sommaire" aria-label="{t["contents"]}">{liens}</nav></div>')

    # Cartes de repères pour la bibliothèque de textes (chiffres 1.6.3)
    points_html = ""
    if nom == "datasets":
        cartes = (
            (("6 300", "Sources dans le catalogue complet de WishAI."),
             ("109", "Sources sélectionnées et classées par domaine."),
             ("80", "Avec licence connue, dont 79 en téléchargement direct."),
             ("16", "Catégories, identiques à la bibliothèque de l'application."))
            if fr else
            (("6,300", "Sources in WishAI's full catalog."),
             ("109", "Selected sources sorted by field."),
             ("80", "With a known license, 79 ready for direct download."),
             ("16", "Categories, matching the in-app text library."))
        )
        points_html = '<div class="points">' + "".join(f'<div class="tuile point"><strong>{a}</strong><span>{b}</span></div>' for a, b in cartes) + "</div>"

    # Découpe entre l'introduction (avant le premier H2) et les sections
    corps = re.sub(r'<p><a id="([^"]+)"></a></p>\s*<h2 ', r'<h2 data-sec-id="\1" ', corps)
    morceaux = re.split(r"(?=<h2 )", corps, maxsplit=1)
    intro_html = re.sub(r"\s*<hr />\s*\Z", "", morceaux[0]).strip()
    suite_html = morceaux[1] if len(morceaux) > 1 else ""

    if nom == "comparison":
        m_intro = re.match(r"<p>(.*?)</p>(.*)", intro_html, flags=re.S)
        if m_intro:
            date_txt = m_intro[1]
            intro_html = m_intro[2].strip()
        bloc_corps = f'<section class="partie reference"><div class="doc">{intro_html}</div></section>'
    else:
        if nom == "architecture":
            intro_html = re.sub(r'<div align="center">\s*(<img [^>]+>)\s*</div>', r'<figure class="carte-vue schema-arch">\1</figure>', intro_html, flags=re.S)
        intro_bloc = f'<div class="intro-dossier doc">{intro_html}</div>' if intro_html else ""
        classe_sec = "reference" if nom == "datasets" else ""
        sections_html = sections(suite_html, classe_sec) if suite_html else ""
        if nom == "changelog":
            sections_html = sections_html.replace('<section class="partie ">', '<section class="partie derniere">', 1)
        bloc_corps = points_html + outils + intro_bloc + sections_html

    pied_guide = (f'<div class="guide-suite"><a class="retour-pilule" href="docs.html">← {t["contents"]}</a>'
                  + ("" if nom == "guide" else f'<a class="plus" href="guide.html">{t["guide"]} <span aria-hidden="true">→</span></a>')
                  + "</div>")
    tete_page = ouverture(titre, resume, date_txt, dessous)
    if ancre_h1:
        tete_page = tete_page.replace('<section class="ouverture">', f'<section class="ouverture"{ancre_h1}>', 1)
    return tete_page + f'<div class="suivi"><svg class="trait-page" aria-hidden="true"></svg>{bloc_corps}{pied_guide}</div>'


def page_info(nom, lang, corps):
    """Met en page un document du site : titre, phrase, date, points clés (la première liste), puis les sections."""
    i = 1 if lang == "fr" else 0
    tete, suite = re.split(r"(?=<h2 )", corps, maxsplit=1)
    paragraphes = re.findall(r"<p>(.*?)</p>", tete, flags=re.S)
    points = "".join(f'<div class="tuile point"><strong>{a}</strong><span>{b}</span></div>'
                     for a, b in re.findall(r"<li><strong>(.*?)</strong>\s*(.*?)</li>", tete, flags=re.S))
    onglets = "".join(f'<a href="{n}.html"{" aria-current=page" if n == nom else ""}>{PAGES[n][i]}</a>' for n in LEGALES)
    if nom in LEGALES:
        onglets = f'<nav class="onglets" aria-label="{T[lang]["legal"]}">{onglets}</nav>'
    elif nom == "download":
        onglets = (f'<div class="actions"><a class="btn plein" href="{TELECHARGER}">'
                   f'{"Télécharger WishAI-Setup" if lang == "fr" else "Download WishAI-Setup"}</a>'
                   f'<a class="btn" href="guide.html">{"Lire le guide" if lang == "fr" else "Read the guide"}</a></div>')
    else:
        onglets = ""
    return (ouverture(re.search(r"<h1[^>]*>(.*?)</h1>", tete, flags=re.S)[1], paragraphes[0], "".join(paragraphes[1:]), onglets)
            + f'<div class="suivi"><svg class="trait-page" aria-hidden="true"></svg><div class="points">{points}</div>{sections(suite)}</div>')


def index_docs(lang):
    i = 0 if lang == "en" else 1
    fr = lang == "fr"
    intro = ("Tous les guides pour installer WishAI, créer une IA, la suivre et discuter avec elle."
             if fr else "Every guide to install WishAI, create an AI, follow it and chat with it.")
    resumes_pages = {
        "faq": ("Frequent questions, in short answers.", "Les questions fréquentes, en réponses courtes."),
        "tutorials": ("First steps, with examples to copy.", "Premiers pas, avec des exemples à copier."),
        "download": ("The installer, the Windows warning and SHA-256.", "L'installateur, l'avertissement Windows et le SHA-256."),
    }

    def carte(n):
        if n in GUIDES:
            v = GUIDES[n]
            titre, desc = v[2 + i], v[4 + i]
        else:
            titre, desc = PAGES[n][i], resumes_pages[n][i]
        return f'<a class="carte" href="{n}.html"><strong>{titre}</strong><span>{html.escape(desc)}</span></a>'

    groupes = (
        ("demarrer", "Démarrer" if fr else "Get started", ("guide", "download", "tutorials", "faq")),
        ("modeles", "Modèles et données" if fr else "Models and data", ("settings", "sft", "datasets", "export")),
        ("technique", "Technique et projet" if fr else "Technical and project", ("cli", "architecture", "comparison", "changelog", "contributing")),
    )
    blocs = "".join(
        f'<section class="partie"><h2 id="{ident}">{nom_g}</h2>'
        f'<div class="doc"><div class="grille guides">{"".join(carte(n) for n in noms)}</div></div></section>'
        for ident, nom_g, noms in groupes
    )
    boutons = (f'<div class="actions"><a class="btn plein" href="guide.html">{T[lang]["guide"]}</a>'
               f'<a class="btn" href="tutorials.html">{T[lang]["tutorials"]}</a></div>')
    return ouverture(T[lang]["docs"], intro, dessous=boutons) + f'<div class="suivi"><svg class="trait-page" aria-hidden="true"></svg>{blocs}</div>'


def construire():
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    (SORTIE / "en").mkdir(parents=True)
    for f in ("style.css", "start.js", "site.js", "words.js", "vapor.js", "home.js", "folder.js"):
        shutil.copyfile(SITE / f, SORTIE / f)
    for origine, nom in (("ui/common/fonts/Geist-Variable.woff2", "Geist.woff2"),
                         ("ui/common/fonts/LICENSE.txt", "Geist-LICENSE.txt"),
                         ("app/icons/icon.png", "icon.png"),
                         ("site/favicon.ico", "favicon.ico")):
        shutil.copyfile(ROOT / origine, SORTIE / nom)
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")
    (SORTIE / "CNAME").write_text("wishai.devliam.com\n", encoding="utf-8")   # l'adresse du site, pour GitHub Pages

    licence = '<details class="licence"><summary>{}</summary>' + f'<pre class="texte" lang="en">{html.escape(lire("LICENSE"))}</pre></details>'
    for lang in ("fr", "en"):
        dossier = SORTIE if lang == "fr" else SORTIE / "en"
        i = 0 if lang == "en" else 1

        def ecrire(nom, titre, corps, classe=""):
            (dossier / f"{nom}.html").write_text(page(lang, nom, titre, corps, classe), encoding="utf-8")

        ecrire("index", "WishAI", accueil(lang, "download.html", copier, copier_vers), "accueil")
        ecrire("docs", T[lang]["docs"], index_docs(lang), "dossier")
        for nom, v in GUIDES.items():
            source = v[i]
            corps = relier(convertir(sans_entete(source, lire(source))), source, lang)
            if nom == "cli":   # le guide du site, puis la référence du dépôt
                reference = re.split(r"<hr />", corps, maxsplit=1)[1]
                ecrire(nom, v[2 + i], guide_cli(lang, "download.html", ouverture, sections, reference), "dossier")
                continue
            classe = "dossier comparaison" if nom == "comparison" else f"dossier page-{nom}"
            ecrire(nom, v[2 + i], page_guide(nom, lang, v[2 + i], v[4 + i], corps), classe)
        for nom, titres in PAGES.items():
            source = f"site/pages/{lang}/{nom}.md"
            corps = relier(convertir(lire(source)), source, lang)
            if nom == "license":
                corps += licence.format("Read the full license" if lang == "en" else "Lire la licence en entier (en anglais)")
            ecrire(nom, titres[i], page_info(nom, lang, corps), "dossier")

    cartes_404 = "".join(
        f'<a class="tuile point" href="{BASE}{lien}"{lang_attr}><strong>{titre}</strong><span>{desc}</span></a>'
        for lien, titre, desc, lang_attr in (
            ("index.html", "Accueil", "Découvrir WishAI et tout ce qu'il fait sur ton PC.", ""),
            ("docs.html", "Documentation", "Guides, paramètres, affinage, export et FAQ.", ""),
            ("download.html", "Télécharger", "L'installateur Windows et sa vérification SHA-256.", ""),
            ("en/index.html", "English home", "Discover WishAI, documentation and download in English.", ' lang="en"'),
        )
    )
    perdu = (ouverture("404", 'Page introuvable · <span lang="en">Page not found.</span>',
                       dessous=f'<div class="actions"><a class="btn plein" href="{BASE}index.html">Accueil</a>'
                               f'<a class="btn" href="{BASE}en/index.html" lang="en">Home</a></div>')
             + f'<div class="suivi"><svg class="trait-page" aria-hidden="true"></svg><div class="points">{cartes_404}</div></div>')
    (SORTIE / "404.html").write_text(page("fr", "404", "404", perdu, "dossier page-404", base=BASE), encoding="utf-8")
    urls = [adresse(lang, f.stem) for lang, d in (("fr", SORTIE), ("en", SORTIE / "en"))
            for f in sorted(d.glob("*.html")) if f.stem != "404"]
    (SORTIE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    (SORTIE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {ADRESSE}sitemap.xml\n", encoding="utf-8")
    dater()


def dater():
    """Ajoute l'empreinte de chaque fichier à son adresse : après un changement, le navigateur ne peut plus garder l'ancien."""
    empreintes = {}
    for p in SORTIE.rglob("*.html"):
        def tampon(nom):
            f = SORTIE / nom[len(BASE):] if nom.startswith(BASE) else (p.parent / nom).resolve()
            if f not in empreintes:
                empreintes[f] = hashlib.sha256(f.read_bytes()).hexdigest()[:10]
            return f"{nom}?v={empreintes[f]}"

        def srcset(m):
            morceaux = []
            for part in m[1].split(","):
                bits = part.split()
                if bits:
                    morceaux.append(" ".join([tampon(bits[0])] + bits[1:]))
            return f'srcset="{", ".join(morceaux)}"'

        contenu = p.read_text(encoding="utf-8")
        contenu = re.sub(r'\bsrcset="([^"]+)"', srcset, contenu)
        p.write_text(re.sub(r'\b(href|src|poster)="((?!https?:)[^"?#]+\.(?:css|js|webp|png|jpg|ico|mp4))"',
                            lambda m: f'{m[1]}="{tampon(m[2])}"', contenu), encoding="utf-8")


def verifier():
    """Chaque lien, ancre et fichier local doit exister ; aucune ressource ne doit venir d'ailleurs."""
    pages = {p: p.read_text(encoding="utf-8") for p in SORTIE.rglob("*.html")}
    ids = {p: set(re.findall(r'\bid="([^"]+)"', c)) for p, c in pages.items()}
    erreurs, total = [], 0
    for p, contenu in pages.items():
        for srcset in re.findall(r'\bsrcset="([^"]*)"', contenu):
            for part in srcset.split(","):
                bits = part.split()
                if bits:
                    chemin = bits[0].partition("?")[0]
                    cible = (p.parent / chemin).resolve() if not chemin.startswith(BASE) else SORTIE / chemin[len(BASE):]
                    if not cible.is_file():
                        erreurs.append(f"{p.relative_to(SORTIE)} : fichier absent {bits[0]}")
        for balise, attribut, url in re.findall(r'<(\w+)\b[^>]*?\b(href|src|poster)="([^"]*)"', contenu):
            url = html.unescape(url)
            if re.match(r"(https?:|mailto:)", url):
                if attribut != "href" or balise == "link" and not url.startswith(ADRESSE):
                    erreurs.append(f"{p.name} : ressource externe {url}")
                continue
            total += 1
            chemin, _, frag = url.partition("#")
            chemin = chemin.partition("?")[0]
            if chemin.startswith(BASE):
                cible = SORTIE / chemin[len(BASE):]
            else:
                cible = (p.parent / chemin).resolve() if chemin else p
            if not cible.is_file():
                erreurs.append(f"{p.relative_to(SORTIE)} : fichier absent {url}")
            elif frag and frag not in ids.get(cible, set()):
                erreurs.append(f"{p.relative_to(SORTIE)} : ancre absente {url}")
    print(f"{len(pages)} pages, {total} liens locaux, {len(erreurs)} erreur(s)")
    for e in erreurs:
        print("  " + e)
    return not erreurs


if __name__ == "__main__":
    construire()
    if "--verifier" in sys.argv and not verifier():
        sys.exit(1)
    print(f"Site construit dans {SORTIE}")
