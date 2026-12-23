"""Actions de l'application : modèles, SFT, premier modèle, chat.

Appelé par dashboard.py. Chaque fonction retourne un dict, ou lève ValueError
avec un message à afficher tel quel.
"""

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

import carte_mots
import gestion_modeles as gm
from core import estimation
from core import licences
from core import verdict as vd
from core.presets import PRESETS

ROOT = gm.ROOT
SYS = os.path.join(ROOT, "system")
DATASETS = os.path.join(ROOT, "SFT", "datasets")
MES_EXEMPLES = "my_dataset.json"   # écrit par l'éditeur de chatting/affiner.html
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_taches = {}   # "train" | "chat" | "monitor" -> Popen
_genre = None  # "sft" | "premier"
_nom = ""      # modèle en cours de création
_arret_demande = False
_dossier_neuf = False   # dossier créé par la création en cours : jetable si elle n'aboutit pas


def _lancer(cle, args, journal, **env):
    global _arret_demande
    if cle == "train":
        _arret_demande = False
        reprendre()
    os.makedirs(os.path.join(SYS, "logs"), exist_ok=True)
    with open(os.path.join(SYS, "logs", journal), "w", encoding="utf-8") as sortie:
        _taches[cle] = subprocess.Popen(
            [sys.executable, "-u"] + args, cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=sortie, stderr=subprocess.STDOUT, creationflags=_SANS_FENETRE,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "WISHAI_APP": "1", **env})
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
    return {"modeles": liste, "premier": _verdict_premier(gpu)}


def options(_=None):
    """Ce qu'on peut choisir pour une nouvelle IA, avec la durée estimée de chaque combinaison."""
    gpu = vd.carte_graphique() or ()
    facteur = estimation.facteur_pc(gm.MODELES)
    textes = estimation.sources() or [{"fichier": "", "mo": estimation.TELECHARGEMENT_MO}]
    for t in textes:
        t["minutes"] = {n: estimation.minutes(n, t["mo"], facteur) for n in estimation.TAILLES}
    tailles = [{"id": n, "nom": nom, "verdict": _verdict_premier(gpu, n),
                "params": vd.compter_params(PRESETS[n]["n_embd"], PRESETS[n]["n_layer"], 4000)}
               for n, nom in estimation.TAILLES.items()]
    for t in tailles:
        t["reglages"] = {c: PRESETS[t["id"]][c] for c in estimation.CHOIX}
    return {"tailles": tailles, "donnees": textes, "choix": estimation.CHOIX,
            "lectures": estimation.LECTURES_CHOIX}


def _choisi(d):
    """(réglages avancés ou None, taille, nombre de lectures) d'une demande de l'application."""
    d = d or {}
    lectures = d.get("lectures", estimation.LECTURES)
    if lectures not in estimation.LECTURES_CHOIX:
        raise ValueError("Nombre de lectures invalide.")
    if d.get("reglages") is not None:
        return estimation.valider(d["reglages"]), "PERSO", lectures
    taille = str(d.get("taille") or "MINI")
    if taille not in estimation.TAILLES:
        raise ValueError("Taille inconnue.")
    return None, taille, lectures


def estimer(d=None):
    """Durée, taille et verdict mémoire des réglages avancés en cours de saisie."""
    reglages, taille, lectures = _choisi(d)
    p = reglages or PRESETS[taille]
    donnees = str((d or {}).get("donnees") or "")
    mo = next((s["mo"] for s in estimation.sources() if s["fichier"] == donnees), estimation.TELECHARGEMENT_MO)
    return {"minutes": estimation.minutes(p, mo, estimation.facteur_pc(gm.MODELES), lectures),
            "params": estimation.parametres(p), "verdict": _verdict_premier(taille=p)}


def _verdict_premier(gpu=None, taille="MINI"):
    p = PRESETS[taille] if isinstance(taille, str) else taille
    return vd.verdict(p["n_embd"], p["n_layer"], p["block_size"], p["batch_size"], gpu=gpu)


def _verdict_sft(nom, gpu=None):
    """Verdict d'un SFT sur ce modèle (avec le lot qu'il utilisera), ou None si sa forme est inconnue."""
    try:
        with open(os.path.join(gm.MODELES, nom, "log_active.json"), encoding="utf-8") as f:
            h = json.load(f)["hyperparams"]
        forme = (h["n_embd"], h["n_layer"], h["block_size"])
        vocab, gpu = h.get("taille_vocab", 4000), gpu or vd.carte_graphique()
        return vd.verdict(*forme, vd.batch_sft(*forme, vocab, gpu=gpu), vocab, gpu=gpu)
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
    noms = sorted(n for n in noms if n.lower().endswith((".json", ".txt")))
    return {"fichiers": noms, "infos": {n: _infos_dataset(n) for n in noms}}


def _infos_dataset(nom):
    """Nombre d'exemples, genre et trois premiers exemples, pour la page d'affinage."""
    chemin = os.path.join(DATASETS, nom)
    try:
        if os.path.getsize(chemin) > 20_000_000:      # trop gros pour être lu à chaque affichage
            return None
        with open(chemin, encoding="utf-8") as f:
            brut = f.read()
        if nom.lower().endswith(".txt"):
            textes = [t.strip() for t in brut.split("\n\n") if t.strip()]
            return {"nombre": len(textes), "genre": "texte", "apercu": [t[:200] for t in textes[:3]]}
        data = json.loads(brut)
        paires = [x for x in data if isinstance(x, dict) and x.get("prompt") and x.get("response")]
        # Autres formats de questions/réponses acceptés par SFT/sft_pipeline.py
        qa = paires or any(isinstance(x, dict) and {"instruction", "question", "input", "messages"} & x.keys()
                           for x in data)
        infos = {"nombre": len(paires) or len(data), "genre": "qa" if qa else "texte",
                 "apercu": [{"prompt": str(x["prompt"])[:200], "response": str(x["response"])[:200]}
                            for x in paires[:3]]}
        if nom == MES_EXEMPLES:                       # relu en entier par l'éditeur
            infos["exemples"] = [{"prompt": str(x["prompt"]), "response": str(x["response"])} for x in paires]
        return infos
    except (OSError, ValueError, TypeError):
        return None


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


def textes(_=None):
    """Tous les fichiers de textes de data/, avec leur poids."""
    fichiers = []
    for dossier, _d, noms in os.walk(os.path.join(ROOT, "data")):
        for nom in noms:
            if nom.lower().endswith(".txt"):
                chemin = os.path.join(dossier, nom)
                fichiers.append({"fichier": os.path.relpath(chemin, ROOT).replace(os.sep, "/"),
                                 "mo": round(os.path.getsize(chemin) / 1e6, 1)})
    return {"fichiers": sorted(fichiers, key=lambda f: f["fichier"])}


def supprimer_texte(d):
    _libre()
    fichier = str((d or {}).get("fichier", ""))
    if fichier not in (f["fichier"] for f in textes()["fichiers"]):   # jamais un chemin venu d'ailleurs
        raise ValueError("Fichier de textes introuvable.")
    os.remove(os.path.join(ROOT, *fichier.split("/")))
    return {"ok": True}


def sources_info(_=None):
    """Pour la bibliothèque : où trouver la taille de chaque jeu, et la place libre."""
    import telecharger
    infos = {cle: {"chemin": s.get("hf_path"), "config": s.get("hf_config"), "split": s.get("hf_split"),
                   "max_mo": s.get("taille_max_mo")} for cle, s in telecharger.SOURCES.items()}
    return {"sources": infos, "licences": {c: [l, licences.categorie(l)] for c, l in licences.table(avec_catalogue=False).items()},
            "libre_mo": shutil.disk_usage(ROOT).free // 1_000_000}


def _demarrer_moniteur():
    with open(os.path.join(SYS, "control.json"), "w", encoding="utf-8") as f:
        json.dump({"commande": "run", "timestamp": time.time()}, f)
    if not _en_cours("monitor"):
        _lancer("monitor", [os.path.join(ROOT, "src", "monitor.py")], "app_monitor.log")


def oublier_session():
    """Sans ça, la page croit pendant 5 minutes qu'un entraînement démarre."""
    try:
        os.remove(os.path.join(SYS, "session.json"))
    except OSError:
        pass


def _session():
    with open(os.path.join(SYS, "session.json"), "w", encoding="utf-8") as f:
        json.dump({"id": str(int(time.time())), "status": "starting", "ts": time.time()}, f)


def lancer_sft(d):
    global _genre, _nom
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
        etapes = max(0, min(int(d.get("etapes") or 0), 1_000_000))   # 0 : automatique
    except (TypeError, ValueError):
        raise ValueError("Nombre d'étapes invalide.")
    _exiger(_verdict_sft(base))
    gm.choisir_teinte(sortie, d.get("teinte"))
    _demarrer_moniteur()
    _session()
    _genre, _nom = "sft", sortie
    _lancer("train", [os.path.join(ROOT, "SFT", "sft_train.py"), "--base", base,
                      "--data", os.path.join(DATASETS, donnees), "--name", sortie,
                      "--steps", str(etapes)],
            "app_train.log")
    return {"ok": True}


def premier_modele(d=None):
    """Crée une IA de zéro, de la taille et avec les textes choisis."""
    global _genre, _nom, _dossier_neuf
    _libre()
    nom = str((d or {}).get("nom") or "quick").strip()
    if not gm.nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if nom.lower() in (m["nom"].lower() for m in gm.lister()):      # Windows ignore la casse
        raise ValueError(f"Une IA « {nom} » existe déjà. Choisis un autre nom.")
    reglages, taille, lectures = _choisi(d)
    env = {"WISHAI_NOM": nom, "WISHAI_TAILLE": taille}
    if reglages:
        env["WISHAI_REGLAGES"] = json.dumps(reglages)
        env["WISHAI_LECTURES"] = str(lectures)
    donnees = str((d or {}).get("donnees") or "")
    if donnees:
        if donnees not in (s["fichier"] for s in estimation.sources()):
            raise ValueError("Fichier de textes introuvable.")
        env["WISHAI_DONNEES"] = os.path.join(ROOT, *donnees.split("/"))
    _exiger(_verdict_premier(taille=reglages or taille))
    _dossier_neuf = not os.path.exists(os.path.join(gm.MODELES, nom))
    gm.choisir_teinte(nom, (d or {}).get("teinte"))
    _genre, _nom = "premier", nom
    _lancer("train", [os.path.join(ROOT, "scripts", "quick.py")], "app_train.log", **env)
    return {"ok": True}


def arreter(_=None):
    global _arret_demande
    if not _en_cours("train"):
        return {"ok": True}
    _arret_demande = True
    reprendre()
    if _genre == "sft":                       # arrêt propre : le script sauvegarde un checkpoint
        with open(os.path.join(SYS, "sft_stop"), "w", encoding="utf-8") as f:
            f.write("stop")
    else:
        p = _taches["train"]
        if _apprend():                        # nanogpt_bpe.py enregistre l'IA, puis se ferme
            with open(os.path.join(SYS, "stop"), "w", encoding="utf-8") as f:
                f.write("stop")
            threading.Thread(target=_forcer_arret, args=(p, _nom, 90), daemon=True).start()
        else:
            _forcer_arret(p, _nom)
    return {"ok": True}


def _pause_voulue():
    return os.path.exists(os.path.join(SYS, "pause"))


def pause(_=None):
    if not _peut_pauser():
        raise ValueError("Rien à mettre en pause pour l'instant.")
    with open(os.path.join(SYS, "pause"), "w", encoding="utf-8") as f:
        f.write("pause")
    return {"ok": True}


def reprendre(_=None):
    try:
        os.remove(os.path.join(SYS, "pause"))
    except OSError:
        pass
    return {"ok": True}


def _peut_pauser():
    """La préparation des textes ne sait pas attendre : seule la boucle d'entraînement le peut."""
    return _en_cours("train") and not _arret_demande and (_genre == "sft" or _apprend())


def _journal_train():
    try:
        with open(os.path.join(SYS, "logs", "app_train.log"), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _apprend():
    """Vrai si la boucle d'entraînement tourne : elle seule sait s'arrêter en enregistrant."""
    return (_commande() != "arret_critique"
            and _journal_train().rfind("ENTRAÎNEMENT EN COURS") > _journal_train().rfind("ARRET CRITIQUE"))


def _forcer_arret(p, nom, delai=0):
    """Laisse `delai` secondes au processus, puis le tue et range ce qu'il a laissé."""
    try:
        p.wait(timeout=delai)
        return
    except subprocess.TimeoutExpired:
        _tuer(p)
        oublier_session()
    dossier = os.path.join(gm.MODELES, nom)
    fini = any(os.path.exists(os.path.join(dossier, f)) for f in ("modele.pt", "best_model.pt"))
    if _dossier_neuf and not fini and os.path.isdir(dossier):
        try:
            p.wait(timeout=10)
            gm.supprimer(nom)                 # corbeille : sinon 250 Mo restent, invisibles dans l'appli
            return
        except Exception:
            pass
    _noter_arret(nom)


def _noter_arret(nom):
    """Le processus tué n'a pas pu l'écrire lui-même : sans ça l'écran le croit encore en route."""
    chemin = os.path.join(gm.MODELES, nom, "log_active.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            log = json.load(f)
        log["status"] = "arrete"
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(log, f, ensure_ascii=False)
    except (OSError, ValueError, TypeError):
        pass


def statut(_=None):
    p = _taches.get("train")
    texte = _journal_train()
    lignes = [l.strip() for l in texte[-4000:].splitlines() if l.strip()]
    fin = lignes[-1] if lignes else ""
    code = None if not p else p.poll()
    if code and _arret_demande:               # arrêt forcé (premier modèle) : pas une erreur
        code = 4
    etape, phase = _phase(texte)
    return {"en_cours": _en_cours("train"), "genre": _genre, "nom": _nom, "phase": phase, "etape": etape,
            "teinte": gm.teinte(_nom) if _nom else None,
            "pause": _en_cours("train") and _commande() in ("pause", "arret_critique"),
            "arret": _en_cours("train") and _arret_demande,
            "pause_voulue": _en_cours("train") and _pause_voulue(), "peut_pauser": _peut_pauser(),
            "progression": _progression() if _en_cours("train") else None,
            "code": code, "derniere_ligne": fin if p else ""}


def _commande():
    """Dernier ordre écrit par la protection ("pause" et "arret_critique" : en attente)."""
    try:
        with open(os.path.join(SYS, "control.json"), encoding="utf-8") as f:
            return json.load(f).get("commande", "")
    except (OSError, ValueError, AttributeError):
        return ""


def _progression():
    """Avancement en %, ou None tant que l'apprentissage n'a pas commencé."""
    try:
        with open(os.path.join(gm.MODELES, _nom, "log_active.json"), encoding="utf-8") as f:
            log = json.load(f)
        total = log["hyperparams"]["max_iters"]
        return min(100, round(log["iteration_courante"] / total * 100, 1))
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return None


def _phase(journal):
    """(numéro, texte simple) pour l'accueil, d'après les titres écrits par quick.py."""
    if _genre == "sft":
        return 0, "Affinage en cours…"
    for etape, titre, texte in ((2, "ENTRAÎNEMENT", "Entraînement…"),
                                (1, "TOKENIZER", "Préparation du vocabulaire…"),
                                (0, "DONNÉES", "Préparation des textes…")):
        if titre in journal:
            return etape, texte
    return 0, "Préparation…"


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


def arriere_plan(_=None):
    """La fenêtre est fermée : le chat garde un modèle en mémoire pour rien."""
    if _en_cours("chat"):
        _tuer(_taches["chat"])
    return {"ok": True}


GET = {"/api/app/models": modeles, "/api/app/datasets": datasets, "/api/app/status": statut,
       "/api/app/options": options, "/api/app/texts": textes,
       "/api/app/sources": sources_info}
POST = {"/api/app/rename": renommer, "/api/app/delete": supprimer, "/api/app/dataset": enregistrer_dataset,
        "/api/app/sft": lancer_sft, "/api/app/first": premier_modele, "/api/app/stop": arreter,
        "/api/app/pause": pause, "/api/app/estimate": estimer, "/api/app/text-delete": supprimer_texte, "/api/app/resume": reprendre,
        "/api/app/chat": chat, "/api/app/background": arriere_plan, "/api/app/words": carte_mots.carte}
