# dashboard.py -- serveur HTTP local pour WishAI
# Sert index.html, library.html ET expose une API pour les telechargements
# python src/dashboard.py   (ou simplement : python go.py)

import math, os, signal, sys, socket, threading, time, webbrowser, json, subprocess, glob, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.dirname(os.path.abspath(__file__))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import re
import app_api
import model_manager
import custom_data
import language
from core import licenses
from core.local_server import ServeurLocal
from core.web_security import (
    requete_locale_ok, chemin_statique_ok, nom_modele_valide, entetes_securite, est_json,
)

_ID_DATASET = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/\-]{0,199}$")
_LANGUES    = {"fr", "en", "multi"}
_MAX_BODY   = 1_000_000   # 1 Mo : largement assez pour les commandes JSON

from http.server import SimpleHTTPRequestHandler
from urllib.parse import urlparse

def _raison(proc):
    """La ligne qui explique le mieux pourquoi le téléchargement a échoué."""
    lignes = [l.strip() for l in (proc.stdout + "\n" + proc.stderr).splitlines() if l.strip()]
    claires = [l for l in lignes if "❌" in l]
    return (claires or lignes or [f"code {proc.returncode}"])[-1][:200]


class ThreadingHTTPServer(ServeurLocal):
    request_queue_size = 128   # 5 par défaut : une page qui demande 12 fichiers était à moitié refusée
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Ignore les deconnexions browser normales (WinError 10053, BrokenPipe, etc.)
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError)):
            return
        super().handle_error(request, client_address)

# --- Garde en memoire les telechargements en cours ---
_downloads_en_cours = app_api.telechargements
_dl_lock = threading.Lock()


def _autorisee_hf(dataset_id, usage):
    try:
        import downloader
        src = downloader.SOURCES.get(dataset_id) or {}
        hf_id = src.get("hf_path") if src.get("_custom") else None
        return bool(hf_id) and licenses.autorisee(hf_id, usage)
    except Exception:
        return False


def _jeton_hf():
    import custom_data
    return bool(custom_data.jeton_hf(ROOT)[0])


def _source_gated(dataset_id):
    try:
        import downloader
        src = downloader.SOURCES.get(dataset_id) or {}
        if src.get("gated"):
            return True
        with open(os.path.join(SRC, "datasets.json"), encoding="utf-8") as f:
            for e in json.load(f):
                if e.get("id") == dataset_id or e.get("cle") == dataset_id:
                    return bool(e.get("gated"))
        for e in licenses.catalogue():
            if e.get("id") == dataset_id:
                return bool(e.get("compte") or e.get("gated"))
    except Exception:
        return False
    return False


class WishAIHandler(SimpleHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # Silencieux

    def end_headers(self):
        entetes_securite(self)
        super().end_headers()

    def send_head(self):
        # Une autre version de WishAI, sur le même port, a des dates de fichiers plus anciennes ou plus
        # récentes : un « 304 » sur la date laisserait la fenêtre avec une page d'une autre version.
        del self.headers["If-Modified-Since"]
        return super().send_head()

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

        if path in ("", "/index.html", "/dashboard.html"):   # anciennes adresses, encore utilisées par l'application déjà compilée
            self.send_response(302)
            self.send_header("Location", "/ui/index.html")
            self.end_headers()
        elif path == "/api/ping":
            self._json({"ok": True, "version": "wishai-2"})
        elif path == "/language.js":
            language.envoyer_script(self)
        elif path == "/api/downloads":
            self._json({cle: "error:" + language.traduire(etat[6:]) if etat.startswith("error:") else etat
                        for cle, etat in list(_downloads_en_cours.items())})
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
                raise ValueError("objet JSON attendu")
        except Exception:
            self._error(400, "JSON invalide")
            return

        if not est_json(self.headers):
            self._error(415, "JSON attendu")
        elif path in app_api.POST:
            self._app(app_api.POST[path], payload)
        elif path == "/api/download":
            self._handle_download(payload)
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
        is_raw_hf  = payload.get("is_raw_hf") is True
        lang       = payload.get("lang", "multi")

        if not dataset_id:
            self._error(400, "dataset_id manquant")
            return
        if not _ID_DATASET.fullmatch(dataset_id):
            self._error(400, "dataset_id invalide")
            return
        if lang not in _LANGUES:
            self._error(400, "lang invalide")
            return

        usage = payload.get("usage") or "perso"
        if not licenses.autorisee(dataset_id, usage) and not _autorisee_hf(dataset_id, usage):
            self._error(400, "Source refusée : licence inconnue ou incompatible avec ton usage.")
            return
        if _source_gated(dataset_id) and not _jeton_hf():
            self._error(400, "Cette source demande un compte Hugging Face. Ajoute ton jeton dans les réglages.")
            return

        with _dl_lock:
            if dataset_id in _downloads_en_cours and _downloads_en_cours[dataset_id] == "running":
                self._json({"status": "already_running"}, 200)
                return
            _downloads_en_cours[dataset_id] = "running"

        def run_dl():
            try:
                cmd = [
                    sys.executable,
                    os.path.join(SRC, "downloader.py"),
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
                    licenses.noter_credit(dataset_id)
                _downloads_en_cours[dataset_id] = "done" if proc.returncode == 0 else ("error:" + _raison(proc))
            except Exception as e:
                _downloads_en_cours[dataset_id] = "error:" + str(e)

        threading.Thread(target=run_dl, daemon=True).start()
        self._json({"status": "started", "dataset_id": dataset_id, "mo": mo})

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
            payload = json.dumps(_fini(obj), ensure_ascii=False)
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
                    elif last_session_id:            # effacée : lancement annulé ou échoué
                        last_session_id = None
                        _send({"type": "session", "data": {}})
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
        body = json.dumps(_fini(data), ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code, msg):
        self._json({"error": language.traduire(msg)}, code)


def _fini(valeur):
    """NaN et Infinity (entraînement qui diverge) sont refusés par JSON.parse dans la page."""
    if isinstance(valeur, float):
        return valeur if math.isfinite(valeur) else None
    if isinstance(valeur, dict):
        return {c: _fini(v) for c, v in valeur.items()}
    if isinstance(valeur, (list, tuple)):
        return [_fini(v) for v in valeur]
    return valeur


def _port_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]

def main():
    os.chdir(ROOT)
    # Permet à atexit (app_api.fermer()) de couper proprement les enfants sur SIGTERM (Unix)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    model_manager.migrate_examples()
    if os.environ.get("WISHAI_APP"):
        app_api.oublier_session()             # l'application a pu être fermée en plein démarrage

    model_manager.noter_coupures()
    custom_data.purger()
    language.activer()
    # Port fixe pour l'application : les brouillons du navigateur survivent au redemarrage
    port = int(os.environ.get("WISHAI_PORT") or 0) or _port_libre()
    srv  = ThreadingHTTPServer(("localhost", port), WishAIHandler)
    os.environ["WISHAI_DASHBOARD"] = str(port)   # le chat ouvert d'ici revient ici, même si un autre tableau de bord démarre
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url     = "http://localhost:" + str(port) + "/ui/index.html"
    lib_url = "http://localhost:" + str(port) + "/ui/library/library.html"
    print("\n  dashboard    -> " + url)
    print("  bibliotheque -> " + lib_url)
    print("  Ctrl+C pour quitter\n")

    os.makedirs(os.path.join(ROOT, "system"), exist_ok=True)
    with open(os.path.join(ROOT, "system", "dashboard_url.json"), "w", encoding="utf-8") as _f:
        json.dump({"port": port, "url": url, "lib_url": lib_url}, _f)

    open_page = os.environ.get("_WISHAI_OPEN_PAGE", "ui/index.html")
    open_url  = "http://localhost:" + str(port) + "/" + open_page
    if not os.environ.get("WISHAI_APP") and not os.environ.get("WISHAI_NO_BROWSER"):
        webbrowser.open(open_url)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass

    srv.shutdown()

if __name__ == "__main__":
    main()
