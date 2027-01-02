"""Lister, renommer et supprimer les modèles de model/.

    python src/model_manager.py renommer <ancien> <nouveau>
    python src/model_manager.py supprimer <nom>
    python src/model_manager.py dupliquer <nom> <copie>
"""

import ctypes
import json
import math
import os
import shutil
import sys
import time

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
sys.path.insert(0, SRC)

import custom_data
from core import fiche
from core.web_security import nom_modele_valide, chemin_dans

MODELES = os.path.join(ROOT, "model")


def _lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _ecrire_json(chemin, data):
    with open(chemin + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(chemin + ".tmp", chemin)


def _dossier(nom):
    if not nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    chemin = chemin_dans(MODELES, nom)
    if not chemin:
        raise ValueError("Nom invalide.")
    return chemin


TEINTES = (158, 174, 190, 212, 234, 256, 267, 278, 300, 318, 336)      # les mêmes que dans ui/common/common.js


def teinte(nom):
    """Couleur choisie pour cette IA, ou None : la page en attribue une."""
    t = (_lire_json(os.path.join(MODELES, nom, "couleur.json")) or {}).get("teinte")
    return t if t in TEINTES else None


def choisir_teinte(nom, valeur):
    if valeur is None:
        return
    if type(valeur) is not int or valeur not in TEINTES:
        raise ValueError("Couleur inconnue.")
    dossier = _dossier(nom)
    os.makedirs(dossier, exist_ok=True)
    _ecrire_json(os.path.join(dossier, "couleur.json"), {"teinte": valeur})


def erreur(log):
    """Erreur de l'état enregistré (le meilleur), à défaut celle du dernier test."""
    garde = (log.get("etat_garde") or {}).get("erreur")
    steps = log.get("steps") or []
    valeur = garde if garde is not None else steps[-1].get("val_loss") if steps else None
    # un entraînement qui a divergé écrit NaN, illisible pour la page
    return None if isinstance(valeur, float) and not math.isfinite(valeur) else valeur


def _processus_disparu(log):
    """Vrai si l'on est sûr que celui qui écrivait ce journal n'existe plus (coupure, plantage)."""
    try:
        import psutil
    except ImportError:
        return False
    ecrit = log.get("last_update", 0)
    if ecrit < psutil.boot_time():                   # écrit avant le démarrage du PC
        return True
    pid = log.get("pid")
    if not isinstance(pid, int):
        return False
    try:
        return psutil.Process(pid).create_time() > ecrit      # numéro repris par un autre programme
    except psutil.NoSuchProcess:
        return True
    except psutil.Error:
        return False


def _vivant(log):
    """Écrit à l'instant, ou en pause protection (le journal n'avance plus mais le processus attend)."""
    statut, age = str(log.get("status")), time.time() - log.get("last_update", 0)
    # après un arrêt critique, le moniteur relance un autre processus : seul l'âge compte alors
    if statut != "arret_critique" and _processus_disparu(log):
        return False
    if statut == "en cours":
        return age < 120
    return (statut.startswith("pause") or statut == "arret_critique" and log.get("mode") != "sft") and age < 1800


def noter_coupures():
    """Un entraînement coupé n'a pas pu l'écrire : sans ça, le tableau de bord le croit encore en route."""
    for nom in os.listdir(MODELES) if os.path.isdir(MODELES) else []:
        chemin = os.path.join(MODELES, nom, "log_active.json")
        log = _lire_json(chemin)
        if not isinstance(log, dict):
            continue
        statut = str(log.get("status"))
        if (statut == "en cours" or statut.startswith("pause")) and _processus_disparu(log):
            _ecrire_json(chemin, {**log, "status": "arrete"})


# Noms des exemples fournis jusqu'à la 1.6.0, encore notés dans les affinages interrompus
RENAMED_EXAMPLES = {"exemple.json": "example.json", "histoires.json": "stories.json"}


def migrate_examples(root=ROOT):
    """Jusqu'à la 1.6.0 le dossier s'appelait « exemples » : les fichiers de l'utilisateur suivent."""
    old, new = os.path.join(root, "exemples"), os.path.join(root, "examples")
    if not os.path.isdir(old):
        return
    os.makedirs(new, exist_ok=True)
    for name in os.listdir(old):
        source, target = os.path.join(old, name), os.path.join(new, name)
        if not os.path.exists(target):        # rien n'est jamais écrasé
            try:
                os.replace(source, target)
            except OSError:
                pass                          # fichier ouvert ailleurs : au prochain lancement
    try:
        if not os.listdir(old):
            os.rmdir(old)
    except OSError:
        pass                                      # dossier retenu par un autre programme


def fichier_modele(dossier):
    """Chemin du modèle final dans `dossier` : modele.safetensors (1.7+) ou modele.pt (1.6.x)."""
    for nom in ("modele.safetensors", "modele.pt"):
        chemin = os.path.join(dossier, nom)
        if os.path.isfile(chemin):
            return chemin
    return None


def chemin_local(chemin):
    """Un chemin lu dans un journal, sauf un partage réseau : l'ouvrir livrerait l'identifiant Windows."""
    return chemin if isinstance(chemin, str) and not chemin.replace("/", "\\").startswith("\\\\") else None


def inacheves():
    """IA interrompues avant la fin, qu'on peut reprendre : un checkpoint, pas de modèle final."""
    res = []
    for nom in sorted(os.listdir(MODELES)) if os.path.isdir(MODELES) else []:
        dossier = os.path.join(MODELES, nom)
        if (fichier_modele(dossier)
                or not os.path.isfile(os.path.join(dossier, "checkpoint.pt"))):
            continue
        log = _lire_json(os.path.join(dossier, "log_active.json")) or {}
        sft = log.get("mode") == "sft"
        if not sft and not os.path.isfile(os.path.join(dossier, "reprise.json")):
            continue
        donnees, chemin = log.get("dataset"), chemin_local(log.get("dataset_chemin"))
        if not (chemin and os.path.isfile(chemin)):        # un fichier resté en place garde son nom
            donnees = RENAMED_EXAMPLES.get(donnees, donnees)
        res.append({"nom": nom, "genre": "sft" if sft else "premier",
                    "etape": log.get("iteration_courante") or 0,
                    "etapes": (log.get("hyperparams") or {}).get("max_iters"),
                    "base": log.get("modele_base") if nom_modele_valide(log.get("modele_base")) else None, "donnees": donnees, "chemin": chemin,
                    "teinte": teinte(nom),
                    # écrit à l'instant : il tourne peut-être encore (autre fenêtre, ligne de commande)
                    "vivant": _vivant(log)})
    return res


def lister():
    res = []
    for nom in sorted(os.listdir(MODELES)) if os.path.isdir(MODELES) else []:
        dossier = os.path.join(MODELES, nom)
        poids = fichier_modele(dossier)
        if not poids:
            continue
        log = _lire_json(os.path.join(dossier, "log_active.json")) or {}
        fiche.ecrire(dossier, os.path.dirname(MODELES))
        tok = _lire_json(os.path.join(dossier, "tokenizer.json"))
        t2i = (tok or {}).get("token_vers_id") or {}
        assistant = (log.get("genre") != "texte"
                     and (log.get("preset") == "SFT" or "<|response|>" in t2i))
        steps = log.get("steps") or []
        res.append({
            "affine": log.get("mode") == "sft" or log.get("preset") == "SFT" or assistant,
            "fin": os.path.isfile(os.path.join(dossier, "dernier.pt")),   # l'état de la fin attend un choix
            "nom": nom,
            "type": "assistant" if assistant else "texte",
            "mo": round(os.path.getsize(poids) / 1e6, 1),
            "params": (log.get("hyperparams") or {}).get("nb_params"),
            "contexte": (log.get("hyperparams") or {}).get("block_size"),
            "erreur": erreur(log),
            "date": int(os.path.getmtime(poids)),
            "teinte": teinte(nom),
            "wishai": fiche.est_wishai(dossier),
        })
    return res


def _inscrire_nom(source, nouveau):
    """Écrit le nom dans les fichiers de l'IA (safetensors et/ou ancien .pt)."""
    st = os.path.join(source, "modele.safetensors")
    if os.path.isfile(st):
        from safetensors import safe_open
        from safetensors.torch import save_file

        with safe_open(st, framework="pt") as f:
            meta = dict(f.metadata() or {})
            tenseurs = {k: f.get_tensor(k).clone() for k in f.keys()}
        meta["nom_modele"] = nouveau
        save_file(tenseurs, st + ".tmp", metadata=meta)
        os.replace(st + ".tmp", st)

    poids = os.path.join(source, "modele.pt")
    if os.path.isfile(poids):
        import torch
        from core.safe_load import charger_checkpoint

        ckpt = charger_checkpoint(poids, map_location="cpu")
        ckpt.setdefault("entrainement", {})["nom_modele"] = nouveau
        torch.save(ckpt, poids + ".tmp")
        os.replace(poids + ".tmp", poids)

    log_file = os.path.join(source, "log_active.json")
    log = _lire_json(log_file)
    if log is not None:
        log["nom_modele"] = nouveau
        _ecrire_json(log_file, log)


def renommer(ancien, nouveau):
    source, cible = _dossier(ancien), _dossier(nouveau)
    if not os.path.isdir(source):
        raise ValueError("Modèle introuvable.")
    if os.path.exists(cible) and os.path.normcase(source) != os.path.normcase(cible):
        raise ValueError("Ce nom est déjà pris.")

    _inscrire_nom(source, nouveau)

    # « cible » garde l'ancienne casse quand seule la casse change : repartir du nom voulu
    os.rename(source, os.path.join(os.path.dirname(source), nouveau))
    fiche.ecrire(os.path.join(os.path.dirname(source), nouveau), os.path.dirname(MODELES))

    actif = os.path.join(MODELES, "active.json")
    data = _lire_json(actif)
    if data and data.get("model") == ancien:
        _ecrire_json(actif, {**data, "model": nouveau})
    for nom in os.listdir(MODELES):
        autre = os.path.join(MODELES, nom, "log_active.json")
        data = _lire_json(autre)
        if data and data.get("modele_base") == ancien:
            _ecrire_json(autre, {**data, "modele_base": nouveau})


def dupliquer(source_nom, nouveau):
    """Copie une IA sous un autre nom, sans ses exports."""
    source, cible = _dossier(source_nom), _dossier(nouveau)
    if not os.path.isdir(source):
        raise ValueError("Modèle introuvable.")
    if os.path.exists(cible):
        raise ValueError("Ce nom est déjà pris.")
    try:
        shutil.copytree(source, cible, ignore=shutil.ignore_patterns("export", "*.tmp"))
        _inscrire_nom(cible, nouveau)
        fiche.ecrire(cible, os.path.dirname(MODELES))
    except BaseException:
        shutil.rmtree(cible, ignore_errors=True)     # jamais de copie à moitié faite
        raise


def _retirer(*chemins):
    for chemin in chemins:
        if os.path.exists(chemin):
            os.remove(chemin)


def garder(nom, choix):
    """Après un entraînement : garder le meilleur moment (déjà enregistré), la fin, ou les deux.
    L'état qui n'est pas choisi est supprimé."""
    dossier = _dossier(nom)
    dernier = os.path.join(dossier, "dernier.pt")
    meilleur = os.path.join(dossier, "best_model.pt")      # même poids que modele.pt à ce moment-là
    if choix not in ("meilleur", "fin", "deux"):
        raise ValueError("Choix inconnu.")
    if not os.path.isfile(dernier):
        raise ValueError("Il n'y a plus d'autre état à garder.")
    if choix == "meilleur":
        _retirer(dernier, meilleur)
        return

    cible, nom_cible = dossier, nom
    if choix == "deux":
        nom_cible = nom[:56] + "-fin"
        cible = _dossier(nom_cible)
        if os.path.exists(cible):
            raise ValueError(f"« {nom_cible} » existe déjà.")

    import torch
    from safetensors.torch import save_file
    from core import checkpoints as _ckpt
    from core.safe_load import charger_checkpoint

    est_pt = os.path.isfile(os.path.join(dossier, "modele.pt"))
    modele = _ckpt.charger_modele_dossier(dossier, map_location="cpu")
    fin = charger_checkpoint(dernier, map_location="cpu")

    if choix == "deux":
        shutil.copytree(dossier, cible, ignore=shutil.ignore_patterns("*.pt", "*.safetensors"))

    if est_pt:
        modele["modele_state"] = fin["modele_state"]
        infos = modele.setdefault("entrainement", {})
        infos.update(nom_modele=nom_cible, val_loss=fin.get("val_loss"))
        torch.save(modele, os.path.join(cible, "modele.pt.tmp"))
        os.replace(os.path.join(cible, "modele.pt.tmp"), os.path.join(cible, "modele.pt"))
    if not est_pt or os.path.isfile(os.path.join(dossier, "modele.safetensors")):
        arch = modele.get("architecture") or {}
        meta = {"format": "wishai-bpe", "dtype": "bfloat16", "nom_modele": nom_cible,
                "val_loss": str(fin.get("val_loss")) if fin.get("val_loss") is not None else "n/a",
                **{k: str(v) for k, v in arch.items()}}
        st_cible = os.path.join(cible, "modele.safetensors")
        exclure_tete = bool(arch.get("weight_tying") or int(arch.get("arch_version") or 1) >= 2)
        save_file(_ckpt.poids_compacts(fin["modele_state"], exclure_tete_liee=exclure_tete),
                  st_cible + ".tmp", metadata=meta)
        os.replace(st_cible + ".tmp", st_cible)

    log_file = os.path.join(cible, "log_active.json")
    log = _lire_json(log_file)
    if log is not None:
        log["nom_modele"] = nom_cible
        if log.get("steps") and fin.get("val_loss") is not None:
            log["etat_garde"] = {"etape": log["steps"][-1]["step"], "erreur": round(fin["val_loss"], 4)}
        _ecrire_json(log_file, log)
    _retirer(dernier, meilleur)


def _corbeille_unix(chemin):
    """Envoie vers la Corbeille sur macOS (~/.Trash ou Finder) ou Linux (Freedesktop Trash)."""
    from urllib.parse import quote
    nom_base = os.path.basename(os.path.normpath(chemin))
    if sys.platform == "darwin":
        corbeille = os.path.expanduser("~/.Trash")
        try:
            os.makedirs(corbeille, mode=0o700, exist_ok=True)
            cible = os.path.join(corbeille, nom_base)
            n = 1
            while os.path.exists(cible):
                cible = os.path.join(corbeille, f"{nom_base}-{n}")
                n += 1
            shutil.move(chemin, cible)
            return
        except PermissionError:
            # Sous macOS TCC récent, ~/.Trash peut être protégé → repli via Finder
            import subprocess
            echappe = os.path.abspath(chemin).replace("\\", "\\\\").replace('"', '\\"')
            r = subprocess.run(
                ["osascript", "-e", f'tell application "Finder" to delete POSIX file "{echappe}"'],
                capture_output=True, text=True, timeout=15,
            )
            if r.returncode != 0:
                raise OSError("Impossible de déplacer vers la Corbeille macOS (autorisation requise).")
            return

    # Spécification Freedesktop Trash (Linux)
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dossier_trash = os.path.join(xdg, "Trash")
    dossier_files = os.path.join(dossier_trash, "files")
    dossier_info  = os.path.join(dossier_trash, "info")
    os.makedirs(dossier_files, mode=0o700, exist_ok=True)
    os.makedirs(dossier_info, mode=0o700, exist_ok=True)
    nom_cible = nom_base
    n = 1
    while (os.path.exists(os.path.join(dossier_files, nom_cible))
           or os.path.exists(os.path.join(dossier_info, nom_cible + ".trashinfo"))):
        nom_cible = f"{nom_base}-{n}"
        n += 1
    date_iso = time.strftime("%Y-%m-%dT%H:%M:%S")
    info_path = os.path.join(dossier_info, nom_cible + ".trashinfo")
    dest_path = os.path.join(dossier_files, nom_cible)
    with open(info_path, "w", encoding="utf-8") as f:
        f.write(f"[Trash Info]\nPath={quote(os.path.abspath(chemin), safe='/')}\nDeletionDate={date_iso}\n")
    try:
        shutil.move(chemin, dest_path)
    except Exception:
        for reste in (info_path, dest_path):
            try:
                if os.path.isdir(reste):
                    shutil.rmtree(reste)
                elif os.path.exists(reste):
                    os.remove(reste)
            except OSError:
                pass
        raise


def _corbeille(chemin):
    """Envoie vers la Corbeille (récupérable) sur Windows, Linux et macOS."""
    if os.name != "nt":
        return _corbeille_unix(chemin)

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", ctypes.c_void_p), ("wFunc", ctypes.c_uint), ("pFrom", ctypes.c_wchar_p),
                    ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort),
                    ("fAnyOperationsAborted", ctypes.c_int), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", ctypes.c_wchar_p)]

    # FO_DELETE, avec FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    op = Op(None, 3, chemin + "\0", None, 0x40 | 0x10 | 0x4 | 0x400, 0, None, None)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.fAnyOperationsAborted:
        raise ValueError("Suppression impossible : un fichier est peut-être ouvert.")


def supprimer(nom):
    dossier = _dossier(nom)
    if not os.path.isdir(dossier):
        raise ValueError("Modèle introuvable.")
    if not fiche.est_wishai(dossier):
        raise ValueError("Cette IA ne vient pas de WishAI : il ne la supprime pas. Retire son dossier à la main.")
    _corbeille(dossier)
    custom_data.nettoyer(nom)
    actif = os.path.join(MODELES, "active.json")
    data = _lire_json(actif)
    if data and data.get("model") == nom:
        os.remove(actif)


if __name__ == "__main__":
    try:
        {"renommer": renommer, "supprimer": supprimer, "garder": garder, "dupliquer": dupliquer}[sys.argv[1]](*sys.argv[2:])
    except Exception as e:
        print(e)
        sys.exit(1)
