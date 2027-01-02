"""Actions de l'application : modèles, SFT, premier modèle, chat.

Appelé par dashboard.py. Chaque fonction retourne un dict, ou lève ValueError
avec un message à afficher tel quel.
"""

import atexit
import functools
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

import word_map
import exporter
import model_manager as gm
from core import capteurs
from core import distant
from core import locks
import language
import custom_data
from core import estimation
from core import fiche
from core import licenses
from core import verdict as vd
from core.presets import PRESETS

ROOT = gm.ROOT
SYS = os.path.join(ROOT, "system")
DATASETS = os.path.join(ROOT, "examples")
MES_EXEMPLES = "my_dataset.json"   # écrit par l'éditeur de ui/finetune/index.html
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_taches = {}   # "train" | "chat" | "monitor" -> Popen
_genre = None  # "sft" | "premier"
_nom = ""      # modèle en cours de création
_arret_demande = False
_niveau_moniteur = None
_dossier_neuf = False   # dossier créé par la création en cours : jetable si elle n'aboutit pas


_reprise = False         # l'entraînement en cours continue un entraînement interrompu


def _lancer(cle, args, journal, **env):
    global _arret_demande, _reprise
    if cle == "train":
        _arret_demande = False
        _reprise = False
        reprendre()
    os.makedirs(os.path.join(SYS, "logs"), exist_ok=True)
    with open(os.path.join(SYS, "logs", journal), "w", encoding="utf-8") as sortie:
        extra = {"creationflags": _SANS_FENETRE} if os.name == "nt" else {"start_new_session": True}
        _taches[cle] = subprocess.Popen(
            [sys.executable, "-u"] + args, cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=sortie, stderr=subprocess.STDOUT, **extra,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "WISHAI_APP": "1", **env})
    return _taches[cle]


def _en_cours(cle):
    p = _taches.get(cle)
    return bool(p) and p.poll() is None


def _tuer(p):
    """Arrête le processus et ses enfants (Windows Job/taskkill ou groupe POSIX)."""
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                       capture_output=True, creationflags=_SANS_FENETRE)
    else:
        import signal
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        except OSError:
            p.terminate()
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                p.kill()


@atexit.register
def fermer():
    for p in _taches.values():
        _tuer(p)


_export = threading.Lock()      # un export à la fois, et rien ne bouge les IA pendant ce temps
_lancement = threading.RLock()  # le serveur a plusieurs fils : deux pages ne lancent pas deux entraînements


def _un_lancement_a_la_fois(action):
    @functools.wraps(action)
    def protege(*a, **kw):
        with _lancement:
            return action(*a, **kw)
    return protege


def _libre():
    """Refuse une action pendant un entraînement."""
    if _export.locked():
        raise ValueError("Un export est en cours. Attends la fin.")
    if _en_cours("train") or locks.entrainement_en_cours():      # aussi celui d'un terminal
        raise ValueError("Un entraînement est en cours. Attends la fin ou arrête-le.")


def _fermer_chat():
    """Le chat et l'entraînement ne doivent pas se partager la carte graphique."""
    if _en_cours("chat"):
        _tuer(_taches["chat"])


def modeles(_=None):
    liste = gm.lister()
    gpu = vd.carte_graphique() or ()          # une seule lecture pour toute la liste
    for m in liste:
        m["verdict"] = _verdict_sft(m["nom"], gpu)
    actif = _nom if _en_cours("train") else None
    return {"modeles": liste, "premier": _verdict_premier(gpu),
            "inacheves": [m for m in gm.inacheves() if m["nom"] != actif and not m["vivant"]]}


def options(_=None):
    """Ce qu'on peut choisir pour une nouvelle IA, avec la durée estimée de chaque combinaison."""
    gpu = vd.carte_graphique() or ()
    facteur = estimation.facteur_pc(gm.MODELES)
    textes = estimation.sources()
    # un petit texte à soi ne doit pas remplacer TinyStories
    if all(t["fichier"].startswith("data/mes_textes/") for t in textes):
        textes.insert(0, {"fichier": "", "mo": estimation.TELECHARGEMENT_MO})
    for t in textes:
        t["minutes"] = {n: estimation.minutes(n, t["mo"], facteur) for n in estimation.TAILLES}
    tailles = [{"id": n, "nom": language.traduire(nom), "verdict": _verdict_premier(gpu, n),
                "params": vd.compter_params(PRESETS[n]["n_embd"], PRESETS[n]["n_layer"], 4000)}
               for n, nom in estimation.TAILLES.items()]
    for t in tailles:
        t["reglages"] = {c: PRESETS[t["id"]][c] for c in estimation.BORNES}
    return {"tailles": tailles, "donnees": textes, "bornes": estimation.BORNES, "carte": capteurs.carte(),
            "mes_textes": len(custom_data.mes_textes()),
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
    if (d or {}).get("mes_textes"):
        mo += sum(t["mo"] for t in custom_data.mes_textes() if t["fichier"] != donnees)
    return {"minutes": estimation.minutes(p, mo, estimation.facteur_pc(gm.MODELES), lectures),
            "params": estimation.parametres(p), "mo": round(mo, 1), "verdict": _verdict_premier(taille=p)}


def _traduit(verdict):
    return {**verdict, "texte": language.traduire(verdict["texte"])}


def _verdict_premier(gpu=None, taille="MINI"):
    p = PRESETS[taille] if isinstance(taille, str) else taille
    return _traduit(vd.verdict(p["n_embd"], p["n_layer"], p["block_size"], p["batch_size"], gpu=gpu))


def _verdict_sft(nom, gpu=None):
    """Verdict d'un SFT sur ce modèle (avec le lot qu'il utilisera), ou None si sa forme est inconnue."""
    try:
        with open(os.path.join(gm.MODELES, nom, "log_active.json"), encoding="utf-8") as f:
            h = json.load(f)["hyperparams"]
        forme = (h["n_embd"], h["n_layer"], h["block_size"])
        vocab, gpu = h.get("taille_vocab", 4000), gpu or vd.carte_graphique()
        return _traduit(vd.verdict(*forme, vd.batch_sft(*forme, vocab, gpu=gpu), vocab, gpu=gpu))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _exiger(v):
    if v and vd.refuser(v):
        raise ValueError(v["texte"])


def _gerer(*args):
    _libre()
    if _en_cours("chat"):                     # le chat garde peut-être ce modèle chargé
        _tuer(_taches["chat"])
    r = subprocess.run([sys.executable, os.path.join(ROOT, "src", "model_manager.py"), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=_SANS_FENETRE, env={**os.environ, "PYTHONUTF8": "1"})
    if r.returncode:
        raise ValueError((r.stdout or r.stderr).strip().splitlines()[-1])
    return {"ok": True}


def renommer(d):
    return _gerer("renommer", str(d.get("nom", "")), str(d.get("nouveau", "")).strip())


def supprimer(d):
    return _gerer("supprimer", str(d.get("nom", "")))


def garder_etat(d):
    return _gerer("garder", str(d.get("nom", "")), str(d.get("choix", "")))


def dupliquer(d):
    return _gerer("dupliquer", str(d.get("nom", "")), str(d.get("nouveau", "")).strip())


def exporter_ia(d):
    _libre()
    _fermer_chat()
    nom, format_ = str(d.get("nom", "")), str(d.get("format", ""))
    with _export:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "src", "exporter.py"), nom, format_],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           creationflags=_SANS_FENETRE, env={**os.environ, "PYTHONUTF8": "1"}, timeout=1800)
    try:
        resultat = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise ValueError("L'export a échoué : " + (r.stderr.strip().splitlines() or ["?"])[-1])
    if "erreur" in resultat:
        raise ValueError(resultat["erreur"])
    return resultat


def ouvrir_dossier(d):
    """Le dossier d'une IA (model/<nom>), dans l'explorateur de fichiers."""
    return _montrer_dossier(str(d.get("nom", "")))


def ouvrir_export(d):
    return _montrer_dossier(str(d.get("nom", "")), "export", "Aucun fichier exporté pour cette IA.")


def _montrer_dossier(nom, sous="", manquant="Modèle introuvable."):
    dossier = os.path.join(gm.MODELES, nom, sous)
    if not gm.nom_modele_valide(nom) or not os.path.isdir(dossier):
        raise ValueError(manquant)
    if os.name == "nt":
        os.startfile(dossier)
        return {"ok": True}
    cmd = ["open", dossier] if sys.platform == "darwin" else None
    if cmd is None:
        lanceur = shutil.which("xdg-open") or shutil.which("wslview")
        if not lanceur:
            raise ValueError("Impossible d'ouvrir le dossier automatiquement (xdg-open absent).")
        cmd = [lanceur, dossier]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=p.wait, daemon=True).start()
    return {"ok": True}


def reglages_generaux(_=None):
    return {**custom_data.reglages(), "formats": [{"id": i, "nom": n, "aide": language.traduire(a), "octets": o}
                                            for i, (n, a, o) in exporter.FORMATS.items()]}


def regler(d):
    custom_data.regler(d)
    if _en_cours("train") or locks.entrainement_en_cours():
        _demarrer_moniteur()
    return reglages_generaux()


def ajouter_texte(d):
    _libre()
    return custom_data.ajouter(d)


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
        # Autres formats de questions/réponses acceptés par src/sft_pipeline.py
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


# Les noms de champs acceptés par src/sft_pipeline.py (qui importe torch : on ne l'importe pas ici)
_PAIRES = (("prompt", "response"), ("instruction", "output"), ("question", "answer"), ("input", "output"))


def _verifier_exemples(contenu):
    """Dit précisément ce qui cloche dans un fichier d'exemples JSON."""
    try:
        data = json.loads(contenu)
    except json.JSONDecodeError as e:
        raise ValueError(f"Ce fichier JSON est mal formé à la ligne {e.lineno}, caractère {e.colno}.")
    if not isinstance(data, list) or not data:
        raise ValueError('Il faut une liste : [{"prompt": "…", "response": "…"}].')
    champs = {c for paire in _PAIRES for c in paire} | {"messages"}
    if not any(isinstance(x, dict) and champs & x.keys() for x in data):
        return                                               # du texte libre
    for n, x in enumerate(data, 1):
        if not isinstance(x, dict):
            raise ValueError(f"Exemple n° {n} : il faut un objet avec « prompt » et « response ».")
        if isinstance(x.get("messages"), list):
            roles = {m.get("role") for m in x["messages"] if isinstance(m, dict) and m.get("content")}
            complet = {"user", "assistant"} <= roles
        else:
            complet = any(str(x.get(q) or "").strip() and str(x.get(r) or "").strip() for q, r in _PAIRES)
        if not complet:
            raise ValueError(f"Exemple n° {n} : il manque la question ou la réponse.")


def enregistrer_dataset(d):
    _libre()
    nom = _nom_fichier(str(d.get("fichier", "")))
    contenu = str(d.get("contenu", ""))
    if not contenu.strip():
        raise ValueError("Le fichier est vide.")
    if nom.endswith(".json"):
        _verifier_exemples(contenu)
    os.makedirs(DATASETS, exist_ok=True)
    chemin = os.path.join(DATASETS, nom)          # à côté puis renommé : disque plein, l'ancien fichier reste
    with open(chemin + ".tmp", "w", encoding="utf-8") as f:
        f.write(contenu)
    os.replace(chemin + ".tmp", chemin)
    return {"fichier": nom}


def textes(_=None):
    """Tous les fichiers de textes de data/, avec leur poids."""
    fichiers = []
    for dossier, sous, noms in os.walk(os.path.join(ROOT, "data")):
        sous[:] = [s for s in sous if s != custom_data.MELANGES]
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
    import downloader
    infos = {cle: {"chemin": s.get("hf_path"), "config": s.get("hf_config"), "split": s.get("hf_split"),
                   "max_mo": s.get("taille_max_mo")} for cle, s in downloader.SOURCES.items()}
    return {"sources": infos, "licences": {c: [l, licenses.categorie(l)] for c, l in licenses.table(avec_catalogue=True).items()},
            "libre_mo": shutil.disk_usage(ROOT).free // 1_000_000}


def _demarrer_moniteur():
    with open(os.path.join(SYS, "control.json"), "w", encoding="utf-8") as f:
        json.dump({"commande": "run", "timestamp": time.time()}, f)
    global _niveau_moniteur
    niveau = custom_data.reglages()["protection"]
    if niveau != _niveau_moniteur and _en_cours("monitor"):     # il garde les seuils lus au départ
        _tuer(_taches["monitor"])
        _taches["monitor"].wait(timeout=10)
    _niveau_moniteur = niveau
    if not _en_cours("monitor"):
        _lancer("monitor", [os.path.join(ROOT, "src", "monitor.py")], "app_monitor.log")


def oublier_session():
    """Sans ça, la page croit pendant 5 minutes qu'un entraînement démarre."""
    try:
        os.remove(os.path.join(SYS, "session.json"))
    except OSError:
        pass


def _session(nom):
    with open(os.path.join(SYS, "session.json"), "w", encoding="utf-8") as f:
        json.dump({"id": str(int(time.time())), "status": "starting", "ts": time.time(), "nom": nom}, f)


@_un_lancement_a_la_fois
def lancer_sft(d, chemin=None):
    """chemin : le fichier d'origine d'un affinage repris, lancé hors de examples/ (jamais venu de la page)."""
    global _genre, _nom
    _libre()
    base, sortie = str(d.get("base", "")), str(d.get("nom", "")).strip()
    donnees = _nom_fichier(str(d.get("donnees", "")))
    noms = [m["nom"] for m in gm.lister()]
    if base not in noms:
        raise ValueError("Modèle de base introuvable.")
    if any(m["nom"] == base and m["affine"] for m in gm.lister()):
        raise ValueError(f"« {base} » est déjà affinée.")
    if not gm.nom_modele_valide(sortie):
        raise ValueError("Nom du nouveau modèle invalide.")
    if sortie.lower() in (n.lower() for n in noms) or sortie.lower() in distant.reserves():
        raise ValueError("Ce nom est déjà pris.")
    reste = _inacheve(sortie)
    if reste and (reste["genre"], reste["base"], reste["donnees"]) != ("sft", base, donnees):
        raise ValueError(f"« {sortie} » est inachevée. Reprends-la depuis l'accueil, supprime-la ou change de nom.")
    fichier = chemin if chemin and os.path.isfile(chemin) else os.path.join(DATASETS, donnees)
    if not os.path.isfile(fichier):
        raise ValueError("Fichier d'exemples introuvable.")
    try:
        etapes = max(0, min(int(d.get("etapes") or 0), 1_000_000))   # 0 : automatique
    except (TypeError, ValueError):
        raise ValueError("Nombre d'étapes invalide.")
    _exiger(_verdict_sft(base))
    gm.choisir_teinte(sortie, d.get("teinte"))
    _fermer_chat()
    _demarrer_moniteur()
    _session(sortie)
    _genre, _nom = "sft", sortie
    _lancer("train", [os.path.join(ROOT, "src", "sft_train.py"), "--base", base,
                      "--data", fichier, "--name", sortie,
                      "--steps", str(etapes)],
            "app_train.log")
    return {"ok": True}


@_un_lancement_a_la_fois
def premier_modele(d=None):
    """Crée une IA de zéro, de la taille et avec les textes choisis."""
    global _genre, _nom, _dossier_neuf
    _libre()
    nom = str((d or {}).get("nom") or "quick").strip()
    if not gm.nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if nom.lower() in (m["nom"].lower() for m in gm.lister()):      # Windows ignore la casse
        raise ValueError(f"Une IA « {nom} » existe déjà. Choisis un autre nom.")
    if nom.lower() in distant.reserves():
        raise ValueError("Ce nom est déjà pris.")
    if fiche.occupe(os.path.join(gm.MODELES, nom)):
        raise ValueError(f"Un dossier « {nom} » qui ne vient pas de WishAI est déjà dans model/. Choisis un autre nom.")
    if _inacheve(nom):
        raise ValueError(f"« {nom} » est inachevée. Reprends-la depuis l'accueil, supprime-la ou change de nom.")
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
    if (d or {}).get("mes_textes") and donnees:
        env["WISHAI_DONNEES"] = custom_data.melanger(donnees, nom)
    _dossier_neuf = not os.path.exists(os.path.join(gm.MODELES, nom))
    gm.choisir_teinte(nom, (d or {}).get("teinte"))
    _fermer_chat()
    _genre, _nom = "premier", nom
    _session(nom)                            # l'écran affiche le bon nom dès la préparation
    _lancer("train", [os.path.join(ROOT, "scripts", "quick.py")], "app_train.log", **env)
    return {"ok": True}


def _inacheve(nom):
    return next((m for m in gm.inacheves() if m["nom"].lower() == nom.lower()), None)


@_un_lancement_a_la_fois
def continuer(d):
    """Reprend une IA interrompue là où son dernier checkpoint l'a laissée."""
    global _genre, _nom, _dossier_neuf
    _libre()
    m = next((m for m in gm.inacheves() if m["nom"] == str((d or {}).get("nom", ""))), None)
    if not m:
        raise ValueError("Rien à reprendre pour cette IA.")
    if m["vivant"]:
        raise ValueError("Cette IA s'entraîne peut-être encore. Réessaie dans deux minutes.")
    global _reprise
    if m["genre"] == "sft":
        lancer_sft({"base": m["base"], "nom": m["nom"], "donnees": m["donnees"]}, chemin=m["chemin"])
        _reprise = True
        return {"ok": True}
    _dossier_neuf = False                    # jamais jetable : il contient le travail déjà fait
    _fermer_chat()
    _genre, _nom = "premier", m["nom"]
    _session(m["nom"])
    _lancer("train", [os.path.join(ROOT, "scripts", "quick.py")], "app_train.log",
            WISHAI_REPRISE=m["nom"], WISHAI_NOM=m["nom"])
    _reprise = True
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
        if _apprend():                        # train.py enregistre l'IA, puis se ferme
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
    fini = any(os.path.exists(os.path.join(dossier, f))
               for f in ("modele.safetensors", "modele.pt", "best_model.pt"))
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


telechargements = {}      # id -> état ; rempli par dashboard.py


def _tache():
    """Ce qui tourne en plus d'un entraînement, et que fermer WishAI couperait."""
    if _export.locked():
        return "export"
    return "telechargement" if "running" in list(telechargements.values()) else None


def statut(_=None):
    p = _taches.get("train")
    texte = _journal_train()
    lignes = [l.strip() for l in texte[-4000:].splitlines() if l.strip()]
    fin = lignes[-1] if lignes else ""
    code = None if not p else p.poll()
    if code and _arret_demande:               # arrêt forcé (premier modèle) : pas une erreur
        code = 4
    etape, phase = _phase(texte)
    return {"en_cours": _en_cours("train"), "tache": _tache(), "genre": _genre, "nom": _nom, "phase": language.traduire(phase), "etape": etape,
            "reprise": _reprise,
            "teinte": gm.teinte(_nom) if _nom else None,
            "pause": _en_cours("train") and _commande() in ("pause", "arret_critique"),
            "arret": _en_cours("train") and _arret_demande,
            "pause_voulue": _en_cours("train") and _pause_voulue(), "peut_pauser": _peut_pauser(),
            "progression": _progression() if _en_cours("train") else None,
            "code": code, "derniere_ligne": language.traduire(fin) if p else "",
            **(_details() if _en_cours("train") else {})}


def _details():
    """Pour l'accueil : étape, temps restant, dernière phrase écrite et température."""
    log = _journal_ia()
    phrases = [s["exemple"] for s in log.get("steps") or [] if s.get("exemple")]
    return {"etape_n": log.get("iteration_courante"), "etapes": (log.get("hyperparams") or {}).get("max_iters"),
            "eta": log.get("eta_secondes"), "temperature": log.get("temp_gpu"),
            "phrase": phrases[-1] if phrases else ""}


def _journal_ia():
    """Le journal de l'IA en cours, seulement s'il a été écrit depuis ce lancement."""
    try:
        with open(os.path.join(gm.MODELES, _nom, "log_active.json"), encoding="utf-8") as f:
            log = json.load(f)
        return log if log.get("status") != "termine" else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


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


@_un_lancement_a_la_fois
def _carte_mots(d):
    _libre()
    return word_map.carte(d)


@_un_lancement_a_la_fois
def chat(d=None):
    if _en_cours("train") or locks.entrainement_en_cours():
        raise ValueError("Un entraînement est en cours. Attends la fin ou arrête-le.")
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
            if _en_cours("train") or locks.entrainement_en_cours():
                _fermer_chat()
                raise ValueError("Un entraînement est en cours. Attends la fin ou arrête-le.")
            if gm.nom_modele_valide(nom):
                _charger_dans_chat(url, nom)
            return {"url": url}
        except (OSError, json.JSONDecodeError):
            if not _en_cours("chat"):
                break
            time.sleep(0.25)
        except ValueError:
            raise
    raise ValueError("Le chat n'a pas démarré. Détails dans system/logs/app_chat.log.")


def arriere_plan(_=None):
    """La fenêtre est fermée : le chat garde un modèle en mémoire pour rien."""
    if _en_cours("chat"):
        _tuer(_taches["chat"])
    return {"ok": True}


def _plafond(ram_mo, carte_mo=None):
    p = estimation.plafond(ram_mo, carte_mo)
    return {**p, "taille": p["taille"] and language.traduire(p["taille"])}


def ce_pc(_=None):
    """Ce qu'est ce PC et le plus gros modèle qu'il peut entraîner."""
    f = capteurs.fiche(ROOT)
    gpu = vd.carte_graphique()
    if gpu:
        f["carte_go"] = round(gpu[0] / 1000, 1)
    return {"fiche": f, "maxi": _plafond(f.get("ram_go", 0) * 1073.74, gpu[0] if gpu else None)}


def machines_distantes(_=None):
    locaux = {m["nom"].lower() for m in gm.lister()}
    etats = [dict(e) for e in distant.suivi.lire()["machines"]]
    if distant.finis(etats) or any(e.get("morts") for e in etats):     # prêt : il arrive tout seul ; mort : on le dit
        threading.Thread(target=distant.rapatrier_tout, args=(etats, gm.MODELES, gm.choisir_teinte), daemon=True).start()
    travaux = distant.travaux()
    for e in etats:
        a_moi = {t["nom"]: t for t in travaux if t["cible"] == e["cible"]}
        # un modèle en cours d'entraînement, ou interrompu, n'est pas encore à copier ; les miens arrivent seuls
        e["a_recuperer"] = [n for n in e.get("modeles") or [] if n.lower() not in locaux
                            and (e["etat"] == "aucun" or n != e.get("modele"))
                            and (n not in a_moi or (e["cible"], n) in distant.echecs)]
        a_moi_rates = [n for n in a_moi if (e["cible"], n) in distant.echecs]
        e["a_recuperer"] += [n for n in a_moi_rates if n in (e.get("modeles") or []) and n not in e["a_recuperer"]]
        e["attendus"] = sorted(a_moi)
        morts = [(n, r) for (c, n), r in list(distant.perdus.items()) if c == e["cible"]]
        e["echecs"] = [f"{n} : {language.traduire(distant.echecs[e['cible'], n])}" for n in a_moi_rates]
        arrete = language.traduire("l'entraînement s'est arrêté avant de rien enregistrer.")
        e["echecs"] += [f"{n} : {arrete} {r}".strip() for n, r in morts]
        f = e.get("fiche") or {}
        if f.get("ram_go") and f.get("carte") in ("cpu", "mps"):   # la mémoire d'une carte distante n'est pas connue
            ram = f["ram_go"] * 1073.74
            e["maxi"] = _plafond(ram, ram * 0.6 if f["carte"] == "mps" else None)
    return {"machines": etats}


def _nom_libre(nom):
    if not gm.nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if (os.path.exists(os.path.join(gm.MODELES, nom)) or nom.lower() in (m["nom"].lower() for m in gm.lister())
            or nom.lower() in distant.reserves()):
        raise ValueError("Ce nom est déjà pris.")


_envois = {}            # un seul lancement à la fois par machine : deux clics ne font pas deux envois


def agir_a_distance(d):
    """Tout ce que la page demande à une autre machine enregistrée."""
    d = d or {}
    cible, action, nom = str(d.get("cible") or ""), str(d.get("action") or ""), str(d.get("nom") or "").strip()
    distant.machine(cible)
    if action not in ("train", "sft"):
        return _agir_a_distance(d, cible, action, nom)
    verrou = _envois.setdefault(cible, threading.Lock())
    if not verrou.acquire(blocking=False):
        raise ValueError("Un envoi vers cette machine est déjà en cours.")
    try:
        return _agir_a_distance(d, cible, action, nom)
    finally:
        verrou.release()


def _agir_a_distance(d, cible, action, nom):
    if action == "journal":
        return distant.journal(cible)
    reponse = {}
    if action == "train":
        _nom_libre(nom)
        donnees = str(d.get("donnees") or "")
        taille = str(d.get("taille") or "")
        if taille not in estimation.TAILLES:
            raise ValueError("Taille inconnue.")
        if donnees.startswith("la:"):                      # textes déjà sur la machine, vérifiés là-bas
            distant.lancer(cible, nom, taille, sur_machine=donnees[3:], teinte=d.get("teinte"), garder=d.get("garder"))
        else:
            if donnees not in (s["fichier"] for s in estimation.sources()):
                raise ValueError("Télécharge d'abord des textes (page Données), puis choisis-les.")
            chemin = os.path.join(ROOT, *donnees.split("/"))
            if d.get("mes_textes"):
                chemin = custom_data.melanger(donnees, nom)
            distant.lancer(cible, nom, taille, chemin, teinte=d.get("teinte"), garder=d.get("garder"))
    elif action == "sft":
        _nom_libre(nom)
        base = str(d.get("base") or "")
        if base not in (m["nom"] for m in gm.lister() if not m["affine"]):
            raise ValueError("Modèle de base introuvable.")
        exemples = os.path.join(DATASETS, _nom_fichier(str(d.get("donnees") or "")))
        if not os.path.isfile(exemples):
            raise ValueError("Fichier d'exemples introuvable.")
        try:
            etapes = max(0, min(int(d.get("etapes") or 0), 1_000_000))
        except (TypeError, ValueError):
            raise ValueError("Nombre d'étapes invalide.")
        distant.affiner(cible, nom, os.path.join(gm.MODELES, base), exemples, etapes, teinte=d.get("teinte"),
                        garder=d.get("garder"))
    elif action == "textes":
        return {"ok": True, **distant.textes(cible)}
    elif action == "download":
        try:
            mo = int(d.get("mo") or 0)
        except (TypeError, ValueError):
            mo = 0
        if not 1 <= mo <= 20_000:
            raise ValueError("Taille inconnue.")
        distant.telecharger(cible, str(d.get("source") or ""), mo)
    elif action == "forget":
        distant.oublier(cible)
    elif action in ("resume", "fetch"):
        if not gm.nom_modele_valide(nom):
            raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
        if action == "fetch":
            distant.recuperer_demande(cible, nom, gm.MODELES, gm.choisir_teinte)
        else:
            distant.ordonner(cible, action, nom)
    else:
        distant.ordonner(cible, action)
    threading.Thread(target=distant.suivi.verifier, daemon=True).start()
    return {"ok": True, **reponse}


def chercher_machines(_=None):
    return {"trouvees": distant.chercher()}


def _dans_une_fenetre(*args):
    """Lance « wishai … » dans une fenêtre où l'utilisateur tape le mot de passe : l'application ne le voit jamais."""
    python = sys.executable.replace("pythonw.exe", "python.exe")
    commande = [python, os.path.join(ROOT, "scripts", "cli.py"), *args]
    if os.name == "nt":
        attendre = "import subprocess, sys; subprocess.call(sys.argv[1:]); input(chr(10) + 'Entree / Enter')"
        subprocess.Popen([python, "-c", attendre, *commande], cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE)
        return {"ok": True, "ouvert": True}
    return {"ok": True, "ouvert": False, "commande": "wishai " + " ".join(args)}


def ajouter_machine(d):
    """Installe WishAI sur une machine du réseau."""
    cible = str((d or {}).get("cible") or "").strip()
    if not distant.cible_valide(cible):
        raise ValueError("Destination attendue : utilisateur@machine")
    return _dans_une_fenetre("install", cible, "--follow")


def wifi_machine(d):
    """Règle une machine enregistrée pour qu'elle revienne seule sur le Wi-Fi."""
    cible = str((d or {}).get("cible") or "")
    distant.machine(cible)
    return _dans_une_fenetre("remote", "wifi", cible)


def catalogue(_=None):
    """Les sources de textes qu'une autre machine peut télécharger elle-même."""
    sys.path.insert(0, os.path.join(ROOT, "scripts")) if os.path.join(ROOT, "scripts") not in sys.path else None
    import cli

    return {"sources": [{"id": s["id"], "nom": s["nom"]} for s in cli.toutes_les_sources("perso")
                        if s["telechargeable"] and "/" not in s["nom"]]}      # le catalogue choisi, pas tout Hugging Face


GET = {"/api/app/device": ce_pc, "/api/app/machines": machines_distantes, "/api/app/machines-find": chercher_machines,
       "/api/app/catalogue": catalogue, "/api/app/models": modeles, "/api/app/datasets": datasets, "/api/app/status": statut,
       "/api/app/options": options, "/api/app/texts": textes,
       "/api/app/sources": sources_info, "/api/app/settings": reglages_generaux}
POST = {"/api/app/remote": agir_a_distance, "/api/app/machines-add": ajouter_machine, "/api/app/machines-wifi": wifi_machine, "/api/app/rename": renommer, "/api/app/open-folder": ouvrir_dossier, "/api/app/delete": supprimer, "/api/app/dataset": enregistrer_dataset,
        "/api/app/sft": lancer_sft, "/api/app/first": premier_modele, "/api/app/stop": arreter,
        "/api/app/continue": continuer, "/api/app/keep": garder_etat,
        "/api/app/pause": pause, "/api/app/estimate": estimer, "/api/app/text-delete": supprimer_texte, "/api/app/resume": reprendre,
        "/api/app/chat": chat, "/api/app/background": arriere_plan, "/api/app/words": _carte_mots,
        "/api/app/duplicate": dupliquer, "/api/app/export": exporter_ia, "/api/app/export-open": ouvrir_export,
        "/api/app/settings": regler, "/api/app/my-text": ajouter_texte}
