"""Notifications du PC pour un entraînement lancé en ligne de commande.

L'application a les siennes : ce module ne sert qu'à « wishai ». Une notification qui échoue
n'interrompt jamais rien. WISHAI_SANS_NOTIF=1 les coupe.
"""

import base64
import json
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import console  # noqa: E402
from core.capteurs import lire_temp_cpu  # noqa: E402

TEMPERATURE_HAUTE = 83          # °C
TESTS_SANS_PROGRES = 6          # tests d'affilée sans que l'erreur baisse
HAUSSE_PAR_COEUR = 0.15         # erreur sur textes nouveaux remontée d'autant

# Le texte passe par l'environnement : rien n'est interprété par PowerShell.
_SCRIPT = """
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$n = New-Object System.Windows.Forms.NotifyIcon
$n.Icon = [System.Drawing.SystemIcons]::Information
$n.Visible = $true
$n.ShowBalloonTip(8000, $env:WISHAI_TITRE, $env:WISHAI_TEXTE, 'Info')
Start-Sleep -Seconds 8
$n.Dispose()
"""


def notifier(titre, texte):
    if os.environ.get("WISHAI_SANS_NOTIF"):
        return
    titre, texte = console.translate(titre), console.translate(texte)
    print(f"  🔔 {titre} : {texte}", file=sys.stderr)
    env = {**os.environ, "WISHAI_TITRE": titre, "WISHAI_TEXTE": texte}
    try:
        if os.name == "nt":
            code = base64.b64encode(_SCRIPT.encode("utf-16-le")).decode()
            commande = ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-EncodedCommand", code]
        elif sys.platform == "darwin":
            commande = ["osascript", "-e", 'display notification (system attribute "WISHAI_TEXTE") '
                                           'with title (system attribute "WISHAI_TITRE")']
        else:
            commande = ["notify-send", "-a", "WishAI", "--", titre, texte]
        subprocess.Popen(commande, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass


def alertes(log):
    """Les problèmes que ce journal montre : {clé: texte}."""
    res = {}
    statut = str(log.get("status") or "")
    if statut.startswith("pause") and statut != "pause_voulue" or statut == "arret_critique":
        res["pause"] = "Le PC manque de mémoire ou chauffe trop : l'entraînement attend."
    temperature = log.get("temp_gpu")
    if isinstance(temperature, (int, float)) and temperature >= TEMPERATURE_HAUTE:
        res["chaud"] = (f"Le processeur est à {temperature:.0f} °C. Aère la machine." if lire_temp_cpu()
                        else f"La carte graphique est à {temperature:.0f} °C. Aère le PC.")
    vals = [s["val_loss"] for s in log.get("steps") or [] if isinstance(s.get("val_loss"), (int, float))]
    if len(vals) > 1:
        meilleur = min(vals)
        if vals[-1] - meilleur >= HAUSSE_PAR_COEUR:
            res["par_coeur"] = "L'erreur sur les textes nouveaux remonte : l'IA apprend par cœur."
        elif len(vals) - 1 - vals.index(meilleur) >= TESTS_SANS_PROGRES:
            res["plafond"] = "L'erreur ne baisse plus : l'IA n'apprend presque plus rien."
    return res


class Surveillance:
    """Lit le journal du modèle pendant l'entraînement et prévient une fois par problème."""

    def __init__(self, nom, journal, periode=5.0):
        self.nom, self.journal, self.periode = nom, journal, periode
        self.vus = set()
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._boucle, daemon=True)

    def _lire(self):
        try:
            with open(self.journal, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def verifier(self):
        log = self._lire()
        # Le journal d'un ancien entraînement ne doit rien annoncer
        if not log or log.get("last_update", 0) < self.debut:
            return
        for cle, texte in alertes(log).items():
            if cle not in self.vus:
                self.vus.add(cle)
                notifier(f"WishAI, « {self.nom} »", texte)

    def _boucle(self):
        while not self._fin.wait(self.periode):
            try:
                self.verifier()
            except Exception:       # la surveillance ne doit jamais gêner l'entraînement
                pass

    def __enter__(self):
        import time
        self.debut = time.time()
        self._fil.start()
        return self

    def __exit__(self, *_):
        self._fin.set()
        self._fil.join(timeout=2)

    def fin(self, code):
        texte = {0: "Terminé : elle est prête.", 4: "Arrêté.",
                 3: "Mis en pause : mémoire ou température.", 5: "Impossible sur ce PC."}.get(
                     code, "L'entraînement n'a pas abouti.")
        notifier(f"WishAI, « {self.nom} »", texte)
