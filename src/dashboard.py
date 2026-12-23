# dashboard.py -- serveur HTTP local pour WishAI
# Sert index.html, library.html ET expose une API pour les telechargements
# python src/dashboard.py   (ou simplement : python go.py)

import os, sys, socket, threading, time, webbrowser, json, subprocess, glob, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.dirname(os.path.abspath(__file__))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import re
import app_api
from core import licences
from core.web_security import (
    requete_locale_ok, chemin_statique_ok, nom_modele_valide,
)

_ID_DATASET = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/\-]{0,199}$")
_LANGUES    = {"fr", "en", "multi"}
_MAX_BODY   = 1_000_000   # 1 Mo : largement assez pour les commandes JSON

from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import urlparse

def _raison(proc):
    """La ligne qui explique le mieux pourquoi le téléchargement a échoué."""
    lignes = [l.strip() for l in (proc.stdout + "\n" + proc.stderr).splitlines() if l.strip()]
    claires = [l for l in lignes if "❌" in l]
    return (claires or lignes or [f"code {proc.returncode}"])[-1][:200]


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    request_queue_size = 128   # 5 par défaut : une page qui demande 12 fichiers était à moitié refusée
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Ignore les deconnexions browser normales (WinError 10053, BrokenPipe, etc.)
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError)):
            return
        super().handle_error(request, client_address)

# --- Garde en memoire les telechargements en cours ---
_downloads_en_cours = {}

# --- Etat du catalogue automatique ---
_catalogue_status = {"state": "idle", "count": 0, "ts": 0}

class WishAIHandler(SimpleHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # Silencieux

    def end_headers(self):
        # Durcissement : pas de sniffing, pas d'affichage dans une iframe tierce
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-cache")   # pas d'interface périmée après une mise à jour
        super().end_headers()

    def _garde(self, lecture_libre=False):
        """Refuse Host/Origin non locaux (CSRF, DNS rebinding). True si OK."""
        if requete_locale_ok(self.headers, lecture_libre=lecture_libre):
            return True
        self._error(403, "Requete refusee (origine non locale)")
        return False

    # -- Routing GET ---------------------------------------------------------
    def do_HEAD(self):
        if not self._garde():
            return
        if not chemin_statique_ok(self.path):
            self._error(404, "Introuvable")
            return
        super().do_HEAD()

    def do_GET(self):
        parsed = urlparse(self.path)
        path   = parsed.path.rstrip("/")

        # /api/ping est appele en no-cors par les pages file:// -> pas d'Origin exige
        if not self._garde(lecture_libre=(path == "/api/ping")):
            return

        if path in ("", "/dashboard.html"):       # ancien nom, encore utilisé par l'application déjà compilée
            self.send_response(302)
            self.send_header("Location", "/index.html")
            self.end_headers()
        elif path == "/api/ping":
            self._json({"ok": True, "version": "wishai-2"})
        elif path == "/api/downloads":
            self._json(_downloads_en_cours)
        elif path == "/api/catalogue/status":
            self._json(_catalogue_status)
        elif path == "/api/events":
            self._handle_sse()
        elif path == "/api/models":
            self._handle_models()
        elif path in app_api.GET:
            self._app(app_api.GET[path], {})
        elif chemin_statique_ok(self.path):
            super().do_GET()
        else:
            self._error(404, "Introuvable")

    # -- Routing POST --------------------------------------------------------
    def do_POST(self):
        if not self._garde():
            return
        parsed = urlparse(self.path)
        path   = parsed.path.rstrip("/")

        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = -1
        if length < 0 or length > _MAX_BODY:
            self._error(413, "Corps de requete invalide ou trop gros")
            return
        body    = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(body)
            if not isinstance(payload, dict):
                payload = {}
        except Exception:
            payload = {}

        if path in app_api.POST:
            # JSON obligatoire : un formulaire d'un autre site ne peut pas l'envoyer
            if self.headers.get("Content-Type", "").startswith("application/json"):
                self._app(app_api.POST[path], payload)
            else:
                self._error(415, "JSON attendu")
        elif path == "/api/download":
            self._handle_download(payload)
        elif path == "/api/catalogue":
            self._handle_catalogue(payload)
        else:
            self._error(404, "Route inconnue")

    def _app(self, action, payload):
        try:
            self._json(action(payload))
        except ValueError as e:
            self._error(400, str(e))
        except Exception as e:
            self._error(500, f"Erreur : {e}")

    # -- Handler telechargement ----------------------------------------------
    def _handle_download(self, payload):
        dataset_id = str(payload.get("dataset_id", "")).strip()
        try:
            mo = max(1, min(int(payload.get("mo", 200)), 200_000))
        except (TypeError, ValueError):
            self._error(400, "mo invalide")
            return
        is_raw_hf  = bool(payload.get("is_raw_hf", False))
        lang       = payload.get("lang", "multi")

        if not dataset_id:
            self._error(400, "dataset_id manquant")
            return
        if not _ID_DATASET.match(dataset_id):
            self._error(400, "dataset_id invalide")
            return
        if lang not in _LANGUES:
            self._error(400, "lang invalide")
            return

        if not licences.autorisee(dataset_id, payload.get("usage", "commercial")):
            self._error(400, "Source refusée : licence inconnue ou incompatible avec ton usage.")
            return

        if dataset_id in _downloads_en_cours and _downloads_en_cours[dataset_id] == "running":
            self._json({"status": "already_running"}, 200)
            return

        _downloads_en_cours[dataset_id] = "running"

        def run_dl():
            try:
                cmd = [
                    sys.executable,
                    os.path.join(SRC, "telecharger.py"),
                    "--download=" + dataset_id,
                    "--mo", str(mo),
                    "--combine",
                ]
                if is_raw_hf:
                    cmd.extend(["--is_raw_hf", "--lang", lang])

                proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                      errors="replace", stdin=subprocess.DEVNULL,
                                      env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                if proc.returncode == 0:
                    licences.noter_credit(dataset_id)
                _downloads_en_cours[dataset_id] = "done" if proc.returncode == 0 else ("error:" + _raison(proc))
            except Exception as e:
                _downloads_en_cours[dataset_id] = "error:" + str(e)

        threading.Thread(target=run_dl, daemon=True).start()
        self._json({"status": "started", "dataset_id": dataset_id, "mo": mo})

    # -- Handler catalogue automatique ---------------------------------------
    def _handle_catalogue(self, payload=None):
        global _catalogue_status

        if _catalogue_status["state"] == "running":
            self._json({"status": "already_running"})
            return

        limit = None
        if payload:
            try:
                limit = int(payload.get("limit") or 0) or None
            except (ValueError, TypeError):
                limit = None

        _catalogue_status = {"state": "running", "count": 0, "ts": time.time()}

        def run_cat():
            global _catalogue_status
            try:
                cmd = [sys.executable, os.path.join(SRC, "catalogue.py")]
                if limit:
                    cmd += ["--limit", str(limit)]
                proc = subprocess.run(
                    cmd,
                    cwd=ROOT, capture_output=True, text=True,
                    encoding="utf-8", errors="replace"
                )
                # Cherche "  OK: N nouveaux datasets ajoutes"
                count = 0
                for line in proc.stdout.splitlines():
                    if "nouveaux datasets" in line:
                        for token in line.split():
                            try:
                                count = int(token)
                                break
                            except ValueError:
                                pass
                        break
                _catalogue_status = {
                    "state": "done" if proc.returncode == 0 else "error",
                    "count": count,
                    "ts": time.time()
                }
            except Exception as e:
                _catalogue_status = {"state": "error", "count": 0, "ts": time.time(), "err": str(e)}

        threading.Thread(target=run_cat, daemon=True).start()
        self._json({"status": "started"})

    # -- SSE : flux temps reel (logs + session + monitor) --------------------
    def _handle_sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        dernier_etat     = None
        last_session_id  = None
        last_mon_ts      = 0
        monitor_url      = None
        tick = 0

        def _get_monitor_url():
            port_file = os.path.join(ROOT, "system", "monitor_port.json")
            try:
                with open(port_file, encoding="utf-8") as f:
                    p = json.load(f).get("port")
                if p:
                    return f"http://localhost:{p}/"
            except Exception:
                pass
            return None

        def _send(obj):
            payload = json.dumps(obj, ensure_ascii=False)
            self.wfile.write(f"data: {payload}\n\n".encode())
            self.wfile.flush()

        try:
            while True:
                # -- logs d'entrainement --
                try:
                    active_file = os.path.join(ROOT, "model", "active.json")
                    if os.path.exists(active_file):
                        with open(active_file, encoding="utf-8") as f:
                            active = json.load(f)
                        nom = active.get("model")
                        if nom and nom_modele_valide(nom):
                            log_file = os.path.join(ROOT, "model", nom, "log_active.json")
                            if os.path.exists(log_file):
                                with open(log_file, encoding="utf-8") as f:
                                    log = json.load(f)
                                # date et statut : l'avancement et les pauses changent entre deux tests
                                etat = (nom, len(log.get("steps", [])), log.get("last_update"), log.get("status"))
                                if etat != dernier_etat:
                                    dernier_etat = etat
                                    _send({"type": "log", "data": log})
                except Exception:
                    pass

                # -- session --
                try:
                    session_file = os.path.join(ROOT, "system", "session.json")
                    if os.path.exists(session_file):
                        with open(session_file, encoding="utf-8") as f:
                            session = json.load(f)
                        sid = str(session.get("id", ""))
                        if sid != last_session_id:
                            last_session_id = sid
                            _send({"type": "session", "data": session})
                except Exception:
                    pass

                # -- monitor (toutes les 2s) --
                if tick % 2 == 0:
                    if monitor_url is None:
                        monitor_url = _get_monitor_url()
                    if monitor_url:
                        try:
                            req = urllib.request.Request(monitor_url, headers={"User-Agent": "wishai-dash/2"})
                            with urllib.request.urlopen(req, timeout=1) as r:
                                mon = json.loads(r.read())
                            _send({"type": "monitor", "data": mon})
                        except Exception:
                            monitor_url = None

                # heartbeat toutes les 15s
                if tick % 15 == 0:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()

                tick += 1
                time.sleep(1)

        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    # -- API : liste tous les modeles avec leurs courbes ---------------------
    def _handle_models(self):
        modeles = {}
        pattern = os.path.join(ROOT, "model", "*", "log_active.json")
        for log_file in sorted(glob.glob(pattern)):
            nom = os.path.basename(os.path.dirname(log_file))
            try:
                with open(log_file, encoding="utf-8") as f:
                    data = json.load(f)
                modeles[nom] = {
                    "nom":    nom,
                    "steps":  [s.get("step", s.get("iter", i)) for i, s in enumerate(data.get("steps", []))],
                    "train":  [s.get("train_loss") for s in data.get("steps", [])],
                    "val":    [s.get("val_loss")   for s in data.get("steps", [])],
                    "params": data.get("hyperparams", {}).get("nb_params"),
                }
            except Exception:
                pass
        self._json(modeles)

    # -- Helpers reponse -----------------------------------------------------
    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code, msg):
        self._json({"error": msg}, code)


def _port_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]

def main():
    os.chdir(ROOT)
    if os.environ.get("WISHAI_APP"):
        app_api.oublier_session()             # l'application a pu être fermée en plein démarrage

    # Port fixe pour l'application : les brouillons du navigateur survivent au redemarrage
    port = int(os.environ.get("WISHAI_PORT") or 0) or _port_libre()
    srv  = ThreadingHTTPServer(("localhost", port), WishAIHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url     = "http://localhost:" + str(port) + "/index.html"
    lib_url = "http://localhost:" + str(port) + "/web/library.html"
    print("\n  dashboard    -> " + url)
    print("  bibliotheque -> " + lib_url)
    print("  Ctrl+C pour quitter\n")

    with open(os.path.join(ROOT, "system", "dashboard_url.json"), "w", encoding="utf-8") as _f:
        json.dump({"port": port, "url": url, "lib_url": lib_url}, _f)

    open_page = os.environ.get("_WISHAI_OPEN_PAGE", "index.html")
    open_url  = "http://localhost:" + str(port) + "/" + open_page
    if not os.environ.get("WISHAI_APP"):
        webbrowser.open(open_url)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass

    srv.shutdown()

if __name__ == "__main__":
    main()
