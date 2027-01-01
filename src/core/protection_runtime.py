"""
Sécurité mémoire/température pendant l'entraînement — WishAI.

Utilisé par train.py (boucle principale). Communique avec
monitor.py et go.py via system/control.json (3 phases : alerte,
pause, critique — voir src/protection.py pour les seuils par niveau).
"""

import os
import sys
import time
import json
import subprocess as _sp

import torch
import psutil

_CORE_DIR = os.path.dirname(os.path.abspath(__file__))
_SRC_DIR  = os.path.dirname(_CORE_DIR)
_ROOT_DIR = os.path.dirname(_SRC_DIR)
_SYS_DIR  = os.path.join(_ROOT_DIR, "system")

CONTROL_FILE = os.path.join(_SYS_DIR, "control.json")
FICHIER_PAUSE = os.path.join(_SYS_DIR, "pause")   # présent : l'utilisateur a demandé une pause

sys.path.insert(0, _SRC_DIR)
from core.capteurs import lire_temp_cpu
from core import hardware as _hw
from protection import (
    charger_seuils as _charger_seuils,
    lire_nvidia_sante as _lire_nvidia_sante,
    FICHIER_NIVEAU as PROTECTION_FILE,
)

# Niveau choisi : variable WISHAI_PROTECTION, sinon system/protection.json,
# sinon automatique selon la RAM (voir src/protection.py)
_PROT_SEUILS, _PROT_NIVEAU = _charger_seuils(PROTECTION_FILE)

# Limites recalculées selon le matériel réel — voir configurer_limites_memoire()
LIMITE_VRAM_GO = 5.0
LIMITE_RAM_GO  = 14.0

# Flag phase 1 — activé par check_securite(), lu par la boucle principale
_ralentir = False

# Fonction « l'utilisateur a demandé l'arrêt ? » (Ctrl+C) — voir set_stop_check()
_stop_check = lambda: False

# Dernière vérification (pour verifier_periodiquement)
_derniere_verif = 0.0


def set_stop_check(fn):
    """Permet à la boucle principale d'interrompre une pause (ex: Ctrl+C)."""
    global _stop_check
    _stop_check = fn


def _ecrire_control(commande, **extra):
    data = {"commande": commande, "timestamp": time.time()}
    data.update(extra)
    # Ecriture atomique : on ecrit dans un .tmp puis on remplace d'un coup,
    # pour qu'un lecteur ne tombe jamais sur un control.json a moitie ecrit.
    try:
        tmp = CONTROL_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, CONTROL_FILE)
    except Exception:
        pass


def _lire_control():
    try:
        with open(CONTROL_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"commande": "run"}


def configurer_limites_memoire(vram_total_go, ram_total_go):
    """Calcule la limite VRAM à 85% du total."""
    global LIMITE_VRAM_GO, LIMITE_RAM_GO
    if vram_total_go > 0:
        LIMITE_VRAM_GO = round(vram_total_go * 0.85, 1)
    # RAM gérée via pourcentage dans check_securite() — LIMITE_RAM_GO garde
    # son rôle de seuil absolu de dernier recours
    LIMITE_RAM_GO = round(ram_total_go * 0.96, 1)


def _init_limites():
    """Limites par défaut d'après le matériel réel (le wizard les recalcule ensuite)."""
    try:
        vram = _hw.memoire_totale_go()
        configurer_limites_memoire(vram, psutil.virtual_memory().total / 1e9)
    except Exception:
        pass


_init_limites()


def _nvidia_actif():
    """Vrai uniquement si l'entraînement tourne réellement sur GPU NVIDIA (respecte WISHAI_DEVICE=cpu)."""
    return _hw.detecter_device() == "cuda" and not _hw.est_rocm()


def lire_vram_systeme():
    """Lit la VRAM utilisée (en Go) du GPU 0 via nvidia-smi caché (repli : mémoire allouée par torch
    sur CUDA, ROCm, XPU ou MPS)."""
    if _nvidia_actif():
        mib, _ = _lire_nvidia_sante(avertir=True)
        if mib is not None:
            return mib * 1048576 / 1e9        # même unité que le total de la carte
    return _hw.memoire_allouee_go()


def _sonde():
    return "CPU" if _hw.detecter_device() == "cpu" else "GPU"


def lire_temp_gpu():
    """Lit la température du GPU 0 (en °C) via nvidia-smi caché ou rocm-smi. 0 si illisible.
    Sans GPU sur une carte ARM (Raspberry Pi), c'est celle du processeur."""
    if _hw.detecter_device() != "cuda":
        return lire_temp_cpu() if _hw.detecter_device() == "cpu" else 0
    if _hw.est_rocm():
        t = _hw.lire_rocm_temp()
        return int(t) if t is not None else 0
    _, t = _lire_nvidia_sante(avertir=True)
    return int(t) if t is not None else 0


def get_memoire():
    """Retourne un dict avec toutes les infos mémoire et CPU."""
    vram_utilise = lire_vram_systeme()
    vram_total   = _hw.memoire_totale_go() or 6.0
    ram          = psutil.virtual_memory()
    return {
        "vram_go"      : round(vram_utilise, 2),
        "vram_total_go": round(vram_total, 2),
        "ram_go"       : round(ram.used / 1e9, 2),
        "ram_total_go" : round(ram.total / 1e9, 2),
        "vram_pct"     : round(vram_utilise / vram_total * 100, 1) if vram_total > 0 else 0,
        "ram_pct"      : round(ram.percent, 1),
        "cpu_pct"      : round(psutil.cpu_percent(interval=None), 1),
    }


def ralentir_actif():
    """Etat du flag phase-1 — la boucle principale ajoute un sleep si True."""
    return _ralentir


def ralentir_ms():
    """Nombre de ms à ajouter par itération quand ralentir_actif() est True."""
    return _PROT_SEUILS["ralentir_ms"]


def check_securite(log_data, log_file):
    """
    Vérifie RAM, VRAM et température selon le niveau de protection choisi.

    3 phases :
      Phase 1 — alerte    : met _ralentir=True, la boucle principale ajoute un sleep
      Phase 2 — pause     : reste en vie, attend signal "resume" de monitor.py
      Phase 3 — critique  : sauvegarde checkpoint, écrit "arret_critique", retourne False
                            → go.py relance automatiquement depuis le checkpoint

    log_data / log_file : dict de log en cours + son chemin sur disque, pour que
    cette fonction puisse y écrire le statut (arret_critique / pause / entrainement).

    Retourne True (continuer) ou False (arrêt, go.py prend le relais).
    """
    global _ralentir, temps_pause, _temp_illisible_dite
    s    = _PROT_SEUILS
    mem  = get_memoire()
    temp = lire_temp_gpu()
    ram_pct = mem["ram_pct"]
    if LIMITE_RAM_GO and mem.get("ram_go", 0) >= LIMITE_RAM_GO:
        ram_pct = max(ram_pct, s["critique_ram"])

    def _ecrire_log(status):
        log_data["status"]      = status
        log_data["last_update"] = time.time()
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(log_data, f, ensure_ascii=False)
        except Exception:
            pass

    # ── Phase 3 : critique — arrêt + reprise automatique ─────────
    crit_ram  = ram_pct >= s["critique_ram"]
    crit_temp = temp > 0 and temp >= s["critique_temp"]
    global _temp_illisible_dite
    if temp == 0 and _hw.detecter_device() == "cuda" and not _temp_illisible_dite:
        print("  ⚠️  Température GPU illisible — la protection thermique ne peut pas s'appliquer.")
        _temp_illisible_dite = True
    if crit_ram or crit_temp:
        raison = []
        if crit_ram:  raison.append(f"RAM {ram_pct:.1f}% ≥ {s['critique_ram']}%")
        if crit_temp: raison.append(f"{_sonde()} {temp}°C ≥ {s['critique_temp']}°C")
        raison_str = " + ".join(raison)
        print(f"\n🔴 CRITIQUE : {raison_str}")
        print("   Arrêt propre — reprise automatique dès que les conditions s'améliorent")
        _ecrire_log("arret_critique")
        _ecrire_control("arret_critique", raison=raison_str)
        return False  # go.py attend le signal "reprendre" de monitor.py

    # ── Phase 2 : pause — reste en vie, attend reprise ───────────
    pause_ram  = ram_pct >= s["pause_ram"]
    if pause_ram:
        raison = f"RAM {ram_pct:.1f}% ≥ {s['pause_ram']}%"
        print(f"\n⏸️  PAUSE : {raison}")
        print("   En attente de libération mémoire (monitor.py surveille)...")
        _ecrire_log("pause")
        _ecrire_control("pause", raison=raison)

        # Boucle d'attente — monitor.py écrira "resume" quand c'est OK.
        # Filet de sécurité : si le moniteur ne tourne pas, on vérifie nous-mêmes.
        debut_pause = time.time()
        while True:
            time.sleep(4)
            if _stop_check():
                temps_pause += time.time() - debut_pause
                _ralentir = False
                return True          # Ctrl+C pendant la pause : la boucle principale s'arrête
            ctrl = _lire_control()
            ram_now  = psutil.virtual_memory().percent
            temp_now = lire_temp_gpu()
            local_ok = (ram_now <= s["resume_ram"]
                        and (temp_now == 0 or temp_now <= s["resume_temp"]))
            if ctrl.get("commande") == "resume" or local_ok:
                print(f"   ▶️  Reprise — RAM {ram_now:.1f}%  {_sonde()} {temp_now}°C")
                _ecrire_control("resume")
                _ecrire_log("en cours")
                _ralentir = False
                temps_pause += time.time() - debut_pause
                break

    # ── Phase 1 : alerte — ralentit via _ralentir ────────────────
    if ram_pct >= s["alerte_ram"]:
        if not _ralentir:
            print(f"\n🟡 ALERTE : RAM {ram_pct:.1f}% ≥ {s['alerte_ram']}% "
                  f"— ralentissement activé (ferme des apps !)")
        _ralentir = True
    else:
        if _ralentir:
            print(f"\n🟢 RAM revenue à {ram_pct:.1f}% — vitesse normale")
        _ralentir = False

    # ── VRAM ─────────────────────────────────────────────────────
    if mem["vram_go"] > LIMITE_VRAM_GO:
        raison = f"VRAM {mem['vram_go']:.2f} Go > {LIMITE_VRAM_GO} Go"
        print(f"\n🚨 {raison} — arrêt propre")
        _ecrire_log("arret_critique")
        _ecrire_control("arret_critique", raison=raison)
        return False
    elif mem["vram_go"] > LIMITE_VRAM_GO * 0.92:
        _hw.vider_cache()
        time.sleep(2)
    elif mem["vram_go"] > LIMITE_VRAM_GO * 0.85:
        _hw.vider_cache()
        time.sleep(0.5)

    return True


temps_pause = 0.0      # secondes passées en pause demandée, à retirer des durées
_temp_illisible_dite = False
_DEMARRAGE = psutil.Process().create_time()


def _pause_demandee():
    try:
        return os.path.getmtime(FICHIER_PAUSE) >= _DEMARRAGE   # plus vieux : reste d'un autre entraînement
    except OSError:
        return False


def _attendre_reprise(log_data, log_file):
    """Pause demandée par l'utilisateur : rien ne calcule, jusqu'à la reprise ou l'arrêt."""
    global temps_pause
    debut, avant, ecrit = time.time(), log_data.get("status"), 0

    def noter(statut):
        log_data["status"], log_data["last_update"] = statut, time.time()
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(log_data, f, ensure_ascii=False)
        except OSError:
            pass

    print("\n⏸️  PAUSE demandée")
    while _pause_demandee() and not _stop_check():
        if time.time() - ecrit > 60:            # l'écran sait ainsi que le programme est toujours là
            noter("pause_voulue")
            ecrit = time.time()
        time.sleep(0.5)
    noter(avant)
    temps_pause += time.time() - debut
    print("   ▶️  Reprise")


def verifier_periodiquement(log_data, log_file, intervalle_s=5.0):
    """
    Appelle check_securite() au plus une fois toutes les `intervalle_s` secondes.

    À appeler à CHAQUE itération d'entraînement : le coût est nul entre deux
    vérifications, et la protection ne dépend plus de eval_interval.
    Retourne True (continuer) ou False (arrêt critique demandé).
    """
    global _derniere_verif
    if _pause_demandee():
        _attendre_reprise(log_data, log_file)
    maintenant = time.time()
    if maintenant - _derniere_verif < intervalle_s:
        return True
    _derniere_verif = maintenant
    return check_securite(log_data, log_file)
