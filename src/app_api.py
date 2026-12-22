"""Actions de l'application : modèles, SFT, premier modèle, chat.

Appelé par dashboard.py. Chaque fonction retourne un dict, ou lève ValueError
avec un message à afficher tel quel.
"""

import atexit
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import gestion_modeles as gm
from core import verdict as vd

ROOT = gm.ROOT
SYS = os.path.join(ROOT, "system")
DATASETS = os.path.join(ROOT, "SFT", "datasets")
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_taches = {}   # "train" | "chat" | "monitor" -> Popen
_genre = None  # "sft" | "premier"
_arret_demande = False


def _lancer(cle, args, journal):
    global _arret_demande
    if cle == "train":
        _arret_demande = False
    os.makedirs(os.path.join(SYS, "logs"), exist_ok=True)
    with open(os.path.join(SYS, "logs", journal), "w", encoding="utf-8") as sortie:
        _taches[cle] = subprocess.Popen(
            [sys.executable, "-u"] + args, cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=sortie, stderr=subprocess.STDOUT, creationflags=_SANS_FENETRE,
            env={**os.environ, "PYTHONUTF8": "1", "WISHAI_APP": "1"})
    return _taches[cle]


def _en_cours(cle):
    p = _taches.get(cle)
    return bool(p) and p.poll() is None


def _tuer(p):
    """Arrête le processus et ses enfants."""
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                       capture_output=True, creationflags=_SANS_FENETRE)
    else:
        p.terminate()


@atexit.register
def fermer():
    for p in _taches.values():
        _tuer(p)


def _libre():
    """Refuse une action pendant un entraînement."""
    if _en_cours("train"):
        raise ValueError("Un entraînement est en cours. Attends la fin ou arrête-le.")


def modeles(_=None):
    liste = gm.lister()
    gpu = vd.carte_graphique() or ()          # une seule lecture pour toute la liste
    for m in liste:
        m["verdict"] = _verdict_sft(m["nom"], gpu)
    return {"modeles": liste, "premier": None if liste else _verdict_premier(gpu)}


def _verdict_premier(gpu=None):
    from core.presets import PRESETS
    p = PRESETS["MINI"]
    return vd.verdict(p["n_embd"], p["n_layer"], p["block_size"], p["batch_size"], gpu=gpu)


def _verdict_sft(nom, gpu=None):
    """Verdict d'un SFT sur ce modèle (batch de 4), ou None si sa forme est inconnue."""
    try:
        with open(os.path.join(gm.MODELES, nom, "log_active.json"), encoding="utf-8") as f:
            h = json.load(f)["hyperparams"]
        return vd.verdict(h["n_embd"], h["n_layer"], h["block_size"], 4, h.get("taille_vocab", 4000), gpu=gpu)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _exiger(v):
    if v and vd.refuser(v):
        raise ValueError(v["texte"])


def _gerer(*args):
    _libre()
    if _en_cours("chat"):                     # le chat garde peut-être ce modèle chargé
        _tuer(_taches["chat"])
    r = subprocess.run([sys.executable, os.path.join(ROOT, "src", "gestion_modeles.py"), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=_SANS_FENETRE, env={**os.environ, "PYTHONUTF8": "1"})
    if r.returncode:
        raise ValueError((r.stdout or r.stderr).strip().splitlines()[-1])
    return {"ok": True}


def renommer(d):
    return _gerer("renommer", str(d.get("nom", "")), str(d.get("nouveau", "")).strip())


def supprimer(d):
    return _gerer("supprimer", str(d.get("nom", "")))


def datasets(_=None):
    noms = os.listdir(DATASETS) if os.path.isdir(DATASETS) else []
    return {"fichiers": sorted(n for n in noms if n.lower().endswith((".json", ".txt")))}


def _nom_fichier(nom):
    if not re.fullmatch(r"[\w\-][\w.\- ]{0,60}\.(json|txt)", nom or "") or ".." in nom:
        raise ValueError("Nom de fichier invalide (.json ou .txt).")
    return nom


def enregistrer_dataset(d):
    nom = _nom_fichier(str(d.get("fichier", "")))
    contenu = str(d.get("contenu", ""))
    if not contenu.strip():
        raise ValueError("Le fichier est vide.")
    if nom.endswith(".json"):
        try:
            json.loads(contenu)
        except ValueError:
            raise ValueError("Ce fichier JSON est mal formé.")
    os.makedirs(DATASETS, exist_ok=True)
    with open(os.path.join(DATASETS, nom), "w", encoding="utf-8") as f:
        f.write(contenu)
    return {"fichier": nom}


def _demarrer_moniteur():
    with open(os.path.join(SYS, "control.json"), "w", encoding="utf-8") as f:
        json.dump({"commande": "run", "timestamp": time.time()}, f)
    if not _en_cours("monitor"):
        _lancer("monitor", [os.path.join(ROOT, "src", "monitor.py")], "app_monitor.log")


def _session():
    with open(os.path.join(SYS, "session.json"), "w", encoding="utf-8") as f:
        json.dump({"id": str(int(time.time())), "status": "starting", "ts": time.time()}, f)


def lancer_sft(d):
    global _genre
    _libre()
    base, sortie = str(d.get("base", "")), str(d.get("nom", "")).strip()
    donnees = _nom_fichier(str(d.get("donnees", "")))
    noms = [m["nom"] for m in gm.lister()]
    if base not in noms:
        raise ValueError("Modèle de base introuvable.")
    if not gm.nom_modele_valide(sortie):
        raise ValueError("Nom du nouveau modèle invalide.")
    if sortie in noms:
        raise ValueError("Ce nom est déjà pris.")
    if not os.path.isfile(os.path.join(DATASETS, donnees)):
        raise ValueError("Fichier d'exemples introuvable.")
    try:
        etapes = max(1, min(int(d.get("etapes", 300)), 1_000_000))
    except (TypeError, ValueError):
        raise ValueError("Nombre d'étapes invalide.")
    _exiger(_verdict_sft(base))
    _demarrer_moniteur()
    _session()
    _genre = "sft"
    _lancer("train", [os.path.join(ROOT, "SFT", "sft_train.py"), "--base", base,
                      "--data", os.path.join(DATASETS, donnees), "--name", sortie,
                      "--steps", str(etapes), "--eval", str(max(1, min(50, etapes // 10)))],
            "app_train.log")
    return {"ok": True}


def premier_modele(_=None):
    global _genre
    _libre()
    if any(m["nom"] == "quick" for m in gm.lister()):
        raise ValueError("Un modèle « quick » existe déjà. Renomme-le d'abord.")
    _exiger(_verdict_premier())
    _genre = "premier"
    _lancer("train", [os.path.join(ROOT, "scripts", "quick.py")], "app_train.log")
    return {"ok": True}


def arreter(_=None):
    global _arret_demande
    if not _en_cours("train"):
        return {"ok": True}
    _arret_demande = True
    if _genre == "sft":                       # arrêt propre : le script sauvegarde un checkpoint
        with open(os.path.join(SYS, "sft_stop"), "w", encoding="utf-8") as f:
            f.write("stop")
    else:
        _tuer(_taches["train"])
    return {"ok": True}


def statut(_=None):
    p = _taches.get("train")
    fin = texte = ""
    try:
        with open(os.path.join(SYS, "logs", "app_train.log"), encoding="utf-8", errors="replace") as f:
            texte = f.read()
        lignes = [l.strip() for l in texte[-4000:].splitlines() if l.strip()]
        fin = lignes[-1] if lignes else ""
    except OSError:
        pass
    code = None if not p else p.poll()
    if code and _arret_demande:               # arrêt forcé (premier modèle) : pas une erreur
        code = 4
    return {"en_cours": _en_cours("train"), "genre": _genre, "phase": _phase(texte),
            "code": code, "derniere_ligne": fin if p else ""}


def _phase(journal):
    """Texte simple pour l'accueil, d'après les titres écrits par quick.py."""
    if _genre == "sft":
        return "SFT en cours…"
    for titre, texte in (("ENTRAÎNEMENT", "Lancement de l’entraînement…"),
                         ("TOKENIZER", "Préparation du vocabulaire…"),
                         ("DONNÉES", "Préparation des données… Le premier téléchargement peut prendre quelques minutes.")):
        if titre in journal:
            return texte
    return "Préparation…"


def _charger_dans_chat(url, nom):
    requete = urllib.request.Request(urllib.parse.urljoin(url, "/api/load"), json.dumps({"name": nom}).encode(),
                                     {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(requete, timeout=10).close()
    except OSError:
        pass                                  # le menu des modèles du chat reste disponible


def chat(d=None):
    nom = str((d or {}).get("nom", ""))
    url_file = os.path.join(SYS, "chat_url.json")
    if not _en_cours("chat"):
        if os.path.exists(url_file):
            os.remove(url_file)
        _lancer("chat", [os.path.join(ROOT, "src", "chat_server.py")], "app_chat.log")
    for _i in range(240):
        try:
            with open(url_file, encoding="utf-8") as f:
                info = json.load(f)
            url = info.get("url") or info.get("chat_url")
            if gm.nom_modele_valide(nom):
                _charger_dans_chat(url, nom)
            return {"url": url}
        except (OSError, ValueError):
            if not _en_cours("chat"):
                break
            time.sleep(0.25)
    raise ValueError("Le chat n'a pas démarré. Détails dans system/logs/app_chat.log.")


GET = {"/api/app/models": modeles, "/api/app/datasets": datasets, "/api/app/status": statut}
POST = {"/api/app/rename": renommer, "/api/app/delete": supprimer, "/api/app/dataset": enregistrer_dataset,
        "/api/app/sft": lancer_sft, "/api/app/first": premier_modele, "/api/app/stop": arreter,
        "/api/app/chat": chat}
