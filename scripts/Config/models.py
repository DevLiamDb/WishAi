import os
import shutil
import json
import sys
import glob

from .utils import (
    sep, ok, err, info, confirmer,
    choisir_modele, lister_modeles_dispo, taille_dossier,
    MODEL_DIR, ROOT
)


def _gestion():
    """Les mêmes actions que l'application : noms vérifiés et métadonnées tenues à jour."""
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import model_manager
    return model_manager


# ════════════════════════════════════════════════════════════════
#  1 — LISTER LES MODELES
# ════════════════════════════════════════════════════════════════

def lister_modeles():
    sep("MODELES ENTRAINES")
    modeles = lister_modeles_dispo()
    if not modeles:
        info("Aucun modele trouve. Lance go.py ou quick.py pour en creer un.")
        return
    total_mo = 0
    for nom, meta in modeles.items():
        params   = meta.get("params", "?")
        val      = meta.get("val_loss", "?")
        date     = meta.get("date", "?")
        taille   = meta.get("taille_mo", 0)
        total_mo += taille
        # Verifier les formats presents (.safetensors et/ou .pt)
        st = os.path.exists(os.path.join(MODEL_DIR, nom, "modele.safetensors"))
        pt_ok = os.path.exists(os.path.join(MODEL_DIR, nom, "modele.pt"))
        fmts = [f for f, ok_f in ((".safetensors", st), (".pt", pt_ok)) if ok_f]
        formats = " + ".join(fmts) if fmts else os.path.basename(meta.get("chemin_pt", "?"))
        print(f"\n  Nom     : {nom}")
        print(f"  Params  : {params}   Val Loss : {val}   Date : {date}")
        print(f"  Taille  : {taille:.1f} Mo   Formats : {formats}")
    sep()
    print(f"  Total : {len(modeles)} modele(s)  |  {total_mo:.1f} Mo sur le disque")


# ════════════════════════════════════════════════════════════════
#  2 — SUPPRIMER UN MODELE
# ════════════════════════════════════════════════════════════════

def supprimer_modele():
    sep("SUPPRIMER UN MODELE")
    nom = choisir_modele("Modele a supprimer")
    if not nom:
        return
    dossier = os.path.join(MODEL_DIR, nom)
    taille  = taille_dossier(dossier)
    print(f"\n  Modele : {nom}  ({taille:.1f} Mo)")
    if confirmer("Confirmer la suppression ?"):
        try:
            _gestion().supprimer(nom)            # Corbeille : récupérable, comme dans l'application
        except ValueError as e:
            err(str(e))
            return
        ok(f"{nom} mis a la Corbeille ({taille:.1f} Mo)")
    else:
        info("Annule.")


# ════════════════════════════════════════════════════════════════
#  3 — SUPPRIMER TOUS LES MODELES
# ════════════════════════════════════════════════════════════════

def supprimer_tous_modeles():
    sep("SUPPRIMER TOUS LES MODELES")
    modeles = lister_modeles_dispo()
    if not modeles:
        info("Aucun modele a supprimer.")
        return
    total = taille_dossier(MODEL_DIR)
    print(f"\n  {len(modeles)} modele(s) trouves  |  {total:.1f} Mo")
    for nom in modeles:
        print(f"    - {nom}")
    print()
    if confirmer("Supprimer TOUS les modeles ? (irreversible)"):
        supprimes = 0
        for nom in modeles:
            try:
                _gestion().supprimer(nom)
                supprimes += 1
            except ValueError as e:               # venue d'ailleurs ou fichier ouvert : les autres partent quand même
                err(f"{nom} : {e}")
        # Garder le dossier model/ mais vider active.json
        active = os.path.join(MODEL_DIR, "active.json")
        if os.path.exists(active):
            os.remove(active)
        ok(f"{supprimes} modele(s) supprimes sur {len(modeles)}")
    else:
        info("Annule.")


# ════════════════════════════════════════════════════════════════
#  4 — VOIR LES HYPERPARAMETRES D'UN MODELE
# ════════════════════════════════════════════════════════════════

def voir_hyperparams():
    sep("HYPERPARAMETRES D'UN MODELE")
    nom = choisir_modele()
    if not nom:
        return
    dossier = os.path.join(MODEL_DIR, nom)
    try:
        if os.path.join(ROOT, "src") not in sys.path:
            sys.path.insert(0, os.path.join(ROOT, "src"))
        from core.checkpoints import fichier_modele, charger_modele_dossier
        if fichier_modele(dossier):
            data = charger_modele_dossier(dossier, map_location="cpu", en_fp32=False)
        else:
            from core.safe_load import charger_checkpoint
            pt = next((os.path.join(dossier, n) for n in ("best_model.pt", "checkpoint.pt")
                       if os.path.exists(os.path.join(dossier, n))), None)
            if not pt:
                err("Aucun fichier de poids trouve pour ce modele.")
                return
            data = charger_checkpoint(pt, map_location="cpu")
        arch = data.get("architecture", data.get("hyperparams", {}))
        if not arch and "log_data" in data:
            arch = data["log_data"].get("hyperparams", {})
        entr = data.get("entrainement", {})
        print(f"\n  Modele : {nom}")
        sep()
        print(f"  Architecture")
        _nb = arch.get('nb_params')
        _nb_str = f"{_nb:,}" if isinstance(_nb, int) else "?"
        _nb_mo  = f"{_nb/1e6:.1f}M" if isinstance(_nb, int) else "?"
        print(f"    Parametres  : {_nb_str}  ({_nb_mo})")
        print(f"    Couches     : {arch.get('n_layer', '?')}")
        print(f"    Tetes       : {arch.get('n_head', '?')}")
        print(f"    Embedding   : {arch.get('n_embd', '?')}")
        print(f"    Contexte    : {arch.get('block_size', '?')} tokens")
        print(f"    Vocab BPE   : {arch.get('vocab_size', '?')} tokens")
        print(f"    Dropout     : {arch.get('dropout', '?')}")
        sep()
        print(f"  Entrainement")
        print(f"    Preset      : {entr.get('preset', '?')}")
        print(f"    Val Loss    : {entr.get('val_loss', '?')}")
        _iters = entr.get('iterations')
        print(f"    Iterations  : {_iters:,}" if isinstance(_iters, int) else f"    Iterations  : ?")
        print(f"    Appareil    : {entr.get('device', '?').upper()}")
        print(f"    Date        : {entr.get('date', '?')}")
    except ImportError:
        err("torch non installe — lance d abord go.py pour installer les dependances")
    except Exception as e:
        err(f"Impossible de lire le modele : {e}")


# ════════════════════════════════════════════════════════════════
#  5 — RENOMMER UN MODELE
# ════════════════════════════════════════════════════════════════

def renommer_modele():
    sep("RENOMMER UN MODELE")
    nom = choisir_modele("Modele a renommer")
    if not nom:
        return
    nouveau = input(f"  Nouveau nom > ").strip()
    if not nouveau:
        err("Nom vide — annule.")
        return
    if not _gestion().nom_modele_valide(nouveau):
        err("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
        return
    dest = os.path.join(MODEL_DIR, nouveau)
    if os.path.exists(dest):
        err(f"Un modele '{nouveau}' existe deja.")
        return
    try:
        _gestion().renommer(nom, nouveau)
    except (ValueError, OSError) as e:
        err(str(e))
        return
    ok(f"{nom}  ->  {nouveau}")


# ════════════════════════════════════════════════════════════════
#  6 — DUPLIQUER UN MODELE
# ════════════════════════════════════════════════════════════════

def dupliquer_modele():
    sep("DUPLIQUER UN MODELE")
    nom = choisir_modele("Modele a dupliquer")
    if not nom:
        return
    copie = input(f"  Nom de la copie [{nom}_copie] > ").strip()
    if not copie:
        copie = nom + "_copie"
    import re
    copie = re.sub(r'[^a-zA-Z0-9_\-]', '_', copie)
    dest = os.path.join(MODEL_DIR, copie)
    if os.path.exists(dest):
        err(f"Un modele '{copie}' existe deja.")
        return
    src = os.path.join(MODEL_DIR, nom)
    taille = taille_dossier(src)
    print(f"  Copie de {nom} -> {copie}  ({taille:.1f} Mo)...")
    try:
        _gestion().dupliquer(nom, copie)
    except (ValueError, OSError) as e:
        err(str(e))
        return
    ok(f"Copie creee : {copie}")


# ════════════════════════════════════════════════════════════════
#  7 — EXPORTER UN MODELE
# ════════════════════════════════════════════════════════════════

def exporter_modele():
    sep("EXPORTER UN MODELE (GGUF / ONNX)")
    nom = choisir_modele("Modele a exporter")
    if not nom:
        return
        
    print("\n  [1/2] Generation des formats GGUF et ONNX...")
    import subprocess
    try:
        # Appelle le script d'export
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "export.py"), nom], check=True)
    except subprocess.CalledProcessError:
        err("L'exportation GGUF/ONNX a echoue.")
        return
        
    print("\n  [2/2] Finalisation du dossier...")
    dest = os.path.join(MODEL_DIR, nom)
    
    # Le tokenizer de l'IA n'est jamais remplacé : celui de system/ a pu être réentraîné
    # depuis, et export.py sait trouver le bon.

    ok(f"Modele '{nom}' exporte (GGUF + ONNX + PT) dans : {dest}")
