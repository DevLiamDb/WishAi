# serve.py -- serveur local WishAI (remplace Live Server)
# python serve.py            -> ouvre index.html
# python serve.py library    -> ouvre library.html
# python serve.py visual     -> ouvre ui/words/index.html

import os, sys, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.join(ROOT, "src")

_PAGES = {
    "library": "ui/library/library.html",
    "visual":  "ui/words/index.html",
}
arg  = sys.argv[1].lower() if len(sys.argv) > 1 else ""
page = _PAGES.get(arg, "ui/index.html")

# Lance dashboard.py qui sert TOUS les fichiers HTML + API
proc = subprocess.Popen(
    [sys.executable, os.path.join(SRC, "dashboard.py")],
    cwd=ROOT,
    env={**os.environ, "_WISHAI_OPEN_PAGE": page}
)

print(f"\n  Serveur demarre -- ouverture de {page}")
print("  Ctrl+C pour arreter\n")

try:
    proc.wait()
except KeyboardInterrupt:
    proc.terminate()
    print("\n  Serveur arrete.")
