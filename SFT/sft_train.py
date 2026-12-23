"""
================================================================
  WishAI — Supervised Fine-Tuning (SFT)
================================================================
Transforme un modèle déjà pré-entraîné (qui sait "compléter du texte")
en modèle qui répond à des instructions — à partir d'un dataset de
paires prompt/réponse (voir SFT/datasets/exemple.json).

Ce script est volontairement séparé de src/nanogpt_bpe.py : le
pretraining continue de fonctionner exactement pareil, que ce
fichier existe ou non.

Utilisation :
    ./wish sft
ou directement :
    python SFT/sft_train.py

Étapes :
  1. Choisir un modèle déjà entraîné (dans model/*/modele.pt)
  2. Choisir un dataset d'instructions (dans SFT/datasets/*.json)
  3. Le tokenizer est agrandi avec 4 tokens spéciaux si besoin
     (<|prompt|> <|response|> <|end|> <|pad|>)
  4. Entraînement (avec les mêmes protections RAM/VRAM/température
     que le pretraining)
  5. Sauvegarde dans model/<nom>-sft/
================================================================
"""

import os
import sys
import argparse
import glob
import json
import math
import time
import contextlib as _contextlib

import psutil
import torch

_SFT_DIR  = os.path.dirname(os.path.abspath(__file__))
_ROOT     = os.path.dirname(_SFT_DIR)
_SRC_DIR  = os.path.join(_ROOT, "src")
sys.path.insert(0, _SRC_DIR)
sys.path.insert(0, _SFT_DIR)

from model import WishAI_BPE, ConfigModele
from tokenizer import TokenizerBPE

from core import presets as _presets
from core import protection_runtime as _prot
from core import checkpoints as _ckpt
from core import verdict as _verdict
from core.safe_load import charger_checkpoint
from core.web_security import nom_modele_valide

import sft_pipeline as _sft
from sft_pipeline import SPECIAL_TOKENS


def _ecrire_json_atomique(chemin, data):
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, chemin)


def _get_lr(iteration, max_steps, lr_max):
    """Warmup linéaire (5 %) puis décroissance cosinus vers 10 % du LR max."""
    warmup = max(1, min(50, max_steps // 20))
    lr_min = lr_max * 0.1
    if iteration < warmup:
        return lr_max * (iteration + 1) / warmup
    if iteration >= max_steps:
        return lr_min
    ratio = (iteration - warmup) / max(1, max_steps - warmup)
    return lr_min + 0.5 * (lr_max - lr_min) * (1.0 + math.cos(math.pi * ratio))


def _lister_modeles():
    """Modèles pré-entraînés disponibles (dossiers avec un modele.pt)."""
    fichiers = sorted(glob.glob(os.path.join(_ROOT, "model", "*", "modele.pt")))
    return [os.path.basename(os.path.dirname(f)) for f in fichiers]


def _charger_modele_base(nom_modele, device):
    """Charge l'architecture + les poids d'un modèle déjà entraîné (chargement sûr)."""
    chemin = os.path.join(_ROOT, "model", nom_modele, "modele.pt")
    ckpt = charger_checkpoint(chemin, map_location=device)

    if "architecture" not in ckpt or "modele_state" not in ckpt:
        raise ValueError(f"{chemin} : format inattendu (modele.pt trop ancien ?)")

    return ckpt["architecture"], ckpt["modele_state"]


def _charger_tokenizer_modele(nom_modele):
    """Charge le tokenizer associé à un modèle (copie locale si présente,
    sinon le tokenizer courant du système)."""
    tok = TokenizerBPE()
    chemin_local = os.path.join(_ROOT, "model", nom_modele, "tokenizer.json")
    chemin_sys   = os.path.join(_ROOT, "system", "tokenizer.json")
    chemin       = chemin_local if os.path.exists(chemin_local) else chemin_sys
    tok.charger(chemin)
    return tok


def _redimensionner_si_besoin(arch, modele_state, tok, device):
    """Reconstruit le modèle avec un vocab agrandi si des tokens spéciaux
    ont été ajoutés au tokenizer. Les poids existants sont copiés tels
    quels ; les nouvelles lignes (une par token spécial) restent à
    l'initialisation aléatoire du constructeur — le modèle apprendra
    leur sens pendant le SFT."""
    ancien_vocab   = arch["vocab_size"]
    nouveau_vocab  = tok.taille_vocab

    cfg = ConfigModele(
        vocab_size=nouveau_vocab, n_embd=arch["n_embd"], n_head=arch["n_head"],
        n_layer=arch["n_layer"], block_size=arch["block_size"], dropout=arch["dropout"],
    )
    modele = WishAI_BPE(cfg).to(device)

    if nouveau_vocab == ancien_vocab:
        modele.load_state_dict(modele_state)
        return modele, cfg

    with torch.no_grad():
        modele.token_embedding.weight[:ancien_vocab] = \
            modele_state["token_embedding.weight"][:ancien_vocab].to(device)
        modele.tete_lm.weight[:ancien_vocab] = \
            modele_state["tete_lm.weight"][:ancien_vocab].to(device)

    reste = {k: v for k, v in modele_state.items()
             if k not in ("token_embedding.weight", "tete_lm.weight")}
    modele.load_state_dict(reste, strict=False)

    print(f"  Vocab agrandi : {ancien_vocab} → {nouveau_vocab} "
          f"(+{nouveau_vocab - ancien_vocab} tokens spéciaux SFT)")
    return modele, cfg


# Codes de sortie lus par l'application
CODE_PAUSE, CODE_ECHEC, CODE_ARRET = 3, 1, 4
_ARGS = None
FICHIER_STOP = os.path.join(_ROOT, "system", "sft_stop")


def _oublier_vieil_arret():
    """Efface une demande d'arrêt d'avant ce lancement ; une demande reçue pendant le chargement compte."""
    try:
        if os.path.getmtime(FICHIER_STOP) < psutil.Process().create_time():
            os.remove(FICHIER_STOP)
    except OSError:
        pass


# Réglages conseillés du SFT
LR_SFT = 1e-4


def _lire_args():
    p = argparse.ArgumentParser()
    p.add_argument("--base"); p.add_argument("--data"); p.add_argument("--name")
    p.add_argument("--steps", type=int, default=0)   # 0 : selon le nombre d'exemples
    p.add_argument("--batch", type=int, default=0)   # 0 : selon la carte graphique
    p.add_argument("--lr", type=float, default=LR_SFT)
    p.add_argument("--eval", type=int, default=0)
    a = p.parse_args()
    return a if a.base and a.data else None


def _etapes_auto(nb_exemples, batch):
    """Environ 8 passages sur les exemples : assez pour apprendre la forme des
    réponses, sans trop les apprendre par cœur."""
    return max(100, min(2000, 8 * math.ceil(nb_exemples / batch)))


def _statut(log_data, log_file, statut):
    log_data["status"] = statut
    log_data["last_update"] = time.time()
    _ecrire_json_atomique(log_file, log_data)


def _demander(question, defaut, type_=str):
    if _ARGS:
        return defaut
    rep = input(f"  {question} [{defaut}] > ").strip()
    if not rep:
        return defaut
    try:
        return type_(rep)
    except Exception:
        print(f"  ⚠️  Valeur invalide, {defaut} conservé")
        return defaut


def main():
    global _ARGS
    _ARGS = _lire_args()
    print("\n" + "=" * 62)
    print("  🎓  WISHAI — SUPERVISED FINE-TUNING (SFT)")
    print("=" * 62)
    print("  Transforme un modèle 'complète du texte' en modèle qui")
    print("  répond à des instructions.")

    # ── ÉTAPE 1 — matériel ──────────────────────────────────────
    device, gpu_nom, vram_go, ram_go, _ = _presets.verifier_pc()
    _prot.configurer_limites_memoire(vram_go, ram_go)

    # ── ÉTAPE 2 — choix du modèle de base ───────────────────────
    modeles = _lister_modeles()
    if not modeles:
        print("\n❌ Aucun modèle entraîné trouvé dans model/")
        print("   Le SFT part toujours d'un modèle déjà pré-entraîné.")
        print("   Lance d'abord ./wish go (ou ./wish quick) pour en créer un.")
        raise SystemExit(1)

    print("\n" + "=" * 62)
    print("  📦  ÉTAPE 1/3 — MODÈLE DE BASE")
    print("=" * 62)
    for i, nom in enumerate(modeles, 1):
        print(f"  [{i}] {nom}")
    if _ARGS:
        if _ARGS.base not in modeles:
            raise SystemExit(f"Modèle de base introuvable : {_ARGS.base}")
        nom_base = _ARGS.base
    else:
        idx = _demander("Choix", 1, int)
        nom_base = modeles[min(max(idx, 1), len(modeles)) - 1]
    print(f"  → Modèle sélectionné : {nom_base}")

    arch, modele_state = _charger_modele_base(nom_base, device)
    tok = _charger_tokenizer_modele(nom_base)

    if tok.taille_vocab != arch["vocab_size"]:
        if _ARGS:
            raise SystemExit("Le tokenizer ne correspond pas à ce modèle.")
        print(f"  ⚠️  Le tokenizer chargé ({tok.taille_vocab} tokens) ne correspond pas "
              f"exactement au modèle ({arch['vocab_size']} tokens) — vérifie que tu utilises "
              f"le bon tokenizer.json.")

    ajoutes = tok.ajouter_tokens_speciaux(SPECIAL_TOKENS)
    if ajoutes:
        print(f"  + {ajoutes} tokens spéciaux ajoutés au vocabulaire : {SPECIAL_TOKENS}")
    else:
        print("  Tokens spéciaux déjà présents dans le tokenizer.")

    modele, cfg_modele = _redimensionner_si_besoin(arch, modele_state, tok, device)
    nb_params = sum(p.numel() for p in modele.parameters())
    print(f"  Paramètres : {nb_params:,} ({nb_params/1e6:.1f}M)")

    # ── ÉTAPE 3 — choix du dataset ──────────────────────────────
    print("\n" + "=" * 62)
    print("  📚  ÉTAPE 2/3 — DATASET D'INSTRUCTIONS")
    print("=" * 62)
    if _ARGS:
        chemin_dataset = _ARGS.data
    else:
        datasets_dispo = sorted(glob.glob(os.path.join(_SFT_DIR, "datasets", "*.json"))
                                + glob.glob(os.path.join(_SFT_DIR, "datasets", "*.txt")))
        if not datasets_dispo:
            print("❌ Aucun dataset trouvé dans SFT/datasets/")
            print('   Format attendu : [{"prompt": "...", "response": "..."}, ...]')
            raise SystemExit(1)
        for i, d in enumerate(datasets_dispo, 1):
            print(f"  [{i}] {os.path.basename(d)}")
        idx = _demander("Choix", 1, int)
        chemin_dataset = datasets_dispo[min(max(idx, 1), len(datasets_dispo)) - 1]

    genre, exemples = _sft.lire_dataset(chemin_dataset)
    print(f"  → {len(exemples)} exemples ({genre}) depuis {os.path.basename(chemin_dataset)}")

    block_size = cfg_modele.block_size
    if genre == "qa":
        inputs, labels = _sft.construire_dataset(tok, exemples, block_size)
    else:
        inputs, labels = _sft.construire_dataset_texte(tok, exemples, block_size)

    # Mélange fixe : sans lui, la validation ne contiendrait que la fin du fichier
    ordre = torch.randperm(len(inputs), generator=torch.Generator().manual_seed(0))
    inputs, labels = inputs[ordre], labels[ordre]

    n_val = max(1, int(0.1 * len(inputs))) if len(inputs) >= 4 else 0
    if n_val:
        train_inputs, val_inputs = inputs[:-n_val], inputs[-n_val:]
        train_labels, val_labels = labels[:-n_val], labels[-n_val:]
    else:
        train_inputs, val_inputs = inputs, inputs
        train_labels, val_labels = labels, labels
    print(f"  Train : {len(train_inputs)} exemples  |  Val : {len(val_inputs)} exemples")

    # ── ÉTAPE 4 — hyperparamètres ────────────────────────────────
    print("\n" + "=" * 62)
    print("  ⚙️   ÉTAPE 3/3 — PARAMÈTRES D'ENTRAÎNEMENT")
    print("=" * 62)
    print("  Le learning rate est généralement plus faible qu'au pretraining")
    print("  (on ajuste un modèle qui sait déjà écrire, on ne réapprend pas tout).")
    if _ARGS:
        nom_sortie = _ARGS.name or f"{nom_base}-sft"
    else:
        nom_sortie = input(f"  Nom du modèle SFT [{nom_base}-sft] > ").strip() or f"{nom_base}-sft"
    if not nom_modele_valide(nom_sortie):
        print(f"  ❌ Nom de modèle invalide : {nom_sortie!r}")
        raise SystemExit(1)
    d = _ARGS or argparse.Namespace(steps=0, batch=0, lr=LR_SFT, eval=0)
    if _ARGS and (nom_sortie == nom_base or os.path.exists(os.path.join(_ROOT, "model", nom_sortie, "modele.pt"))):
        raise SystemExit(f"Un modèle « {nom_sortie} » existe déjà.")
    batch_auto    = d.batch or _verdict.batch_sft(cfg_modele.n_embd, cfg_modele.n_layer,
                                                  cfg_modele.block_size, tok.taille_vocab)
    batch_size    = max(1, _demander("Batch size", min(batch_auto, len(train_inputs)), int))
    max_steps     = max(1, _demander("Nombre d'étapes",
                                     d.steps or _etapes_auto(len(train_inputs), batch_size), int))
    learning_rate = _demander("Learning rate", d.lr, float)
    eval_interval = max(1, _demander("Évaluer toutes les N étapes", d.eval or max(1, min(50, max_steps // 10)), int))

    v = _verdict.verdict(cfg_modele.n_embd, cfg_modele.n_layer, cfg_modele.block_size,
                         batch_size, tok.taille_vocab)
    print(f"\n  {v['texte']}")
    if _verdict.refuser(v):
        raise SystemExit(_verdict.CODE_IMPOSSIBLE)

    # ── PRÉPARATION DE L'ENTRAÎNEMENT ────────────────────────────
    MODEL_DIR       = os.path.join(_ROOT, "model", nom_sortie)
    os.makedirs(MODEL_DIR, exist_ok=True)
    CHECKPOINT_FILE = os.path.join(MODEL_DIR, "checkpoint.pt")
    BEST_FILE       = os.path.join(MODEL_DIR, "best_model.pt")
    LOG_FILE        = os.path.join(MODEL_DIR, "log_active.json")

    optimiseur = torch.optim.AdamW(modele.parameters(), lr=learning_rate)

    log_data = {
        "hyperparams": {
            "batch_size": batch_size, "block_size": block_size,
            "max_iters": max_steps, "learning_rate": learning_rate,
            "n_embd": cfg_modele.n_embd, "n_head": cfg_modele.n_head,
            "n_layer": cfg_modele.n_layer, "dropout": cfg_modele.dropout,
            "nb_params": nb_params, "taille_vocab": tok.taille_vocab,
            "tokenizer": "BPE", "device": device, "gpu": gpu_nom,
            "vram_total_go": round(vram_go, 1), "ram_total_go": round(ram_go, 1),
        },
        "nom_modele": nom_sortie,
        "preset": "SFT",
        "modele_base": nom_base,
        "dataset": os.path.basename(chemin_dataset),
        "mode": "sft",
        "genre": genre,   # "qa" ou "texte"
        "iteration_courante": 0,
        "steps": [],
        "status": "en cours",
        "debut": time.strftime("%H:%M:%S"),
        "last_update": time.time(),
    }

    start_iter = 0
    if os.path.exists(CHECKPOINT_FILE):
        print("\n  💾 Checkpoint SFT détecté — reprise automatique.")
        try:
            ckpt = charger_checkpoint(CHECKPOINT_FILE, map_location=device)
            modele.load_state_dict(ckpt["modele_state"])
            optimiseur.load_state_dict(ckpt["optimiseur_state"])
            start_iter = ckpt["iteration"] + 1
            log_data = ckpt.get("log_data", log_data)
            log_data["status"] = "en cours"
            print(f"  → Reprise à l'étape {start_iter}")
        except Exception as e:
            print(f"  ⚠️  Checkpoint SFT illisible : {e}")
            print("  → Nouveau départ depuis zéro (ancien conservé en .corrompu)")
            try:
                os.replace(CHECKPOINT_FILE, CHECKPOINT_FILE + ".corrompu")
            except OSError:
                pass

    # Le dashboard suit ce modèle
    _ecrire_json_atomique(LOG_FILE, log_data)
    _ecrire_json_atomique(os.path.join(_ROOT, "model", "active.json"), {"model": nom_sortie})
    _oublier_vieil_arret()

    _amp_on = (device == "cuda")
    _amp_dtype = torch.bfloat16 if (_amp_on and torch.cuda.is_bf16_supported()) else torch.float16
    _amp_ctx = torch.amp.autocast(device_type="cuda", dtype=_amp_dtype) if _amp_on else _contextlib.nullcontext()
    scaler = torch.amp.GradScaler("cuda", enabled=(_amp_on and _amp_dtype == torch.float16))

    def get_batch(split):
        if split == "train":
            return _sft.get_batch_sft(train_inputs, train_labels, batch_size, device)
        return _sft.get_batch_sft(val_inputs, val_labels, batch_size, device)

    @torch.no_grad()
    def estimer_perte():
        modele.eval()
        pertes = {}
        for split in ("train", "val"):
            # Plusieurs lots : un seul tiré au hasard rendait le « meilleur modèle » aléatoire.
            # Validation : tous les exemples mis de côté (200 au plus).
            if split == "val":
                lots = [(val_inputs[i:i + batch_size].to(device), val_labels[i:i + batch_size].to(device))
                        for i in range(0, min(200, len(val_inputs)), batch_size)]
            else:
                lots = [get_batch(split) for _ in range(4)]
            somme = 0.0
            for X, Y in lots:
                with _amp_ctx:
                    _, p = modele(X, Y)
                somme += p.item()
            pertes[split] = somme / len(lots)
        modele.train()
        return pertes

    print("\n" + "=" * 62)
    print(f"  🚀  ENTRAÎNEMENT SFT — {start_iter} → {max_steps} étapes")
    print("=" * 62 + "\n")

    meilleure_val = float("inf")
    val_courante  = None
    nan_consecutifs = 0
    derniere_iter = start_iter - 1

    modele.train()
    debut_run = time.time()
    _prot.set_stop_check(lambda: os.path.exists(FICHIER_STOP))
    try:
        for iteration in range(start_iter, max_steps):
            derniere_iter = iteration
            if not _prot.verifier_periodiquement(log_data, LOG_FILE):
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, max(0, iteration - 1), modele, optimiseur, log_data)
                print("  Arrêt propre — relance pour reprendre depuis le checkpoint.")
                _statut(log_data, LOG_FILE, "arret_critique")
                raise SystemExit(CODE_PAUSE)

            if os.path.exists(FICHIER_STOP):
                os.remove(FICHIER_STOP)
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, max(0, iteration - 1), modele, optimiseur, log_data)
                _statut(log_data, LOG_FILE, "arrete")
                raise SystemExit(CODE_ARRET)

            if _prot.ralentir_actif():
                time.sleep(_prot.ralentir_ms() / 1000.0)

            lr_now = _get_lr(iteration, max_steps, learning_rate)
            for pg in optimiseur.param_groups:
                pg["lr"] = lr_now

            X, Y = get_batch("train")
            with _amp_ctx:
                _, perte = modele(X, Y)

            if not torch.isfinite(perte):
                nan_consecutifs += 1
                optimiseur.zero_grad(set_to_none=True)
                if nan_consecutifs >= 20:
                    print("  ❌ 20 étapes NaN/Inf consécutives — arrêt pour protéger les poids.")
                    _statut(log_data, LOG_FILE, "echec")
                    raise SystemExit(CODE_ECHEC)
                continue
            nan_consecutifs = 0

            optimiseur.zero_grad(set_to_none=True)
            if scaler.is_enabled():
                scaler.scale(perte).backward()
                scaler.unscale_(optimiseur)
                torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
                scaler.step(optimiseur)
                scaler.update()
            else:
                perte.backward()
                torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
                optimiseur.step()

            log_data["iteration_courante"] = iteration + 1

            if iteration % eval_interval == 0 or iteration == max_steps - 1:
                pertes = estimer_perte()
                val_courante = pertes["val"]
                print(f"  Étape {iteration:>5}/{max_steps}  "
                      f"train_loss={pertes['train']:.4f}  val_loss={val_courante:.4f}  "
                      f"lr={lr_now:.2e}")
                log_data["steps"].append({
                    "step": iteration, "temps": int(time.time() - debut_run - _prot.temps_pause), "train_loss": pertes["train"],
                    "val_loss": val_courante, "lr": lr_now, "timestamp": time.time(),
                })
                log_data["lr_actuel"] = lr_now
                log_data["last_update"] = time.time()
                _ecrire_json_atomique(LOG_FILE, log_data)

                if math.isfinite(val_courante) and val_courante < meilleure_val:
                    meilleure_val = val_courante
                    tmp_best = BEST_FILE + ".tmp"
                    torch.save({
                        "iteration": iteration,
                        "val_loss": val_courante,
                        "modele_state": _ckpt.modele_brut(modele).state_dict(),
                    }, tmp_best)
                    os.replace(tmp_best, BEST_FILE)

            if iteration % 100 == 0 and iteration > 0:
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, iteration, modele, optimiseur, log_data)

    except KeyboardInterrupt:
        print("\n  ⏹️  Interruption manuelle — sauvegarde du checkpoint SFT...")
        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, max(0, derniere_iter), modele, optimiseur, log_data)
        print("  Relance ./wish sft pour reprendre.")
        return

    # ── SAUVEGARDE FINALE ────────────────────────────────────────
    val_restauree = _ckpt.restaurer_meilleur_modele(modele, BEST_FILE, val_courante, device)
    val_finale = val_restauree if val_restauree is not None else val_courante
    if val_restauree is not None:
        print(f"  🏆 Meilleur modèle SFT restauré (val_loss={val_restauree:.4f})")

    log_data["status"] = "termine"
    log_data["last_update"] = time.time()
    _ecrire_json_atomique(LOG_FILE, log_data)

    _ckpt.sauvegarder_modele_final(
        MODEL_DIR, CHECKPOINT_FILE, nom_sortie, {"preset": "SFT"}, modele, device,
        cfg_modele.n_embd, cfg_modele.n_head, cfg_modele.n_layer, cfg_modele.block_size,
        cfg_modele.dropout, tok.taille_vocab, nb_params, log_data,
        val_loss_finale=val_finale,
    )
    tok.sauvegarder(os.path.join(MODEL_DIR, "tokenizer.json"))
    print(f"\n  ✅ Modèle SFT sauvegardé : model/{nom_sortie}/")
    print(f"  → Pour discuter avec : ./wish chat  (choisis '{nom_sortie}')")


if __name__ == "__main__":
    main()
