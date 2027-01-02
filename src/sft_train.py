"""
================================================================
  WishAI — Supervised Fine-Tuning (SFT)
================================================================
Transforme un modèle déjà pré-entraîné (qui sait "compléter du texte")
en modèle qui répond à des instructions — à partir d'un dataset de
paires prompt/réponse (voir examples/example.json).

Ce script est volontairement séparé de src/train.py : le
pretraining continue de fonctionner exactement pareil, que ce
fichier existe ou non.

Utilisation :
    ./wish sft
ou directement :
    python src/sft_train.py

Étapes :
  1. Choisir un modèle déjà entraîné (dans model/*/modele.pt)
  2. Choisir un dataset d'instructions (dans examples/*.json)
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

# Allocateur PyTorch avant import torch (réduit la fragmentation VRAM)
if sys.platform.startswith("linux"):
    os.environ.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
elif sys.platform == "win32":
    os.environ.setdefault("PYTORCH_ALLOC_CONF", "max_split_size_mb:128")

import psutil
import torch

_ICI      = os.path.dirname(os.path.abspath(__file__))
_ROOT     = os.path.dirname(_ICI)
_SRC_DIR  = os.path.join(_ROOT, "src")
sys.path.insert(0, _SRC_DIR)

from model import WishAI_BPE, ConfigModele, config_depuis_dict
from tokenizer import TokenizerBPE

from core import hardware as _hw
from core import presets as _presets
from core import protection_runtime as _prot
from core import checkpoints as _ckpt
from core import verdict as _verdict
from core import fiche
from core.safe_load import charger_checkpoint
from core.locks import reserver_entrainement
from core.web_security import nom_modele_valide

import model_manager
import sft_pipeline as _sft
from sft_pipeline import SPECIAL_TOKENS


def _ecrire_json_atomique(chemin, data):
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    # Windows refuse de remplacer un fichier que la page est en train de lire : on patiente
    for _ in range(40):
        try:
            return os.replace(tmp, chemin)
        except PermissionError:
            time.sleep(0.05)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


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
    """Modèles pré-entraînés disponibles (dossiers avec modele.safetensors ou modele.pt)."""
    racine = os.path.join(_ROOT, "model")
    return [
        nom for nom in (sorted(os.listdir(racine)) if os.path.isdir(racine) else [])
        if _ckpt.fichier_modele(os.path.join(racine, nom))
    ]


def _charger_modele_base(nom_modele, device=None):
    """Charge l'architecture + les poids en FP32 sur CPU (safetensors ou ancien modele.pt,
    évite un pic 2× VRAM pendant le chargement)."""
    dossier = os.path.join(_ROOT, "model", nom_modele)
    ckpt = _ckpt.charger_modele_dossier(dossier, map_location="cpu", en_fp32=True)

    if "architecture" not in ckpt or "modele_state" not in ckpt or "n_embd" not in ckpt["architecture"]:
        raise ValueError(f"{dossier} : format inattendu (modèle trop ancien ?)")

    return ckpt["architecture"], ckpt["modele_state"]


def _charger_tokenizer_modele(nom_modele):
    """Charge le tokenizer associé à un modèle (copie locale si présente,
    sinon le tokenizer courant du système)."""
    tok = TokenizerBPE()
    chemin_local = os.path.join(_ROOT, "model", nom_modele, "tokenizer.json")
    if not os.path.exists(chemin_local):
        raise SystemExit(f"Tokenizer introuvable pour « {nom_modele} ».")
    tok.charger(chemin_local)
    return tok


def _redimensionner_si_besoin(arch, modele_state, tok, device):
    """Reconstruit le modèle avec un vocab agrandi si des tokens spéciaux
    ont été ajoutés au tokenizer. Les poids existants sont copiés tels
    quels ; les nouvelles lignes (une par token spécial) restent à
    l'initialisation aléatoire du constructeur — le modèle apprendra
    leur sens pendant le SFT."""
    ancien_vocab   = arch["vocab_size"]
    nouveau_vocab  = tok.taille_vocab

    cfg = config_depuis_dict(arch, vocab_size=nouveau_vocab)
    modele = WishAI_BPE(cfg).to(device)

    if nouveau_vocab == ancien_vocab:
        modele.load_state_dict(modele_state)
        return modele, cfg

    with torch.no_grad():
        modele.token_embedding.weight[:ancien_vocab] = \
            modele_state["token_embedding.weight"][:ancien_vocab].to(device)
        if not cfg.weight_tying and "tete_lm.weight" in modele_state:
            modele.tete_lm.weight[:ancien_vocab] = \
                modele_state["tete_lm.weight"][:ancien_vocab].to(device)

    reste = {k: v for k, v in modele_state.items()
             if k not in ("token_embedding.weight", "tete_lm.weight")}
    modele.load_state_dict(reste, strict=False)
    if cfg.weight_tying:
        modele.tete_lm.weight = modele.token_embedding.weight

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
PATIENCE_SFT, MIN_ETAPES_SFT = 5, 200      # évaluations sans progrès avant l'arrêt automatique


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


def _min_etapes_sft(max_steps):
    """Le plancher de 200 étapes ne doit pas dépasser un budget auto souvent plus court."""
    return min(MIN_ETAPES_SFT, max(1, max_steps // 4))


def arret_sft_auto(sans_progres, iteration, max_steps):
    """Vrai si l'affinage automatique peut s'arrêter : patience atteinte, après le plancher."""
    return sans_progres >= PATIENCE_SFT and iteration >= _min_etapes_sft(max_steps)


def _statut(log_data, log_file, statut):
    log_data["status"] = statut
    log_data["last_update"] = time.time()
    _ecrire_json_atomique(log_file, log_data)


def plan_de_reprise(log_data, max_steps, batch_size, learning_rate, eval_interval):
    """Une reprise garde le plan d'origine : étapes, lot, vitesse d'apprentissage."""
    hp = log_data.get("hyperparams") or {}
    max_steps = hp.get("max_iters") or max_steps
    eval_sauve = hp.get("eval_interval")
    return (max_steps, hp.get("batch_size") or batch_size, hp.get("learning_rate") or learning_rate,
            int(eval_sauve) if eval_sauve else max(1, min(50, max_steps // 10)))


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
    reserver_entrainement()
    print("\n" + "=" * 62)
    print("  🎓  WISHAI — SUPERVISED FINE-TUNING (SFT)")
    print("=" * 62)
    print("  Transforme un modèle 'complète du texte' en modèle qui")
    print("  répond à des instructions.")

    # ── ÉTAPE 1 — matériel ──────────────────────────────────────
    device, gpu_nom, vram_go, ram_go, _ = _presets.verifier_pc()
    _hw.activer_optimisations(device)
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
        raise SystemExit("Le tokenizer ne correspond pas à ce modèle.")

    ajoutes = tok.ajouter_tokens_speciaux(SPECIAL_TOKENS)
    if ajoutes:
        print(f"  + {ajoutes} tokens spéciaux ajoutés au vocabulaire : {SPECIAL_TOKENS}")
    else:
        print("  Tokens spéciaux déjà présents dans le tokenizer.")

    modele, cfg_modele = _redimensionner_si_besoin(arch, modele_state, tok, device)
    del modele_state
    _hw.vider_cache(device)
    if _hw.eco_vram_demande():
        modele.activer_eco_vram(True)
        print("  Éco VRAM : activé (gradient checkpointing)")
    nb_params = sum(p.numel() for p in modele.parameters())
    print(f"  Paramètres : {nb_params:,} ({nb_params/1e6:.1f}M)")

    # ── ÉTAPE 3 — choix du dataset ──────────────────────────────
    print("\n" + "=" * 62)
    print("  📚  ÉTAPE 2/3 — DATASET D'INSTRUCTIONS")
    print("=" * 62)
    if _ARGS:
        chemin_dataset = _ARGS.data
    else:
        model_manager.migrate_examples()
        datasets_dispo = sorted(glob.glob(os.path.join(_ROOT, "examples", "*.json"))
                                + glob.glob(os.path.join(_ROOT, "examples", "*.txt")))
        if not datasets_dispo:
            print("❌ Aucun dataset trouvé dans examples/")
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
    question_essai = exemples[int(ordre[-1]) % len(exemples)][0] if genre == "qa" else ""
    del exemples
    tok._cache.clear()
    inputs, labels = inputs[ordre], labels[ordre]

    n_val = max(1, int(0.1 * len(inputs))) if len(inputs) >= 4 else 0
    if n_val:
        train_inputs, val_inputs = inputs[:-n_val], inputs[-n_val:]
        train_labels, val_labels = labels[:-n_val], labels[-n_val:]
    else:
        train_inputs, val_inputs = inputs, inputs
        train_labels, val_labels = labels, labels
    del inputs, labels
    # Petit dataset SFT (< 50 Mo) : placé directement sur GPU → zéro transfert par étape
    _octets_sft = (train_inputs.numel() + train_labels.numel()) * train_inputs.element_size()
    if device != "cpu" and _octets_sft < 50_000_000:
        train_inputs = train_inputs.to(device)
        train_labels = train_labels.to(device)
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
    if (nom_sortie == nom_base or _ckpt.fichier_modele(os.path.join(_ROOT, "model", nom_sortie))):
        raise SystemExit(f"Un modèle « {nom_sortie} » existe déjà.")
    batch_auto    = d.batch or _verdict.batch_sft(cfg_modele.n_embd, cfg_modele.n_layer,
                                                  cfg_modele.block_size, tok.taille_vocab)
    batch_size    = max(1, _demander("Batch size", min(batch_auto, len(train_inputs)), int))
    max_steps     = max(1, _demander("Nombre d'étapes",
                                     d.steps or _etapes_auto(len(train_inputs), batch_size), int))
    learning_rate = _demander("Learning rate", d.lr, float)
    eval_interval = max(1, _demander("Évaluer toutes les N étapes", d.eval or max(1, min(50, max_steps // 10)), int))

    v = _verdict.verdict(cfg_modele.n_embd, cfg_modele.n_layer, cfg_modele.block_size,
                         batch_size, tok.taille_vocab,
                         eco_vram=_hw.eco_vram_demande(), arch_version=cfg_modele.arch_version)
    print(f"\n  {v['texte']}")
    if _verdict.refuser(v):
        raise SystemExit(_verdict.CODE_IMPOSSIBLE)

    # ── PRÉPARATION DE L'ENTRAÎNEMENT ────────────────────────────
    MODEL_DIR       = os.path.join(_ROOT, "model", nom_sortie)
    if fiche.occupe(MODEL_DIR):
        print(f"\n  Un dossier « {nom_sortie} » qui ne vient pas de WishAI est déjà dans model/. Choisis un autre nom.")
        sys.exit(1)
    os.makedirs(MODEL_DIR, exist_ok=True)
    if os.environ.get("WISHAI_JETON"):     # lancé depuis un autre PC : la preuve voyage avec le dossier
        with open(os.path.join(MODEL_DIR, "distant.id"), "w", encoding="ascii") as f:
            f.write(os.environ["WISHAI_JETON"])
    CHECKPOINT_FILE = os.path.join(MODEL_DIR, "checkpoint.pt")
    BEST_FILE       = os.path.join(MODEL_DIR, "best_model.pt")
    LOG_FILE        = os.path.join(MODEL_DIR, "log_active.json")

    optimiseur = _hw.creer_adamw(modele, lr=learning_rate, device=device)

    log_data = {
        "hyperparams": {
            "batch_size": batch_size, "block_size": block_size,
            "max_iters": max_steps, "learning_rate": learning_rate,
            "eval_interval": eval_interval,
            "n_embd": cfg_modele.n_embd, "n_head": cfg_modele.n_head,
            "n_kv_head": cfg_modele.n_kv_head, "n_layer": cfg_modele.n_layer,
            "dropout": cfg_modele.dropout, "arch_version": cfg_modele.arch_version,
            "weight_tying": cfg_modele.weight_tying, "qk_norm": cfg_modele.qk_norm,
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
        "n_exemples": len(train_inputs), "n_val": n_val,
        "iteration_courante": 0,
        "steps": [],
        "status": "en cours",
        "pid": os.getpid(),
        "debut": time.strftime("%H:%M:%S"),
        "last_update": time.time(),
    }

    log_data["dataset_chemin"] = os.path.abspath(chemin_dataset)
    # Arrêt automatique seulement si le nombre d'étapes n'a été choisi par personne
    log_data["etapes_auto"] = not d.steps and max_steps == _etapes_auto(len(train_inputs), batch_size)

    start_iter = 0
    if os.path.exists(CHECKPOINT_FILE):
        print("\n  💾 Checkpoint SFT détecté — reprise automatique.")
        try:
            ckpt = charger_checkpoint(CHECKPOINT_FILE, map_location="cpu")
            _ckpt.modele_brut(modele).load_state_dict(ckpt["modele_state"])
            _hw.charger_optimiseur(optimiseur, ckpt.get("optimiseur_state"))
            start_iter = max(0, ckpt["iteration"] + 1)
            ancien = ckpt.get("log_data") or {}
            del ckpt
            _hw.vider_cache(device)
            chemin_sauve = ancien.get("dataset_chemin")
            if chemin_sauve and os.path.abspath(chemin_dataset) != os.path.abspath(chemin_sauve):
                raise SystemExit("Ce checkpoint vient d'un autre fichier d'exemples. Reprends avec le même fichier.")
            if ancien.get("genre") and ancien.get("genre") != genre:
                raise SystemExit("Ce checkpoint vient d'un autre type d'exemples.")
            log_data = ancien or log_data
            log_data["status"] = "en cours"
            log_data["modele_base"] = nom_base      # la base a pu être renommée depuis
            log_data["pid"], log_data["last_update"] = os.getpid(), time.time()
            max_steps, batch_size, learning_rate, eval_interval = plan_de_reprise(
                log_data, max_steps, batch_size, learning_rate, eval_interval)
            print(f"  → Reprise à l'étape {start_iter} sur {max_steps}")
        except SystemExit:
            raise
        except Exception as e:
            print(f"  ⚠️  Checkpoint SFT illisible : {e}")
            print("  → Reprise impossible (ancien conservé en .corrompu)")
            try:
                os.replace(CHECKPOINT_FILE, CHECKPOINT_FILE + ".corrompu")
            except OSError:
                pass
            raise SystemExit(1)

    # Le dashboard suit ce modèle
    _ecrire_json_atomique(LOG_FILE, log_data)
    _ecrire_json_atomique(os.path.join(_ROOT, "model", "active.json"), {"model": nom_sortie})
    _oublier_vieil_arret()

    _amp_on, _amp_dtype, _amp_ctx, scaler, _ = _hw.configurer_amp(device)
    modele, _compile_ok, _compile_detail = _hw.compiler_modele(modele, device)
    if _compile_ok:
        print("  torch.compile : activé")

    def get_batch(split):
        if split == "train":
            return _sft.get_batch_sft(train_inputs, train_labels, batch_size, device)
        return _sft.get_batch_sft(val_inputs, val_labels, batch_size, device)

    @torch.inference_mode()
    def estimer_perte():
        modele.eval()
        pertes = {}
        for split in ("train", "val"):
            # Générateur : ne copie qu'un lot à la fois sur le GPU, + 1 seul .item() par split.
            somme = torch.zeros((), device=device, dtype=torch.float32)
            nb_lots = 0
            if split == "val":
                for i in range(0, min(200, len(val_inputs)), batch_size):
                    X = val_inputs[i:i + batch_size].to(device, non_blocking=True).long()
                    Y = val_labels[i:i + batch_size].to(device, non_blocking=True).long()
                    with _amp_ctx:
                        _, p = modele(X, Y)
                    somme = somme + p.float()
                    nb_lots += 1
            else:
                for _ in range(4):
                    X, Y = get_batch(split)
                    with _amp_ctx:
                        _, p = modele(X, Y)
                    somme = somme + p.float()
                    nb_lots += 1
            pertes[split] = (somme / max(1, nb_lots)).item()
        modele.train()
        return pertes

    print("\n" + "=" * 62)
    print(f"  🚀  ENTRAÎNEMENT SFT — {start_iter} → {max_steps} étapes")
    print("=" * 62 + "\n")

    meilleure_val = float("inf")
    val_courante  = None
    nan_consecutifs = 0
    derniere_iter = start_iter - 1

    # Reprise : repartir du meilleur état déjà gardé, sinon la première évaluation l'écraserait
    if start_iter and os.path.exists(BEST_FILE):
        try:
            meilleure_val = charger_checkpoint(BEST_FILE, map_location="cpu")["val_loss"]
        except Exception as e:
            print(f"  ⚠️  best_model.pt illisible : {e}")
            meilleure_val = float(log_data.get("meilleure_val", float("inf")))
    elif os.path.exists(BEST_FILE):
        os.remove(BEST_FILE)

    # Arrêt automatique quand l'erreur ne baisse plus (seulement si le nombre d'étapes est automatique)
    auto = log_data.get("etapes_auto", False)
    repere = log_data.get("sft_repere", meilleure_val)
    sans_progres = int(log_data.get("sft_sans_progres", 0) or 0)
    dernier_ckpt = time.time()

    def essai():
        """Une réponse (ou un début de texte) écrite maintenant, pour voir ses progrès."""
        if genre == "qa":
            question = question_essai
            ids = ([tok.token_vers_id["<|prompt|>"]] + _sft._encoder_texte(tok, question)
                   + [tok.token_vers_id["<|response|>"]])[-block_size:]
        else:
            question, ids = "", [tok.token_vers_id["<|end|>"]]
        fin = tok.token_vers_id["<|end|>"]
        modele.eval()
        with torch.inference_mode(), _amp_ctx:
            sortie = _ckpt.modele_brut(modele).generer(torch.tensor([ids], device=device), 80, temperature=0.7)[0, len(ids):].tolist()
        modele.train()
        return question, tok.decoder(sortie[:sortie.index(fin)] if fin in sortie else sortie).strip()

    repere_temps, repere_iter = time.time() - _prot.temps_pause, start_iter

    modele.train()
    debut_run = time.time() - (log_data["steps"][-1].get("temps", 0) if log_data["steps"] else 0)
    _prot.set_stop_check(lambda: os.path.exists(FICHIER_STOP))
    try:
        for iteration in range(start_iter, max_steps):
            if not _prot.verifier_periodiquement(log_data, LOG_FILE):
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, derniere_iter, modele, optimiseur, log_data)
                print("  Arrêt propre — relance pour reprendre depuis le checkpoint.")
                _statut(log_data, LOG_FILE, "arret_critique")
                raise SystemExit(CODE_PAUSE)

            if os.path.exists(FICHIER_STOP):
                os.remove(FICHIER_STOP)
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, derniere_iter, modele, optimiseur, log_data)
                _statut(log_data, LOG_FILE, "arrete")
                raise SystemExit(CODE_ARRET)

            if _prot.ralentir_actif():
                time.sleep(_prot.ralentir_ms() / 1000.0)

            lr_now = _get_lr(iteration, max_steps, learning_rate)
            for pg in optimiseur.param_groups:
                pg["lr"] = lr_now

            optimiseur.zero_grad(set_to_none=True)
            X, Y = get_batch("train")
            with _amp_ctx:
                _, perte = modele(X, Y)

            if scaler.is_enabled():
                scaler.scale(perte).backward()
                scaler.unscale_(optimiseur)
                norme = torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
                if not torch.isfinite(norme):
                    scaler.update()
                    optimiseur.zero_grad(set_to_none=True)
                    nan_consecutifs += 1
                    if nan_consecutifs >= 20:
                        print("  ❌ 20 étapes NaN/Inf consécutives — arrêt pour protéger les poids.")
                        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, derniere_iter, modele, optimiseur, log_data)
                        _statut(log_data, LOG_FILE, "echec")
                        raise SystemExit(CODE_ECHEC)
                    continue
                scaler.step(optimiseur)
                scaler.update()
            else:
                perte.backward()
                norme = torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
                if not torch.isfinite(norme):
                    optimiseur.zero_grad(set_to_none=True)
                    nan_consecutifs += 1
                    if nan_consecutifs >= 20:
                        print("  ❌ 20 étapes NaN/Inf consécutives — arrêt pour protéger les poids.")
                        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, derniere_iter, modele, optimiseur, log_data)
                        _statut(log_data, LOG_FILE, "echec")
                        raise SystemExit(CODE_ECHEC)
                    continue
                optimiseur.step()
            nan_consecutifs = 0
            derniere_iter = iteration

            log_data["iteration_courante"] = iteration + 1

            # Le tableau de bord suit en direct : au plus toutes les 1,5 s (évite de saturer Windows)
            maintenant_log = time.time() - _prot.temps_pause
            if (iteration + 1) % 10 == 0 and (maintenant_log - repere_temps >= 1.5 or iteration == max_steps - 1):
                vitesse = (iteration + 1 - repere_iter) / max(maintenant_log - repere_temps, 1e-6)
                repere_temps, repere_iter = maintenant_log, iteration + 1
                log_data.update(vitesse_its=round(vitesse, 2), eta_secondes=round((max_steps - iteration - 1) / max(vitesse, .01)),
                                temp_gpu=_prot.lire_temp_gpu(), memoire=_prot.get_memoire(), last_update=time.time(),
                                progression=round((iteration + 1) / max_steps * 100, 1))
                _ecrire_json_atomique(LOG_FILE, log_data)

            if iteration % eval_interval == 0 or iteration == max_steps - 1:
                pertes = estimer_perte()
                val_courante = pertes["val"]
                question, reponse = essai() if iteration else ("", "")
                print(f"  Étape {iteration:>5}/{max_steps}  "
                      f"train_loss={pertes['train']:.4f}  val_loss={val_courante:.4f}  "
                      f"lr={lr_now:.2e}")
                log_data["steps"].append({
                    "step": iteration, "temps": int(time.time() - debut_run - _prot.temps_pause), "train_loss": pertes["train"],
                    "val_loss": val_courante, "lr": lr_now, "timestamp": time.time(),
                    "question": question[:200], "exemple": reponse[:400], "memoire": _prot.get_memoire(),
                })
                log_data["lr_actuel"] = lr_now
                log_data["last_update"] = time.time()
                _ecrire_json_atomique(LOG_FILE, log_data)

                if math.isfinite(val_courante) and val_courante < meilleure_val:
                    meilleure_val = val_courante
                    log_data["meilleure_val"] = val_courante
                    tmp_best = BEST_FILE + ".tmp"
                    torch.save({
                        "iteration": iteration,
                        "val_loss": val_courante,
                        "modele_state": _ckpt.poids_compacts(_ckpt.modele_brut(modele).state_dict()),
                    }, tmp_best)
                    os.replace(tmp_best, BEST_FILE)

                if math.isfinite(val_courante) and val_courante < repere - 0.005:
                    repere, sans_progres = val_courante, 0
                else:
                    sans_progres += 1
                if math.isfinite(repere):
                    log_data["sft_repere"] = repere
                log_data["sft_sans_progres"] = sans_progres
                if auto and arret_sft_auto(sans_progres, iteration, max_steps):
                    print(f"  ✅ L'erreur ne baisse plus : arrêt à l'étape {iteration}.")
                    log_data["arret_auto"] = True
                    log_data["etapes_prevues"] = max_steps
                    log_data["hyperparams"]["max_iters"] = log_data["iteration_courante"]
                    break

            # Toujours un checkpoint dès le début : une coupure précoce reste reprenable
            if iteration == start_iter or (iteration % 100 == 0 or time.time() - dernier_ckpt >= (120 if str(device) == "cpu" else 300)):
                _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, iteration, modele, optimiseur, log_data)
                dernier_ckpt = time.time()

    except KeyboardInterrupt:
        print("\n  ⏹️  Interruption manuelle — sauvegarde du checkpoint SFT...")
        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, derniere_iter, modele, optimiseur, log_data)
        print("  Relance ./wish sft pour reprendre.")
        raise SystemExit(CODE_ARRET)

    # ── SAUVEGARDE FINALE ────────────────────────────────────────
    val_restauree = _ckpt.restaurer_meilleur_modele(modele, BEST_FILE, val_courante, device)
    val_finale = val_restauree if val_restauree is not None else val_courante
    if val_restauree is not None:
        print(f"  🏆 Meilleur modèle SFT restauré (val_loss={val_restauree:.4f})")

    if log_data["steps"]:
        garde = (min(log_data["steps"], key=lambda s: s["val_loss"]) if val_restauree is not None
                 else log_data["steps"][-1])
        err_fin = val_finale if val_finale is not None else garde.get("val_loss")
        log_data["etat_garde"] = {"etape": garde["step"], "erreur": round(err_fin, 4) if err_fin is not None else None}
    _ckpt.sauvegarder_modele_final(
        MODEL_DIR, CHECKPOINT_FILE, nom_sortie, {"preset": "SFT"}, modele, device,
        cfg_modele.n_embd, cfg_modele.n_head, cfg_modele.n_layer, cfg_modele.block_size,
        cfg_modele.dropout, tok.taille_vocab, nb_params, log_data,
        val_loss_finale=val_finale,
    )
    tok.sauvegarder(os.path.join(MODEL_DIR, "tokenizer.json"))
    # « terminé » seulement une fois le modèle écrit : l'écran propose alors tout de suite de discuter
    log_data.update(status="termine", progression=100.0 if not log_data.get("arret_auto") else log_data.get("progression"),
                    eta_secondes=0, last_update=time.time())
    _ecrire_json_atomique(LOG_FILE, log_data)
    print(f"\n  ✅ Modèle SFT sauvegardé : model/{nom_sortie}/")
    print(f"  → Pour discuter avec : ./wish chat  (choisis '{nom_sortie}')")


if __name__ == "__main__":
    main()
