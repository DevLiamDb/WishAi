"""
Reprise automatique après un arrêt critique (RAM / VRAM / température) — WishAI.

Protocole (voir aussi protection_runtime.py et monitor.py) :

  train.py         détecte le seuil critique, sauvegarde un checkpoint, écrit
                   "arret_critique" dans system/control.json et se termine avec
                   le code CODE_ARRET_CRITIQUE.
  monitor.py       (watchdog) attend que la RAM et la température redescendent,
                   puis écrit "reprendre" dans control.json.
  go.py/quick.py   appellent attendre_reprise() : elle BLOQUE jusqu'à "reprendre"
                   (ou jusqu'à ce que les conditions soient bonnes si le moniteur
                   ne tourne plus), puis relancent l'entraînement avec --resume.

Avant ce module, go.py lisait control.json une seule fois juste après la fin de
l'entraînement, à l'instant où le moniteur n'avait pas encore eu le temps
d'écrire "reprendre" : la reprise automatique ne se déclenchait jamais.
"""

import json
import os
import sys
import time

CODE_ARRET_CRITIQUE = 3          # code de sortie de train.py
MAX_REPRISES        = 8          # garde-fou : évite une boucle infinie de redémarrages


def lire_control(control_file):
    try:
        with open(control_file, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"commande": "run"}


def _lire_temp_rocm_sans_torch():
    """Lit la température AMD ROCm (Linux) sans importer torch, ou None."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        import subprocess
        r = subprocess.run(["rocm-smi", "--showtemp", "--csv"], capture_output=True, text=True, timeout=2)
        if r.returncode == 0:
            for ligne in r.stdout.splitlines()[1:]:
                for champ in ligne.split(",")[1:]:
                    champ = champ.strip()
                    if champ:
                        try:
                            return float(champ)
                        except ValueError:
                            continue
    except Exception:
        pass
    return None


def _conditions_ok(seuils):
    """Vérification locale (sans moniteur) : RAM et température sous les seuils de reprise."""
    try:
        import psutil
        from protection import lire_nvidia_sante, vram_disponible
        ram_ok = psutil.virtual_memory().percent <= seuils["resume_ram"]
        _, temp = lire_nvidia_sante(ttl=1.5)
        if temp is None:
            temp = _lire_temp_rocm_sans_torch()
        temp_ok = temp is None or temp <= seuils["resume_temp"]
        return ram_ok and temp_ok and vram_disponible()
    except Exception:
        return False  # impossible de mesurer : on n'autorise pas une reprise aveugle


def attendre_reprise(control_file, seuils, moniteur=None, intervalle_s=3.0,
                     timeout_s=None, sortie=None):
    """
    Attend que l'entraînement puisse reprendre après un arrêt critique.

    control_file : chemin de system/control.json
    seuils       : dict de niveau de protection (clés resume_ram, resume_temp)
    moniteur     : subprocess.Popen du monitor.py (ou None). S'il est mort, on
                   vérifie nous-mêmes RAM/température.
    timeout_s    : abandon après ce délai (None = attendre indéfiniment)
    sortie       : fonction print à utiliser (par défaut print)

    Retourne True si on peut reprendre, False sinon (Ctrl+C, timeout, ou
    control.json n'est plus en état d'arrêt critique).
    """
    out = sortie or print
    debut = time.time()
    dernier_msg = 0.0
    try:
        while True:
            ctrl = lire_control(control_file)
            cmd = ctrl.get("commande", "run")
            if cmd == "reprendre":
                return True
            if cmd not in ("arret_critique", "pause"):
                return False   # quelqu'un a repris la main (ex. « run » écrit à la main)

            moniteur_actif = moniteur is not None and moniteur.poll() is None
            if not moniteur_actif and _conditions_ok(seuils):
                return True

            if time.time() - dernier_msg > 30:
                dernier_msg = time.time()
                out(f"  ⏳ Arrêt critique ({ctrl.get('raison', '?')}) — attente de conditions "
                    "sûres pour reprendre (Ctrl+C pour abandonner)...")
            if timeout_s is not None and time.time() - debut > timeout_s:
                return False
            time.sleep(intervalle_s)
    except KeyboardInterrupt:
        return False
