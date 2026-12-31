# go.py -- lance tout WishAI en une commande
# python go.py

import os, sys, subprocess, time, json, webbrowser, atexit

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC  = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)
import console
console.brancher()

SYS_DIR      = os.path.join(ROOT, "system")
os.makedirs(SYS_DIR, exist_ok=True)
CONTROL_FILE = os.path.join(SYS_DIR, "control.json")

def run(script):
    try:
        return subprocess.run([sys.executable, os.path.join(SRC, script)], cwd=ROOT).returncode
    except KeyboardInterrupt:
        return 1

def run_args(script, args):
    try:
        return subprocess.run([sys.executable, os.path.join(SRC, script)] + args, cwd=ROOT).returncode
    except KeyboardInterrupt:
        return 1

_PROCESSUS_FOND = []     # processus lancés en arrière-plan (dashboard, moniteur, Julia)

def bg(script):
    p = subprocess.Popen([sys.executable, os.path.join(SRC, script)], cwd=ROOT)
    _PROCESSUS_FOND.append(p)
    return p

def bg_julia(script):
    try:
        p = subprocess.Popen(["julia", os.path.join(SRC, script)], cwd=ROOT)
        _PROCESSUS_FOND.append(p)
        return p
    except Exception:
        return None

def _nettoyer():
    """Arrête dashboard, moniteur et Julia à la sortie (sinon ils restent orphelins
    et gardent leurs ports ouverts jusqu'au prochain lancement)."""
    for p in _PROCESSUS_FOND:
        try:
            if p.poll() is None:
                p.terminate()
        except Exception:
            pass
    for p in _PROCESSUS_FOND:
        try:
            p.wait(timeout=3)
        except Exception:
            try: p.kill()
            except Exception: pass

atexit.register(_nettoyer)

def donnees_existent():
    import glob
    def non_vide(p):
        return os.path.exists(p) and os.path.getsize(p) > 1024
    
    # Cherche n'importe quel manifest.json dans data/
    for manifest in glob.glob(os.path.join(ROOT, "data", "*", "manifest.json")):
        if non_vide(manifest):
            return True
            
    # Cherche n'importe quel fichier .txt dans data/ et ses sous-dossiers
    for txt_file in glob.glob(os.path.join(ROOT, "data", "**", "*.txt"), recursive=True):
        if non_vide(txt_file):
            return True
            
    return False

def lire_control():
    try:
        with open(CONTROL_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"commande": "run"}

def ecrire_control(commande, **extra):
    data = {"commande": commande, "timestamp": time.time()}
    data.update(extra)
    # Ecriture atomique : on ecrit dans un .tmp puis on remplace d'un coup,
    # pour qu'un lecteur ne tombe jamais sur un control.json a moitie ecrit.
    tmp = CONTROL_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, CONTROL_FILE)


print("\n  WishAI\n")

# dependances (installe uniquement ce qui manque, < 1s si deja installe)
if run("require.py"):
    sys.exit(1)

# -- Demarrage anticipe du serveur dashboard ----------------------------
_dash_url_file = os.path.join(SYS_DIR, "dashboard_url.json")
if os.path.exists(_dash_url_file):
    try: os.remove(_dash_url_file)
    except Exception: pass
_dash_proc = bg("dashboard.py")

def _wait_dash_url(timeout=10):
    for _ in range(timeout * 4):
        if os.path.exists(_dash_url_file):
            try:
                with open(_dash_url_file, encoding="utf-8") as _f:
                    return json.load(_f)
            except Exception:
                pass
        time.sleep(0.25)
    return None

# initialise control.json a "run"
ecrire_control("run")

# donnees d'entrainement
if not donnees_existent():
    print("\n  Aucune donnee d'entrainement trouvee.")
    print("  Sans donnees, l'IA n'a rien a lire.\n")
    print("  [O] Bot automatique (recommande — detecte l'espace disque, propose un preset)")
    print("  [m] Mode manuel — choisir moi-meme dans la bibliotheque")
    print("  [n] Plus tard")
    print()
    choix_dl = console.demander("  Choix [O] > ").strip().lower()
    if choix_dl == "n":
        print("\n  Lance ./wish serve library quand tu es pret, puis relance go.py.\n")
        sys.exit(0)
    elif choix_dl == "m":
        run_args("downloader.py", [])
        if not donnees_existent():
            print("\n  Toujours pas de donnees -- arret.")
            sys.exit(1)
    else:
        # Mode bot automatique
        import importlib.util, types
        _spec = importlib.util.spec_from_file_location(
            "downloader", os.path.join(SRC, "downloader.py")
        )
        _mod = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        _mod.auto_bot()
        if not donnees_existent():
            print("\n  Toujours pas de donnees -- arret.")
            sys.exit(1)
else:
    print("\n  [?] Des donnees existent deja.")
    print("  Veux-tu ouvrir la bibliotheque pour en rajouter ? [o/N]")
    choix_dl = console.demander("  Choix [N] > ").strip().lower()
    if choix_dl in ("o", "y"):
        print("\n  Demarrage du serveur en cours...")
        _dash_info = _wait_dash_url(timeout=10)
        if _dash_info and _dash_info.get("lib_url"):
            webbrowser.open(_dash_info["lib_url"])
        else:
            _lib = os.path.join(ROOT, "ui", "library", "library.html")
            webbrowser.open("file:///" + _lib.replace("\\", "/"))
        print("\n  Bibliotheque ouverte dans le navigateur.")
        console.demander("  Appuie sur Entree quand tu as fini... ")
        print("\n  Retour a go.py...")

# tokenizer -- se reentraine automatiquement si le dataset a change
print("\n  Verification du tokenizer...")
print()
run("tokenizer.py")

# monitor -- en arriere-plan (dashboard deja lance plus haut)
_mon_proc = bg("monitor.py")

# estimations avancees en Julia -- en arriere-plan
bg_julia("estimates.jl")

_wait_dash_url(timeout=8)
time.sleep(1)

# -- Signal nouvelle session pour le dashboard -------------------------
with open(os.path.join(SYS_DIR, "session.json"), "w", encoding="utf-8") as _sf:
    json.dump({"id": str(int(time.time())), "status": "starting", "ts": time.time()}, _sf)

# -- Boucle d'entrainement (reprise auto phase 3) ----------------------
# Si nanogpt_bpe.py s'arrete sur un seuil critique (RAM / VRAM / temperature) :
#   1. il sauvegarde un checkpoint et sort avec le code CODE_ARRET_CRITIQUE ;
#   2. on ATTEND ici que le moniteur signale « reprendre » (conditions sures) ;
#   3. on relance avec --resume : meme configuration, aucune question.
sys.path.insert(0, SRC)
from core.resume import CODE_ARRET_CRITIQUE, MAX_REPRISES, attendre_reprise
from protection import charger_seuils, FICHIER_NIVEAU

_seuils, _niveau = charger_seuils(FICHIER_NIVEAU)
reprises = 0
args_train = []

while True:
    ecrire_control("run")
    code = run_args("nanogpt_bpe.py", args_train)

    ctrl = lire_control()
    # Arret critique = code de sortie dedie ; un autre code d'erreur avec control.json en
    # « arret_critique » (crash pendant l'arret) compte aussi. Un entrainement termine
    # normalement (code 0) n'est jamais relance.
    arret_critique = (code == CODE_ARRET_CRITIQUE
                      or (code != 0 and ctrl.get("commande") == "arret_critique"))
    if not arret_critique:
        break

    reprises += 1
    if reprises > MAX_REPRISES:
        print(f"\n  Trop d'arrets critiques ({MAX_REPRISES}) -- abandon. "
              "Ferme des applications ou choisis un modele plus petit.")
        break

    print("\n" + "="*56)
    print(f"  ARRET CRITIQUE ({ctrl.get('raison', 'seuil depasse')}) -- checkpoint sauvegarde")
    print(f"  Reprise automatique des que les conditions sont sures ({reprises}/{MAX_REPRISES})")
    print("="*56)
    if not attendre_reprise(CONTROL_FILE, _seuils, moniteur=_mon_proc):
        print("\n  Reprise abandonnee. Relance python go.py pour continuer depuis le checkpoint.")
        break

    print("\n" + "="*56)
    print("  CONDITIONS OK -- REPRISE DE L'ENTRAINEMENT")
    print("="*56 + "\n")
    args_train = ["--resume"]
    time.sleep(2)

if code == 0:
    print("\n  Termine. Pour discuter avec ton IA : ./wish chat --terminal\n")
sys.exit(code)
