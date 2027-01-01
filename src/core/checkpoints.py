"""
Gestion des checkpoints et de la sauvegarde du modèle — WishAI.

Reprise d'entraînement, fine-tuning depuis un modèle existant,
sauvegarde périodique et sauvegarde finale (.pt + .safetensors).
"""

import os
import glob
import time

import torch
from safetensors.torch import save_file as safe_save_file

from .safe_load import charger_checkpoint
from . import hardware as _hw


def modele_brut(modele):
    """Module sous-jacent, sans le préfixe '_orig_mod.' ajouté par torch.compile
    → les checkpoints restent compatibles qu'on ait compilé ou non."""
    return getattr(modele, "_orig_mod", modele)


def gerer_reprise_ou_finetune(quick_mode, checkpoint_file, root, device, modele, optimiseur,
                              log_data_defaut, auto_reprise=False):
    """
    Gère la reprise depuis un checkpoint existant, ou propose le fine-tuning
    depuis un modèle déjà entraîné s'il n'y a pas de checkpoint.

    auto_reprise=True (relance automatique par go.py après un arrêt critique) :
    aucune question posée, on reprend le checkpoint s'il existe et est lisible.

    Retourne (start_iter, log_data).
    """
    start_iter = 0
    log_data   = log_data_defaut

    if quick_mode and not auto_reprise and os.path.exists(checkpoint_file):
        # Un checkpoint encore là après un crash : on le reprend au lieu de l'effacer.
        auto_reprise = True

    if os.path.exists(checkpoint_file):
        print("\n" + "="*62)
        print("  💾  CHECKPOINT DÉTECTÉ !")
        print("="*62)
        try:
            _ckpt_tmp = charger_checkpoint(checkpoint_file, map_location="cpu")
            ckpt_iter = _ckpt_tmp["iteration"]
        except Exception as e:
            # Checkpoint illisible (écriture interrompue, fichier non sûr...) :
            # on ne plante pas, on repart proprement.
            print(f"  ⚠️  Checkpoint illisible : {e}")
            try:
                os.replace(checkpoint_file, checkpoint_file + ".corrompu")
            except OSError:
                pass
            if auto_reprise:
                print("  → Le fichier est conservé en .corrompu")
                raise SystemExit("Reprise impossible : le checkpoint est illisible.")
            print("  → Nouveau départ depuis zéro (le fichier est conservé en .corrompu)")
            return start_iter, log_data
        print(f"  Sauvegarde trouvée à l'étape {ckpt_iter:,}")
        if auto_reprise:
            choix = "o"
            print("  → Reprise automatique")
        else:
            print()
            print("  [O] Continuer l'entraînement depuis cette étape")
            print("  [n] Recommencer depuis zéro  (efface le checkpoint)")
            choix = input("  Choix [O] > ").strip().lower()
        if choix != 'n':
            modele_brut(modele).load_state_dict(_ckpt_tmp["modele_state"])
            _hw.charger_optimiseur(optimiseur, _ckpt_tmp.get("optimiseur_state"))
            start_iter = max(0, ckpt_iter + 1)
            log_data   = _ckpt_tmp.get("log_data", log_data)
            log_data["status"] = "en cours"
            del _ckpt_tmp
            _hw.vider_cache(device)
            print(f"  → Reprise à l'étape {start_iter:,}")
        else:
            del _ckpt_tmp
            os.remove(checkpoint_file)
            print("  → Nouveau départ depuis zéro")
        return start_iter, log_data

    if auto_reprise:
        raise SystemExit("Reprise impossible : aucun checkpoint lisible.")

    # Pas de checkpoint : proposer le fine-tuning depuis un modèle existant (hors mode rapide / auto)
    modeles_dispo = sorted(glob.glob(os.path.join(root, "model", "*", "modele.pt")))
    if modeles_dispo and not auto_reprise and not quick_mode:
        print("\n" + "="*62)
        print("  🔄  FINE-TUNING — partir d'un modèle existant ?")
        print("="*62)
        print("  Le fine-tuning charge les poids d'un modèle déjà entraîné")
        print("  et continue sur de nouvelles données.")
        print("  Utile pour spécialiser un modèle généraliste.")
        print()
        for i, f in enumerate(modeles_dispo):
            nom_base = os.path.basename(os.path.dirname(f))
            taille = os.path.getsize(f) / 1_000_000
            print(f"    [{i+1}] {nom_base}  ({taille:.0f} Mo)")
        print("    [0] Nouveau modèle depuis zéro  ← par défaut")
        choix_base = input("  Choix [0] > ").strip()
        try:
            idx_base = int(choix_base)
            if 1 <= idx_base <= len(modeles_dispo):
                base_file = modeles_dispo[idx_base - 1]
                base_ckpt = charger_checkpoint(base_file, map_location="cpu")
                modele_brut(modele).load_state_dict(base_ckpt["modele_state"])
                del base_ckpt
                _hw.vider_cache(device)
                print(f"  → Poids chargés depuis {base_file}")
                print("     Fine-tuning activé !")
        except Exception:
            print("  → Nouveau modèle depuis zéro")

    return start_iter, log_data


def sauvegarder_checkpoint_periodique(checkpoint_file, iteration, modele, optimiseur, log_data):
    """Sauvegarde le checkpoint courant (appelé toutes les checkpoint_interval étapes)."""
    try:
        ckpt = {
            "iteration"       : iteration,
            "modele_state"    : modele_brut(modele).state_dict(),
            "optimiseur_state": optimiseur.state_dict(),
            "log_data"        : log_data,
        }
        # Ecriture atomique : si le PC s'éteint pendant la sauvegarde, l'ancien
        # checkpoint reste intact au lieu d'être remplacé par un fichier tronqué.
        tmp = checkpoint_file + ".tmp"
        torch.save(ckpt, tmp)
        os.replace(tmp, checkpoint_file)
        return True
    except Exception as e:
        print(f"  ⚠️  Checkpoint échoué : {e}")
        return False


def restaurer_meilleur_modele(modele, best_file, val_courante, device):
    """
    Recharge dans `modele` les poids de best_model.pt si leur val_loss est meilleure
    que celle de l'état courant (pour ne pas exporter un modèle qui a re-dégradé).

    Retourne la val_loss du modèle restauré, ou None si rien n'a été restauré.
    """
    # L'état de la fin est mis de côté quand c'est le meilleur qui est exporté : on peut le choisir ensuite
    dernier = os.path.join(os.path.dirname(best_file), "dernier.pt")
    if os.path.exists(dernier):
        os.remove(dernier)
    if not os.path.exists(best_file):
        return None
    try:
        best = charger_checkpoint(best_file, map_location="cpu")
        val_best = best.get("val_loss")
        # tolérance 1e-4 : val_courante vient du log (arrondie à 4 décimales)
        if val_best is None or (val_courante is not None and val_best >= val_courante - 1e-4):
            return None
        torch.save({"modele_state": modele_brut(modele).state_dict(), "val_loss": val_courante}, dernier)
        modele_brut(modele).load_state_dict(best["modele_state"])
        del best
        return val_best
    except Exception as e:
        print(f"  ⚠️  best_model.pt ignoré : {e}")
        return None


def _retirer_meilleur_en_double(model_dir, val_finale):
    """best_model.pt ne sert plus une fois modele.pt écrit, sauf s'il est resté meilleur que lui."""
    best_file = os.path.join(model_dir, "best_model.pt")
    if val_finale is None or not os.path.exists(best_file):
        return
    try:
        val_best = charger_checkpoint(best_file, map_location="cpu").get("val_loss")
        if val_best is not None and val_finale <= val_best + 1e-4:
            os.remove(best_file)
    except Exception as e:
        print(f"  ⚠️  best_model.pt conservé : {e}")


def sauvegarder_modele_final(model_dir, checkpoint_file, nom_modele, cfg, modele, device,
                              n_embd, n_head, n_layer, block_size, dropout,
                              taille_vocab, nb_params, log_data, val_loss_finale=None):
    """
    Sauvegarde le modèle final en deux formats complémentaires :
      modele.pt          → poids + architecture complète (PyTorch natif)
      modele.safetensors → poids seuls + métadonnées (format universel)
    """
    print("\n" + "="*62)
    print("  💾  SAUVEGARDE DU MODÈLE")
    print("="*62)

    modele_file      = os.path.join(model_dir, "modele.pt")
    safetensors_file = os.path.join(model_dir, "modele.safetensors")

    date_iso   = time.strftime("%Y-%m-%d %H:%M:%S")
    if val_loss_finale is not None:
        val_finale = val_loss_finale
    else:
        val_finale = (log_data["steps"][-1]["val_loss"] if log_data.get("steps") else None)

    modele_final = {
        "modele_state": modele_brut(modele).state_dict(),
        "architecture": {
            "n_embd"    : n_embd,
            "n_head"    : n_head,
            "n_layer"   : n_layer,
            "block_size": block_size,
            "dropout"   : dropout,
            "vocab_size": taille_vocab,
            "nb_params" : nb_params,
        },
        "entrainement": {
            "tokenizer"   : "BPE",
            "preset"      : cfg.get("preset", "CUSTOM"),
            "nom_modele"  : nom_modele,
            "device"      : device,
            "iterations"  : log_data.get("iteration_courante", 0),
            "val_loss"    : round(val_finale, 6) if val_finale else None,
            "date"        : date_iso,
        },
    }
    torch.save(modele_final, modele_file)
    print(f"  OK modele.pt          -> {modele_file}")
    _retirer_meilleur_en_double(model_dir, val_finale)

    # modele.safetensors -- format universel avec metadonnees
    try:
        meta = {
            "format"     : "wishai-bpe",
            "nom_modele" : nom_modele,
            "preset"     : cfg.get("preset", "CUSTOM"),
            "n_embd"     : str(n_embd),
            "n_head"     : str(n_head),
            "n_layer"    : str(n_layer),
            "block_size" : str(block_size),
            "dropout"    : str(dropout),
            "vocab_size" : str(taille_vocab),
            "nb_params"  : str(nb_params),
            "tokenizer"  : "BPE",
            "val_loss"   : str(round(val_finale, 6)) if val_finale else "n/a",
            "date"       : date_iso,
            "device"     : device,
        }
        safe_save_file(modele_brut(modele).state_dict(), safetensors_file, metadata=meta)
        print(f"  OK modele.safetensors -> {safetensors_file}")
    except Exception as e:
        print(f"  ATTENTION : Impossible de sauvegarder en .safetensors : {e}")

    # Nettoyage : supprime checkpoint.pt residuel s il existe
    if os.path.exists(checkpoint_file):
        try:
            os.remove(checkpoint_file)
            print("  checkpoint.pt supprime (remplace par le modele final)")
        except Exception:
            pass

    taille_pt = os.path.getsize(modele_file) / 1e6 if os.path.exists(modele_file) else 0
    taille_st = os.path.getsize(safetensors_file) / 1e6 if os.path.exists(safetensors_file) else 0
    print()
    print(f"  Modele : {nb_params/1e6:.1f}M params  |  "
          f".pt {taille_pt:.1f} Mo  |  .safetensors {taille_st:.1f} Mo")
    if val_finale:
        print(f"  Val Loss finale : {val_finale:.4f}")
    print("\n  💡 Info : Tu peux exporter ce modele (GGUF / ONNX) avec la commande :")
    print(f"     ./wish export {nom_modele}")
    print("="*62)
