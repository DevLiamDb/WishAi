"""État des entraînements sur d'autres machines (Raspberry Pi, Mac), lu par SSH avec une clé.

Aucun mot de passe n'est gardé : system/machines.json ne contient que l'adresse et le chemin de la clé.
Un échec n'est jamais présenté comme « aucun entraînement ».
"""

import gzip
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import zlib

from core import locks

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FICHIER = os.path.join(ROOT, "system", "machines.json")
WISHAI = '"$HOME/.local/bin/wishai" agent'
_CIBLE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*@[A-Za-z0-9_][A-Za-z0-9_.-]*")
PERIODE = 30            # secondes entre deux vérifications
_ATTENTE_PAGE = 120     # plus personne ne regarde : on arrête d'appeler SSH
FICHIERS_MODELE = ("modele.safetensors", "modele.pt", "best_model.pt", "dernier.pt", "tokenizer.json",
                   "log_active.json")


def empreinte_poids(dossier):
    """SHA-256 des poids finaux d'un dossier de modèle, ou None."""
    for nom in ("modele.safetensors", "modele.pt"):
        chemin = os.path.join(dossier, nom)
        if os.path.isfile(chemin):
            somme = hashlib.sha256()
            with open(chemin, "rb") as f:
                while bloc := f.read(1 << 20):
                    somme.update(bloc)
            return somme.hexdigest()
    return None


def extraire(flux, dossier, max_octets=20_000_000_000):
    """Déballe une archive de modèle : seulement les fichiers attendus, jamais hors du dossier."""
    recu = 0
    try:
        with tarfile.open(fileobj=flux, mode="r|gz") as tf:
            for membre in tf:
                recu += membre.size
                if membre.name not in FICHIERS_MODELE or not membre.isfile() or recu > max_octets:
                    raise tarfile.TarError
                with tf.extractfile(membre) as source, open(os.path.join(dossier, membre.name), "wb") as f:
                    shutil.copyfileobj(source, f)
    except (tarfile.TarError, EOFError, OSError, gzip.BadGzipFile, zlib.error):
        raise ValueError("La copie du modèle a échoué.")


def machines():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            return [m for m in json.load(f) if _CIBLE.fullmatch(str(m.get("cible")))]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def _ecrire(liste):
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(liste, f, indent=2)


def enregistrer(cible, cle=None, hote=None):
    if not _CIBLE.fullmatch(cible):
        raise ValueError("Destination attendue : utilisateur@machine")
    ancienne = next((m for m in machines() if m["cible"] == cible), {})
    fiche = {"cible": cible, "cle": os.path.abspath(cle) if cle else ancienne.get("cle")}
    if hote or ancienne.get("hote"):
        fiche["hote"] = hote or ancienne["hote"]
    _ecrire([m for m in machines() if m["cible"] != cible] + [fiche])


def oublier(cible):
    restantes = [m for m in machines() if m["cible"] != cible]
    if len(restantes) == len(machines()):
        raise ValueError(f"Machine inconnue : {cible}")
    _ecrire(restantes)
    for t in travaux():
        if t["cible"] == cible:
            _noter_travail(retirer=t)


def cible_valide(cible):
    return bool(_CIBLE.fullmatch(cible))


def machine(cible):
    """Seules les machines enregistrées peuvent recevoir un ordre."""
    for m in machines():
        if m["cible"] == cible:
            return m
    raise ValueError(f"Machine inconnue : {cible}")


def _commande(m, suite, autre_adresse=None):
    commande = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4"]
    if m.get("cle"):
        commande += ["-o", "IdentitiesOnly=yes", "-i", m["cle"]]
    cible = m["cible"]
    if autre_adresse:          # l'adresse IP a changé : même machine, reconnue à sa clé d'hôte
        utilisateur, ancien = cible.split("@", 1)
        commande += ["-o", f"HostKeyAlias={ancien}", "-o", "StrictHostKeyChecking=yes"]
        cible = f"{utilisateur}@{autre_adresse}"
    return commande + [cible, " ".join([WISHAI, *(shlex.quote(x) for x in suite)])]


def _lancer(commande, limite=None, **options):
    """subprocess.run, avec en plus une taille maximale pour le fichier reçu."""
    if not limite:
        return subprocess.run(commande, **options)
    fin = time.monotonic() + options.pop("timeout")
    with subprocess.Popen(commande, **options) as p:
        while True:
            try:
                sortie, erreurs = p.communicate(timeout=0.5)
                return subprocess.CompletedProcess(commande, p.returncode, sortie, erreurs)
            except subprocess.TimeoutExpired:
                if os.fstat(options["stdout"].fileno()).st_size > limite or time.monotonic() > fin:
                    p.kill()
                    raise ValueError("La copie du modèle a échoué.")


def _ssh(m, suite, delai=30, limite=None, **kwargs):
    """Lance une action sur la machine ; essaie <nom>.local si son adresse ne répond plus."""
    options = dict(timeout=delai, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kwargs)
    if "stdin" not in options:
        options["stdin"] = subprocess.DEVNULL
    options.setdefault("stdout", subprocess.PIPE)
    r = _lancer(_commande(m, suite), limite, stderr=subprocess.PIPE, **options)
    hote = str(m.get("hote") or "").removesuffix(".local")
    # seulement si la connexion n'a pas eu lieu : un ordre arrivé ne doit pas partir deux fois
    injoignable = any(x in r.stderr for x in (b"ssh: connect to host", b"Could not resolve"))
    if r.returncode == 255 and injoignable and re.fullmatch(r"[A-Za-z0-9-]+", hote):
        for flux in (options.get("stdin"), options.get("stdout")):
            if hasattr(flux, "seek"):
                flux.seek(0)
        autre = _lancer(_commande(m, suite, f"{hote}.local"), limite, stderr=subprocess.PIPE, **options)
        if autre.returncode != 255:
            return autre
    return r


def _reponse(sortie):
    texte = (sortie or b"").decode("utf-8", "replace")
    return json.loads(next(l for l in reversed(texte.splitlines()) if l.startswith("{")))


HORS_LIGNE = "Appareil éteint ou hors ligne."
CLE_REFUSEE = "La machine refuse la connexion : relance l'installation depuis ce PC (wishai install … --follow)."


def interroger_toutes(liste=None):
    """Toutes les machines en même temps, avec peu d'attente : une machine éteinte ne bloque pas."""
    from concurrent.futures import ThreadPoolExecutor

    liste = machines() if liste is None else liste
    with ThreadPoolExecutor(max(1, len(liste))) as fils:
        return list(fils.map(lambda m: interroger(m, delai=12), liste))


def interroger(m, delai=30):
    """{"cible", "etat", …} : etat vaut en_cours, pause, preparation, aucun, interrompu, injoignable, cle ou erreur."""
    cible = m["cible"]
    try:
        r = _ssh(m, ["status"], delai=delai)
    except subprocess.TimeoutExpired:
        return {"cible": cible, "etat": "injoignable"}
    except OSError:
        return {"cible": cible, "etat": "erreur"}
    if r.returncode == 255:
        refus = b"Permission denied" in r.stderr
        return {"cible": cible, "etat": "cle" if refus else
                "erreur" if b"Host key verification failed" in r.stderr else "injoignable"}
    try:
        d = _reponse(r.stdout)
        if d["code"] != 0:
            raise ValueError
        en_cours, statut = bool(d["en_cours"]), str(d.get("statut") or "")
    except (StopIteration, ValueError, KeyError, TypeError):
        return {"cible": cible, "etat": "erreur"}
    if en_cours:
        etat = "preparation" if statut == "préparation" else "pause" if statut.startswith(("pause", "arret")) else "en_cours"
    else:
        etat = "interrompu" if statut == "interrompu" else "aucun"
    # Sans « agent », la machine a une ancienne version ou une ancienne clé : lecture seule
    return {"cible": cible, "etat": etat, "pilotable": "agent" in d,
            **{c: d.get(c) for c in ("modele", "etape", "etapes", "temp", "carte", "hote", "modeles", "reprenable",
                                     "genre", "fiche", "telechargement", "jetons",
                                     "parametres", "erreur", "eta", "phrase", "inacheves", "morts")}}


def _agir(cible, suite, delai=60, **kwargs):
    m = machine(cible)
    try:
        r = _ssh(m, suite, delai=delai, **kwargs)
    except subprocess.TimeoutExpired:
        raise ValueError(HORS_LIGNE)
    if r.returncode == 255:
        if b"Permission denied" in r.stderr or b"Host key verification failed" in r.stderr:
            raise ValueError(CLE_REFUSEE)          # un refus clair : le nom n'est pas réservé
        raise ValueError(HORS_LIGNE)
    try:
        d = _reponse(r.stdout)
        if d.get("agent") != 1 or d.get("action") != suite[0]:
            raise ValueError
    except (StopIteration, ValueError, TypeError):
        raise ValueError(f"Mets à jour la machine : wishai install {cible} --follow")
    if not d.get("ok"):
        raise ValueError(str(d.get("erreur") or "Action refusée."))
    return d


def ordonner(cible, action, nom=None):
    """pause, unpause, stop ou resume."""
    if action not in ("pause", "unpause", "stop", "resume"):
        raise ValueError("Action refusée.")
    return _agir(cible, [action] + ([nom] if action == "resume" else []), delai=150)


def journal(cible):
    return _agir(cible, ["journal"])


def textes(cible):
    return _agir(cible, ["data"])


def telecharger(cible, source, mo):
    return _agir(cible, ["download", str(source), str(int(mo))])


# ── Ce que le PC a lancé ailleurs, à rapatrier quand c'est fini ──────────
TRAVAUX = os.path.join(ROOT, "system", "distant_travaux.json")
_verrou_travaux = threading.Lock()


def travaux():
    try:
        with open(TRAVAUX, encoding="utf-8") as f:
            return [t for t in json.load(f) if isinstance(t, dict) and t.get("nom") and t.get("cible")]
    except (OSError, ValueError, TypeError):
        return []


def _noter_travail(travail=None, retirer=None):
    os.makedirs(os.path.dirname(TRAVAUX), exist_ok=True)
    with _verrou_travaux, locks.exclusif(TRAVAUX + ".lock"):      # l'application et le CLI écrivent ici
        liste = travaux()
        cle = travail or retirer
        liste = [t for t in liste if (t["cible"], t["nom"]) != (cle["cible"], cle["nom"])]
        with open(TRAVAUX + ".nouveau", "w", encoding="utf-8") as f:
            json.dump(liste + ([travail] if travail else []), f, indent=2)
        os.replace(TRAVAUX + ".nouveau", TRAVAUX)


def reserves():
    """Les noms des modèles attendus d'une autre machine : à ne pas réutiliser sur ce PC."""
    return {t["nom"].lower() for t in travaux()}


def _confier(travail, reglages, envoyer):
    """Le travail est noté avant l'envoi : si la liaison coupe, le modèle reviendra quand même.
    Le jeton relie ce travail au modèle créé là-bas : un homonyme n'est ni copié ni supprimé."""
    reglages["jeton"] = secrets.token_hex(8)
    travail = {**travail, "jeton": reglages["jeton"], "depuis": time.time()}
    perdus.pop((travail["cible"], travail["nom"]), None)
    _noter_travail(travail)
    try:
        return envoyer()
    except ValueError as e:
        if str(e) != HORS_LIGNE:        # refus clair : rien n'a démarré
            _noter_travail(retirer=travail)
        raise


def _envoyer(cible, action, reglages, textes_pc):
    """Réglages sur une ligne puis textes compressés, passés par un fichier : rien d'entier en mémoire."""
    with tempfile.TemporaryFile() as envoi:
        if textes_pc:
            somme, octets = hashlib.sha256(), 0
            with open(textes_pc, "rb") as f:
                while bloc := f.read(1 << 20):
                    somme.update(bloc)
                    octets += len(bloc)
            ext = os.path.splitext(textes_pc)[1].lower()
            reglages.update(octets=octets, sha256=somme.hexdigest(), ext=ext if ext in (".json", ".jsonl") else ".txt")
        envoi.write(json.dumps(reglages).encode() + b"\n")
        if textes_pc:
            with open(textes_pc, "rb") as f, gzip.GzipFile(fileobj=envoi, mode="wb", compresslevel=5) as zippe:
                shutil.copyfileobj(f, zippe)
        envoi.seek(0)
        return _agir(cible, [action], delai=3600, stdin=envoi)


def lancer(cible, nom, taille, textes_pc=None, etapes=0, sur_machine=None, teinte=None, garder=False):
    """Envoie les textes (ou désigne ceux de la machine) et démarre l'entraînement là-bas."""
    reglages = {"nom": nom, "taille": taille, "etapes": int(etapes or 0)}
    if sur_machine:
        reglages["fichier"] = sur_machine
    travail = {"cible": cible, "nom": nom, "genre": "modele", "teinte": teinte, "garder": bool(garder)}
    return _confier(travail, reglages,
                    lambda: _envoyer(cible, "train", reglages, None if sur_machine else textes_pc))


def affiner(cible, nom, dossier_base, exemples, etapes=0, teinte=None, garder=False):
    """Envoie le modèle de base (s'il manque là-bas) et les exemples, puis affine."""
    base = os.path.basename(os.path.normpath(dossier_base))
    somme = empreinte_poids(dossier_base)
    if not somme:
        raise ValueError("Modèle de base introuvable.")
    distante = _agir(cible, ["base", base, somme], delai=600).get("present")
    if not distante:
        presents = [f for f in ("modele.safetensors", "modele.pt", "tokenizer.json", "log_active.json")
                    if os.path.isfile(os.path.join(dossier_base, f))]
        if "modele.safetensors" in presents and "modele.pt" in presents:
            presents.remove("modele.pt")
        octets = sum(os.path.getsize(os.path.join(dossier_base, f)) for f in presents)
        with tempfile.TemporaryFile() as envoi:
            envoi.write(json.dumps({"nom": base, "sha256": somme, "octets": octets}).encode() + b"\n")
            with tarfile.open(fileobj=envoi, mode="w|gz") as tf:
                for f in presents:
                    tf.add(os.path.join(dossier_base, f), arcname=f)
            envoi.seek(0)
            distante = _agir(cible, ["put"], delai=3600, stdin=envoi)["modele"]
    travail = {"cible": cible, "nom": nom, "genre": "sft", "base": base, "teinte": teinte, "garder": bool(garder)}
    reglages = {"nom": nom, "base": distante, "etapes": int(etapes or 0)}
    return _confier(travail, reglages, lambda: _envoyer(cible, "sft", reglages, exemples))


def recuperer(cible, nom, modeles):
    """Copie un modèle entraîné là-bas dans model/ de ce PC, sans jamais en remplacer un."""
    m = machine(cible)
    destination = os.path.join(modeles, nom)
    if os.path.basename(nom) != nom or not nom.strip(". "):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if os.path.exists(destination):
        raise ValueError(f"Une IA « {nom} » existe déjà. Choisis un autre nom.")
    os.makedirs(modeles, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=modeles, prefix=".recu-") as temporaire:
        archive, dossier = os.path.join(temporaire, "m.tar.gz"), os.path.join(temporaire, "m")
        os.mkdir(dossier)
        with open(archive, "w+b") as sortie:
            r = _ssh(m, ["fetch", nom], delai=3600, limite=20 * 10**9, stdout=sortie)
        with open(archive, "rb") as f:
            if r.returncode:
                try:
                    erreur = str(_reponse(f.read(2000))["erreur"])
                except (StopIteration, ValueError, KeyError, TypeError):
                    erreur = "La copie du modèle a échoué."
                raise ValueError(erreur)
            extraire(f, dossier)
        if not empreinte_poids(dossier):
            raise ValueError("La copie du modèle a échoué.")
        os.replace(dossier, destination)
    return destination


def rapatrier(travail, modeles, teinter=None):
    """Copie le modèle fini sur ce PC puis, sauf demande contraire, le retire de la machine."""
    cible, nom = travail["cible"], travail["nom"]
    destination = os.path.join(modeles, nom)
    if travail.get("copie") and not os.path.isdir(destination):
        _noter_travail(retirer=travail)      # supprimé ou renommé ici depuis : on ne le recopie pas, on n'efface rien
        return
    if not travail.get("copie"):
        somme = empreinte_poids(destination)        # coupé juste après la copie : elle est peut-être déjà là
        if not (somme and _agir(cible, ["base", nom, somme], delai=600).get("present") == nom):
            recuperer(cible, nom, modeles)
        travail = {**travail, "copie": True}
        _noter_travail(travail)
        if travail.get("base"):                 # la base a pu porter un autre nom sur la machine
            chemin = os.path.join(destination, "log_active.json")
            try:
                with open(chemin, encoding="utf-8") as f:
                    journal = json.load(f)
                journal["modele_base"] = travail["base"]
                with open(chemin, "w", encoding="utf-8") as f:
                    json.dump(journal, f)
            except (OSError, ValueError):
                pass
        if teinter and travail.get("teinte") is not None:
            teinter(nom, travail["teinte"])
    if not travail.get("garder"):
        _agir(cible, ["purge", nom, empreinte_poids(destination)], delai=600)
    _noter_travail(retirer=travail)


def recuperer_demande(cible, nom, modeles, teinter=None):
    """Le bouton « Récupérer » : un modèle lancé d'ici suit le même chemin que la copie automatique."""
    travail = next((t for t in travaux() if (t["cible"], t["nom"]) == (cible, nom)), None)
    if travail:
        with _rapatriement:
            rapatrier(travail, modeles, teinter)
    else:
        recuperer(cible, nom, modeles)
    echecs.pop((cible, nom), None)


def _en_route(e, nom):
    """Encore en cours là-bas, ou coupé mais reprenable : il n'est pas fini."""
    return e.get("modele") == nom and (e.get("etat") in ("en_cours", "pause", "preparation") or bool(e.get("reprenable")))


def _jeton_present(e, t):
    return bool(t.get("jeton")) and (e.get("jetons") or {}).get(t["nom"]) == t["jeton"]


def finis(etats):
    """Les travaux dont le modèle est prêt sur sa machine."""
    par_cible = {e.get("cible"): e for e in etats}
    prets = []
    for t in travaux():
        e = par_cible.get(t["cible"]) or {}
        if not e.get("pilotable"):
            continue
        if t.get("copie") or (t["nom"] in (e.get("modeles") or []) and _jeton_present(e, t)
                              and not _en_route(e, t["nom"])):
            prets.append(t)
    return prets


def _oublier_les_morts(etats):
    """Un entraînement mort avant d'avoir rien enregistré : le dire, et rendre son nom."""
    par_cible = {e.get("cible"): e for e in etats}
    for t in travaux():
        mort = ((par_cible.get(t["cible"]) or {}).get("morts") or {}).get(t["nom"])
        if mort and not t.get("copie") and mort.get("jeton") == t.get("jeton") and time.time() - t.get("depuis", 0) > 120:
            perdus[t["cible"], t["nom"]] = mort.get("raison") or ""
            _noter_travail(retirer=t)


def _oublier_les_perdus(etats):
    """Un envoi coupé avant le démarrage ne doit pas réserver son nom pour toujours."""
    par_cible = {e.get("cible"): e for e in etats}
    for t in travaux():
        e = par_cible.get(t["cible"]) or {}
        if (e.get("pilotable") and not t.get("copie") and not _jeton_present(e, t) and e.get("modele") != t["nom"]
                and time.time() - t.get("depuis", 0) > 4000):       # un envoi dure une heure au plus
            _noter_travail(retirer=t)


_rapatriement = threading.Lock()
echecs = {}             # (cible, nom) → pourquoi la dernière copie automatique a échoué
reessai = {}            # (cible, nom) → pas de nouvelle copie automatique avant cette heure
perdus = {}             # (cible, nom) → fin du journal d'un entraînement mort sur la machine


def rapatrier_tout(etats, modeles, teinter=None):
    """Rapatrie tout ce qui est fini ; une seule fois à la fois. Renvoie les noms arrivés."""
    if not _rapatriement.acquire(blocking=False):
        return []
    arrives = []
    try:
        _oublier_les_morts(etats)
        _oublier_les_perdus(etats)
        for t in finis(etats):
            if time.time() < reessai.get((t["cible"], t["nom"]), 0):
                continue            # disque plein, liaison faible : pas un nouveau téléchargement toutes les 5 s
            try:
                rapatrier(t, modeles, teinter)
                arrives.append(t["nom"])
                echecs.pop((t["cible"], t["nom"]), None)
            except (ValueError, OSError, subprocess.TimeoutExpired) as e:
                echecs[t["cible"], t["nom"]] = str(e)
                reessai[t["cible"], t["nom"]] = time.time() + 300
    finally:
        _rapatriement.release()
    return arrives


def chercher():
    """Les machines du réseau local qui acceptent SSH. Seulement à la demande."""
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            ici = s.getsockname()[0]
        except OSError:
            return []
    trouvees = {}

    def essayer(ip):
        try:
            with socket.create_connection((ip, 22), timeout=1) as c:
                c.settimeout(2)
                trouvees[ip] = c.recv(100).decode("ascii", "replace").strip()
        except OSError:
            pass

    base = ici.rsplit(".", 1)[0]
    fils = [threading.Thread(target=essayer, args=(f"{base}.{i}",), daemon=True) for i in range(1, 255)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    try:
        arp = subprocess.run(["arp", "-a"], capture_output=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.decode("ascii", "replace")
    except (OSError, subprocess.TimeoutExpired):
        arp = ""
    raspberry = ("b8-27-eb", "dc-a6-32", "e4-5f-01", "d8-3a-dd", "2c-cf-67", "28-cd-c1", "88-a2-9e")
    resultat = []
    for ip, banniere in sorted(trouvees.items(), key=lambda x: int(x[0].rsplit(".", 1)[1])):
        ligne = next((l.lower().replace(":", "-") for l in arp.splitlines() if f"{ip} " in l or f"({ip})" in l), "")
        resultat.append({"ip": ip, "type": "Raspberry Pi" if any(m in ligne for m in raspberry) else banniere})
    return resultat


class Suivi:
    """Vérifie les machines en arrière-plan : la page ne patiente jamais sur SSH."""

    def __init__(self, periode=PERIODE):
        self.periode = periode
        self.etats = {}
        self.demande = 0.0
        self._fil = None
        self._verrou = threading.Lock()

    def verifier(self):
        resultats = {}
        fils = [threading.Thread(target=lambda m=m: resultats.__setitem__(m["cible"], interroger(m)), daemon=True)
                for m in machines()]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        maintenant = time.time()
        for cible, etat in resultats.items():
            ancien = self.etats.get(cible, {})
            etat["vu"] = maintenant if etat["etat"] not in ("injoignable", "cle", "erreur") else ancien.get("vu")
            # seulement si la machine est toujours enregistrée : une machine oubliée ne doit pas revenir
            fiche = next((f for f in machines() if f["cible"] == cible), None)
            if etat.get("hote") and fiche and fiche.get("hote") != etat["hote"]:
                enregistrer(cible, hote=etat["hote"])
        self.etats = resultats

    def _boucle(self):
        while time.monotonic() - self.demande < _ATTENTE_PAGE:
            self.verifier()
            time.sleep(self.periode)

    def lire(self):
        self.demande = time.monotonic()
        with self._verrou:
            if machines() and not (self._fil and self._fil.is_alive()):
                self._fil = threading.Thread(target=self._boucle, daemon=True)
                self._fil.start()
        return {"machines": [self.etats.get(m["cible"], {"cible": m["cible"], "etat": "attente"}) for m in machines()]}


suivi = Suivi()
