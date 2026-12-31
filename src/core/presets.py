"""
Presets matériels et détection du PC — WishAI.
Extrait de nanogpt_bpe.py pour alléger le fichier principal.
"""

import psutil

# ================================================================
#  CONFIGURATIONS PRÊTES À L'EMPLOI (PRESETS)
# ================================================================
#
#  Plutôt que de configurer chaque paramètre à la main, tu peux
#  choisir un preset adapté à ton matériel.
#
#  GLOSSAIRE DES PARAMÈTRES :
#
#  batch_size   → Nombre d'exemples traités EN PARALLÈLE à chaque étape
#                 ↑ plus grand = plus rapide, mais utilise plus de VRAM
#                 Exemple : 16 = l'IA apprend sur 16 textes à la fois
#
#  block_size   → Longueur du contexte en tokens BPE
#                 C'est la "fenêtre de lecture" de l'IA
#                 128 tokens ≈  90 mots  |  256 ≈ 180 mots  |  512 ≈ 360 mots
#
#  n_embd       → Dimension des vecteurs internes (l'"espace" de l'IA)
#                 ↑ plus grand = l'IA est plus expressive, mais plus lente
#                 Exemple : 512 = chaque token est représenté par 512 nombres
#
#  n_head       → Nombre de "têtes" d'attention en parallèle
#                 Chaque tête apprend à regarder le texte sous un angle différent
#                 OBLIGATOIRE : n_embd doit être divisible par 2 × n_head (RoPE ; ex. 512 et 8 têtes ✅)
#
#  n_layer      → Nombre de blocs Transformer empilés
#                 ↑ plus de couches = l'IA "réfléchit" plus profondément
#                 Exemple : 12 couches = architecture similaire à GPT-2 small
#
#  dropout      → Régularisation : éteint X% des neurones aléatoirement
#                 Empêche l'IA de mémoriser par cœur (overfitting)
#                 Valeur typique : 0.1 à 0.3 — 0.2 est un bon choix
#
#  learning_rate → Vitesse d'apprentissage ("la taille des pas")
#                  Trop grand → instable  |  Trop petit → très lent
#                  Valeur typique : 3e-4 (= 0.0003)
# ================================================================

PRESETS = {
    "NANO": {
        "emoji"           : "🐢",
        "description"     : "CPU ou GPU < 4 Go — petit modèle, entraînement rapide",
        "vram_min_go"     : 0,
        "batch_size"      : 4,
        "grad_accum_steps": 2,
        "block_size"      : 256,
        "n_embd"          : 128,
        "n_head"          : 4,
        "n_layer"         : 4,
        "dropout"         : 0.1,
        "learning_rate"   : 3e-4,
        "nb_params_approx": "~2M",
    },
    "SMALL": {
        "emoji"           : "🚀",
        "description"     : "GPU 4-6 Go — bon équilibre vitesse et qualité",
        "vram_min_go"     : 4,
        "batch_size"      : 4,
        "grad_accum_steps": 4,
        "block_size"      : 256,
        "n_embd"          : 256,
        "n_head"          : 4,
        "n_layer"         : 6,
        "dropout"         : 0.15,
        "learning_rate"   : 3e-4,
        "nb_params_approx": "~7M",
    },
    "MINI": {
        "emoji"           : "⚡",
        "description"     : "GPU 4-8 Go — 21M params, bon point de départ pour tester",
        "vram_min_go"     : 4,
        "batch_size"      : 4,
        "grad_accum_steps": 4,
        "block_size"      : 256,
        "n_embd"          : 384,
        "n_head"          : 6,
        "n_layer"         : 10,
        "dropout"         : 0.15,
        "learning_rate"   : 3e-4,
        "nb_params_approx": "~21M",
    },
    "MEDIUM": {
        "emoji"           : "⚡",
        "description"     : "GPU 6-8 Go — meilleur rapport qualité / ressources",
        "vram_min_go"     : 6,
        "batch_size"      : 4,
        "grad_accum_steps": 4,
        "block_size"      : 256,
        "n_embd"          : 512,
        "n_head"          : 8,
        "n_layer"         : 12,
        "dropout"         : 0.2,
        "learning_rate"   : 3e-4,
        "nb_params_approx": "~43M",
    },
    "LARGE": {
        "emoji"           : "🧠",
        "description"     : "GPU 12+ Go — modèle puissant, entraînement long",
        "vram_min_go"     : 12,
        "batch_size"      : 4,
        "grad_accum_steps": 8,
        "block_size"      : 512,
        "n_embd"          : 768,
        "n_head"          : 12,
        "n_layer"         : 16,
        "dropout"         : 0.2,
        "learning_rate"   : 1e-4,
        "nb_params_approx": "~119M",
    },
}

# ================================================================
#  VÉRIFICATION DU PC
# ================================================================

def verifier_pc():
    """
    Analyse le matériel disponible et recommande un preset.
    Retourne : (device, gpu_nom, vram_go, ram_go, preset_recommande)
    """
    import torch   # ici seulement : le serveur de l'application lit PRESETS et torch lui coûterait 450 Mo
    print("\n" + "="*62)
    print("  🖥️  VÉRIFICATION DE TON PC")
    print("="*62)

    # ── GPU et VRAM ──────────────────────────────────────────────
    if torch.cuda.is_available():
        gpu_nom = torch.cuda.get_device_name(0)
        vram_go = torch.cuda.get_device_properties(0).total_memory / 1e9
        device  = "cuda"
        print(f"  ✅ GPU      : {gpu_nom}")
        print(f"  ✅ VRAM     : {vram_go:.1f} Go")
    elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        # Apple Silicon : memoire unifiee (pas de VRAM dediee).
        # On estime la part utilisable depuis la RAM systeme pour la reco de preset.
        gpu_nom = "Apple Silicon (MPS)"
        ram_totale = psutil.virtual_memory().total / 1e9
        vram_go = ram_totale * 0.6
        device  = "mps"
        print(f"  ✅ GPU      : {gpu_nom}")
        print(f"  ✅ Mémoire  : unifiée (~{vram_go:.1f} Go utilisables sur {ram_totale:.0f} Go)")
    else:
        gpu_nom = "Pas de GPU (CPU uniquement)"
        vram_go = 0.0
        device  = "cpu"
        print("  ⚠️  Aucun GPU détecté — entraînement sur CPU")
        print("     L'entraînement sera lent.")
        print("     → Utilise le preset NANO pour rester raisonnable.")

    # ── RAM système ──────────────────────────────────────────────
    ram_go = psutil.virtual_memory().total / 1e9
    print(f"  ✅ RAM      : {ram_go:.1f} Go")

    # ── Recommandation automatique ───────────────────────────────
    if   vram_go >= 12: recommande = "LARGE"
    elif vram_go >= 6 : recommande = "MEDIUM"
    elif vram_go >= 3 : recommande = "SMALL"
    else              : recommande = "NANO"

    p = PRESETS[recommande]
    print(f"\n  💡 Config recommandée pour ton PC : {p['emoji']} {recommande}")
    print(f"     {p['description']}")
    print(f"     {p['nb_params_approx']} paramètres")
    print("="*62)

    return device, gpu_nom, vram_go, ram_go, recommande
