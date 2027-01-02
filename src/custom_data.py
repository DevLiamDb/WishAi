"""Ce qui est à l'utilisateur : ses textes d'entraînement et ses réglages généraux.

Ses textes vont dans data/mes_textes/, et data/mes_donnees.json en tient la liste.
N'importe pas torch.
"""

import json
import os
import time

import protection
from core.web_security import nom_modele_valide

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MELANGES = "_melanges"      # textes + mes textes, préparés pour un entraînement : pas une source


def _mes(racine):
    return os.path.join(racine, "data", "mes_textes")


def _index(racine):
    return os.path.join(racine, "data", "mes_donnees.json")


def mes_textes(racine=ROOT):
    """La liste de data/mes_donnees.json, remise d'accord avec les fichiers présents."""
    try:
        with open(_index(racine), encoding="utf-8") as f:
            connus = {t["fichier"]: t for t in json.load(f)["textes"]}
    except (OSError, ValueError, KeyError, TypeError):
        connus = {}
    dossier, textes = _mes(racine), []
    for nom in sorted(os.listdir(dossier)) if os.path.isdir(dossier) else []:
        if not nom.lower().endswith(".txt"):
            continue
        chemin, fichier = os.path.join(dossier, nom), f"data/mes_textes/{nom}"
        t = connus.get(fichier) or {"genre": "fichier", "ajoute": time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(chemin)))}
        textes.append({"nom": nom[:-4], "fichier": fichier, "genre": t.get("genre", "fichier"),
                       "mo": round(os.path.getsize(chemin) / 1e6, 3), "ajoute": t.get("ajoute", "")})
    return textes


def _ecrire_index(racine, textes):
    os.makedirs(os.path.dirname(_index(racine)), exist_ok=True)
    with open(_index(racine), "w", encoding="utf-8") as f:
        json.dump({"textes": textes}, f, ensure_ascii=False, indent=2)


def ajouter(d, racine=ROOT):
    """Reçoit un texte, en un ou plusieurs morceaux : {nom, contenu, genre, debut, fin}."""
    nom = str(d.get("nom") or "").strip()
    contenu = d.get("contenu")
    if not nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if not isinstance(contenu, str) or "\x00" in contenu:
        raise ValueError("Ce n'est pas un fichier de texte.")
    debut, fin = d.get("debut", True), d.get("fin", True)
    os.makedirs(_mes(racine), exist_ok=True)
    final = os.path.join(_mes(racine), nom + ".txt")
    partiel = final + ".part"
    if debut and os.path.exists(final):
        raise ValueError(f"Un texte « {nom} » existe déjà. Choisis un autre nom.")
    if not debut and not os.path.exists(partiel):
        raise ValueError("L'envoi a été interrompu. Recommence.")
    with open(partiel, "w" if debut else "a", encoding="utf-8", newline="") as f:
        f.write(contenu)
    if not fin:
        return {"ok": True}
    with open(partiel, encoding="utf-8") as f:
        vide = not f.read(4096).strip()
    if vide:
        os.remove(partiel)
        raise ValueError("Le texte est vide.")
    os.replace(partiel, final)
    textes = mes_textes(racine)
    for t in textes:
        if t["nom"] == nom and d.get("genre") == "écrit":
            t["genre"] = "écrit"
    _ecrire_index(racine, textes)
    return {"ok": True}


def melanger(base, nom, racine=ROOT):
    """Met les textes de `base` et tous les miens dans un seul fichier, et donne son chemin."""
    miens = [t["fichier"] for t in mes_textes(racine)]
    if not miens:
        raise ValueError("Tu n'as pas encore ajouté de textes.")
    dossier = os.path.join(racine, "data", MELANGES)
    os.makedirs(dossier, exist_ok=True)
    sortie = os.path.join(dossier, nom + ".txt")
    with open(sortie, "wb") as tout:
        # les miens d'abord : le tokenizer ne lit que le début d'un gros corpus
        for fichier in miens + [base] * bool(base and base not in miens):
            with open(os.path.join(racine, *fichier.split("/")), "rb") as f:
                while bloc := f.read(1 << 20):
                    tout.write(bloc)
            tout.write(b"\n\n")
    return sortie


def nettoyer(nom, racine=ROOT):
    """Retire le mélange d'un entraînement fini ou d'une IA supprimée, et son cache."""
    dossier = os.path.join(racine, "data", MELANGES)
    for fichier in (nom + ".txt", f"bpe_cache_{nom}.txt.pt"):
        try:
            os.remove(os.path.join(dossier, fichier))
        except OSError:
            pass


def purger(racine=ROOT):
    """Au démarrage : les envois de textes restés à moitié."""
    dossier = _mes(racine)
    for nom in os.listdir(dossier) if os.path.isdir(dossier) else []:
        if nom.endswith(".part"):
            os.remove(os.path.join(dossier, nom))


# ── Réglages généraux ────────────────────────────────────────────
def _jeton(racine):
    return os.path.join(racine, "system", "hf_token.txt")


_VARIABLES_HF = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HUGGINGFACE_HUB_TOKEN")


def jeton_hf(racine=ROOT):
    """(jeton, d'où il vient) ou (None, None). Cherche, dans l'ordre : les variables d'environnement, le jeton
    enregistré dans WishAI, puis la connexion Hugging Face de ce PC (« hf auth login »). Rien n'est recopié."""
    for nom in _VARIABLES_HF:
        if jeton := os.environ.get(nom, "").strip():
            return jeton, nom
    dossier = os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")
    for chemin, source in ((_jeton(racine), "wishai"),
                           (os.environ.get("HF_TOKEN_PATH") or os.path.join(dossier, "token"), "connexion")):
        try:
            with open(chemin, encoding="utf-8") as f:
                if jeton := f.read().strip():
                    return jeton, source
        except (OSError, UnicodeDecodeError):
            pass
    return None, None


def reglages(racine=ROOT):
    try:
        with open(os.path.join(racine, "system", "protection.json"), encoding="utf-8") as f:
            niveau = json.load(f).get("niveau")
    except (OSError, ValueError, AttributeError):
        niveau = None
    ram = protection._ram_totale_go()
    return {"protection": niveau if niveau in protection.NIVEAUX else "auto",
            "conseille": protection.niveau_auto(ram) if ram else protection.DEFAUT,
            "hf": os.path.isfile(_jeton(racine)),         # le jeton lui-même ne ressort jamais
            "hf_source": jeton_hf(racine)[1]}


def regler(d, racine=ROOT):
    """{protection} et/ou {hf_token}. Un jeton vide l'efface."""
    os.makedirs(os.path.join(racine, "system"), exist_ok=True)
    if "protection" in d:
        niveau = str(d["protection"])
        if niveau != "auto" and niveau not in protection.NIVEAUX:
            raise ValueError("Niveau de protection inconnu.")
        with open(os.path.join(racine, "system", "protection.json"), "w", encoding="utf-8") as f:
            json.dump({"niveau": niveau}, f)
    if "hf_token" in d:
        jeton = str(d["hf_token"]).strip()
        if not jeton:
            if os.path.isfile(_jeton(racine)):
                os.remove(_jeton(racine))
        elif jeton.startswith("hf_") and jeton.isascii() and jeton[3:].isalnum():
            fd = os.open(_jeton(racine), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(jeton)
        else:
            raise ValueError("Ce jeton n'a pas la bonne forme : il commence par hf_.")
    return reglages(racine)
