"""Lister, renommer et supprimer les modèles de model/.

    python src/gestion_modeles.py renommer <ancien> <nouveau>
    python src/gestion_modeles.py supprimer <nom>
"""

import ctypes
import json
import os
import shutil
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
sys.path.insert(0, SRC)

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


TEINTES = (190, 212, 234, 256, 278, 300)      # les mêmes que dans chatting/commun/commun.js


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


def lister():
    res = []
    for nom in sorted(os.listdir(MODELES)) if os.path.isdir(MODELES) else []:
        dossier = os.path.join(MODELES, nom)
        poids = os.path.join(dossier, "modele.pt")
        if not os.path.isfile(poids):
            continue
        log = _lire_json(os.path.join(dossier, "log_active.json")) or {}
        tok = _lire_json(os.path.join(dossier, "tokenizer.json"))
        assistant = (log.get("genre") != "texte"
                     and (log.get("preset") == "SFT" or "<|response|>" in json.dumps(tok or {})))
        steps = log.get("steps") or []
        res.append({
            "nom": nom,
            "type": "assistant" if assistant else "texte",
            "mo": round(os.path.getsize(poids) / 1e6, 1),
            "params": (log.get("hyperparams") or {}).get("nb_params"),
            "erreur": steps[-1].get("val_loss") if steps else None,
            "date": int(os.path.getmtime(poids)),
            "teinte": teinte(nom),
        })
    return res


def renommer(ancien, nouveau):
    source, cible = _dossier(ancien), _dossier(nouveau)
    if not os.path.isdir(source):
        raise ValueError("Modèle introuvable.")
    if os.path.exists(cible) and os.path.normcase(source) != os.path.normcase(cible):
        raise ValueError("Ce nom est déjà pris.")

    poids = os.path.join(source, "modele.pt")
    if os.path.isfile(poids):
        import torch
        from core.safe_load import charger_checkpoint

        ckpt = charger_checkpoint(poids, map_location="cpu")
        ckpt.setdefault("entrainement", {})["nom_modele"] = nouveau
        torch.save(ckpt, poids + ".tmp")
        os.replace(poids + ".tmp", poids)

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

    log_file = os.path.join(source, "log_active.json")
    log = _lire_json(log_file)
    if log is not None:
        log["nom_modele"] = nouveau
        _ecrire_json(log_file, log)

    os.rename(source, cible)

    actif = os.path.join(MODELES, "active.json")
    data = _lire_json(actif)
    if data and data.get("model") == ancien:
        _ecrire_json(actif, {**data, "model": nouveau})
    for nom in os.listdir(MODELES):
        autre = os.path.join(MODELES, nom, "log_active.json")
        data = _lire_json(autre)
        if data and data.get("modele_base") == ancien:
            _ecrire_json(autre, {**data, "modele_base": nouveau})


def _corbeille(chemin):
    """Envoie vers la Corbeille (récupérable)."""
    if os.name != "nt":
        raise ValueError("La mise à la corbeille n'est prise en charge que sous Windows.")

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
    _corbeille(dossier)
    actif = os.path.join(MODELES, "active.json")
    data = _lire_json(actif)
    if data and data.get("model") == nom:
        os.remove(actif)


if __name__ == "__main__":
    try:
        {"renommer": renommer, "supprimer": supprimer}[sys.argv[1]](*sys.argv[2:])
    except Exception as e:
        print(e)
        sys.exit(1)
