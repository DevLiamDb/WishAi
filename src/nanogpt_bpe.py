"""
================================================================
  WISHAI BPE — Entraîne ta propre IA de zéro
  Auteur  : Liam
  Version : 1.0.0 — Open Source
================================================================

COMMENT UTILISER CE PROJET (dans l'ordre) :

  Étape 1 — Télécharge des données d'entraînement
    python telecharger.py

  Étape 2 — Entraîne le tokenizer (une seule fois !)
    python tokenizer.py

  Étape 3 — Lance l'entraînement de ton IA
    python nanogpt_bpe.py

  Étape 4 — Surveille l'entraînement en direct
    Ouvre dashboard.html dans ton navigateur
    (sous VS Code : clic droit → "Open with Live Server")

  Étape 5 — Parle avec ton IA !
    ./wish chat --terminal

----------------------------------------------------------------
QU'EST-CE QU'UN TOKENIZER BPE ?

  L'IA ne lit pas les lettres directement — elle travaille
  avec des morceaux de mots appelés "tokens".
  Le BPE (Byte Pair Encoding) fusionne les séquences les plus
  fréquentes pour former des tokens plus grands :
    'h','e' → 'he' → 'the' → ' the' → ' the '  etc.

  Résultat avec un bloc de 256 tokens :
    Char-level : ~50 mots de contexte
    BPE 4000   : ~180 mots de contexte  (3× plus !)

----------------------------------------------------------------
QU'EST-CE QU'UN TRANSFORMER ?

  C'est l'architecture de base de GPT, Llama, Claude...
  Elle fonctionne avec de l'"attention" : chaque mot peut
  regarder tous les autres pour mieux comprendre le contexte.

  Structure d'un bloc :
    Texte encodé
      → Multi-Head Attention (chaque token regarde les autres)
      → + connexion résiduelle + LayerNorm
      → Feed-Forward Network (raisonnement local)
      → + connexion résiduelle + LayerNorm
    Représentation enrichie

  On empile N blocs → le modèle "réfléchit" de plus en plus
  profondément à chaque couche.

----------------------------------------------------------------
PRÉREQUIS (à installer une seule fois) :

  python require.py
----------------------------------------------------------------
STRUCTURE DE CE FICHIER :

  Ce script reste le point d'entrée (lancé par go.py / ./wish go),
  mais délègue l'essentiel à des modules dédiés dans src/core/ :

    core.presets             → configs matérielles + détection du PC
    core.protection_runtime  → surveillance RAM/VRAM/température
    core.config_wizard       → assistant de configuration interactif
    core.data_pipeline       → tokenizer + encodage BPE + cache
    core.checkpoints         → reprise, fine-tuning, sauvegarde

  Ce qui reste ici : création du modèle, AMP/compile, et la boucle
  d'entraînement elle-même — trop couplée à l'état local (modèle,
  optimiseur, data) pour être extraite sans tout complexifier.
================================================================
"""

import math
import torch
import os, sys, time, json, datetime
import contextlib as _contextlib
import signal as _sig

from tokenizer import VOCAB_SIZE as _VOCAB_SIZE
from model import WishAI_BPE, ConfigModele

from core import protection_runtime as _prot
from core import config_wizard as _wizard
from core import data_pipeline as _data
from core import checkpoints as _ckpt

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ================================================================
#  LANCEMENT DE LA CONFIGURATION
# ================================================================

_QUICK_MODE = "--quick" in sys.argv
cfg = _wizard.configurer_quick() if _QUICK_MODE else _wizard.configurer(_VOCAB_SIZE)

# Extraction des variables
nom_modele          = cfg["nom_modele"]
device              = cfg["device"]
batch_size          = cfg["batch_size"]
grad_accum_steps    = cfg.get("grad_accum_steps", 1)
block_size          = cfg["block_size"]
n_embd              = cfg["n_embd"]
n_head              = cfg["n_head"]
n_layer             = cfg["n_layer"]
dropout             = cfg["dropout"]
learning_rate       = cfg["learning_rate"]
checkpoint_interval = cfg["checkpoint_interval"]
eval_interval       = cfg["eval_interval"]
eval_iters          = cfg["eval_iters"]
max_iters           = 999_999_999   # sera ajusté par choisir_duree()

# ================================================================
#  TOKENIZER + DONNÉES D'ENTRAÎNEMENT
# ================================================================

tok, taille_vocab = _data.charger_tokenizer()

DATA_SOURCE, DATA_LANG = _data.choisir_donnees(_QUICK_MODE)

_data_dir   = os.path.dirname(DATA_SOURCE["chemin"])
CACHE_FILE  = os.path.join(_data_dir, "bpe_cache.pt")
RELOAD_FLAG = os.path.join(_ROOT, "data", DATA_LANG, "reload_requested.flag") if DATA_LANG != "custom" else None
_TEMP_DIR   = os.path.join(_ROOT, "TEMP")
os.makedirs(_TEMP_DIR, exist_ok=True)

data = _data.charger_ou_encoder(tok, DATA_SOURCE, CACHE_FILE, _ROOT, _TEMP_DIR)

# Division train/validation (90% / 10%)
#   Train : données sur lesquelles l'IA apprend
#   Val   : données JAMAIS vues pendant l'entraînement → mesure la vraie performance
n          = int(0.9 * len(data))
train_data = data[:n]
val_data   = data[n:]

print(f"\n  Train : {len(train_data):,} tokens (90%)")
print(f"  Val   : {len(val_data):,}   tokens (10%) — jamais vus pendant l'entraînement")
print(f"  RAM   : {data.element_size() * data.nelement() / 1e9:.2f} Go")

def get_batch(split):
    return _data.get_batch(train_data, val_data, block_size, batch_size, device, split)

# ================================================================
#  ARCHITECTURE DU MODÈLE GPT
# ================================================================
#
#  On implémente un GPT Decoder-Only — la même architecture
#  que GPT-2 (OpenAI), à plus petite échelle.
#
#  Flux de données :
#    [tokens] → Token Embedding + Position Embedding
#             → N × BlocTransformer
#             → LayerNorm finale
#             → Linear → probabilités sur le vocabulaire
# ================================================================

# Les classes du modèle (CoucheAttention, MultiTetesAttention, CoucheFFN,
# BlocTransformer, WishAI_BPE) vivent désormais dans src/model.py (importées
# plus haut). Paramétrées par ConfigModele → testables sans entraînement.


# ================================================================
#  CRÉATION DU MODÈLE
# ================================================================
print("\n" + "="*62)
print("  🧠  CRÉATION DU MODÈLE")
print("="*62)

_cfg_modele = ConfigModele(
    vocab_size=taille_vocab, n_embd=n_embd, n_head=n_head,
    n_layer=n_layer, block_size=block_size, dropout=dropout,
)
modele    = WishAI_BPE(_cfg_modele).to(device)
nb_params = sum(p.numel() for p in modele.parameters())
print(f"  Paramètres  : {nb_params:,}  ({nb_params/1e6:.1f}M)")
print(f"  Vocab       : {taille_vocab} tokens BPE")
print(f"  Contexte    : {block_size} tokens  ≈ {block_size * 3 // 4} mots")
print(f"  Architecture: {n_layer} couches × {n_head} têtes × {n_embd} dim")
print(f"  Device      : {device.upper()}")

# ── Précision mixte (AMP) — accélère et réduit la mémoire sur GPU NVIDIA ──
_amp_on = (device == "cuda")
if _amp_on:
    _amp_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    _amp_ctx   = torch.amp.autocast(device_type="cuda", dtype=_amp_dtype)
    print(f"  AMP         : activée ({'bfloat16' if _amp_dtype == torch.bfloat16 else 'float16'})")
else:
    _amp_dtype = torch.float32
    _amp_ctx   = _contextlib.nullcontext()
    print(f"  AMP         : désactivée (float32 sur {device.upper()})")
# GradScaler : indispensable en fp16 pour éviter les NaN ; inutile en bf16/float32.
scaler = torch.amp.GradScaler("cuda", enabled=(_amp_on and _amp_dtype == torch.float16))

# ── Compilation (PyTorch 2.x) — activée seulement sur Linux+CUDA ──
# (instable / non supportée sur Windows et MPS → on saute proprement)
_compile_status = "Non (ignoré)"
try:
    if hasattr(torch, "compile") and device == "cuda" and sys.platform.startswith("linux"):
        modele = torch.compile(modele)
        _compile_status = "Oui"
        print("  torch.compile : activé")
    else:
        print("  torch.compile : ignoré (Linux+CUDA uniquement)")
except Exception as _e:
    _compile_status = f"Erreur ({_e})"
    print(f"  torch.compile : indisponible ({_e}) — on continue sans")

@torch.no_grad()
def estimer_perte():
    """
    Calcule la perte moyenne sur train et val SANS modifier les poids.
    (torch.no_grad() désactive le calcul de gradient → plus rapide)

    Utilise eval_iters batches aléatoires pour une estimation stable.
    Retourne un dict : {"train": float, "val": float}
    """
    out = {}
    modele.eval()  # désactive le dropout pendant l'évaluation
    for split in ['train', 'val']:
        pertes = torch.zeros(eval_iters)
        for k in range(eval_iters):
            X, Y      = get_batch(split)
            _, p      = modele(X, Y)
            pertes[k] = p.item()
        out[split] = pertes.mean()
    modele.train()  # réactive le dropout pour l'entraînement
    return out

optimiseur = torch.optim.AdamW(modele.parameters(), lr=learning_rate)
#
#  AdamW = Adam + weight decay
#  C'est l'optimiseur standard pour les Transformers.
#  Il adapte le learning rate de chaque paramètre séparément.

# ── Learning Rate Scheduler (warmup + cosine decay) ─────────────
WARMUP_ITERS = 100      # étapes de montée progressive
LR_MIN       = learning_rate * 0.1   # LR minimum = 10% du LR initial

def get_lr(iteration):
    """Calcule le learning rate avec warmup et cosine decay."""
    if iteration < WARMUP_ITERS:
        return learning_rate * (iteration + 1) / WARMUP_ITERS

    decay_iters = 10_000 if (max_iters == 999_999_999) else (max_iters - WARMUP_ITERS)
    progress = (iteration - WARMUP_ITERS) / max(decay_iters, 1)
    progress = min(progress, 1.0)
    coeff = 0.5 * (1.0 + math.cos(math.pi * progress))
    return LR_MIN + coeff * (learning_rate - LR_MIN)

# tout va dans model/<nom>/ — propre et rangé (chemins absolus pour eviter
# tout bug de CWD entre la creation du dossier et l'ecriture du log)
MODEL_DIR = os.path.join(_ROOT, "model", nom_modele)
os.makedirs(MODEL_DIR, exist_ok=True)

CHECKPOINT_FILE = os.path.join(MODEL_DIR, "checkpoint.pt")
LOG_FILE        = os.path.join(MODEL_DIR, "log_active.json")

# le dashboard lit ce fichier pour savoir quel modèle surveiller
os.makedirs(os.path.join(_ROOT, "model"), exist_ok=True)
with open(os.path.join(_ROOT, "model", "active.json"), "w", encoding="utf-8") as _f:
    json.dump({"model": nom_modele}, _f)

log_data = {
    "hyperparams": {
        "batch_size"   : batch_size,
        "block_size"   : block_size,
        "max_iters"    : max_iters,
        "learning_rate": learning_rate,
        "n_embd"       : n_embd,
        "n_head"       : n_head,
        "n_layer"      : n_layer,
        "dropout"      : dropout,
        "nb_params"    : nb_params,
        "taille_vocab" : taille_vocab,
        "tokenizer"    : "BPE",
        "device"       : device,
        "gpu"          : torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "vram_total_go": round(cfg["vram_total_go"], 1),
        "ram_total_go" : round(cfg["ram_total_go"], 1),
        "nb_tokens_train": len(train_data),
    },
    "nom_modele" : nom_modele,
    "preset"     : cfg.get("preset", "CUSTOM"),
    "mode"       : "auto",
    "steps"      : [],
    "status"     : "en cours",
    "debut"      : time.strftime("%H:%M:%S"),
    "last_update": time.time(),
}

# ── Reprise depuis checkpoint / fine-tuning ──────────────────────
start_iter, log_data = _ckpt.gerer_reprise_ou_finetune(
    _QUICK_MODE, CHECKPOINT_FILE, _ROOT, device, modele, optimiseur, log_data
)

# ================================================================
#  SÉLECTEUR DE DURÉE D'ENTRAÎNEMENT
# ================================================================

def choisir_duree():
    """
    Demande combien de temps doit durer l'entraînement.

    Mode automatique (Entrée) :
      Mesure la val_loss toutes les eval_interval étapes.
      Si elle ne s'améliore plus pendant 5 évaluations → arrêt.
      C'est le mode recommandé pour obtenir le meilleur résultat.

    Mode minuté (ex: 60) :
      Lance un warmup de 100 étapes pour mesurer la vitesse,
      puis calcule exactement combien d'étapes rentrent
      dans le temps imparti.
    """
    global max_iters
    print("\n" + "="*62)
    print("  ⏱️   DURÉE D'ENTRAÎNEMENT")
    print("="*62)
    print("  Combien de minutes veux-tu entraîner ton IA ?")
    print()
    print("  Exemples : 30, 60, 120, 240, 480 (en minutes)")
    print("  [Entrée] = Mode automatique — s'arrête tout seul quand")
    print("             l'IA ne progresse plus (recommandé !)")
    print()
    saisie = input("  Minutes [auto] > ").strip()

    if not saisie:
        max_iters = 999_999_999
        log_data["hyperparams"]["max_iters"] = max_iters
        log_data["mode"] = "auto"
        print("  → Mode automatique — arrêt à la convergence (Ctrl+C pour forcer l'arrêt)")
        return start_iter

    try:
        minutes = float(saisie)
    except Exception:
        minutes = 60.0

    duree_s  = int(minutes * 60)
    hm       = (f"{int(minutes)//60}h{int(minutes)%60:02d}m"
                if minutes >= 60 else f"{int(minutes)}min")

    print(f"\n  Durée cible : {hm}")
    print("  Calcul de la vitesse sur 100 étapes de warmup...")

    debut_w = time.time()
    for _ in range(100):
        xb, yb    = get_batch('train')
        optimiseur.zero_grad(set_to_none=True)
        with _amp_ctx:
            _, loss_w = modele(xb, yb)
        scaler.scale(loss_w).backward()
        scaler.step(optimiseur)
        scaler.update()
    vitesse = 100 / max(time.time() - debut_w, 1e-6)

    new_start      = start_iter + 100
    iters_restants = int(vitesse * duree_s)
    new_max        = new_start + iters_restants
    heure_fin      = time.strftime("%H:%M", time.localtime(time.time() + duree_s))

    print(f"\n  Vitesse mesurée : {vitesse:.2f} it/s")
    print(f"  Étapes planifiées : {new_max:,}  ({iters_restants:,} après warmup)")
    print(f"  Fin prévue à      : {heure_fin}")

    confirm = input("\n  Confirmer ? [O/n] > ").strip().lower()
    if confirm != 'n':
        max_iters = new_max
        log_data["hyperparams"]["max_iters"] = max_iters
        log_data["mode"] = f"minuté {int(minutes)}min"
        print(f"  ✅ Entraînement jusqu'à l'étape {max_iters:,}")
    return new_start

if _QUICK_MODE:
    # Mode rapide : 30 minutes max, puis arrêt propre
    _QUICK_MAX_MINUTES = 30
    _QUICK_MAX_SEC     = _QUICK_MAX_MINUTES * 60
    print(f"\n  ⚡ Mode rapide — mesure de la vitesse (50 étapes)...")
    _t0_warmup = time.time()
    for _wi in range(50):
        _xw, _yw = get_batch('train')
        optimiseur.zero_grad(set_to_none=True)
        with _amp_ctx:
            _, _lw = modele(_xw, _yw)
            _lw = _lw / grad_accum_steps
        scaler.scale(_lw).backward()
        scaler.step(optimiseur)
        scaler.update()
    _vitesse_quick = 50 / max(time.time() - _t0_warmup, 1e-6)
    _iters_30min   = int(_vitesse_quick * _QUICK_MAX_SEC)
    max_iters      = start_iter + 50 + _iters_30min
    log_data["hyperparams"]["max_iters"] = max_iters
    log_data["mode"] = f"quick {_QUICK_MAX_MINUTES}min"
    new_start_iter  = start_iter + 50
    _heure_fin = time.strftime("%H:%M", time.localtime(time.time() + _QUICK_MAX_SEC))
    print(f"  Vitesse : {_vitesse_quick:.1f} it/s  →  ~{_iters_30min:,} étapes en {_QUICK_MAX_MINUTES} min")
    print(f"  Fin prévue à {_heure_fin}")
    _QUICK_DEADLINE = time.time() + _QUICK_MAX_SEC
else:
    _QUICK_DEADLINE = None
    new_start_iter = choisir_duree()

print("\n" + "="*62)
print("  🚀  ENTRAÎNEMENT EN COURS")
print("="*62)
print(f"  Étapes  : {new_start_iter:,} → {max_iters:,}")
print(f"  Vocab   : {taille_vocab} tokens BPE")
print(f"  Contexte: {block_size} tokens  ≈ {block_size * 3 // 4} mots")
print()
print("  Légende des métriques :")
print("  train_loss = erreur sur les données d'entraînement")
print("  val_loss   = erreur sur données jamais vues (plus importante !)")
print("  perp       = perplexité = e^(val_loss)  |  GPT-2 small ≈ 30")
print("  Gap        = val_loss − train_loss  |  idéal ≈ 0  (si > 0.3 → overfitting)")
print("="*62 + "\n")

# ── Initialisation des logs ──────────────────────────────────────
debut        = time.time()
LOG_INTERVAL = 50      # fréquence de mise à jour du log pour le dashboard
_dernier_log = time.time()

with open(LOG_FILE, "w", encoding="utf-8") as f:
    json.dump(log_data, f, ensure_ascii=False)

def _log_historique_temp():
    hist_file = os.path.join(_TEMP_DIR, "historique_entrainements.log")
    try:
        with open(hist_file, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] DÉBUT ENTRAÎNEMENT\n")
            f.write(f"  Modèle       : {nom_modele} ({cfg.get('preset', 'CUSTOM')})\n")
            f.write(f"  Source (BPE) : {DATA_SOURCE} (tokens: {len(train_data):,})\n")
            f.write(f"  Architecture : {n_layer} couches × {n_head} têtes × {n_embd} dim\n")
            f.write(f"  Paramètres   : {nb_params:,} ({nb_params/1e6:.1f}M)\n")
            f.write(f"  Contexte     : {block_size} tokens\n")
            gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
            f.write(f"  Device       : {device.upper()} ({gpu_name})\n")
            f.write(f"  AMP activé   : {'Oui' if _amp_on else 'Non'}\n")
            f.write(f"  Compile      : {_compile_status}\n")
            f.write(f"  Mode / Temps : {log_data.get('mode', 'auto')}\n")
            f.write("-" * 60 + "\n")
    except Exception:
        pass
_log_historique_temp()

# ── Early stopping ───────────────────────────────────────────────
_meilleur_val = float('inf')
_patience     = 5       # nb d'évaluations sans amélioration avant d'arrêter
_sans_progres = 0
_mode_auto    = (max_iters == 999_999_999)

# ── Arrêt propre au Ctrl+C ───────────────────────────────────────
_stop_demande = False
def _stop_handler(sig, frame):
    global _stop_demande
    _stop_demande = True
    print("\n⚠️  Ctrl+C détecté — arrêt propre en cours...")
_sig.signal(_sig.SIGINT, _stop_handler)

# ================================================================
#  BOUCLE D'ENTRAÎNEMENT PRINCIPALE
# ================================================================

for iteration in range(new_start_iter, max_iters):

    # ── Application du Learning Rate ─────────────────────────────
    lr_actuel = get_lr(iteration)
    for param_group in optimiseur.param_groups:
        param_group['lr'] = lr_actuel

    # ── Mise à jour du log toutes les LOG_INTERVAL étapes ────────
    #    (pour que le dashboard se rafraîchisse en temps réel)
    if iteration % LOG_INTERVAL == 0 and iteration > 0:
        maintenant    = time.time()
        duree_segment = max(maintenant - _dernier_log, 1e-6)
        vitesse       = round(LOG_INTERVAL / duree_segment, 2)
        restant       = (max_iters - iteration) / vitesse if vitesse > 0 else 0
        _dernier_log  = maintenant

        log_data["iteration_courante"] = iteration
        log_data["vitesse_its"]        = vitesse
        log_data["eta_secondes"]       = round(restant)
        log_data["progression"]        = round(iteration / max_iters * 100, 1)
        log_data["temp_gpu"]           = _prot.lire_temp_gpu()
        log_data["memoire"]            = _prot.get_memoire()
        log_data["lr_actuel"]          = lr_actuel
        log_data["last_update"]        = time.time()

        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(log_data, f, ensure_ascii=False)

    # ── Évaluation (toutes les eval_interval étapes) ─────────────
    if iteration % eval_interval == 0 or iteration == max_iters - 1:
        pertes = estimer_perte()
        ecoul  = time.time() - debut
        perp   = round(math.exp(pertes['val'].item()), 2)
        gap    = round(pertes['val'].item() - pertes['train'].item(), 4)

        print(f"Étape {iteration:6,}  │  train: {pertes['train']:.4f}  "
              f"val: {pertes['val']:.4f}  "
              f"perp: {perp:.1f}  "
              f"gap: {gap:+.4f}  │  {ecoul:.0f}s")

        # Génère un exemple de texte pour voir la progression
        exemple_texte = ""
        if iteration > 0:
            modele.eval()
            with torch.no_grad():
                contexte  = torch.zeros((1, 1), dtype=torch.long, device=device)
                ids_gen   = modele.generer(contexte, max_nouveaux_tokens=80)[0].tolist()
                exemple_texte = tok.decoder(ids_gen)
                print(f"  Exemple : {exemple_texte[:120].strip()!r}")
            modele.train()

        mem = _prot.get_memoire()
        print(f"  Mémoire : VRAM {mem['vram_go']:.2f}/{mem['vram_total_go']:.1f} Go  │  "
              f"RAM {mem['ram_go']:.1f} Go  │  GPU {_prot.lire_temp_gpu()}°C\n")

        # Sauvegarde dans le log
        log_data["steps"].append({
            "step"      : iteration,
            "train_loss": round(pertes['train'].item(), 4),
            "val_loss"  : round(pertes['val'].item(), 4),
            "temps"     : round(ecoul, 1),
            "exemple"   : exemple_texte[:120].strip(),
            "memoire"   : mem,
        })
        log_data["status"]      = "termine" if iteration == max_iters - 1 else "en cours"
        log_data["progression"] = round(iteration / max_iters * 100, 1)
        log_data["memoire"]     = mem
        log_data["temp_gpu"]    = _prot.lire_temp_gpu()
        log_data["last_update"] = time.time()

        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(log_data, f, ensure_ascii=False)

        # ── Export embeddings pour le visualiseur (visual/index.html) ──
        try:
            import numpy as _np
            _w = _ckpt.modele_brut(modele).token_embedding.weight.detach().cpu().float().numpy()
            # PCA 2D rapide (< 5ms pour 4000×64)
            _X   = _w - _w.mean(axis=0)
            _cov = _np.cov(_X.T)
            _val, _vec = _np.linalg.eigh(_cov)
            _top2 = _np.argsort(_val)[::-1][:2]
            _proj = (_X @ _vec[:, _top2]).tolist()
            _vocab = [tok.id_vers_token.get(i, f"<{i}>") for i in range(len(_proj))]
            _emb_json = {
                "step"      : iteration,
                "val_loss"  : round(pertes['val'].item(), 4),
                "n_embd"    : n_embd,
                "vocab_size": len(_vocab),
                "updated"   : time.strftime("%Y-%m-%d %H:%M:%S"),
                "tokens"    : _vocab,
                "x"         : [round(p[0], 5) for p in _proj],
                "y"         : [round(p[1], 5) for p in _proj],
            }
            with open(os.path.join(MODEL_DIR, "embeddings.json"), "w", encoding="utf-8") as _ef:
                json.dump(_emb_json, _ef, ensure_ascii=False)
        except Exception:
            pass  # silencieux — la visualisation est un bonus

        # Vérification sécurité mémoire/température
        if not _prot.check_securite(log_data, LOG_FILE):
            print("\n🛑 Limite mémoire ou température atteinte — sauvegarde et arrêt")
            break

        # Early stopping (mode automatique uniquement)
        if _mode_auto:
            val_actuel = pertes['val'].item()
            if val_actuel < _meilleur_val - 0.005:
                _meilleur_val = val_actuel
                _sans_progres = 0

                # 🏆 Sauvegarde du meilleur modele
                try:
                    best_ckpt = {
                        "modele_state": _ckpt.modele_brut(modele).state_dict(),
                        "optimiseur_state": optimiseur.state_dict(),
                        "iteration": iteration,
                        "val_loss": val_actuel
                    }
                    torch.save(best_ckpt, os.path.join(MODEL_DIR, "best_model.pt"))
                    print(f"  🏆 Nouveau meilleur modele sauvegarde (val_loss: {val_actuel:.4f})")
                except Exception:
                    pass
            else:
                _sans_progres += 1
                print(f"  ⏳ Pas d'amélioration {_sans_progres}/{_patience} "
                      f"(meilleure val_loss : {_meilleur_val:.4f})")
                if _sans_progres >= _patience:
                    print(f"\n✅ Convergence atteinte — val_loss stable à {_meilleur_val:.4f}")
                    print("   L'IA a atteint son meilleur niveau sur ces données.")
                    break

    # ── Checkpoint + hot-reload (toutes les checkpoint_interval étapes) ──
    if iteration % checkpoint_interval == 0 and iteration > 0:
        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, iteration, modele, optimiseur, log_data)

        # Rechargement à chaud si nouvelles sources ajoutées
        if RELOAD_FLAG and os.path.exists(RELOAD_FLAG):
            print(f"\n  ♻️  Nouvelles données détectées (étape {iteration}) — "
                  "ré-tokenisation en cours...")
            os.remove(RELOAD_FLAG)
            data = _data.recharger_donnees(tok, DATA_SOURCE, CACHE_FILE)
            n          = int(0.9 * len(data))
            train_data = data[:n]
            val_data   = data[n:]
            print(f"  ✅ {len(data):,} tokens disponibles — reprise de l'entraînement\n")

    # ── Etape d'entrainement ──────────────────────────────────────
    optimiseur.zero_grad(set_to_none=True)
    for micro_step in range(grad_accum_steps):
        xb, yb        = get_batch('train')
        with _amp_ctx:
            logits, perte = modele(xb, yb)
            perte = perte / grad_accum_steps
        scaler.scale(perte).backward()
    scaler.step(optimiseur)
    scaler.update()

    # Phase 1 protection : ralentit si RAM en alerte
    if _prot.ralentir_actif():
        time.sleep(_prot.ralentir_ms() / 1000)

    if _stop_demande:
        print("\n  Arrêt propre en cours — sauvegarde du modèle...")
        break

    if _QUICK_DEADLINE and time.time() >= _QUICK_DEADLINE:
        print(f"\n  ⏱️  30 minutes écoulées — arrêt du mode rapide.")
        break

# ================================================================
#  SAUVEGARDE FINALE DU MODÈLE
# ================================================================
_ckpt.sauvegarder_modele_final(
    MODEL_DIR, CHECKPOINT_FILE, nom_modele, cfg, modele, device,
    n_embd, n_head, n_layer, block_size, dropout,
    taille_vocab, nb_params, log_data
)
