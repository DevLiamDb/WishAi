"""La commande `wishai` en anglais : ce qui s'affiche est traduit ligne par ligne.

Le code reste écrit en français. src/languages/console.en.json (la ligne de commande et les
entraînements qu'elle lance) complète en.json (l'application). En français, rien ne passe par ici.
"""

import codecs
import json
import os
import re
import sys
import threading

import language

lang = "fr"               # posée par la commande au démarrage
_tables = None
_UNITES = re.compile(r"(\d) ([KMG])o(\)?)$")     # « … 1.0 Mo » en fin de ligne → « MB »
_DEBUT = re.compile(r"^[\W\d_]*")         # « ✅ », « [2] », « ── » devant une phrase


def choose():
    """WISHAI_LANG=fr|en, sinon la langue de l'application, sinon celle du système."""
    voulue = os.environ.get("WISHAI_LANG", "").lower()
    return voulue if voulue in language.LANGUES else language.preferee()


def brancher():
    """Traduit la sortie de go.py, wish quick et les autres raccourcis, comme wishai."""
    global lang
    lang = choose()
    os.environ["WISHAI_LANG"] = lang
    if lang == "en" and sys.stdout is not None and sys.stderr is not None:
        sys.stdout = Stream(sys.stdout)
        sys.stderr = Stream(sys.stderr)
    return lang


def demander(invite):
    """Affiche l'invite dans la langue voulue, puis lit la réponse."""
    texte = translate(invite) if lang == "en" else invite
    sortie = getattr(sys.stdout, "sortie", sys.stdout)
    if sortie is not None:
        sortie.write(texte)
        sortie.flush()
        return input()
    return input(texte)


def _charger():
    global _tables
    if _tables is None:
        textes = {}
        for nom in ("en.json", "console.en.json"):
            with open(os.path.join(language.SRC, "languages", nom), encoding="utf-8") as f:
                textes.update(json.load(f))
        a_trous = []
        for cle, texte in textes.items():
            fixe = re.sub(r"\{\d\}", "", cle)
            if "{0}" in cle and len(re.findall(r"[^\W\d_]", fixe)) >= 3:
                motif = re.sub(r"\\\{(\d)\\\}", r"(?P<v\1>.*?)", re.escape(cle))
                a_trous.append((len(fixe), re.compile(motif), texte))
        a_trous.sort(key=lambda x: -x[0])          # la phrase la plus précise d'abord
        _tables = textes, [(motif, texte) for _, motif, texte in a_trous]
    return _tables


def _valeur(valeur):
    """Une valeur replacée dans une phrase. Un mot seul est souvent un nom choisi par
    l'utilisateur (« aucun », « jaune ») : seules les phrases de WishAI sont traduites."""
    if re.fullmatch(r"\d+,\d+", valeur):
        return valeur.replace(",", ".")
    return _charger()[0].get(valeur, valeur) if " " in valeur else valeur


def _phrase(phrase):
    """La traduction d'une phrase entière, ou None."""
    textes, motifs = _charger()
    if phrase in textes:
        return textes[phrase]
    for motif, texte in motifs:
        m = motif.fullmatch(phrase)
        if m:
            valeurs = {c[1:]: _valeur(v) for c, v in m.groupdict().items()}
            return re.sub(r"\{(\d)\}", lambda t: valeurs.get(t.group(1), t.group()), texte)
    return None


def translate(line):
    """Une ligne dans la langue voulue ; inchangée si elle n'est pas connue."""
    if lang != "en" or not line.strip():
        return line
    corps = line.rstrip()
    cadre = ""
    if corps.endswith("║"):                       # la phrase d'un cadre : on garde sa largeur
        corps, cadre = corps[:-1].rstrip(), "║"
    fin = line[len(line.rstrip()):]
    blancs = len(corps) - len(corps.lstrip())
    for debut in dict.fromkeys((blancs, _DEBUT.match(corps).end())):
        traduit = _phrase(corps[debut:])
        if traduit is not None:
            res = corps[:debut].replace("« ", "“") + traduit
            if res[debut:].startswith("« ") and "”" in res:
                res = res.replace("« ", "“", 1)
            if cadre:
                res = res.ljust(len(line.rstrip()) - 1) + cadre
            return res + fin
    return _UNITES.sub(r"\1 \2B\3", line)


class Stream:
    """Un flux de texte qui traduit chaque ligne terminée (ou réécrite par « \\r »)."""

    def __init__(self, sortie):
        self.sortie, self.reste, self._retour = sortie, "", False
        self._verrou = threading.Lock()

    def write(self, texte):
        with self._verrou:
            morceaux = re.split(r"([\r\n])", self.reste + texte)
            self.reste = morceaux.pop()
            for ligne, saut in zip(morceaux[::2], morceaux[1::2]):
                self.sortie.write(translate(ligne) + saut)
                self._retour = saut == "\r"
            if morceaux:
                self.sortie.flush()
        return len(texte)

    def flush(self):
        with self._verrou:
            if self.reste:                         # barre de progression (\r) ou invite input()
                self.sortie.write(translate(self.reste))
                self.reste = ""
        self.sortie.flush()

    def close(self):
        """Écrit la ligne non terminée ; le flux d'origine reste ouvert."""
        if self.reste:
            self.sortie.write(translate(self.reste))
            self.reste = ""
        self.sortie.flush()

    def __getattr__(self, nom):
        return getattr(self.sortie, nom)


def relay(pipe, sortie):
    """Recopie la sortie d'un processus, traduite, au fil de l'eau."""
    decodeur = codecs.getincrementaldecoder("utf-8")("replace")
    ouvert = True
    while bloc := pipe.read1(4096):
        if not ouvert:
            continue                  # plus personne ne lit : on vide quand même, sinon le script bloque
        try:
            sortie.write(decodeur.decode(bloc))
            sortie.flush()
        except (OSError, ValueError):
            ouvert = False
    pipe.close()
