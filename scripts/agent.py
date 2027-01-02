"""wishai agent : les seules actions qu'un autre PC peut demander à cette machine par SSH.

La clé posée par « wishai install --follow » ne peut lancer que cette commande. Rien n'est passé
à un terminal : l'action est choisie dans une liste, les noms sont vérifiés.
"""

import gzip
import hashlib
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time

import model_manager as gm
from core import capteurs, distant, estimation, locks
from core import licenses as lic

ROOT = gm.ROOT
PROTOCOLE = 1
ACTIONS = ("status", "journal", "train", "sft", "base", "put", "stop", "pause", "unpause", "resume", "fetch", "purge",
           "data", "download")
TAILLES = ("NANO", "SMALL", "MINI", "MEDIUM", "LARGE")
MAX_TEXTES = 500_000_000
_SOURCE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")


def _systeme(nom):
    return os.path.join(ROOT, "system", nom)


def demande(argv, original):
    """(action, arguments). Avec la clé restreinte, la commande voulue arrive dans SSH_ORIGINAL_COMMAND."""
    mots = shlex.split(original) if original else ["agent", *argv]
    if "agent" in mots:
        mots = mots[mots.index("agent") + 1:]
    elif "status" in mots:                      # ancienne application : « wishai status --json »
        mots = ["status"]
    else:
        mots = []
    if not mots or mots[0] not in ACTIONS:
        raise ValueError("Action refusée.")
    return mots[0], mots[1:]


def _nom(args):
    if len(args) != 1 or not gm.nom_modele_valide(args[0]):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    return args[0]


def _lancement():
    try:
        with open(_systeme("distant.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _lire(nom):
    try:
        with open(_systeme(nom), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _noter(nom, valeur):
    provisoire = _systeme(nom) + ".nouveau"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump(valeur, f)
    os.replace(provisoire, _systeme(nom))          # jamais de fichier à moitié écrit


MARQUE = "distant.id"        # posé dans le dossier d'un modèle : la preuve que c'est bien celui créé pour le PC
_JETON = re.compile(r"[0-9a-f]{16}")


def _marque(dossier):
    try:
        with open(os.path.join(dossier, MARQUE), encoding="ascii") as f:
            return f.read(40).strip()
    except (OSError, ValueError):
        return None


def _jeton(r):
    jeton = r.get("jeton") or secrets.token_hex(8)
    if not isinstance(jeton, str) or not _JETON.fullmatch(jeton):
        raise ValueError("Demande illisible.")
    return jeton


def _en_vie(nom):
    """L'entraînement de « nom », lancé d'ici, a-t-il encore son processus ?"""
    import psutil

    lancement = _lancement()
    if not nom or lancement.get("nom") != nom:
        return False
    try:
        return bool({"train", "sft", "resume"} & set(psutil.Process(lancement["pid"]).cmdline()))
    except (KeyError, TypeError, ValueError, psutil.Error, OSError):
        return False


def _avorte(nom, courant=None):
    """Demandé par le PC, mais mort sans modèle ni point de reprise : ni fini, ni reprenable."""
    dossier = os.path.join(gm.MODELES, nom)
    return (_lances().get(nom, {}).get("genre") in ("modele", "sft") and not _en_vie(nom)
            and not (nom == courant and locks.entrainement_en_cours())
            and not gm.fichier_modele(dossier)                      # des poids, même partiels, ne se jettent pas
            and not any(os.path.isfile(os.path.join(dossier, f))
                        for f in ("checkpoint.pt", "best_model.pt", "dernier.pt")))


def _morts(courant):
    """Les travaux du PC morts avant d'avoir rien enregistré, avec la fin du journal quand on l'a."""
    verrou = locks._prendre(_systeme("distant.lock"))
    if not verrou:                    # un envoi est en cours : son entraînement n'a pas encore commencé
        return {}
    try:
        morts = {}
        for nom, v in _lances().items():
            if not _avorte(nom, courant):
                continue
            raison = ""
            if _lancement().get("nom") == nom:
                try:
                    with open(_systeme("distant_train.log"), encoding="utf-8", errors="replace") as f:
                        raison = " ".join(f.read()[-2000:].split())[-200:]
                except OSError:
                    pass
            morts[nom] = {"jeton": v.get("jeton"), "raison": raison}
        return morts
    finally:
        verrou.close()


def _lances():
    """Ce que le PC a fait créer ici : la seule chose qu'il a le droit de faire supprimer."""
    return _lire("distant_modeles.json")


def _telechargement():
    d = _lire("distant_download.json")
    if not d:
        return None
    try:
        import psutil

        en_cours = "download" in psutil.Process(d["pid"]).cmdline()
    except Exception:
        en_cours = False
    dernier = ""
    try:
        with open(_systeme("distant_download.log"), encoding="utf-8", errors="replace") as f:
            dernier = next((l.strip() for l in reversed(f.read()[-2000:].splitlines()) if l.strip()), "")[-160:]
    except OSError:
        pass
    return {"id": d.get("id"), "en_cours": en_cours, "dernier": dernier}


def etat(status):
    """L'état de l'entraînement (celui de « wishai status ») et ce que cette machine sait faire."""
    d = dict(status)
    if d.get("statut") == "préparation":
        d["modele"] = _lancement().get("nom") or d.get("modele")
    journal = gm._lire_json(os.path.join(gm.MODELES, str(d.get("modele")), "log_active.json")) or {}
    fiche = capteurs.fiche(ROOT)
    d.update(carte=fiche["carte"], fiche=fiche, hote=socket.gethostname(), disque_go=fiche["disque_libre_go"],
             genre=_lances().get(d.get("modele"), {}).get("genre") or ("sft" if journal.get("mode") == "sft" else "modele"),
             modeles=sorted(m["nom"] for m in gm.lister()),
             jetons={n: j for n in (os.listdir(gm.MODELES) if os.path.isdir(gm.MODELES) else [])
                     if (j := _marque(os.path.join(gm.MODELES, n)))},
             parametres=(journal.get("hyperparams") or {}).get("nb_params"),
             eta=journal.get("eta_secondes"),
             phrase=" ".join(str(((journal.get("steps") or [{}])[-1]).get("exemple") or "").split())[:120],
             reprenable=any(i["nom"] == d.get("modele") for i in gm.inacheves()),
             inacheves=sorted(i["nom"] for i in gm.inacheves() if i["nom"] in _lances() and not _en_vie(i["nom"])),
             morts=_morts(d.get("modele")),
             telechargement=_telechargement())
    return d


def journal_suivi(status):
    """Le journal de l'entraînement, pour la page de suivi du PC. Rien de plus que ce que « fetch » donne déjà."""
    import psutil

    preparation = status.get("statut") == "préparation"
    nom = (_lancement().get("nom") if preparation else None) or status.get("modele")
    d = gm._lire_json(os.path.join(gm.MODELES, str(nom), "log_active.json")) or {}
    # En préparation, le journal trouvé peut être celui d'un essai précédent : seul un processus vivant fait foi
    if preparation and not (d.get("pid") and psutil.pid_exists(d["pid"])):
        d = {}
    if d:
        en_cours = bool(status.get("en_cours"))
        d = {**d, "nom_modele": nom, "temp": status.get("temp"),
             "age": 0 if en_cours else max(0, time.time() - (d.get("last_update") or 0))}
        if not en_cours and status.get("statut") == "interrompu":
            d["status"] = "interrompu"
    return {"journal": d or None, "modele": nom, "en_cours": bool(status.get("en_cours")), "preparation": preparation}


def _lancer(nom, args, jeton=None):
    """Détache « wishai … » et attend qu'il tienne le verrou, pour ne pas échouer en silence."""
    journal = _systeme("distant_train.log")
    eveil = ["caffeinate", "-i"] if sys.platform == "darwin" else []      # un Mac ne doit pas s'endormir
    with open(journal, "wb") as sortie:
        proc = subprocess.Popen([*eveil, sys.executable, "-u", os.path.join(ROOT, "scripts", "cli.py"), *args],
                                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=sortie, stderr=subprocess.STDOUT,
                                start_new_session=True,
                                env={**os.environ, "PYTHONUTF8": "1", "WISHAI_SANS_NOTIF": "1",
                                     **({"WISHAI_JETON": jeton} if jeton else {})})
    _noter("distant.json", {"nom": nom, "pid": proc.pid})
    for _ in range(180):
        if proc.poll() is not None:
            break
        if locks.entrainement_en_cours():
            return {"modele": nom}
        time.sleep(0.5)
    if proc.poll() is None:
        return {"modele": nom}
    with open(journal, encoding="utf-8", errors="replace") as f:
        raise ValueError("L'entraînement n'a pas démarré : " + " ".join(f.read().split())[-300:])


def _libre(nom):
    _nom([nom])
    if locks.entrainement_en_cours():
        raise ValueError("Un entraînement est déjà en cours. Attends la fin ou arrête-le.")
    reste = os.path.join(gm.MODELES, nom)
    if os.path.isdir(reste) and _avorte(nom):      # un essai mort avant le premier point de reprise libère son nom
        _retirer(reste)
    if nom.lower() in (m["nom"].lower() for m in gm.lister()) or os.path.exists(os.path.join(gm.MODELES, nom)):
        raise ValueError(f"Une IA « {nom} » existe déjà. Choisis un autre nom.")


def _place(octets):
    if shutil.disk_usage(ROOT).free < octets + 500_000_000:
        raise ValueError("Pas assez de place sur le disque de cette machine.")


class _Flux:
    """L'envoi du PC : une liaison coupée ne doit pas garder le verrou de la machine pendant des heures."""

    def __init__(self, flux, delai=120):
        import signal

        self.flux, self.delai, self.signal = flux, delai, signal
        signal.signal(signal.SIGALRM, self._coupe)

    def _coupe(self, *_):
        raise ValueError("La liaison avec le PC s'est coupée pendant l'envoi.")

    def _lire(self, methode, *args):
        self.signal.alarm(self.delai)
        try:
            return getattr(self.flux, methode)(*args)
        finally:
            self.signal.alarm(0)

    def read(self, *args):
        return self._lire("read", *args)

    def read1(self, *args):
        return self._lire("read1", *args)

    def readline(self, *args):
        return self._lire("readline", *args)

    def __getattr__(self, nom):
        return getattr(self.flux, nom)


def _entree():
    import signal

    return _Flux(sys.stdin.buffer) if hasattr(signal, "SIGALRM") else sys.stdin.buffer


def _entete(entree):
    try:
        r = json.loads(entree.readline(10_000))
        if not isinstance(r, dict):
            raise ValueError
        return r
    except ValueError:
        raise ValueError("Demande illisible.")


def _recevoir_textes(entree, r, nom):
    """Les textes déjà présents ici, ou ceux que le PC envoie (vérifiés par leur empreinte)."""
    sur_place = r.get("fichier")
    if sur_place:
        if sur_place not in (s["fichier"] for s in estimation.sources()) and not _exemples(sur_place):
            raise ValueError("Fichier de textes introuvable.")
        return os.path.join(ROOT, *sur_place.split("/")), False
    try:
        octets, empreinte, ext = int(r["octets"]), r["sha256"], r.get("ext", ".txt")
    except (ValueError, KeyError, TypeError):
        raise ValueError("Demande illisible.")
    if ext not in (".txt", ".json", ".jsonl"):
        raise ValueError("Demande illisible.")
    if not 0 < octets <= MAX_TEXTES:
        raise ValueError("Pas assez de place sur le disque de cette machine.")
    _place(octets * 3)
    dossier = os.path.join(ROOT, "data", "distant")
    os.makedirs(dossier, exist_ok=True)
    chemin, somme, recu = os.path.join(dossier, nom + ext), hashlib.sha256(), 0
    try:
        with gzip.GzipFile(fileobj=entree) as source, open(chemin, "wb") as cible:
            while bloc := source.read(1 << 20):
                recu += len(bloc)
                if recu > octets:
                    break
                somme.update(bloc)
                cible.write(bloc)
    except (OSError, EOFError):
        recu = -1
    if recu != octets or somme.hexdigest() != empreinte:
        os.remove(chemin)
        raise ValueError("Textes reçus incomplets : réessaie.")
    return chemin, True


def _exemples(chemin):
    """Les fichiers d'exemples pour l'affinage : data/datasets, examples ou data/mes_textes."""
    parties = str(chemin).split("/")
    return (parties[:2] in (["data", "datasets"], ["data", "distant"]) or parties[:1] == ["examples"]) and ".." not in parties \
        and os.path.isfile(os.path.join(ROOT, *parties))


def _effacer_ordres():
    for f in ("stop", "sft_stop", "pause"):
        if os.path.exists(_systeme(f)):
            os.remove(_systeme(f))


def entrainer(entree):
    """entree : une ligne JSON de réglages, puis les textes compressés."""
    r = _entete(entree)
    try:
        nom, taille, pas = r["nom"], r["taille"], int(r.get("etapes") or 0)
    except (ValueError, KeyError, TypeError):
        raise ValueError("Demande illisible.")
    if taille not in TAILLES or not 0 <= pas <= 10_000_000:
        raise ValueError("Demande illisible.")
    jeton = _jeton(r)
    with locks.exclusif(_systeme("distant.lock")):       # deux demandes à la fois ne se mélangent pas
        _libre(nom)
        chemin, envoye = _recevoir_textes(entree, r, nom)
        _effacer_ordres()
        _noter("distant_modeles.json", {**_lances(), nom: {"genre": "modele", "jeton": jeton,
                                                          "textes": chemin if envoye else None}})
        args = ["train", nom, "--size", taille, "--data", chemin, "--no-compile"]
        return _lancer(nom, args + (["--steps", str(pas)] if pas else []), jeton)


def affiner(entree):
    r = _entete(entree)
    try:
        nom, base, pas = r["nom"], r["base"], int(r.get("etapes") or 0)
    except (ValueError, KeyError, TypeError):
        raise ValueError("Demande illisible.")
    if not 0 <= pas <= 1_000_000:
        raise ValueError("Demande illisible.")
    jeton = _jeton(r)
    with locks.exclusif(_systeme("distant.lock")):
        _libre(nom)
        if base not in (m["nom"] for m in gm.lister()):
            raise ValueError("Modèle de base introuvable.")
        chemin, envoye = _recevoir_textes(entree, r, nom)
        _effacer_ordres()
        _noter("distant_modeles.json", {**_lances(), nom: {"genre": "sft", "base": base, "jeton": jeton,
                                                          "textes": chemin if envoye else None}})
        return _lancer(nom, ["sft", base, "--data", chemin, "--name", nom] + (["--steps", str(pas)] if pas else []), jeton)


def base_presente(args):
    """base NOM EMPREINTE : un modèle d'ici a-t-il exactement les mêmes poids ?"""
    if len(args) != 2:
        raise ValueError("Demande illisible.")
    nom = _nom(args[:1])
    for candidat in (nom, nom + "-pc"):
        if distant.empreinte_poids(os.path.join(gm.MODELES, candidat)) == args[1]:
            return {"present": candidat}
    return {"present": None}


def recevoir_base(entree):
    """put : le modèle à affiner, envoyé par le PC. Rien d'existant n'est remplacé."""
    r = _entete(entree)
    nom = _nom([str(r.get("nom"))])
    libre = next((c for c in (nom, nom + "-pc", nom + "-pc2", nom + "-pc3")
                  if not os.path.exists(os.path.join(gm.MODELES, c))), None)
    if not libre:
        raise ValueError(f"Une IA « {nom} » existe déjà. Choisis un autre nom.")
    octets = int(r.get("octets") or 0)
    _place(octets * 2)
    os.makedirs(gm.MODELES, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    dossier = os.path.join(gm.MODELES, libre)
    jeton = secrets.token_hex(8)
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "data"), prefix=".recu-") as temporaire:
        partiel = os.path.join(temporaire, "m")
        os.mkdir(partiel)
        distant.extraire(entree, partiel, max_octets=octets)
        if distant.empreinte_poids(partiel) != r.get("sha256"):
            raise ValueError("Textes reçus incomplets : réessaie.")
        with open(os.path.join(partiel, MARQUE), "w", encoding="ascii") as f:
            f.write(jeton)
        os.replace(partiel, dossier)
    _noter("distant_modeles.json", {**_lances(), libre: {"genre": "base", "jeton": jeton, "sha256": r.get("sha256")}})
    return {"modele": libre}


def _retirer(dossier):
    """Efface les fichiers d'un modèle ; ce que quelqu'un d'autre a ajouté dans le dossier reste."""
    for f in (*distant.FICHIERS_MODELE, MARQUE, "checkpoint.pt", "log_train.txt", "wishai.json",
              "reprise.json", "couleur.json", "distant.id"):
        chemin = os.path.join(dossier, f)
        if os.path.isfile(chemin):
            os.remove(chemin)
    if not os.listdir(dossier):
        os.rmdir(dossier)


def _textes_encore_utiles(textes, lances):
    fichier = os.path.basename(textes)
    if any(v.get("textes") == textes for v in lances.values()):
        return True
    for nom in os.listdir(gm.MODELES) if os.path.isdir(gm.MODELES) else []:
        try:
            with open(os.path.join(gm.MODELES, nom, "log_active.json"), encoding="utf-8") as f:
                if fichier in f.read():
                    return True
        except (OSError, ValueError):
            pass
    return False


def supprimer_copie(args):
    """purge NOM EMPREINTE : seulement ce que le PC a fait créer ici, et dont il a prouvé avoir la copie."""
    if len(args) != 2:
        raise ValueError("Demande illisible.")
    nom, empreinte = _nom(args[:1]), args[1]
    lances = _lances()
    dossier = os.path.join(gm.MODELES, nom)
    if not os.path.exists(dossier):
        return {"supprime": True}
    if nom not in lances or not lances[nom].get("jeton") or _marque(dossier) != lances[nom]["jeton"]:
        raise ValueError("Ce modèle n'a pas été créé depuis le PC : il reste sur la machine.")
    # un autre entraînement lancé par le PC ne gêne pas, sauf s'il part de ce modèle
    courant = _lancement().get("nom")
    if locks.entrainement_en_cours() and (not _en_vie(courant) or nom == courant
                                          or lances.get(courant, {}).get("base") == nom):
        raise ValueError("Un entraînement est déjà en cours. Attends la fin ou arrête-le.")
    if distant.empreinte_poids(dossier) != empreinte:
        raise ValueError("La copie du PC ne correspond pas : rien n'est supprimé.")
    fiche = lances.pop(nom)
    _retirer(dossier)
    base = fiche.get("base")
    info = lances.get(base) or {}
    if base and info.get("genre") == "base" and not any(v.get("base") == base for v in lances.values()):
        lances.pop(base)
        chemin = os.path.join(gm.MODELES, base)          # seulement s'il est toujours celui que le PC a envoyé
        if _marque(chemin) == info.get("jeton") and distant.empreinte_poids(chemin) == info.get("sha256"):
            _retirer(chemin)
    textes = fiche.get("textes")
    if textes and not _textes_encore_utiles(textes, lances):
        dossier_textes, fichier = os.path.split(textes)
        for f in (textes, os.path.join(dossier_textes, f"bpe_cache_{fichier}.pt")):
            if os.path.isfile(f):
                os.remove(f)
    _noter("distant_modeles.json", lances)
    return {"supprime": True}


def lister_textes():
    return {"textes": estimation.sources(), "telechargement": _telechargement()}


def telecharger(args):
    """download SOURCE MO : une source du catalogue, jamais une adresse libre."""
    if len(args) != 2 or not _SOURCE.fullmatch(args[0]) or not args[1].isdigit() or not 1 <= int(args[1]) <= 20_000:
        raise ValueError("Demande illisible.")
    source, mo = args[0], int(args[1])
    if not lic.autorisee(source, "perso"):
        raise ValueError("Source refusée : inconnue, sans licence vérifiée ou incompatible avec cet usage.")
    if (_telechargement() or {}).get("en_cours"):
        raise ValueError("Un téléchargement est déjà en cours sur cette machine.")
    _place(mo * 3_000_000)
    with open(_systeme("distant_download.log"), "wb") as sortie:
        proc = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "scripts", "cli.py"), "download", source,
                                 "--mo", str(mo)], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=sortie,
                                stderr=subprocess.STDOUT, start_new_session=True,
                                env={**os.environ, "PYTHONUTF8": "1", "WISHAI_SANS_NOTIF": "1"})
    _noter("distant_download.json", {"id": source, "pid": proc.pid})
    return {"source": source}


def arreter(status):
    if not status.get("en_cours"):
        return {}
    import psutil

    nom = _lancement().get("nom") or status.get("modele")
    pid = (gm._lire_json(os.path.join(gm.MODELES, str(nom), "log_active.json")) or {}).get("pid")
    # Un journal peu bavard (machine lente) ressemble à une préparation : si son processus vit, arrêt propre
    if status.get("statut") == "préparation" and not (pid and psutil.pid_exists(pid)):
        import signal

        try:
            p = psutil.Process(_lancement()["pid"])
            if {"train", "sft", "resume"} & set(p.cmdline()):
                os.killpg(p.pid, signal.SIGTERM)
        except (KeyError, TypeError, psutil.Error, OSError):
            raise ValueError("Impossible d'arrêter la préparation.")
        return {}
    for f in ("stop", "sft_stop"):
        with open(_systeme(f), "w", encoding="utf-8") as sortie:
            sortie.write("stop")
    if os.path.exists(_systeme("pause")):
        os.remove(_systeme("pause"))
    return {}


def envoyer_modele(nom, sortie):
    dossier = os.path.join(gm.MODELES, nom)
    presents = [f for f in distant.FICHIERS_MODELE if os.path.isfile(os.path.join(dossier, f))]
    if "modele.safetensors" in presents and "modele.pt" in presents:
        presents.remove("modele.pt")
    if not any(f.startswith("modele.") for f in presents):
        raise ValueError(f"Modèle introuvable : {nom}. Voir : wishai list")
    with tarfile.open(fileobj=sortie, mode="w|gz") as tf:
        for f in presents:
            tf.add(os.path.join(dossier, f), arcname=f)
    sortie.flush()


def repondre(argv, lire_status):
    """Écrit une réponse JSON (ou l'archive d'un modèle) et renvoie le code de sortie."""
    original = os.environ.get("SSH_ORIGINAL_COMMAND", "")
    action = None
    try:
        action, args = demande(argv, original)
        if action == "status":
            d = etat(lire_status())
        elif action == "journal":
            d = journal_suivi(lire_status())
        elif action == "train":
            d = entrainer(_entree())
        elif action == "sft":
            d = affiner(_entree())
        elif action == "base":
            d = base_presente(args)
        elif action == "put":
            d = recevoir_base(_entree())
        elif action == "purge":
            d = supprimer_copie(args)
        elif action == "data":
            d = lister_textes()
        elif action == "download":
            d = telecharger(args)
        elif action == "stop":
            d = arreter(lire_status())
        elif action in ("pause", "unpause"):
            if action == "pause":
                if not lire_status().get("en_cours"):
                    raise ValueError("Aucun entraînement en cours.")
                with open(_systeme("pause"), "w", encoding="utf-8") as f:
                    f.write("pause")
            elif os.path.exists(_systeme("pause")):
                os.remove(_systeme("pause"))
            d = {}
        elif action == "resume":
            if locks.entrainement_en_cours():
                raise ValueError("Un entraînement est déjà en cours. Attends la fin ou arrête-le.")
            nom = _nom(args)
            d = _lancer(nom, ["resume", nom])
        else:
            envoyer_modele(_nom(args), sys.__stdout__.buffer)
            return 0
        reponse, code = {"ok": True, **d}, 0
    except Exception as e:
        reponse, code = {"ok": False, "erreur": str(e)}, 1
    reponse.update(agent=PROTOCOLE, action=action, code=code)
    sys.__stdout__.write(json.dumps(reponse, ensure_ascii=False) + "\n")
    sys.__stdout__.flush()
    return code
