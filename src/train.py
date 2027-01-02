"""
================================================================
  WISHAI BPE — Entraîne ta propre IA de zéro
  Auteur  : Liam
  Version : 1.0.0 — Open Source
================================================================

COMMENT UTILISER CE PROJET (dans l'ordre) :

  Étape 1 — Télécharge des données d'entraînement
    python downloader.py

  Étape 2 — Entraîne le tokenizer (une seule fois !)
    python tokenizer.py

  Étape 3 — Lance l'entraînement de ton IA
    python src/train.py

  Étape 4 — Surveille l'entraînement en direct
    Ouvre ui/index.html dans ton navigateur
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
import gc
import os, sys, time, json, datetime, shutil
import signal as _sig

# Allocateur PyTorch avant import torch (réduit la fragmentation VRAM)
if sys.platform.startswith("linux"):
    os.environ.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
elif sys.platform == "win32":
    os.environ.setdefault("PYTORCH_ALLOC_CONF", "max_split_size_mb:128")

import torch

from tokenizer import VOCAB_SIZE as _VOCAB_SIZE
from model import WishAI_BPE, ConfigModele

from core.locks import reserver_entrainement
from core import hardware as _hw
from core import protection_runtime as _prot
from core import config_wizard as _wizard
import custom_data
from core import data_pipeline as _data
from core import checkpoints as _ckpt
from core import verdict as _verdict
from core import estimation as _estimation
from core import fiche
from core.resume import CODE_ARRET_CRITIQUE as _CODE_ARRET_CRITIQUE

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ================================================================
#  LANCEMENT DE LA CONFIGURATION
# ================================================================

_QUICK_MODE = "--quick" in sys.argv

# --resume : relance automatique par go.py après un arrêt critique (RAM/VRAM/température).
# On réutilise la configuration exacte de l'entraînement interrompu, sans poser de questions.
_RESUME_FILE  = os.path.join(_ROOT, "system", "resume_state.json")
_RESUME       = ("--resume" in sys.argv) and not _QUICK_MODE
# WISHAI_REPRISE=<nom> : reprendre cette IA interrompue (application, ou après une protection)
_REPRISE_NOM  = os.environ.get("WISHAI_REPRISE")
if _REPRISE_NOM:
    _RESUME_FILE = os.path.join(_ROOT, "model", _REPRISE_NOM, "reprise.json")
    _RESUME      = True
_etat_reprise = None
if _RESUME:
    try:
        with open(_RESUME_FILE, encoding="utf-8") as _f:
            _etat_reprise = json.load(_f)
        _etat_reprise["cfg"]; _etat_reprise["data_source"]; _etat_reprise["max_iters"]; _etat_reprise["data_lang"]
    except Exception:
        _etat_reprise = None
    if _etat_reprise is None and _REPRISE_NOM:
        print("  ❌ Cette IA n'a pas d'état de reprise lisible.")
        sys.exit(1)
    if _etat_reprise is None:
        print("  ⚠️  Pas d'état de reprise exploitable — configuration interactive.")
        _RESUME = False

if _RESUME:
    cfg = _etat_reprise["cfg"]
    _prot.configurer_limites_memoire(cfg["vram_total_go"], cfg["ram_total_go"])
    print("\n" + "="*62)
    print(f"  🔁  REPRISE AUTOMATIQUE — modèle « {cfg['nom_modele']} »")
    print("="*62)
else:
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

reserver_entrainement()     # un seul entraînement à la fois (hérité de quick.py)

# Une reprise relit le tokenizer de l'IA : celui du système a pu changer depuis
_TOK_SYSTEME = os.path.join(_ROOT, "system", "tokenizer.json")
_TOK_IA      = os.path.join(_ROOT, "model", nom_modele, "tokenizer.json")
tok, taille_vocab = _data.charger_tokenizer(_TOK_IA if _RESUME and os.path.isfile(_TOK_IA) else _TOK_SYSTEME)

# Verdict avant de charger les données : autant le savoir tout de suite
_arch_v_verdict = (int(cfg.get("arch_version") or 1) if _RESUME
                   else (2 if os.environ.get("WISHAI_ARCH", "").strip().lower() in ("2", "v2")
                         else int(cfg.get("arch_version") or 1)))
_v = _verdict.verdict(n_embd, n_layer, block_size, batch_size, taille_vocab,
                      eco_vram=_hw.eco_vram_demande(), arch_version=_arch_v_verdict)
print(f"\n  {_v['texte']}")
if _verdict.refuser(_v):
    print("  Choisis une taille plus petite (WISHAI_FORCE=1 pour essayer quand même).")
    sys.exit(_verdict.CODE_IMPOSSIBLE)

if _RESUME:
    DATA_SOURCE, DATA_LANG = _etat_reprise["data_source"], _etat_reprise["data_lang"]
    print(f"  → Données : {DATA_SOURCE['chemin']}")
else:
    DATA_SOURCE, DATA_LANG = _data.choisir_donnees(_QUICK_MODE)

_data_dir   = (os.path.dirname(DATA_SOURCE["chemin"])
               if DATA_SOURCE.get("type") == "manifest" else DATA_SOURCE["chemin"])
CACHE_FILE  = os.path.join(_data_dir, "bpe_cache.pt")
_fichiers_src = DATA_SOURCE.get("fichiers") or []
if len(_fichiers_src) == 1 and (os.environ.get("WISHAI_DONNEES") or _RESUME):
    CACHE_FILE = os.path.join(_data_dir, f"bpe_cache_{os.path.basename(_fichiers_src[0])}.pt")
if _RESUME and os.path.isfile(_TOK_IA) and not _data.meme_tokenizer(tok, _TOK_SYSTEME):
    CACHE_FILE = os.path.join(_ROOT, "model", nom_modele, "bpe_cache.pt")     # le cache commun ne convient plus
RELOAD_FLAG = os.path.join(_ROOT, "data", DATA_LANG, "reload_requested.flag") if DATA_LANG != "custom" else None
_TEMP_DIR   = os.path.join(_ROOT, "TEMP")
os.makedirs(_TEMP_DIR, exist_ok=True)

data = _data.charger_ou_encoder(tok, DATA_SOURCE, CACHE_FILE, _ROOT, _TEMP_DIR)

# Division train/validation (90% / 10%)
#   Train : données sur lesquelles l'IA apprend
#   Val   : données JAMAIS vues pendant l'entraînement → mesure la vraie performance
# Découpage par morceaux entrelacés : ajouter des données plus tard (rechargement
# à chaud) ne fait jamais passer un morceau de validation dans l'entraînement.
train_data, val_data = _data.decouper_train_val(data, block_size, sans_copie=True)
if len(val_data) <= block_size:
    print("❌ Pas assez de texte pour cette mémoire de lecture : ajoute du texte ou réduis-la.")
    sys.exit(1)

print(f"\n  Train : {len(train_data):,} tokens (90%)")
print(f"  Val   : {len(val_data):,}   tokens (10%) — jamais vus pendant l'entraînement")
print(f"  Dataset : {data.element_size() * data.nelement() / 1e9:.2f} Go (vue sans copie)")
del data
gc.collect()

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

_hw.activer_optimisations(device)
if _RESUME:
    _arch_v = int(cfg.get("arch_version") or 1)
else:
    _arch_v = 2 if os.environ.get("WISHAI_ARCH", "").strip().lower() in ("2", "v2") else int(cfg.get("arch_version") or 1)
cfg["arch_version"] = _arch_v
_cfg_modele = ConfigModele(
    vocab_size=taille_vocab, n_embd=n_embd, n_head=n_head,
    n_layer=n_layer, block_size=block_size, dropout=dropout,
    arch_version=_arch_v,
)
_eco_vram = _hw.eco_vram_demande()
modele    = WishAI_BPE(_cfg_modele, grad_checkpoint=_eco_vram).to(device)
nb_params = sum(p.numel() for p in modele.parameters())
print(f"  Paramètres  : {nb_params:,}  ({nb_params/1e6:.1f}M)")
print(f"  Vocab       : {taille_vocab} tokens BPE")
print(f"  Contexte    : {block_size} tokens  ≈ {block_size * 3 // 4} mots")
print(f"  Architecture: {n_layer} couches × {n_head} têtes × {n_embd} dim"
      + (f" (v2 : GQA { _cfg_modele.n_kv_head } KV, Weight Tying, QK-Norm)" if _arch_v >= 2 else ""))
print(f"  Device      : {device.upper()}")
if _eco_vram:
    print("  Éco VRAM    : activé (gradient checkpointing)")

# ── Précision mixte (AMP) — adaptée au matériel (CUDA, ROCm, XPU, MPS, CPU) ──
_amp_on, _amp_dtype, _amp_ctx, scaler, _amp_label = _hw.configurer_amp(device)
if _amp_on:
    print(f"  AMP         : activée ({_amp_label})")
else:
    print(f"  AMP         : désactivée (float32 sur {device.upper()})")

# ── Compilation (PyTorch 2.x) — activée seulement sur Linux+GPU supporté ──
# (instable / non supportée sur Windows et MPS → on saute proprement)
modele, _compile_ok, _compile_detail = _hw.compiler_modele(modele, device)
_compile_status = "Oui" if _compile_ok else f"Non ({_compile_detail})"
print(f"  torch.compile : {_compile_detail}")

@torch.inference_mode()
def estimer_perte():
    """
    Calcule la perte moyenne sur train et val SANS modifier les poids.
    (torch.inference_mode() + AMP + 1 seule sync .item() par split)

    Utilise eval_iters batches aléatoires pour une estimation stable.
    Retourne un dict : {"train": float, "val": float}
    """
    out = {}
    modele.eval()  # désactive le dropout pendant l'évaluation
    for split in ['train', 'val']:
        somme = torch.zeros((), device=device, dtype=torch.float32)
        for _ in range(eval_iters):
            X, Y = get_batch(split)
            with _amp_ctx:
                _, p = modele(X, Y)
            somme = somme + p.float()
        out[split] = (somme / eval_iters).cpu()
    modele.train()  # réactive le dropout pour l'entraînement
    return out

optimiseur = _hw.creer_adamw(modele, lr=learning_rate, device=device)

GRAD_CLIP = 1.0     # norme maximale du gradient (évite les pics de loss qui ruinent le modèle)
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

def _pas_entrainement():
    """
    UN pas d'entraînement complet : grad_accum_steps micro-batches, clipping du
    gradient, mise à jour des poids. Utilisé par la boucle principale ET par les
    mesures de vitesse (sinon la durée estimée serait fausse avec grad_accum > 1).

    Retourne True si le pas est valide, False si le gradient était NaN/inf
    (le pas est alors ignoré et les poids restent intacts).
    """
    optimiseur.zero_grad(set_to_none=True)
    for _ in range(grad_accum_steps):
        xb, yb = get_batch('train')
        with _amp_ctx:
            _, perte = modele(xb, yb)
            perte = perte / grad_accum_steps
        scaler.scale(perte).backward()
    scaler.unscale_(optimiseur)          # sans effet si le GradScaler est désactivé
    norme = torch.nn.utils.clip_grad_norm_(modele.parameters(), GRAD_CLIP)
    if not torch.isfinite(norme):
        optimiseur.zero_grad(set_to_none=True)
        if scaler.is_enabled():
            scaler.update()
        return False
    scaler.step(optimiseur)
    scaler.update()
    return True


def _appliquer_lr(iteration):
    lr = get_lr(iteration)
    for g in optimiseur.param_groups:
        g['lr'] = lr
    return lr


# tout va dans model/<nom>/ — propre et rangé (chemins absolus pour eviter
# tout bug de CWD entre la creation du dossier et l'ecriture du log)
MODEL_DIR = os.path.join(_ROOT, "model", nom_modele)
if fiche.occupe(MODEL_DIR):
    print(f"\n  Un dossier « {nom_modele} » qui ne vient pas de WishAI est déjà dans model/. Choisis un autre nom.")
    sys.exit(1)
os.makedirs(MODEL_DIR, exist_ok=True)
if os.environ.get("WISHAI_JETON"):     # lancé depuis un autre PC : la preuve voyage avec le dossier
    with open(os.path.join(MODEL_DIR, "distant.id"), "w", encoding="ascii") as f:
        f.write(os.environ["WISHAI_JETON"])
# chaque modèle garde son tokenizer : un prochain entraînement peut changer celui du système
if not _RESUME:
    shutil.copy2(os.path.join(_ROOT, "system", "tokenizer.json"), os.path.join(MODEL_DIR, "tokenizer.json"))

CHECKPOINT_FILE = os.path.join(MODEL_DIR, "checkpoint.pt")
BEST_FILE       = os.path.join(MODEL_DIR, "best_model.pt")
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
        "arch_version" : _cfg_modele.arch_version,
        "n_kv_head"    : _cfg_modele.n_kv_head,
        "weight_tying" : _cfg_modele.weight_tying,
        "qk_norm"      : _cfg_modele.qk_norm,
        "tokenizer"    : "BPE",
        "device"       : device,
        "gpu"          : _hw.infos_materiel(device)["nom"],
        "vram_total_go": round(cfg["vram_total_go"], 1),
        "ram_total_go" : round(cfg["ram_total_go"], 1),
        "nb_tokens_train": len(train_data),
    },
    "nom_modele" : nom_modele,
    "preset"     : cfg.get("preset", "CUSTOM"),
    "mode"       : "auto",
    "textes"     : ", ".join(_data.noms_appris(DATA_SOURCE)) or None,   # pour la fiche de l'IA
    "steps"      : [],
    "status"     : "en cours",
    "debut"      : time.strftime("%H:%M:%S"),
    "last_update": time.time(),
}

# ── Reprise depuis checkpoint / fine-tuning ──────────────────────
start_iter, log_data = _ckpt.gerer_reprise_ou_finetune(
    _QUICK_MODE, CHECKPOINT_FILE, _ROOT, device, modele, optimiseur, log_data,
    auto_reprise=_RESUME,
)

# Pour l'écran d'entraînement (le journal d'un checkpoint ancien n'a pas ces champs)
log_data["hyperparams"]["grad_accum_steps"] = grad_accum_steps
_facteur = _estimation.facteur_pc(defaut=None)
if _facteur:     # débit habituel de ce PC pour cette taille, en tokens par seconde
    log_data["debit_attendu"] = round(_estimation.debit(cfg) * _facteur)

# Nouveau départ (pas de reprise) : un best_model.pt laissé par un ancien entraînement du
# même nom ne doit pas être « restauré » à la fin à la place du modèle actuel.
if start_iter == 0 and os.path.exists(BEST_FILE):
    try:
        os.remove(BEST_FILE)
    except OSError:
        pass

# ================================================================
#  SÉLECTEUR DE DURÉE D'ENTRAÎNEMENT
# ================================================================

_DEADLINE = None    # fixé par choisir_duree() en mode minuté
_DUREE_S  = None    # durée demandée, en secondes ; None en mode auto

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
    global max_iters, _DEADLINE, _DUREE_S
    if _RESUME:
        # Reprise automatique : on garde le plan de l'entraînement interrompu.
        max_iters = _etat_reprise["max_iters"]
        log_data["hyperparams"]["max_iters"] = max_iters
        log_data["mode"] = _etat_reprise.get("mode", "auto")
        print(f"  → Reprise du plan initial : étape {start_iter:,} → {max_iters:,} ({log_data['mode']})")
        return start_iter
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

    # 2 pas non chronométrés pour absorber une éventuelle compilation torch.compile (Linux)
    for _c in range(2):
        _appliquer_lr(start_iter + _c)
        _pas_entrainement()
    _hw.synchroniser(device)

    debut_w = time.time()
    for _w in range(100):
        _appliquer_lr(start_iter + 2 + _w)
        _pas_entrainement()      # même pas complet que l'entraînement (grad_accum inclus)
    _hw.synchroniser(device)
    vitesse = 100 / max(time.time() - debut_w, 1e-6)

    new_start      = start_iter + 102
    # 90 % du temps : le reste absorbe les évaluations, checkpoints et ralentissements
    iters_restants = int(vitesse * duree_s * 0.9)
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
        _DUREE_S = duree_s
        _DEADLINE = time.time() + duree_s     # plafond dur : jamais plus long que demandé
        print(f"  ✅ Entraînement jusqu'à l'étape {max_iters:,} (au plus {hm})")
    return new_start

_TAILLE = os.environ.get("WISHAI_TAILLE")   # posé par l'application : la durée dépend des textes
_STEPS_FORCE = 0
try:
    _STEPS_FORCE = max(0, int(os.environ.get("WISHAI_STEPS") or 0))
except ValueError:
    _STEPS_FORCE = 0

if _RESUME:
    new_start_iter = choisir_duree()
    duree = (_etat_reprise or {}).get("duree_s")
    if duree:
        deja = log_data["steps"][-1].get("temps", 0) if log_data.get("steps") else 0
        _QUICK_DEADLINE = time.time() + max(1, int(duree) - int(deja))
    else:
        _QUICK_DEADLINE = None
elif _STEPS_FORCE > 0:
    max_iters = start_iter + _STEPS_FORCE
    log_data["hyperparams"]["max_iters"] = max_iters
    log_data["mode"] = f"{_STEPS_FORCE} étapes"
    new_start_iter, _QUICK_DEADLINE = start_iter, None
elif _QUICK_MODE and _TAILLE:
    max_iters = max(start_iter + 1, _estimation.etapes(
        cfg, len(train_data), int(os.environ.get("WISHAI_LECTURES") or _estimation.LECTURES)))
    log_data["hyperparams"]["max_iters"] = max_iters
    log_data["mode"] = "selon les textes"
    new_start_iter, _QUICK_DEADLINE = start_iter, None
elif _QUICK_MODE and start_iter > 0:
    _QUICK_MAX_SEC = 30 * 60
    max_iters = max(start_iter + 1, int(log_data.get("hyperparams", {}).get("max_iters", start_iter + 500)))
    deja = log_data["steps"][-1].get("temps", 0) if log_data.get("steps") else 0
    _DUREE_S = _QUICK_MAX_SEC
    new_start_iter = start_iter
    _QUICK_DEADLINE = time.time() + max(1, _QUICK_MAX_SEC - int(deja))
elif _QUICK_MODE:
    # Mode rapide : 30 minutes max, puis arrêt propre
    _QUICK_MAX_MINUTES = 30
    _QUICK_MAX_SEC     = _QUICK_MAX_MINUTES * 60
    print(f"\n  ⚡ Mode rapide — mesure de la vitesse (50 étapes)...")
    # 2 pas non chronométrés pour absorber une éventuelle compilation torch.compile (Linux)
    for _ci in range(2):
        _appliquer_lr(start_iter + _ci)
        _pas_entrainement()
    _hw.synchroniser(device)
    _t0_warmup = time.time()
    for _wi in range(50):
        _appliquer_lr(start_iter + 2 + _wi)
        _pas_entrainement()
    _hw.synchroniser(device)
    _vitesse_quick = 50 / max(time.time() - _t0_warmup, 1e-6)
    _iters_30min   = int(_vitesse_quick * _QUICK_MAX_SEC)
    max_iters      = start_iter + 52 + _iters_30min
    log_data["hyperparams"]["max_iters"] = max_iters
    log_data["mode"] = f"quick {_QUICK_MAX_MINUTES}min"
    _DUREE_S = _QUICK_MAX_SEC
    new_start_iter  = start_iter + 52
    _heure_fin = time.strftime("%H:%M", time.localtime(time.time() + _QUICK_MAX_SEC))
    print(f"  Vitesse : {_vitesse_quick:.1f} it/s  →  ~{_iters_30min:,} étapes en {_QUICK_MAX_MINUTES} min")
    print(f"  Fin prévue à {_heure_fin}")
    _QUICK_DEADLINE = time.time() + _QUICK_MAX_SEC
else:
    _QUICK_DEADLINE = None
    new_start_iter = choisir_duree()

# Plafond de durée (mode minuté) — voir choisir_duree()
if _DEADLINE is not None:
    _QUICK_DEADLINE = _DEADLINE

# Etat de reprise : tout ce qu'il faut pour relancer SANS question après un arrêt critique
_REPRISE_IA = os.path.join(MODEL_DIR, "reprise.json")    # reste avec l'IA : reprise même après un autre entraînement
if not _RESUME:
    for _cible in [_REPRISE_IA] + ([] if _QUICK_MODE else [_RESUME_FILE]):
        try:
            with open(_cible + ".tmp", "w", encoding="utf-8") as _f:
                json.dump({"cfg": cfg, "data_source": DATA_SOURCE, "data_lang": DATA_LANG,
                           "max_iters": max_iters, "mode": log_data.get("mode", "auto"),
                           "duree_s": _DUREE_S},
                          _f, ensure_ascii=False)
            os.replace(_cible + ".tmp", _cible)
        except Exception as _e:
            print(f"  ⚠️  Etat de reprise non sauvegardé ({_e}) : pas de reprise possible.")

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
_deja        = log_data["steps"][-1].get("temps", 0) if log_data["steps"] else 0   # temps d'avant la reprise
debut        = time.time() - _deja
_dernier_ckpt = time.time()
# une coupure ne coûte jamais plus de 5 minutes (2 sans carte graphique, où chaque étape coûte cher)
CHECKPOINT_SECONDES = 120 if str(device) == "cpu" else 300
LOG_INTERVAL = 50      # fréquence de mise à jour du log pour le dashboard
_dernier_log = time.time()
_iter_log    = new_start_iter   # étape de la dernière mesure de vitesse

def _ecrire_log_atomique(chemin, donnees):
    """Écriture JSON atomique avec reprises sur PermissionError (Windows) et sans NaN."""
    def _nettoyer(v):
        if isinstance(v, float):
            return v if math.isfinite(v) else None
        if isinstance(v, dict):
            return {k: _nettoyer(val) for k, val in v.items()}
        if isinstance(v, list):
            return [_nettoyer(val) for val in v]
        return v
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_nettoyer(donnees), f, ensure_ascii=False)
    for essai in range(25):
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == 24:
                return
            time.sleep(0.05)


log_data["pid"] = os.getpid()      # pour savoir plus tard si cet entraînement vit encore
log_data["last_update"] = time.time()      # à la reprise, l'ancienne date ferait croire à une coupure
_ecrire_log_atomique(LOG_FILE, log_data)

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
            gpu_name = _hw.infos_materiel(device)["nom"]
            f.write(f"  Device       : {device.upper()} ({gpu_name})\n")
            f.write(f"  AMP activé   : {'Oui' if _amp_on else 'Non'}\n")
            f.write(f"  Compile      : {_compile_status}\n")
            f.write(f"  Mode / Temps : {log_data.get('mode', 'auto')}\n")
            f.write("-" * 60 + "\n")
    except Exception:
        pass
_log_historique_temp()

# ── Early stopping ───────────────────────────────────────────────
_meilleur_val = float(log_data.get("early_meilleur_val", float("inf")))
_patience     = 5       # nb d'évaluations sans amélioration avant d'arrêter
_sans_progres = int(log_data.get("early_sans_progres", 0) or 0)
_mode_auto    = (max_iters == 999_999_999)
# Meilleure val_loss déjà sauvegardée dans best_model.pt (persistée dans log_data,
# donc retrouvée après une reprise)
_meilleure_val_sauvee = log_data.get("meilleure_val", float('inf'))

_arret_critique = False    # protection RAM/VRAM/température déclenchée
_divergence     = False    # trop de pas consécutifs avec gradient NaN/inf
_pas_invalides  = 0
_PAS_INVALIDES_MAX = 20

# ── Arrêt propre au Ctrl+C ───────────────────────────────────────
_stop_demande = False
_FICHIER_STOP = os.path.join(_ROOT, "system", "stop")
if os.path.exists(_FICHIER_STOP):
    os.remove(_FICHIER_STOP)
def _stop_handler(sig, frame):
    global _stop_demande
    _stop_demande = True
    print("\n⚠️  Ctrl+C détecté — arrêt propre en cours...")
_sig.signal(_sig.SIGINT, _stop_handler)
try:
    _sig.signal(_sig.SIGTERM, _stop_handler)   # go.py peut demander un arrêt propre
except (ValueError, OSError, AttributeError):
    pass
# Ctrl+C et « wishai stop » interrompent aussi une pause protection
_prot.set_stop_check(lambda: _stop_demande or os.path.exists(_FICHIER_STOP))

# ================================================================
#  BOUCLE D'ENTRAÎNEMENT PRINCIPALE
# ================================================================

_etape_faite = new_start_iter - 1
iteration = _etape_faite
for iteration in range(new_start_iter, max_iters):
    if _stop_demande or os.path.exists(_FICHIER_STOP):
        _stop_demande = True
        print("\n  Arrêt propre en cours — sauvegarde du modèle...")
        break

    # ── Application du Learning Rate ─────────────────────────────
    lr_actuel = _appliquer_lr(iteration)

    # ── Mise à jour du log toutes les LOG_INTERVAL étapes ────────
    #    (pour que le dashboard se rafraîchisse en temps réel)
    if iteration % LOG_INTERVAL == 0 and iteration > 0:
        maintenant    = time.time() - _prot.temps_pause
        duree_segment = max(maintenant - _dernier_log, 1e-6)
        faites        = iteration - _iter_log
        if faites > 0:              # rien à mesurer au tout premier passage
            vitesse = round(faites / duree_segment, 2)
            log_data["vitesse_its"]  = vitesse
            restant = (max_iters - iteration) / max(vitesse, 0.01)
            if _QUICK_DEADLINE:     # la durée demandée arrête tout, même s'il reste des étapes
                restant = min(restant, max(0, _QUICK_DEADLINE - maintenant))
            log_data["eta_secondes"] = round(restant)
        _dernier_log  = maintenant
        _iter_log     = iteration

        log_data["iteration_courante"] = iteration
        log_data["progression"]        = round(iteration / max_iters * 100, 1)
        log_data["temp_gpu"]           = _prot.lire_temp_gpu()
        log_data["memoire"]            = _prot.get_memoire()
        log_data["lr_actuel"]          = lr_actuel
        log_data["last_update"]        = time.time()

        _ecrire_log_atomique(LOG_FILE, log_data)

    # ── Évaluation (toutes les eval_interval étapes) ─────────────
    if iteration % eval_interval == 0 or iteration == max_iters - 1:
        pertes = estimer_perte()
        ecoul  = time.time() - debut - _prot.temps_pause
        val_f  = pertes['val'].item()
        trn_f  = pertes['train'].item()
        perp   = round(math.exp(min(val_f, 50.0)), 2) if math.isfinite(val_f) else float("inf")
        gap    = round(val_f - trn_f, 4) if (math.isfinite(val_f) and math.isfinite(trn_f)) else float("nan")

        print(f"Étape {iteration:6,}  │  train: {pertes['train']:.4f}  "
              f"val: {pertes['val']:.4f}  "
              f"perp: {perp:.1f}  "
              f"gap: {gap:+.4f}  │  {ecoul:.0f}s")

        # Génère un exemple de texte pour voir la progression
        exemple_texte = ""
        if iteration > 0:
            modele.eval()
            with torch.inference_mode(), _amp_ctx:
                contexte  = torch.zeros((1, 1), dtype=torch.long, device=device)
                ids_gen   = _ckpt.modele_brut(modele).generer(contexte, max_nouveaux_tokens=80)[0].tolist()
                exemple_texte = tok.decoder(ids_gen)
                print(f"  Exemple : {exemple_texte[:120].strip()!r}")
            modele.train()

        mem = _prot.get_memoire()
        if _hw.detecter_device() == "cpu":          # ni VRAM ni carte graphique
            print(f"  Mémoire : RAM {mem['ram_go']:.1f} Go  │  CPU {_prot.lire_temp_gpu()}°C\n")
        else:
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
        log_data["iteration_courante"] = iteration
        log_data["status"]      = "termine" if iteration == max_iters - 1 else "en cours"
        log_data["progression"] = round(iteration / max_iters * 100, 1)
        log_data["memoire"]     = mem
        log_data["temp_gpu"]    = _prot.lire_temp_gpu()
        log_data["last_update"] = time.time()

        _ecrire_log_atomique(LOG_FILE, log_data)

        # Vérification sécurité mémoire/température (aussi faite à chaque itération,
        # voir plus bas : ici on force une vérification juste après l'évaluation)
        if not _prot.verifier_periodiquement(log_data, LOG_FILE):
            _arret_critique = True
            print("\n🛑 Limite mémoire ou température atteinte — sauvegarde et arrêt")
            break

        val_actuel = pertes['val'].item()

        # 🏆 Meilleur modèle : sauvegardé dans TOUS les modes (auto et minuté), pour pouvoir
        # exporter le meilleur état et non le dernier si la val_loss a re-monté ensuite.
        if math.isfinite(val_actuel) and val_actuel < _meilleure_val_sauvee:
            try:
                best_tmp = BEST_FILE + ".tmp"
                torch.save({
                    "modele_state": _ckpt.poids_compacts(_ckpt.modele_brut(modele).state_dict()),
                    "iteration": iteration,
                    "val_loss": val_actuel,
                }, best_tmp)
                os.replace(best_tmp, BEST_FILE)
                _meilleure_val_sauvee = val_actuel
                log_data["meilleure_val"] = val_actuel
                print(f"  🏆 Nouveau meilleur modele sauvegarde (val_loss: {val_actuel:.4f})")
            except Exception as _e:
                print(f"  ⚠️  best_model.pt non sauvegardé : {_e}")

        # Early stopping (mode automatique uniquement)
        if _mode_auto:
            if math.isfinite(val_actuel) and val_actuel < _meilleur_val - 0.005:
                _meilleur_val = val_actuel
                _sans_progres = 0
            else:
                _sans_progres += 1
                print(f"  ⏳ Pas d'amélioration {_sans_progres}/{_patience} "
                      f"(meilleure val_loss : {_meilleur_val:.4f})")
                if _sans_progres >= _patience:
                    print(f"\n✅ Convergence atteinte — val_loss stable à {_meilleur_val:.4f}")
                    print("   L'IA a atteint son meilleur niveau sur ces données.")
                    if math.isfinite(_meilleur_val):
                        log_data["early_meilleur_val"] = _meilleur_val
                    log_data["early_sans_progres"] = _sans_progres
                    break
            if math.isfinite(_meilleur_val):
                log_data["early_meilleur_val"] = _meilleur_val
            log_data["early_sans_progres"] = _sans_progres

    # ── Etape d'entrainement ──────────────────────────────────────
    if _pas_entrainement():
        _pas_invalides = 0
        _etape_faite = iteration
    else:
        _pas_invalides += 1
        if _pas_invalides == 1 or _pas_invalides % 5 == 0:
            print(f"  ⚠️  Gradient NaN/inf à l'étape {iteration} — pas ignoré "
                  f"({_pas_invalides}/{_PAS_INVALIDES_MAX})")
        if _pas_invalides >= _PAS_INVALIDES_MAX:
            _divergence = True
            print("\n  ❌ Entraînement divergé (gradients NaN répétés) — arrêt. "
                  "Baisse le learning rate ou vérifie les données.")
            break

    # Phase 1 protection : ralentit si RAM en alerte
    if _prot.ralentir_actif():
        time.sleep(_prot.ralentir_ms() / 1000)

    # Protection RAM / VRAM / température à CHAQUE itération (au plus une mesure
    # toutes les 5 s) : ne dépend plus de eval_interval.
    if not _prot.verifier_periodiquement(log_data, LOG_FILE):
        _arret_critique = True
        print("\n🛑 Limite mémoire ou température atteinte — sauvegarde et arrêt")
        break

    if os.path.exists(_FICHIER_STOP):       # « wishai stop »
        os.remove(_FICHIER_STOP)
        _stop_demande = True

    if _stop_demande:
        print("\n  Arrêt propre en cours — sauvegarde du modèle...")
        break

    if _QUICK_DEADLINE and time.time() - _prot.temps_pause >= _QUICK_DEADLINE:
        if _QUICK_MODE:
            print(f"\n  ⏱️  30 minutes écoulées — arrêt du mode rapide.")
        else:
            print(f"\n  ⏱️  Durée demandée écoulée — arrêt.")
        break

    # ── Checkpoint + hot-reload (toutes les checkpoint_interval étapes) ──
    # Après le pas : l'étape sauvegardée est vraiment terminée, la reprise ne la saute pas.
    _a_l_heure = time.time() - _dernier_ckpt >= CHECKPOINT_SECONDES
    if iteration > 0 and _etape_faite >= 0 and (iteration % checkpoint_interval == 0 or _a_l_heure):
        _ckpt.sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, _etape_faite, modele, optimiseur, log_data)
        _dernier_ckpt = time.time()

        # Rechargement à chaud si nouvelles sources ajoutées
        if RELOAD_FLAG and os.path.exists(RELOAD_FLAG):
            print(f"\n  ♻️  Nouvelles données détectées (étape {iteration}) — "
                  "ré-tokenisation en cours...")
            os.remove(RELOAD_FLAG)
            del train_data, val_data
            gc.collect()
            _nouvelles = _data.recharger_donnees(tok, DATA_SOURCE, CACHE_FILE)
            train_data, val_data = _data.decouper_train_val(_nouvelles, block_size, sans_copie=True)
            _nb_nouv = len(_nouvelles)
            del _nouvelles
            gc.collect()
            print(f"  ✅ {_nb_nouv:,} tokens disponibles — reprise de l'entraînement\n")

# Dernière évaluation après le dernier pas : sinon la val_loss finale est celle d'avant.
if not _arret_critique and not _divergence and _etape_faite >= 0 and (not log_data.get("steps") or log_data["steps"][-1].get("step") != _etape_faite):
    pertes = estimer_perte()
    log_data["steps"].append({
        "step": _etape_faite,
        "train_loss": round(pertes["train"].item(), 4),
        "val_loss": round(pertes["val"].item(), 4),
        "temps": round(time.time() - debut - _prot.temps_pause, 1),
        "exemple": "",
        "memoire": _prot.get_memoire(),
    })

# ================================================================
#  ARRÊT CRITIQUE : checkpoint + sortie pour reprise automatique
# ================================================================
if _arret_critique:
    print("\n  💾 Sauvegarde du checkpoint pour la reprise automatique...")
    _ok = _ckpt.sauvegarder_checkpoint_periodique(
        CHECKPOINT_FILE, _etape_faite, modele, optimiseur, log_data)
    if not _ok:
        print("  ❌ Checkpoint impossible — la reprise repartira du dernier checkpoint périodique.")
    # Le modèle final n'est PAS écrit : l'entraînement n'est pas fini, et le
    # checkpoint doit rester en place pour que go.py relance avec --resume.
    sys.exit(_CODE_ARRET_CRITIQUE)

if _divergence:
    print("\n  💾 Divergence : le checkpoint est gardé, le modèle final n'est pas écrit.")
    _ckpt.sauvegarder_checkpoint_periodique(
        CHECKPOINT_FILE, _etape_faite, modele, optimiseur, log_data)
    sys.exit(2)

# ================================================================
#  SAUVEGARDE FINALE DU MODÈLE
# ================================================================
_val_finale = log_data["steps"][-1]["val_loss"] if log_data.get("steps") else None
_val_best = _ckpt.restaurer_meilleur_modele(modele, BEST_FILE, _val_finale, device)
if _val_best is not None:
    _vf_txt = f"{_val_finale:.4f}" if isinstance(_val_finale, (int, float)) else "?"
    print(f"\n  🏆 Le meilleur état (val_loss {_val_best:.4f}) est meilleur que le dernier "
          f"({_vf_txt}) — c'est lui qui est sauvegardé.")

log_data["iteration_courante"] = max(log_data.get("iteration_courante") or 0, _etape_faite + 1)
_ckpt.sauvegarder_modele_final(
    MODEL_DIR, CHECKPOINT_FILE, nom_modele, cfg, modele, device,
    n_embd, n_head, n_layer, block_size, dropout,
    taille_vocab, nb_params, log_data,
    val_loss_finale=_val_best if _val_best is not None else _val_finale,
)

# L'état réellement enregistré : le meilleur s'il a été restauré, sinon le dernier
if log_data.get("steps"):
    _garde = (min(log_data["steps"], key=lambda s: s["val_loss"]) if _val_best is not None
              else log_data["steps"][-1])
    log_data["etat_garde"] = {"etape": _garde["step"],
                              "erreur": round(_val_best if _val_best is not None else _garde["val_loss"], 4)}
    _ecrire_log_atomique(LOG_FILE, log_data)
# Le journal doit dire que c'est fini (arrêt au temps imparti ou demandé)
if log_data.get("status") == "en cours" and not _divergence:
    log_data["status"] = "arrete" if _stop_demande else "termine"
    if not _stop_demande:
        log_data["progression"] = 100.0
    log_data["last_update"] = time.time()
    _ecrire_log_atomique(LOG_FILE, log_data)
# Entraînement terminé : plus rien à reprendre
del train_data, val_data
gc.collect()
for _fini in (_RESUME_FILE, _REPRISE_IA, os.path.join(MODEL_DIR, "bpe_cache.pt")):
    try:
        os.remove(_fini)
    except OSError:
        pass
custom_data.nettoyer(nom_modele)
