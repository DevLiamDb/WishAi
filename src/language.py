"""Langue de l'application (français ou anglais).

Le code est écrit en français. src/languages/en.json donne la traduction de chaque texte :
les pages le reçoivent par /language.js, l'application Rust l'embarque, et les messages du
serveur sont traduits ici au moment d'être envoyés. Seuls les serveurs appellent activer() ;
la commande `wishai` a sa propre traduction (console.py) et les journaux restent en français.
"""

import ctypes
import json
import locale
import os
import re

SRC = os.path.dirname(os.path.abspath(__file__))
CHOIX = os.path.join(os.path.dirname(SRC), "system", "langue.json")
LANGUES = ("fr", "en")

_actif = False
_modeles = None


def activer():
    global _actif
    _actif = True


def _systeme():
    if os.name == "nt":
        francais = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C
    else:
        brut = next((os.environ.get(v) for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "")
        loc = brut or (locale.getlocale()[0] or "")
        francais = loc.lower().startswith("fr")
    return "fr" if francais else "en"


def courante():
    """La langue choisie dans l'application, sinon celle du système."""
    return preferee() if _actif else "fr"


def preferee():
    """La langue voulue par l'utilisateur, que la traduction soit activée ou non."""
    try:
        with open(CHOIX, encoding="utf-8") as f:
            choix = json.load(f)["langue"]
        if choix in LANGUES:
            return choix
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return _systeme()


def choisir(d):
    choix = (d or {}).get("langue")
    if choix not in LANGUES:
        raise ValueError("Langue inconnue.")
    os.makedirs(os.path.dirname(CHOIX), exist_ok=True)
    with open(CHOIX, "w", encoding="utf-8") as f:
        json.dump({"langue": choix}, f)
    return {"langue": choix}


def _textes():
    with open(os.path.join(SRC, "languages", "en.json"), encoding="utf-8") as f:
        return json.load(f)


def _preparer():
    """(textes exacts, [(motif, traduction)]) : « Ce nom « {0} » existe » reconnaît tous les noms."""
    global _modeles
    if _modeles is None:
        textes = _textes()
        a_trous = sorted((c for c in textes if "{0}" in c), key=lambda c: -len(re.sub(r"\{\d\}", "", c)))
        _modeles = textes, [(re.compile(re.sub(r"\\\{(\d)\\\}", r"(?P<v\1>.+?)", re.escape(c)), re.DOTALL), textes[c])
                            for c in a_trous if len(re.sub(r"\{\d\}|\W", "", c)) >= 8]
    return _modeles


def traduire(message):
    """Le message dans la langue de l'application ; inchangé s'il n'est pas connu."""
    if not message or courante() == "fr":
        return message
    textes, motifs = _preparer()
    if message in textes:
        return textes[message]
    icone = re.match(r"[^\w\s«(]+\s+", message)              # « 🟢 Ça passe… », « ❌ Échec… »
    if icone:
        return icone.group() + traduire(message[icone.end():])
    if message.startswith("Erreur : "):                      # trop court pour servir de motif
        return "Error: " + traduire(message[9:])
    for motif, traduction in motifs:
        m = motif.fullmatch(message)
        if m:
            valeurs = {k[1:]: re.sub(r"^(\d+),(\d+)$", r"\1.\2", v) for k, v in m.groupdict().items()}
            return re.sub(r"\{(\d)\}", lambda t: valeurs.get(t.group(1), t.group()), traduction)
    return message


def script():
    """Contenu de /language.js, chargé par toutes les pages avant leurs propres scripts."""
    if courante() == "fr":
        return 'window.WISH_LANGUE = "fr";\n'
    return ('window.WISH_LANGUE = "en";\nwindow.WISH_TEXTES = '
            + json.dumps(_textes(), ensure_ascii=False).replace("</", "<\\/") + ";\n")


def envoyer_script(handler):
    corps = script().encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/javascript; charset=utf-8")
    handler.send_header("Content-Length", str(len(corps)))
    handler.end_headers()
    handler.wfile.write(corps)
