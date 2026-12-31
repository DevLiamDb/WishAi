"""
Assistant de configuration interactif — WishAI.

Pose toutes les questions nécessaires (nom du modèle, taille, checkpoint,
paramètres avancés...) avant de lancer l'entraînement, avec reprise de
session si l'utilisateur interrompt en cours de route.
"""

import os
import json
import re as _re
import datetime

from . import presets as _presets
from . import protection_runtime as _prot

_CORE_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR  = os.path.dirname(_CORE_DIR)
_ROOT     = os.path.dirname(_SRC_DIR)

# ================================================================
#  SYSTÈME DE SESSION DE CONFIGURATION
# ================================================================

_TEMP_DIR = os.path.join(_ROOT, "TEMP")
os.makedirs(_TEMP_DIR, exist_ok=True)
_SESSION_FILE = os.path.join(_TEMP_DIR, "config_resume.json")
_session_state = {}


def _sauvegarder_session():
    try:
        # On ajoute un timestamp lisible sans écraser les vraies clés de configuration
        copie_state = _session_state.copy()
        copie_state["_timestamp"] = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M:%S")
        with open(_SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump(copie_state, f, indent=2)
    except Exception:
        pass


def input_session(question, cle):
    """Pose une question ou récupère la réponse de la session."""
    if cle in _session_state:
        val = _session_state[cle]
        print(f"  {question} > {val}  [repris]")
        return val

    rep = input(f"  {question} > ").strip()
    _session_state[cle] = rep
    _sauvegarder_session()
    return rep


def demander_session(question, defaut, cle, type_=str, mini=None, maxi=None):
    """Demande avec défaut, ou récupère depuis la session."""
    if cle in _session_state:
        val = _session_state[cle]
        try:
            val = type_(val)
        except (TypeError, ValueError):
            del _session_state[cle]
        else:
            hors = (mini is not None and val < mini) or (maxi is not None and val > maxi)
            if hors:
                del _session_state[cle]
            else:
                print(f"  {question} [{defaut}] > {val}  [repris]")
                return val

    valeur_str = input(f"  {question} [{defaut}] > ").strip()
    if not valeur_str:
        valeur = defaut
    else:
        try:
            valeur = type_(valeur_str)
            if mini is not None and valeur < mini:
                print(f"  ⚠️  Minimum = {mini} → valeur ajustée")
                valeur = type_(mini)
            if maxi is not None and valeur > maxi:
                print(f"  ⚠️  Maximum = {maxi} → valeur ajustée")
                valeur = type_(maxi)
        except (ValueError, TypeError):
            print(f"  ⚠️  Valeur invalide → {defaut} conservé")
            valeur = defaut

    _session_state[cle] = valeur
    _sauvegarder_session()
    return valeur


_TETES_CANDIDATES = (1, 2, 4, 8, 12, 16)


def tete_compatible(n_embd, n_head):
    """RoPE exige une taille de tête entière et paire : n_embd % (2 * n_head) == 0."""
    return isinstance(n_head, int) and n_head > 0 and n_embd % (2 * n_head) == 0


def tetes_valides(n_embd, candidats=_TETES_CANDIDATES):
    """Têtes proposées dont la taille est paire (RoPE)."""
    return [d for d in candidats if tete_compatible(n_embd, d)]


# ================================================================
#  ASSISTANT DE CONFIGURATION GUIDÉ
#  Pose toutes les questions nécessaires avant de commencer.
# ================================================================

def configurer(vocab_size):
    """
    Guide l'utilisateur à travers toute la configuration.

    vocab_size : VOCAB_SIZE du tokenizer (constante), utilisé pour estimer
                 le nombre de paramètres en mode CUSTOM.

    Retourne un dict avec tous les paramètres d'entraînement.
    """
    global _session_state

    # Vérification d'une session de configuration existante
    if os.path.exists(_SESSION_FILE):
        try:
            with open(_SESSION_FILE, "r", encoding="utf-8") as f:
                saved_state = json.load(f)
            if saved_state:
                timestamp = saved_state.get("_timestamp", "")
                msg_timestamp = f" (sauvegardée le {timestamp})" if timestamp else ""
                print("\n" + "="*62)
                print("  💾  REPRISE DE CONFIGURATION")
                print("="*62)
                rep = input(f"  Une configuration inachevée{msg_timestamp} a été trouvée. Reprendre ? [O/n] > ").strip().lower()
                if rep not in ["n", "non"]:
                    _session_state = saved_state
                else:
                    os.remove(_SESSION_FILE)
        except Exception:
            pass

    # ────────────────────────────────────────────────────────────
    #  DÉTECTION DU PC
    # ────────────────────────────────────────────────────────────
    device, gpu_nom, vram_go, ram_go, preset_recommande = _presets.verifier_pc()
    _prot.configurer_limites_memoire(vram_go, ram_go)

    # ────────────────────────────────────────────────────────────
    #  ÉTAPE 1 — NOM DU MODÈLE
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*62)
    print("  📝  ÉTAPE 1 / 4 — NOM DE TON MODÈLE")
    print("="*62)
    print("  Donne un nom à ton IA.")
    print("  Ce nom sera utilisé pour les fichiers sauvegardés.")
    print("  Exemples : MonIA, GPT_v1, swift2, Jarvis, Zephyr...")
    print()
    nom_saisi = input_session("Nom", "nom_saisi")
    if not nom_saisi:
        nom_saisi = "monIA"
    # Retire les caractères spéciaux pour un nom de fichier propre
    nom_modele = _re.sub(r'[^a-zA-Z0-9_\-]', '_', nom_saisi)
    print(f"  → Nom retenu : {nom_modele}")

    # ────────────────────────────────────────────────────────────
    #  ÉTAPE 2 — TAILLE DU MODÈLE (preset ou custom)
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*62)
    print("  ⚙️   ÉTAPE 2 / 4 — TAILLE DU MODÈLE")
    print("="*62)
    print("  Choisis une configuration adaptée à ton matériel.")
    print()

    # MINI is not offered here: it's the dedicated preset for `./wish quick`
    # (zero-config, quick testing) — excluded from manual selection to keep
    # 5 clear options aligned with the README.
    noms_presets = [n for n in _presets.PRESETS.keys() if n != "MINI"]
    for i, nom_p in enumerate(noms_presets, 1):
        p = _presets.PRESETS[nom_p]
        recomm = "  ← RECOMMANDÉ POUR TON PC" if nom_p == preset_recommande else ""
        print(f"  [{i}] {p['emoji']} {nom_p:<8} {p['nb_params_approx']:<8} "
              f"{p['description']}{recomm}")
    idx_custom = len(noms_presets) + 1
    print(f"  [{idx_custom}] 🔧 CUSTOM   Je configure chaque paramètre moi-même")
    print()
    print("  Appuie sur Entrée pour utiliser la config recommandée.")

    idx_defaut = noms_presets.index(preset_recommande) + 1
    choix_num = demander_session("Choix", idx_defaut, "choix_preset", type_=int, mini=1, maxi=idx_custom)

    checkpoint_interval = None  # sera défini dans ÉTAPE 3 ou dans le mode Simple custom

    if 1 <= choix_num <= len(noms_presets):
        # ── Preset sélectionné ───────────────────────────────────
        nom_preset       = noms_presets[choix_num - 1]
        p                = _presets.PRESETS[nom_preset]
        batch_size       = p["batch_size"]
        grad_accum_steps = p.get("grad_accum_steps", 1)
        block_size       = p["block_size"]
        n_embd        = p["n_embd"]
        n_head        = p["n_head"]
        n_layer       = p["n_layer"]
        dropout       = p["dropout"]
        learning_rate = p["learning_rate"]
        print(f"\n  ✅ {p['emoji']} Config {nom_preset} sélectionnée")
        print(f"     {p['description']}")
        print(f"     → Environ {p['nb_params_approx']} paramètres")

    else:
        # ── Mode CUSTOM ──────────────────────────────────────────
        nom_preset = "CUSTOM"
        print("\n  🔧 MODE CUSTOM")
        print()
        print("  Combien de paramètres veux-tu pour ton modèle ?")
        print("  (C'est la taille de l'IA — plus c'est grand, plus elle est capable.)")
        print()
        print("     2M   → très rapide, petit modèle (CPU ok)")
        print("    10M   → bon départ, quelques heures")
        print("    43M   → niveau MEDIUM, bonne qualité (6 Go VRAM)")
        print("   100M   → niveau GPT-2 small (8+ Go VRAM)")
        print("   200M   → ambitieux, GPU solide requis")
        print()

        def _parser_params(s):
            s = s.strip().lower().replace(" ", "")
            if s.endswith("m"):
                return int(float(s[:-1]) * 1_000_000)
            if s.endswith("k"):
                return int(float(s[:-1]) * 1_000)
            if s.endswith("b"):
                return int(float(s[:-1]) * 1_000_000_000)
            return int(float(s))

        while True:
            cible_str = input_session("Params cibles [43M]", "cible_str")
            if not cible_str:
                cible_str = "43M"
            try:
                cible = _parser_params(cible_str)
                if cible < 500_000:
                    _session_state.pop("cible_str", None)
                    print("  ⚠️  Minimum 500k params recommandé.")
                    continue
                if cible > 1_500_000_000:
                    _session_state.pop("cible_str", None)
                    print("  ⚠️  Plus d'1.5 milliard — hors de portée sur machine locale.")
                    continue
                break
            except Exception:
                _session_state.pop("cible_str", None)
                print("  ❌ Format invalide. Exemples : 2M, 10M, 43M, 100M")

        def _calculer_config(cible):
            import math as _math
            VOCAB = vocab_size
            BLOCK = 256
            best = None
            best_ecart = float("inf")
            for n_layer in [2, 4, 6, 8, 12, 16, 24, 32]:
                a = 12 * n_layer
                b_coef = VOCAB + BLOCK
                disc = b_coef * b_coef + 4 * a * cible
                n_embd_f = (-b_coef + _math.sqrt(disc)) / (2 * a)
                for candidate in sorted(set([
                    max(64, int(n_embd_f // 64) * 64),
                    max(64, (int(n_embd_f // 64) + 1) * 64),
                ])):
                    if candidate > 2048:
                        continue
                    n_head = max([d for d in [1, 2, 4, 8, 12, 16] if candidate % d == 0], default=1)
                    params = 12 * n_layer * candidate ** 2 + (VOCAB + BLOCK) * candidate
                    ecart = abs(params - cible)
                    if ecart < best_ecart:
                        best_ecart = ecart
                        best = (candidate, n_head, n_layer, params)
            return best

        n_embd_calc, n_head_calc, n_layer_calc, params_reel = _calculer_config(cible)

        if params_reel < 5_000_000:
            bs_c, ga_c, bl_c, lr_c, do_c = 4, 2, 128, 3e-4, 0.1
        elif params_reel < 20_000_000:
            bs_c, ga_c, bl_c, lr_c, do_c = 4, 4, 256, 3e-4, 0.1
        elif params_reel < 60_000_000:
            bs_c, ga_c, bl_c, lr_c, do_c = 4, 4, 256, 3e-4, 0.2
        elif params_reel < 150_000_000:
            bs_c, ga_c, bl_c, lr_c, do_c = 4, 8, 512, 1e-4, 0.2
        else:
            bs_c, ga_c, bl_c, lr_c, do_c = 4, 16, 512, 1e-4, 0.2

        p_m = params_reel / 1_000_000
        params_label = f"~{p_m:.1f}M" if p_m >= 1 else f"~{params_reel // 1000}k"

        print()
        print("  " + "-" * 50)
        print(f"  Config calculée pour {params_label} paramètres :")
        print(f"     n_embd  = {n_embd_calc:<6}  (richesse interne)")
        print(f"     n_head  = {n_head_calc:<6}  (têtes d'attention)")
        print(f"     n_layer = {n_layer_calc:<6}  (profondeur du réseau)")
        print("  " + "-" * 50)
        print()
        print("  Mode :")
        print("  [1] Simple  — utiliser cette config directement")
        print("  [2] Expert  — modifier les paramètres un par un")
        print()
        mode_c = input_session("Choix [1]", "mode_c")

        if mode_c == "2":
            # ── Expert : valeurs calculées pré-remplies, recommandations dynamiques ──
            VOCAB_E = vocab_size; BLOCK_E = 256

            def _conseil(msg):
                print("  \U0001f4a1 " + msg)

            def _params_reels(ne, nl):
                return 12 * nl * ne * ne + (VOCAB_E + BLOCK_E) * ne

            print("\n  ⚠️  Les valeurs calculées sont pré-remplies.")
            print("  Appuie sur Entrée pour les garder.\n")

            # ── BATCH SIZE ──────────────────────────────────────────────────────
            print("  ─── BATCH SIZE PHYSIQUE (VRAM) ───────────────────────────────────")
            print("  Nombre d'exemples traités en parallèle — limité par ta VRAM.")
            print("  4 = sûr pour presque toutes les configs (1-2 Go VRAM).")
            batch_size = demander_session("Batch size", bs_c, "batch_size", int, mini=1, maxi=512)
            _batch_rec_ga = max(1, 32 // batch_size)
            _conseil(f"Pour batch_size={batch_size}, vise accumulation={_batch_rec_ga} → batch effectif {batch_size * _batch_rec_ga}.")

            # ── ACCUMULATION ────────────────────────────────────────────────────
            print("\n  ─── ACCUMULATION DE GRADIENTS ────────────────────────────────")
            print("  Simule un plus grand batch sans consommer plus de VRAM.")
            print(f"  Recommandé : {_batch_rec_ga} (pour atteindre batch effectif ~32).")
            grad_accum_steps = demander_session("Accumulation", ga_c, "grad_accum_steps", int, mini=1, maxi=128)
            _eff = batch_size * grad_accum_steps
            if _eff < 8:
                _conseil(f"Batch effectif {_eff} est faible — apprentissage potentiellement instable. Monte l'accumulation.")
            elif _eff > 128:
                _conseil(f"Batch effectif {_eff} est très élevé — peut ralentir sans gain. 16-64 suffit généralement.")
            else:
                _conseil(f"Batch effectif {_eff} — bon équilibre stabilité/vitesse.")

            # ── BLOCK SIZE ──────────────────────────────────────────────────────
            print("\n  ─── LONGUEUR DU CONTEXTE (block_size) ──────────────────────────")
            print("  128 ≈ 90 mots  |  256 ≈ 180 mots  |  512 ≈ 360 mots")
            block_size = demander_session("Block size", bl_c, "block_size", int, mini=32, maxi=1024)
            _bl_words = block_size * 0.7
            if block_size > 512 and params_reel < 20_000_000:
                _conseil(f"Block size {block_size} est grand pour un modèle {params_label} — préfère 256 pour éviter le surapprentissage.")
            elif block_size < 128:
                _conseil(f"Block size {block_size} = ~{int(_bl_words)} mots de contexte — très court, le modèle verra peu de structure.")
            else:
                _conseil(f"Block size {block_size} = ~{int(_bl_words)} mots de contexte — bien adapté.")

            # ── N_EMBD ──────────────────────────────────────────────────────────
            print("\n  ─── TAILLE INTERNE (n_embd) ─────────────────────────────────────")
            print(f"  Calculé automatiquement : {n_embd_calc}. Doit être multiple de 64.")
            n_embd = demander_session("N_embd", n_embd_calc, "n_embd", int, mini=64, maxi=2048)
            while n_embd % 2:
                print("  ⚠️  n_embd doit être pair : RoPE exige une taille de tête paire.")
                _session_state.pop("n_embd", None)
                n_embd = demander_session("N_embd (corriger)", n_embd_calc if n_embd_calc % 2 == 0 else n_embd_calc + 1, "n_embd", int, mini=64, maxi=2048)
            if n_embd % 64 != 0:
                _conseil(f"{n_embd} n'est pas multiple de 64 — moins efficace sur GPU. Essaie {(n_embd//64)*64} ou {(n_embd//64+1)*64}.")
            else:
                _p_new = _params_reels(n_embd, n_layer_calc)
                _delta_pct = (_p_new - cible) / cible * 100
                _sign = "+" if _delta_pct >= 0 else ""
                _conseil(f"n_embd={n_embd} donne ~{_p_new/1e6:.1f}M params ({_sign}{_delta_pct:.0f}% vs cible {params_label}).")

            # ── N_HEAD ──────────────────────────────────────────────────────────
            diviseurs_valides = tetes_valides(n_embd) or tetes_valides(n_embd, range(1, 33))
            print("\n  ─── TÊTES D'ATTENTION (n_head) ─────────────────────────────────────")
            print(f"  Valides pour n_embd={n_embd} : {diviseurs_valides}")
            if diviseurs_valides:
                print(f"  Head size cible ≈ 64 (stable) — recommandé : {diviseurs_valides[-1]} (head size = {n_embd // diviseurs_valides[-1]}).")
            else:
                print("  ⚠️  n_embd doit être pair : RoPE exige une taille de tête paire.")
            n_head_def = n_head_calc if tete_compatible(n_embd, n_head_calc) else (diviseurs_valides[-1] if diviseurs_valides else 1)
            n_head = demander_session("N_head", n_head_def, "n_head", int, mini=1, maxi=32)
            while not tete_compatible(n_embd, n_head):
                print(f"  ⚠️  {n_head} têtes ne vont pas avec n_embd={n_embd} (taille de tête paire requise) — valides : {diviseurs_valides}")
                _session_state.pop("n_head", None)
                n_head = demander_session("N_head (corriger)", diviseurs_valides[-1] if diviseurs_valides else 1, "n_head", int, mini=1, maxi=32)
            _hs = n_embd // n_head
            if _hs < 32:
                _conseil(f"Head size {_hs} est petit — peut limiter la capacité d'attention. Essaie {diviseurs_valides[max(0,len(diviseurs_valides)-2)]} têtes.")
            elif _hs > 128:
                _conseil(f"Head size {_hs} est grand — envisage plus de têtes pour mieux capturer les patterns.")
            else:
                _conseil(f"Head size {_hs} par tête — bon équilibre.")

            # ── N_LAYER ─────────────────────────────────────────────────────────
            print("\n  ─── PROFONDEUR (n_layer) ──────────────────────────────────────────")
            print("  4 (rapide) · 6 · 8 · 12 (MEDIUM) · 16 (puissant)")
            n_layer = demander_session("N_layer", n_layer_calc, "n_layer", int, mini=1, maxi=48)
            _p_final = _params_reels(n_embd, n_layer)
            _delta2 = (_p_final - cible) / cible * 100
            _sign2 = "+" if _delta2 >= 0 else ""
            _conseil(f"Config finale : {n_embd} embd × {n_layer} layers = ~{_p_final/1e6:.1f}M params ({_sign2}{_delta2:.0f}% vs cible).")
            if abs(_delta2) > 50:
                print(f"  ⚠️  Écart important avec la cible {params_label} — tu peux ajuster n_embd ou n_layer.")

            # ── DROPOUT ─────────────────────────────────────────────────────────
            print("\n  ─── ORIGINALITÉ (dropout) ─────────────────────────────────────────")
            print("  0.0 → aucune régularisation · 0.2 → équilibré · 0.4 → original")
            _do_rec = 0.1 if _p_final < 10_000_000 else 0.2 if _p_final < 60_000_000 else 0.25
            print(f"  Pour {_p_final/1e6:.1f}M params, recommandé : {_do_rec}")
            dropout = demander_session("Dropout", do_c, "dropout", float, mini=0.0, maxi=0.5)
            if dropout > 0.35 and _p_final < 20_000_000:
                _conseil(f"Dropout {dropout} est élevé pour un petit modèle — risque de sous-apprentissage. Essaie {_do_rec}.")
            elif dropout == 0.0:
                _conseil("Dropout 0.0 = pas de régularisation — risque d'overfitting si le dataset est petit.")

            # ── LEARNING RATE ────────────────────────────────────────────────────
            print("\n  ─── VITESSE D'APPRENTISSAGE (learning_rate) ───────────────────────")
            _lr_rec = 3e-4 if _p_final < 60_000_000 else 1e-4
            print(f"  Recommandé pour {_p_final/1e6:.1f}M params : {_lr_rec:.0e}")
            print("  Trop grand → instable (loss explose). Trop petit → très lent.")
            learning_rate = demander_session("Learning rate", lr_c, "learning_rate", float, mini=1e-6, maxi=1e-2)
            if learning_rate > 5e-4 and _p_final > 50_000_000:
                _conseil(f"{learning_rate:.0e} est élevé pour un grand modèle — risque d'instabilité. Essaie {_lr_rec:.0e}.")
            elif learning_rate < 1e-5:
                _conseil(f"{learning_rate:.0e} est très lent — l'entraînement prendra très longtemps.")
            else:
                _conseil(f"Learning rate {learning_rate:.0e} — dans la plage recommandée.")

        else:
            # ── Simple : config calculée directement ──────────────────
            batch_size       = bs_c
            grad_accum_steps = ga_c
            block_size       = bl_c
            n_embd           = n_embd_calc
            n_head           = n_head_calc
            n_layer          = n_layer_calc
            learning_rate    = lr_c

            print()
            print("  ─── ORIGINALITÉ ──────────────────────────────────────────────────────────")
            print("  0.0 → texte cohérent et prévisible")
            print("  0.2 → bon équilibre  ← recommandé")
            print("  0.4 → texte plus original, moins répétitif")
            dropout = demander_session("Originalité", do_c, "dropout", float, mini=0.0, maxi=0.5)

            print("\n  ─── SAUVEGARDE AUTOMATIQUE (checkpoint) ────────────────────────")
            print("  Toutes les  100 étapes → très fréquent")
            print("  Toutes les  500 étapes → bon équilibre  ← recommandé")
            print("  Toutes les 1000 étapes → moins fréquent")
            checkpoint_interval = demander_session("Sauvegarder toutes les N étapes", 500, "checkpoint_interval", int, mini=10, maxi=10000)
            print(f"\n  ✅ Config : {n_embd} embd / {n_head} heads / {n_layer} layers — {params_label} — originalité {dropout} — checkpoint /{checkpoint_interval}")

    # ────────────────────────────────────────────────────────────
    #  ÉTAPE 3 — SAUVEGARDE AUTOMATIQUE (CHECKPOINT)
    # ────────────────────────────────────────────────────────────
    if checkpoint_interval is None:
        print("\n" + "="*62)
        print("  💾  ÉTAPE 3 / 4 — SAUVEGARDE AUTOMATIQUE")
        print("="*62)
        print("  Un checkpoint = une sauvegarde complète de l'entraînement.")
        print("  Si ton PC s'éteint ou plante, tu peux reprendre EXACTEMENT")
        print("  là où tu t'es arrêté au prochain lancement.")
        print()
        print("  Toutes les  100 étapes → très fréquent (prend un peu plus de place)")
        print("  Toutes les  500 étapes → bon équilibre  ← recommandé")
        print("  Toutes les 1000 étapes → moins fréquent (risque de perdre + de travail)")
        print()
        checkpoint_interval = demander_session(
            "Sauvegarder toutes les N étapes", 500, "checkpoint_interval", int, mini=10, maxi=10000
        )
        print(f"  → Checkpoint toutes les {checkpoint_interval} étapes")

    # ────────────────────────────────────────────────────────────
    #  ÉTAPE 4 — PARAMÈTRES AVANCÉS (optionnel)
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*62)
    print("  🔬  ÉTAPE 4 / 4 — PARAMÈTRES AVANCÉS (optionnel)")
    print("="*62)
    print("  Ces paramètres ont déjà de bonnes valeurs par défaut.")
    print("  Appuie sur Entrée pour les garder sans les modifier.")
    print()

    print("  ─── EVAL INTERVAL ────────────────────────────────────────")
    print("  Tous les combien d'étapes calcule-t-on la val_loss ?")
    print("  Évaluer trop souvent ralentit l'entraînement (mais c'est plus précis).")
    eval_interval = demander_session("Évaluer toutes les N étapes", 500, "eval_interval", int, mini=50, maxi=5000)

    print("\n  ─── EVAL ITERS ───────────────────────────────────────────")
    print("  Combien de batches utiliser pour calculer la val_loss ?")
    print("  ↑ = mesure plus précise, mais légèrement plus lente")
    eval_iters = demander_session("Batches pour l'évaluation", 100, "eval_iters", int, mini=10, maxi=500)

    # ────────────────────────────────────────────────────────────
    #  RÉCAPITULATIF
    # ────────────────────────────────────────────────────────────
    print("\n" + "="*62)
    print("  📋  RÉCAPITULATIF DE TA CONFIGURATION")
    print("="*62)
    print(f"  Nom du modèle    : {nom_modele}")
    print(f"  Appareil         : {device.upper()}  ({gpu_nom})")
    print(f"  Batch size       : {batch_size} (x{grad_accum_steps} accum = {batch_size * grad_accum_steps} effectif)")
    print(f"  Block size       : {block_size} tokens  (≈ {block_size * 3 // 4} mots)")
    print(f"  Architecture     : {n_layer} couches · {n_head} têtes · {n_embd} dim")
    print(f"  Dropout          : {dropout}")
    print(f"  Learning rate    : {learning_rate:.2e}")
    print(f"  Checkpoint       : toutes les {checkpoint_interval} étapes")
    print(f"  Évaluation       : toutes les {eval_interval} étapes")
    print(f"  Limite VRAM      : {_prot.LIMITE_VRAM_GO} Go  (arrêt auto au-dessus)")
    print(f"  Limite RAM       : {_prot.LIMITE_RAM_GO} Go  (arrêt auto au-dessus)")
    print("="*62)

    # Configuration terminée, on peut supprimer la session
    _session_state.clear()
    try: os.remove(_SESSION_FILE)
    except Exception: pass

    return {
        "nom_modele"         : nom_modele,
        "device"             : device,
        "gpu_nom"            : gpu_nom,
        "vram_total_go"      : vram_go,
        "ram_total_go"       : ram_go,
        "batch_size"         : batch_size,
        "grad_accum_steps"   : grad_accum_steps,
        "block_size"         : block_size,
        "n_embd"             : n_embd,
        "n_head"             : n_head,
        "n_layer"            : n_layer,
        "dropout"            : dropout,
        "learning_rate"      : learning_rate,
        "checkpoint_interval": checkpoint_interval,
        "eval_interval"      : eval_interval,
        "eval_iters"         : eval_iters,
        "preset"             : nom_preset,
    }


# ================================================================
#  MODE RAPIDE (--quick) : zéro question, preset MINI
# ================================================================

def configurer_quick():
    """
    Configuration automatique pour python go.py --quick (ou quick.py).
    Aucune interaction : preset MINI, nom 'quick', 30 minutes au plus.
    """
    print("\n" + "="*62)
    print("  ⚡  MODE RAPIDE — WishAI Quick")
    print("="*62)
    device, gpu_nom, vram_go, ram_go, _ = _presets.verifier_pc()
    _prot.configurer_limites_memoire(vram_go, ram_go)
    taille = os.environ.get("WISHAI_TAILLE") or "MINI"
    reglages = os.environ.get("WISHAI_REGLAGES")     # mode avancé de l'application
    if reglages:
        from core.estimation import valider
        p = valider(json.loads(reglages))
        print(f"\n  Réglages personnalisés : {p}")
    else:
        p = _presets.PRESETS[taille]
        print(f"\n  Preset sélectionné : {p['emoji']} {taille} — {p['nb_params_approx']} paramètres")
        print(f"  {p['description']}")
    print(f"  (nom du modèle : {os.environ.get('WISHAI_NOM') or 'quick'})")
    print("  (durée : selon les textes)" if os.environ.get("WISHAI_TAILLE") else "  (durée : 30 minutes max)")
    print("="*62)
    return {
        "nom_modele"         : os.environ.get("WISHAI_NOM") or "quick",
        "device"             : device,
        "gpu_nom"            : gpu_nom,
        "vram_total_go"      : vram_go,
        "ram_total_go"       : ram_go,
        "batch_size"         : p["batch_size"],
        "grad_accum_steps"   : p.get("grad_accum_steps", 2),
        "block_size"         : p["block_size"],
        "n_embd"             : p["n_embd"],
        "n_head"             : p["n_head"],
        "n_layer"            : p["n_layer"],
        "dropout"            : p["dropout"],
        "learning_rate"      : p["learning_rate"],
        "checkpoint_interval": 500,
        "eval_interval"      : 500,
        "eval_iters"         : 100,
        "preset"             : taille,
    }
