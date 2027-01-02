"""
Tests de securite et de fiabilite pour WishAI -- vrais serveurs HTTP locaux,
vrais fichiers temporaires, vrai (tout petit) modele sur CPU.

Lancer depuis la racine du projet :
    python -m unittest discover -s tests

Couvre : liste blanche de fichiers et controles Host/Origin des serveurs, refus des
checkpoints .pt malveillants, choix reel du niveau de protection, arret critique
(VRAM) et attente de reprise, decoupage train/validation stable, encodage par
morceaux, checkpoints atomiques, coherence des dependances.
"""

import ast
import contextlib
import http.client
import io
import json
import http.server
import os
import pickle
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

import torch

from core import web_security, safe_load, data_pipeline, checkpoints, resume
from core import protection_runtime as prot
import protection
from model import ConfigModele, WishAI_BPE
from tokenizer import TokenizerBPE


def _silencieux(fonction, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fonction(*args, **kwargs)


# ─────────────────────────────────────────────────────────────────────
#  Liste blanche, Host, Origin, noms de modeles
# ─────────────────────────────────────────────────────────────────────
class TestWebSecurity(unittest.TestCase):
    def test_static_whitelist_allows_the_web_interfaces(self):
        for chemin in ("/ui/index.html", "/ui/library/library.html", "/ui/chat/chat.js",
                       "/ui/words/visual.js", "/model/active.json",
                       "/model/monIA/log_active.json", "/src/datasets.json",
                       "/ui/chat/index.html?x=1"):
            self.assertTrue(web_security.chemin_statique_ok(chemin), chemin)

    def test_static_whitelist_blocks_secrets_and_code(self):
        for chemin in ("/system/hf_token.txt", "/system/control.json", "/src/model.py",
                       "/go.py", "/README.md", "/", "/ui/.env", "/model/monIA/modele.pt",
                       "/model/monIA/checkpoint.pt", "/.git/config"):
            self.assertFalse(web_security.chemin_statique_ok(chemin), chemin)

    def test_static_whitelist_blocks_traversal(self):
        for chemin in ("/ui/../system/hf_token.txt", "/%2e%2e/system/hf_token.txt",
                       "/ui/%2e%2e/system/hf_token.txt", "/model/../src/model.py",
                       "/ui/..%2fsystem/hf_token.txt", "/ui/x\\..\\y.html",
                       # « ;paramètres » : urlparse les retirait avant le contrôle, pas le serveur
                       "/ui/chat/a.json;%2f..%2f..%2f..%2fsystem%2fhf_token.txt",
                       "/ui/x.json%3b%2f..%2f..%2fsystem%2fhf_token.txt",
                       "/ui/%5c..%5csystem%5chf_token.txt", "/ui/index.html::$DATA"):
            self.assertFalse(web_security.chemin_statique_ok(chemin), chemin)

    def test_host_and_origin(self):
        ok = web_security.requete_locale_ok
        self.assertTrue(ok({"Host": "localhost:8000"}))
        self.assertTrue(ok({"Host": "127.0.0.1:8000", "Origin": "http://localhost:8000"}))
        self.assertFalse(ok({"Host": "evil.example:8000"}))           # DNS rebinding
        self.assertFalse(ok({"Host": "localhost:8000", "Origin": "http://evil.example"}))
        self.assertFalse(ok({"Host": "localhost:8000", "Origin": "null"}))
        self.assertFalse(ok({"Host": "localhost:8000", "Origin": "http://localhost:3000"}))  # autre serveur local
        self.assertTrue(ok({"Host": "[::1]:8000", "Origin": "http://[::1]:8000"}))
        self.assertTrue(ok({"Host": "localhost:8000", "Origin": "http://evil.example"},
                           lecture_libre=True))                        # /api/ping seulement

    def test_other_windows_accounts_are_refused(self):
        from core import local_server
        if os.name != "nt":
            self.skipTest("Windows seulement")
        with socket.create_server(("127.0.0.1", 0)) as serveur:
            with socket.create_connection(serveur.getsockname()) as client:
                ports = client.getsockname()[1], serveur.getsockname()[1]
                self.assertEqual(local_server.pid_du_client(*ports), os.getpid())
                self.assertTrue(local_server.meme_compte(*ports))
                with unittest.mock.patch.object(local_server, "compte_du_processus",
                                                lambda pid: b"moi" if pid == os.getpid() else None), \
                        unittest.mock.patch.object(local_server, "pid_du_client", lambda *a: 4):
                    self.assertFalse(local_server.meme_compte(*ports))
                with unittest.mock.patch.object(local_server, "pid_du_client", lambda *a: None):
                    self.assertFalse(local_server.meme_compte(*ports))
                with unittest.mock.patch.object(local_server, "compte_du_processus",
                                                lambda pid: None if pid == os.getpid() else b"client"):
                    self.assertFalse(local_server.meme_compte(*ports))

    def test_nobody_else_can_take_localhost_over_ipv6(self):
        from core import local_server
        try:
            with socket.socket(socket.AF_INET6) as s:
                s.bind(("::1", 0))
        except OSError:
            self.skipTest("pas d'IPv6 sur cette machine")
        with socket.socket(socket.AF_INET6) as autre:       # quelqu'un tient déjà ::1 : le port est écarté
            autre.bind(("::1", 0))
            autre.listen()
            pris = autre.getsockname()[1]
            self.assertNotEqual(local_server.port_libre(pris), pris)
        srv = local_server.ServeurLocal(("localhost", 0), http.server.BaseHTTPRequestHandler)
        try:
            with socket.socket(socket.AF_INET6) as intrus:
                with self.assertRaises(OSError):
                    intrus.bind(("::1", srv.server_address[1]))
        finally:
            srv.server_close()

    def test_a_network_path_in_a_log_is_never_opened(self):
        import model_manager
        for chemin in ("\\\\hote\\partage\\a.json", "//hote/partage/a.json", "/\\hote/partage", "\\/hote/partage", None, 3):
            self.assertIsNone(model_manager.chemin_local(chemin), chemin)
        self.assertEqual(model_manager.chemin_local("C:/textes/a.json"), "C:/textes/a.json")

    def test_model_names(self):
        for bon in ("monIA", "GPT_v1", "swift-2", "a.b"):
            self.assertTrue(web_security.nom_modele_valide(bon), bon)
        for mauvais in ("", "..", "../x", "a/b", "a\\b", ".cache", "x" * 100, None, 3, "ia\n", "CON", "nul", "com1.x"):
            self.assertFalse(web_security.nom_modele_valide(mauvais), repr(mauvais))

    def test_chemin_dans_stays_inside(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(web_security.chemin_dans(tmp, "a", "modele.pt").startswith(
                os.path.realpath(tmp)))
            self.assertIsNone(web_security.chemin_dans(tmp, "..", "x"))
            self.assertIsNone(web_security.chemin_dans(tmp, "a", "..", "..", "x"))


# ─────────────────────────────────────────────────────────────────────
#  Chargement sur des checkpoints
# ─────────────────────────────────────────────────────────────────────
class _Malveillant:
    """Objet dont le depickling ecrit un fichier : preuve d'execution de code."""
    def __init__(self, marqueur):
        self.marqueur = marqueur

    def __reduce__(self):
        return (open, (self.marqueur, "w"))


class TestSafeLoad(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.marqueur = os.path.join(self.tmp.name, "PWNED")
        self.pt = os.path.join(self.tmp.name, "evil.pt")
        torch.save({"modele_state": {}, "x": _Malveillant(self.marqueur)}, self.pt)

    def test_malicious_checkpoint_is_refused_and_does_not_run(self):
        with self.assertRaises(safe_load.ChargementRefuse):
            safe_load.charger_checkpoint(self.pt)
        self.assertFalse(os.path.exists(self.marqueur), "le code du .pt a ete execute !")

    def test_explicit_opt_in_is_required_to_load_unsafe_files(self):
        anciennes = os.environ.get("WISHAI_UNSAFE_LOAD")
        os.environ["WISHAI_UNSAFE_LOAD"] = "1"      # l'ancienne forme n'ouvre plus rien
        with self.assertRaises(safe_load.ChargementRefuse):
            safe_load.charger_checkpoint(self.pt)
        os.environ["WISHAI_UNSAFE_LOAD"] = self.pt
        try:
            _silencieux(safe_load.charger_checkpoint, self.pt)
        finally:
            if anciennes is None:
                os.environ.pop("WISHAI_UNSAFE_LOAD", None)
            else:
                os.environ["WISHAI_UNSAFE_LOAD"] = anciennes
        self.assertTrue(os.path.exists(self.marqueur))

    def test_regular_checkpoint_loads(self):
        chemin = os.path.join(self.tmp.name, "ok.pt")
        torch.save({"iteration": 3, "modele_state": {"w": torch.ones(2)},
                    "log_data": {"steps": [{"val_loss": 1.5}], "status": "en cours"}}, chemin)
        ckpt = safe_load.charger_checkpoint(chemin)
        self.assertEqual(ckpt["iteration"], 3)

    def test_missing_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            safe_load.charger_checkpoint(os.path.join(self.tmp.name, "absent.pt"))

    def test_no_unsafe_fallback_left_in_the_code(self):
        """Seul safe_load.py peut mentionner weights_only=False."""
        for dossier in ("src", "scripts"):
            for racine, dirs, noms in os.walk(os.path.join(ROOT, dossier)):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                for nom in noms:
                    if not nom.endswith(".py") or nom == "safe_load.py":
                        continue
                    with open(os.path.join(racine, nom), encoding="utf-8") as f:
                        self.assertNotIn("weights_only=False", f.read(), nom)


# ─────────────────────────────────────────────────────────────────────
#  Serveurs HTTP (vrais sockets sur localhost)
# ─────────────────────────────────────────────────────────────────────
def _requete(port, methode, chemin, corps=None, en_tetes=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    conn.putrequest(methode, chemin, skip_host=True)
    conn.putheader("Host", host or f"localhost:{port}")
    data = None
    if corps is not None:
        data = json.dumps(corps).encode("utf-8")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(len(data)))
    for k, v in (en_tetes or {}).items():
        conn.putheader(k, v)
    conn.endheaders(data)
    rep = conn.getresponse()
    lu = rep.read()
    entetes = {k.lower(): v for k, v in rep.getheaders()}
    conn.close()
    return rep.status, entetes, lu


class _ServeurTemp:
    """Demarre un serveur du projet sur un port libre, dans un dossier temporaire."""
    def __init__(self, classe_serveur, handler, arbre):
        self.tmp = tempfile.TemporaryDirectory()
        for chemin, contenu in arbre.items():
            complet = os.path.join(self.tmp.name, chemin)
            os.makedirs(os.path.dirname(complet), exist_ok=True)
            with open(complet, "w", encoding="utf-8") as f:
                f.write(contenu)
        self.ancien_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.srv = classe_serveur(("localhost", 0), handler)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def arreter(self):
        self.srv.shutdown()
        self.srv.server_close()
        os.chdir(self.ancien_cwd)
        self.tmp.cleanup()


SECRET = "hf_SECRET_TOKEN_123"


class TestDashboardServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import dashboard
        cls.dashboard = dashboard
        cls.s = _ServeurTemp(dashboard.ThreadingHTTPServer, dashboard.WishAIHandler, {
            "ui/index.html": "<html>dash</html>",
            "ui/library/library.html": "<html>lib</html>",
            "system/hf_token.txt": SECRET,
            "system/control.json": '{"commande": "run"}',
            "src/model.py": "SECRET_CODE = 1",
            "src/datasets.json": "[]",
        })

    @classmethod
    def tearDownClass(cls):
        cls.s.arreter()

    def get(self, chemin, **kw):
        return _requete(self.s.port, "GET", chemin, **kw)

    def test_pages_are_served(self):
        for chemin in ("/ui/index.html", "/ui/library/library.html", "/src/datasets.json"):
            statut, _, corps = self.get(chemin)
            self.assertEqual(statut, 200, chemin)

    def test_page_gardee_en_cache_n_est_pas_reutilisee(self):
        """Autre version installée sur le même port, fichiers plus anciens : jamais de 304 sur la date."""
        statut, _, corps = self.get("/ui/index.html", en_tetes={"If-Modified-Since": "Fri, 01 Jan 2100 00:00:00 GMT"})
        self.assertEqual((statut, corps), (200, b"<html>dash</html>"))

    def test_token_and_code_are_not_served(self):
        for chemin in ("/system/hf_token.txt", "/system/control.json", "/src/model.py",
                       "/ui/../system/hf_token.txt", "/%2e%2e/system/hf_token.txt"):
            statut, _, corps = self.get(chemin)
            self.assertEqual(statut, 404, chemin)
            self.assertNotIn(SECRET.encode(), corps)

    def test_ancienne_adresse_redirigee(self):
        """L'application déjà compilée ouvre /index.html."""
        statut, entetes, _ = self.get("/index.html")
        self.assertEqual((statut, entetes["location"]), (302, "/ui/index.html"))

    def test_root_redirects_and_has_no_directory_listing(self):
        for chemin in ("/", "/dashboard.html"):   # ancien nom de la page
            statut, entetes, corps = self.get(chemin)
            self.assertEqual(statut, 302, chemin)
            self.assertEqual(entetes["location"], "/ui/index.html")

    def test_no_cors_wildcard_on_any_response(self):
        for chemin in ("/api/ping", "/api/models", "/api/downloads", "/ui/index.html", "/nope"):
            _, entetes, _ = self.get(chemin)
            self.assertNotIn("access-control-allow-origin", entetes, chemin)

    def test_foreign_host_is_rejected(self):
        statut, _, corps = self.get("/api/models", host="evil.example")
        self.assertEqual(statut, 403)

    def test_cross_origin_post_is_rejected(self):
        statut, _, _ = _requete(self.s.port, "POST", "/api/download",
                                {"dataset_id": "fr_wiki", "mo": 1},
                                en_tetes={"Origin": "http://evil.example"})
        self.assertEqual(statut, 403)

    def test_ping_works_without_origin_check(self):
        statut, _, corps = self.get("/api/ping", en_tetes={"Origin": "null"})
        self.assertEqual(statut, 200)
        self.assertTrue(json.loads(corps)["ok"])

    def test_download_input_validation(self):
        mauvais = [
            {"dataset_id": "--combine"},          # injection d'option de ligne de commande
            {"dataset_id": "a b; rm -rf /"},
            {"dataset_id": "../../etc/passwd"},
            {"dataset_id": ""},
            {"dataset_id": "fr_wiki", "lang": "../x"},
            {"dataset_id": "fr_wiki", "mo": "beaucoup"},
        ]
        for corps in mauvais:
            statut, _, _ = _requete(self.s.port, "POST", "/api/download", corps)
            self.assertEqual(statut, 400, corps)

    def test_download_defaults_to_personal_use(self):
        vus = []

        def faux(cle, usage, licences=None):
            vus.append((cle, usage))
            return False

        with unittest.mock.patch.object(self.dashboard.licenses, "autorisee", faux):
            statut, _, _ = _requete(self.s.port, "POST", "/api/download",
                                    {"dataset_id": "dial_persona", "mo": 1})
        self.assertEqual(statut, 400)
        self.assertEqual(vus, [("dial_persona", "perso")])

    def test_huge_body_is_rejected(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=10)
        conn.putrequest("POST", "/api/download", skip_host=True)
        conn.putheader("Host", f"localhost:{self.s.port}")
        conn.putheader("Content-Length", str(50_000_000))
        conn.endheaders()
        self.assertEqual(conn.getresponse().status, 413)
        conn.close()

    def test_security_headers(self):
        _, entetes, _ = self.get("/ui/index.html")
        self.assertEqual(entetes.get("x-content-type-options"), "nosniff")
        self.assertEqual(entetes.get("x-frame-options"), "DENY")
        csp = entetes["content-security-policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertNotIn("script-src", csp)           # les scripts suivent default-src : jamais de script intégré

    def test_pages_have_no_inline_script(self):
        """La CSP les bloquerait."""
        for dossier, _, noms in os.walk(os.path.join(ROOT, "ui")):
            for nom in (n for n in noms if n.endswith(".html")):
                with open(os.path.join(dossier, nom), encoding="utf-8") as f:
                    page = f.read()
                self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)|\son[a-z]+=[\"']", page), nom)

    def test_post_requires_json(self):
        """Un formulaire HTML d'un autre site ne peut pas lancer un téléchargement."""
        conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=10)
        conn.request("POST", "/api/download", '{"dataset_id": "fr_wiki"}',
                     {"Host": f"localhost:{self.s.port}", "Content-Type": "text/plain"})
        self.assertEqual(conn.getresponse().status, 415)
        conn.close()

    def test_papers_with_code_route_is_gone(self):
        statut, _, _ = self.get("/api/pwc?q=x")
        self.assertEqual(statut, 404)


def _petit_checkpoint_char(chemin, texte="abcdefgh "):
    chars = sorted(set(texte))
    c2i = {c: i for i, c in enumerate(chars)}
    i2c = {i: c for c, i in c2i.items()}
    cfg = ConfigModele(vocab_size=len(chars), n_embd=16, n_head=2, n_layer=1,
                       block_size=16, dropout=0.0)
    torch.manual_seed(0)
    mdl = WishAI_BPE(cfg)
    torch.save({
        "char_vers_int": c2i, "int_vers_char": i2c,
        "hyperparams": {"n_embd": 16, "n_head": 2, "n_layer": 1, "block_size": 16, "dropout": 0.0},
        "taille_vocab": len(chars),
        "modele_state": mdl.state_dict(),
    }, chemin)


class TestChatServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import chat_server
        cls.chat = chat_server
        cls.s = _ServeurTemp(chat_server.ThreadingHTTPServer, chat_server.ChatHandler, {
            "ui/chat/index.html": "<html>chat</html>",
            "ui/index.html": "<html>dash</html>",
            "ui/library/library.html": "<html>lib</html>",
            "system/hf_token.txt": SECRET,
            "src/model.py": "SECRET_CODE = 1",
        })
        # Faux projet : un modele valide et un modele malveillant
        cls.racine_avant = chat_server.ROOT
        chat_server.ROOT = cls.s.tmp.name
        cls._sans_train = unittest.mock.patch.object(chat_server, "entrainement_en_cours", return_value=False)
        cls._sans_train.start()
        os.makedirs(os.path.join(cls.s.tmp.name, "model", "bon"))
        os.makedirs(os.path.join(cls.s.tmp.name, "model", "evil"))
        _petit_checkpoint_char(os.path.join(cls.s.tmp.name, "model", "bon", "modele.pt"))
        cls.marqueur = os.path.join(cls.s.tmp.name, "PWNED")
        torch.save({"modele_state": {}, "x": _Malveillant(cls.marqueur)},
                   os.path.join(cls.s.tmp.name, "model", "evil", "modele.pt"))

    @classmethod
    def tearDownClass(cls):
        cls._sans_train.stop()
        cls.chat.ROOT = cls.racine_avant
        cls.s.arreter()

    def attendre_chargement(self):
        for _ in range(100):
            _, _, corps = _requete(self.s.port, "GET", "/api/status")
            st = json.loads(corps)
            if not st["loading"]:
                return st
            time.sleep(0.1)
        self.fail("chargement trop long")

    def test_static_files_limited_to_the_chat_interface(self):
        self.assertEqual(_requete(self.s.port, "GET", "/ui/chat/index.html")[0], 200)
        for chemin in ("/system/hf_token.txt", "/src/model.py", "/ui/index.html", "/ui/library/library.html", "/dashboard.html"):
            self.assertEqual(_requete(self.s.port, "GET", chemin)[0], 404, chemin)

    def test_chat_links_to_the_dashboard_that_opened_it(self):
        fichier = os.path.join(self.s.tmp.name, "system", "dashboard_url.json")

        def adresse(ouvert_par, dernier_lance):
            with open(fichier, "w", encoding="utf-8") as f:
                json.dump({"port": dernier_lance}, f)
            with unittest.mock.patch.dict(os.environ, {"WISHAI_DASHBOARD": str(ouvert_par)}):
                return json.loads(_requete(self.s.port, "GET", "/api/status")[2])["appli"]

        with socket.create_server(("localhost", 0)) as a, socket.create_server(("localhost", 0)) as b:
            pa, pb = a.getsockname()[1], b.getsockname()[1]
            self.assertEqual(adresse(pa, pb), f"http://localhost:{pa}/")
            self.assertEqual(adresse("", pb), f"http://localhost:{pb}/")
            a.close()
            self.assertEqual(adresse(pa, pb), f"http://localhost:{pb}/")
        self.assertIsNone(adresse(pa, pb))
        os.remove(fichier)

    def test_no_cors_wildcard(self):
        for chemin in ("/api/status", "/api/models", "/ui/chat/index.html"):
            _, entetes, _ = _requete(self.s.port, "GET", chemin)
            self.assertNotIn("access-control-allow-origin", entetes, chemin)

    def test_cross_origin_and_foreign_host_are_rejected(self):
        self.assertEqual(_requete(self.s.port, "POST", "/api/load", {"name": "bon"},
                                  en_tetes={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(_requete(self.s.port, "GET", "/api/status", host="evil.example")[0], 403)

    def test_path_traversal_in_model_name_is_rejected(self):
        for nom in ("../../etc", "..", "a/b", "..\\x"):
            statut, _, _ = _requete(self.s.port, "POST", "/api/load", {"name": nom})
            self.assertEqual(statut, 400, nom)

    def test_invalid_json_and_parameters_return_400(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.s.port, timeout=10)
        conn.request("POST", "/api/load", body=b"{pas du json",
                     headers={"Content-Length": "11"})
        self.assertEqual(conn.getresponse().status, 400)
        conn.close()

    def test_malicious_model_is_refused_without_running_code(self):
        _requete(self.s.port, "POST", "/api/load", {"name": "evil"})
        st = self.attendre_chargement()
        self.assertFalse(st["loaded"] and st["name"] == "evil")
        self.assertIsNotNone(st["error"])
        self.assertFalse(os.path.exists(self.marqueur), "le code du .pt a ete execute !")

    def test_load_then_stream_a_reply_even_with_concurrent_requests(self):
        _requete(self.s.port, "POST", "/api/load", {"name": "bon"})
        st = self.attendre_chargement()
        self.assertTrue(st["loaded"], st)

        reponses = []

        def discuter():
            statut, _, corps = _requete(self.s.port, "POST", "/api/chat",
                                        {"prompt": "abc\n def", "max_tokens": 12,
                                         "temperature": 0.8})
            reponses.append((statut, corps.decode("utf-8")))

        t = threading.Thread(target=discuter)
        t.start()
        # Pendant la generation, le serveur repond toujours (il n'est plus mono-thread)
        for _ in range(3):
            statut, _, _ = _requete(self.s.port, "GET", "/api/status")
            self.assertEqual(statut, 200)
        t.join(30)
        self.assertEqual(len(reponses), 1)
        statut, texte = reponses[0]
        self.assertEqual(statut, 200)
        evenements = [json.loads(l[6:]) for l in texte.split("\n\n") if l.startswith("data: ")]
        self.assertTrue(evenements[-1]["done"])
        self.assertGreaterEqual(sum(1 for e in evenements if not e.get("done")), 10)


# ─────────────────────────────────────────────────────────────────────
#  Niveaux de protection reels
# ─────────────────────────────────────────────────────────────────────
class TestProtectionLevels(unittest.TestCase):
    def setUp(self):
        self.ancien_env = os.environ.pop(protection.ENV_NIVEAU, None)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self._restaurer_env)

    def _restaurer_env(self):
        os.environ.pop(protection.ENV_NIVEAU, None)
        if self.ancien_env is not None:
            os.environ[protection.ENV_NIVEAU] = self.ancien_env

    def fichier(self, contenu):
        chemin = os.path.join(self.tmp.name, "protection.json")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(contenu)
        return chemin

    def test_automatic_level_follows_total_ram(self):
        for ram, attendu in ((4, "max"), (8, "protection"), (16, "standard"),
                             (31.8, "minim"), (64, "minim")):
            self.assertEqual(protection.niveau_auto(ram), attendu, ram)
            seuils, nom = protection.charger_seuils(os.path.join(self.tmp.name, "absent.json"),
                                                    ram_go=ram)
            self.assertEqual(nom, attendu)
            self.assertIs(seuils, protection.NIVEAUX[attendu])

    def test_file_overrides_automatic_level(self):
        chemin = self.fichier('{"niveau": "max"}')
        self.assertEqual(protection.charger_seuils(chemin, ram_go=64)[1], "max")

    def test_environment_overrides_file(self):
        chemin = self.fichier('{"niveau": "max"}')
        os.environ[protection.ENV_NIVEAU] = "MINIM"
        self.assertEqual(protection.charger_seuils(chemin, ram_go=4)[1], "minim")

    def test_invalid_values_fall_back_to_automatic(self):
        os.environ[protection.ENV_NIVEAU] = "n'importe quoi"
        chemin = self.fichier('{"niveau": "turbo"}')
        self.assertEqual(protection.charger_seuils(chemin, ram_go=16)[1], "standard")
        self.assertEqual(protection.charger_seuils(self.fichier("pas du json"), ram_go=16)[1],
                         "standard")

    def test_levels_are_ordered_from_permissive_to_strict(self):
        ordre = ["minim", "standard", "protection", "max"]
        for cle in ("alerte_ram", "pause_ram", "critique_ram"):
            valeurs = [protection.NIVEAUX[n][cle] for n in ordre]
            self.assertEqual(valeurs, sorted(valeurs, reverse=True), cle)
        for n in ordre:
            s = protection.NIVEAUX[n]
            self.assertLess(s["alerte_ram"], s["pause_ram"])
            self.assertLess(s["pause_ram"], s["critique_ram"])
            self.assertLess(s["resume_ram"], s["alerte_ram"])

    def test_nvidia_reader_returns_none_when_unavailable(self):
        # Simule l'absence de « nvidia-smi » (fonctionne aussi sur un PC avec GPU NVIDIA)
        with unittest.mock.patch.object(
            protection.subprocess, "run", side_effect=FileNotFoundError("nvidia-smi")
        ):
            self.assertIsNone(protection.lire_nvidia("temperature.gpu", timeout=1))


class TestRuntimeProtection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ancien = (prot.CONTROL_FILE, prot.get_memoire, prot.lire_temp_gpu,
                       prot.LIMITE_VRAM_GO, prot._derniere_verif)
        prot.CONTROL_FILE = os.path.join(self.tmp.name, "control.json")
        prot.lire_temp_gpu = lambda: 50
        self.addCleanup(self._restaurer)

    def _restaurer(self):
        (prot.CONTROL_FILE, prot.get_memoire, prot.lire_temp_gpu,
         prot.LIMITE_VRAM_GO, prot._derniere_verif) = self.ancien

    def _mem(self, vram=1.0, ram=30.0):
        return lambda: {"vram_go": vram, "vram_total_go": 8.0, "ram_go": 4.0,
                        "ram_total_go": 16.0, "vram_pct": 10.0, "ram_pct": ram, "cpu_pct": 1.0}

    def test_vram_overflow_stops_training_and_writes_critical_stop(self):
        prot.get_memoire = self._mem(vram=7.9)
        prot.LIMITE_VRAM_GO = 6.0
        log = {}
        with contextlib.redirect_stdout(io.StringIO()):
            ok = prot.check_securite(log, os.path.join(self.tmp.name, "log.json"))
        self.assertFalse(ok)
        with open(prot.CONTROL_FILE, encoding="utf-8") as f:
            ctrl = json.load(f)
        self.assertEqual(ctrl["commande"], "arret_critique")
        self.assertIn("VRAM", ctrl["raison"])
        self.assertEqual(log["status"], "arret_critique")

    def test_ram_critical_stops_training(self):
        prot.get_memoire = self._mem(ram=99.0)
        with contextlib.redirect_stdout(io.StringIO()):
            ok = prot.check_securite({}, os.path.join(self.tmp.name, "log.json"))
        self.assertFalse(ok)

    def test_healthy_machine_continues(self):
        prot.get_memoire = self._mem(vram=1.0, ram=30.0)
        prot.LIMITE_VRAM_GO = 6.0
        self.assertTrue(prot.check_securite({}, os.path.join(self.tmp.name, "log.json")))

    def test_periodic_check_is_throttled_but_runs_every_interval(self):
        appels = []
        vrai = prot.check_securite
        prot.check_securite = lambda *a: appels.append(1) or True
        try:
            prot._derniere_verif = 0.0
            for _ in range(50):                       # 50 itérations d'affilée
                prot.verifier_periodiquement({}, "x", intervalle_s=60.0)
            self.assertEqual(len(appels), 1)
            prot._derniere_verif = time.time() - 61   # l'intervalle est écoulé
            prot.verifier_periodiquement({}, "x", intervalle_s=60.0)
            self.assertEqual(len(appels), 2)
        finally:
            prot.check_securite = vrai

    def test_pause_ends_by_itself_when_monitor_is_dead(self):
        """Phase 2 : sans moniteur, la pause ne doit pas bloquer l'entrainement pour toujours."""
        seuils = dict(prot._PROT_SEUILS)
        prot._PROT_SEUILS = dict(seuils, pause_ram=10, alerte_ram=5, critique_ram=99, resume_ram=100)
        prot.get_memoire = self._mem(ram=50.0)
        vrai_sleep = time.sleep
        time.sleep = lambda s: vrai_sleep(0.01)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ok = prot.check_securite({}, os.path.join(self.tmp.name, "log.json"))
            self.assertTrue(ok)
        finally:
            time.sleep = vrai_sleep
            prot._PROT_SEUILS = seuils


class TestResume(unittest.TestCase):
    SEUILS = {"resume_ram": 100, "resume_temp": 200}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ctrl = os.path.join(self.tmp.name, "control.json")

    def ecrire(self, commande, **extra):
        with open(self.ctrl, "w", encoding="utf-8") as f:
            json.dump(dict(commande=commande, **extra), f)

    def test_waits_until_the_monitor_writes_reprendre(self):
        """Le bug d'origine : go.py lisait control.json une seule fois, trop tot."""
        self.ecrire("arret_critique", raison="RAM 95%")

        class MoniteurVivant:
            def poll(self):
                return None

        def le_moniteur_reprend_plus_tard():
            time.sleep(0.5)
            self.ecrire("reprendre")

        threading.Thread(target=le_moniteur_reprend_plus_tard, daemon=True).start()
        debut = time.time()
        ok = resume.attendre_reprise(self.ctrl, self.SEUILS, moniteur=MoniteurVivant(),
                                      intervalle_s=0.05, timeout_s=10, sortie=lambda *_: None)
        self.assertTrue(ok)
        self.assertGreaterEqual(time.time() - debut, 0.4)     # il a bien ATTENDU

    def test_does_not_resume_by_itself_while_the_monitor_is_alive(self):
        self.ecrire("arret_critique")

        class MoniteurVivant:
            def poll(self):
                return None

        ok = resume.attendre_reprise(self.ctrl, self.SEUILS, moniteur=MoniteurVivant(),
                                      intervalle_s=0.05, timeout_s=0.3, sortie=lambda *_: None)
        self.assertFalse(ok)

    def test_falls_back_to_local_check_when_monitor_is_dead(self):
        self.ecrire("arret_critique")

        class MoniteurMort:
            def poll(self):
                return 1

        ok = resume.attendre_reprise(self.ctrl, self.SEUILS, moniteur=MoniteurMort(),
                                      intervalle_s=0.05, timeout_s=5, sortie=lambda *_: None)
        self.assertTrue(ok)

    def test_stops_waiting_if_someone_else_took_over(self):
        self.ecrire("run")
        self.assertFalse(resume.attendre_reprise(self.ctrl, self.SEUILS, timeout_s=1,
                                                  sortie=lambda *_: None))

    def test_exit_code_is_distinct_from_success_and_python_errors(self):
        self.assertNotIn(resume.CODE_ARRET_CRITIQUE, (0, 1, 2))
        self.assertGreater(resume.MAX_REPRISES, 0)


# ─────────────────────────────────────────────────────────────────────
#  Donnees : decoupage, encodage par morceaux, caracteres inconnus
# ─────────────────────────────────────────────────────────────────────
class TestDataSplit(unittest.TestCase):
    def test_split_keeps_every_token_exactly_once(self):
        data = torch.arange(100_000, dtype=torch.int32)
        train, val = data_pipeline.decouper_train_val(data, 64)
        self.assertEqual(len(train) + len(val), len(data))
        self.assertEqual(len(set(train.tolist()) & set(val.tolist())), 0)
        self.assertAlmostEqual(len(val) / len(data), 0.1, delta=0.03)

    def test_validation_never_leaks_into_train_when_data_is_appended(self):
        """Avant : data[:90%] / data[90%:] -> ajouter des donnees en fin de corpus faisait
        passer d'anciens tokens de validation dans l'entrainement."""
        data = torch.arange(100_000, dtype=torch.int32)
        _, val_avant = data_pipeline.decouper_train_val(data, 64)
        plus = torch.cat([data, torch.arange(100_000, 160_000, dtype=torch.int32)])
        train_apres, val_apres = data_pipeline.decouper_train_val(plus, 64)
        self.assertTrue(set(val_avant.tolist()) <= set(val_apres.tolist()))
        self.assertEqual(len(set(val_avant.tolist()) & set(train_apres.tolist())), 0)

    def test_tiny_dataset_falls_back_to_contiguous_split(self):
        train, val = data_pipeline.decouper_train_val(torch.arange(300, dtype=torch.int32), 64)
        self.assertEqual((len(train), len(val)), (270, 30))

    def test_batches_can_be_drawn_from_both_splits(self):
        data = torch.randint(0, 50, (60_000,), dtype=torch.int32)
        train, val = data_pipeline.decouper_train_val(data, 32)
        for d in (train, val):
            x, y = data_pipeline.get_batch(train, val, 32, 4, "cpu", "train" if d is train else "val")
            self.assertEqual(tuple(x.shape), (4, 32))


class TestChunkedEncoding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        texte = ("le chat noir dort sur le canape et le chat gris regarde la fenetre "
                 "the black cat sleeps on the couch\net le chat gris\tregarde ") * 40
        cls.texte = texte
        cls.tok = TokenizerBPE()
        _silencieux(cls.tok.entrainer, texte, vocab_size=80)

    def test_chunks_cover_the_text_and_never_cut_a_word(self):
        morceaux = list(data_pipeline._morceaux(self.texte, taille=50))
        self.assertGreater(len(morceaux), 5)
        self.assertEqual("".join(morceaux), self.texte)
        self.assertEqual([m for m in " ".join(morceaux).split()], self.texte.split())

    def test_chunked_encoding_equals_whole_text_encoding(self):
        entier = _silencieux(self.tok.encoder_dataset, self.texte)
        import numpy as np
        morceaux = []
        for m in data_pipeline._morceaux(self.texte, taille=100):
            morceaux.extend(_silencieux(self.tok.encoder_dataset, m))
        self.assertEqual(morceaux, entier)

    def test_chat_encoding_matches_training_encoding_for_newlines(self):
        """encoder() coupait sur ' ' seulement : « a\\nb » devenait un mot inconnu.
        Les serveurs de chat normalisent maintenant avec split()."""
        phrase = "le chat\nnoir\tdort"
        normalise = self.tok.encoder(" ".join(phrase.split()))
        self.assertEqual(normalise, _silencieux(self.tok.encoder_dataset, phrase))

    def test_unknown_characters_are_reported(self):
        inconnus, total, mesure = data_pipeline.caracteres_inconnus(self.tok, "le chat é é ü ")
        self.assertEqual(dict(inconnus), {"é": 2, "ü": 1})
        self.assertEqual(total, 3)


# ─────────────────────────────────────────────────────────────────────
#  Checkpoints
# ─────────────────────────────────────────────────────────────────────
def _mini_modele():
    torch.manual_seed(1)
    cfg = ConfigModele(vocab_size=20, n_embd=16, n_head=2, n_layer=1, block_size=8, dropout=0.0)
    m = WishAI_BPE(cfg)
    return m, torch.optim.AdamW(m.parameters(), lr=1e-3)


class TestCheckpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ckpt = os.path.join(self.tmp.name, "checkpoint.pt")

    def test_periodic_checkpoint_is_atomic_and_reloadable(self):
        m, opt = _mini_modele()
        ok = checkpoints.sauvegarder_checkpoint_periodique(
            self.ckpt, 42, m, opt, {"steps": [], "status": "en cours"})
        self.assertTrue(ok)
        self.assertFalse(os.path.exists(self.ckpt + ".tmp"))
        m2, opt2 = _mini_modele()
        with contextlib.redirect_stdout(io.StringIO()):
            start, log = checkpoints.gerer_reprise_ou_finetune(
                False, self.ckpt, self.tmp.name, "cpu", m2, opt2, {"status": "x"},
                auto_reprise=True)
        self.assertEqual(start, 43)
        self.assertEqual(log["status"], "en cours")

    def test_resume_asks_no_question_in_auto_mode(self):
        m, opt = _mini_modele()
        checkpoints.sauvegarder_checkpoint_periodique(self.ckpt, 5, m, opt, {"steps": []})
        import builtins
        vrai_input = builtins.input
        builtins.input = lambda *_: self.fail("input() appelé pendant une reprise automatique")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                start, _ = checkpoints.gerer_reprise_ou_finetune(
                    False, self.ckpt, self.tmp.name, "cpu", *_mini_modele(), {}, auto_reprise=True)
        finally:
            builtins.input = vrai_input
        self.assertEqual(start, 6)

    def test_corrupt_checkpoint_does_not_crash_the_resume(self):
        with open(self.ckpt, "wb") as f:
            f.write(b"ceci n'est pas un checkpoint")
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                checkpoints.gerer_reprise_ou_finetune(
                    False, self.ckpt, self.tmp.name, "cpu", *_mini_modele(), {"a": 1}, auto_reprise=True)
        self.assertTrue(os.path.exists(self.ckpt + ".corrompu"))

    def test_best_model_is_restored_only_if_it_is_better(self):
        best = os.path.join(self.tmp.name, "best_model.pt")
        m_best, _ = _mini_modele()
        torch.save({"modele_state": m_best.state_dict(), "val_loss": 1.0, "iteration": 10}, best)

        courant, _ = _mini_modele()
        with torch.no_grad():
            for p in courant.parameters():
                p.add_(1.0)                                  # état « dégradé »
        self.assertIsNone(checkpoints.restaurer_meilleur_modele(courant, best, 0.9, "cpu"))
        val = checkpoints.restaurer_meilleur_modele(courant, best, 2.0, "cpu")
        self.assertEqual(val, 1.0)
        for a, b in zip(courant.parameters(), m_best.parameters()):
            self.assertTrue(torch.equal(a, b))
        self.assertIsNone(checkpoints.restaurer_meilleur_modele(
            courant, os.path.join(self.tmp.name, "absent.pt"), 2.0, "cpu"))

    def test_final_save_records_the_restored_validation_loss(self):
        m, _ = _mini_modele()
        log = {"steps": [{"val_loss": 3.0}], "iteration_courante": 10}
        with contextlib.redirect_stdout(io.StringIO()):
            checkpoints.sauvegarder_modele_final(
                self.tmp.name, self.ckpt, "t", {"preset": "NANO"}, m, "cpu",
                16, 2, 1, 8, 0.0, 20, 1234, log, val_loss_finale=1.25)
        ckpt = checkpoints.charger_modele_dossier(self.tmp.name)
        self.assertEqual(ckpt["entrainement"]["val_loss"], 1.25)

    def test_final_save_drops_the_best_model_copy_unless_it_is_better(self):
        best = os.path.join(self.tmp.name, "best_model.pt")
        m, _ = _mini_modele()
        for val_finale, reste in ((1.0, False), (0.9, False), (2.0, True)):
            torch.save({"modele_state": m.state_dict(), "val_loss": 1.0}, best)
            with contextlib.redirect_stdout(io.StringIO()):
                checkpoints.sauvegarder_modele_final(
                    self.tmp.name, self.ckpt, "t", {}, m, "cpu", 16, 2, 1, 8, 0.0, 20, 1234, {},
                    val_loss_finale=val_finale)
            self.assertEqual(os.path.exists(best), reste, val_finale)


# ─────────────────────────────────────────────────────────────────────
#  Entrainement : gradient, NaN, durée (mêmes règles que train.py)
# ─────────────────────────────────────────────────────────────────────
class TestTrainingSourceInvariants(unittest.TestCase):
    """train.py s'execute a l'import (script interactif) : on verifie par lecture
    du source que les garde-fous restent en place."""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(SRC, "train.py"), encoding="utf-8") as f:
            cls.src = f.read()

    def test_gradient_clipping_and_nan_guard(self):
        self.assertIn("clip_grad_norm_", self.src)
        self.assertIn("isfinite", self.src)

    def test_speed_measurement_uses_the_real_training_step(self):
        """Avant : le warmup ne faisait qu'un micro-batch par pas -> durée sous-estimée
        d'un facteur grad_accum_steps."""
        debut = self.src.index("def choisir_duree")
        fin = self.src.index("if _QUICK_MODE:", debut)
        self.assertIn("_pas_entrainement()", self.src[debut:fin])
        self.assertNotIn("modele(xb, yb)", self.src[debut:fin])

    def test_protection_is_checked_every_iteration_not_only_at_evaluation(self):
        self.assertIn("verifier_periodiquement", self.src)

    def test_critical_stop_keeps_the_checkpoint_and_exits_with_the_resume_code(self):
        i = self.src.index("if _arret_critique:")
        bloc = self.src[i:self.src.index("SAUVEGARDE FINALE DU MODÈLE")]
        self.assertIn("sauvegarder_checkpoint_periodique", bloc)
        self.assertIn("_etape_faite", bloc)
        self.assertIn("sys.exit(_CODE_ARRET_CRITIQUE)", bloc)
        self.assertNotIn("sauvegarder_modele_final", bloc)

    def test_best_model_is_tracked_in_every_mode(self):
        i = self.src.index("Meilleur modèle")
        j = self.src.index("if _mode_auto:", i)
        self.assertLess(i, j)          # sauvegardé AVANT (donc hors) du bloc « mode auto »

    def test_timed_mode_has_a_hard_deadline(self):
        self.assertIn("_DEADLINE = time.time() + duree_s", self.src)

    def test_periodic_checkpoint_is_saved_after_the_training_step(self):
        train = self.src.index("# ── Etape d'entrainement")
        ckpt = self.src.index("sauvegarder_checkpoint_periodique(CHECKPOINT_FILE, _etape_faite")
        self.assertLess(train, ckpt)

    def test_resume_restores_early_stop_and_remaining_time(self):
        self.assertIn('log_data.get("early_meilleur_val"', self.src)
        self.assertIn('log_data.get("early_sans_progres"', self.src)
        self.assertIn('(_etat_reprise or {}).get("duree_s")', self.src)
        self.assertIn('"duree_s": _DUREE_S', self.src)


# ─────────────────────────────────────────────────────────────────────
#  Dépendances
# ─────────────────────────────────────────────────────────────────────
class TestAuditRegressions(unittest.TestCase):
    def test_downloader_refuses_a_source_without_known_licence(self):
        r = subprocess.run([sys.executable, "-B", os.path.join(SRC, "downloader.py"), "--download", "fr_gutenberg", "--mo", "1"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONUTF8": "1"}, timeout=120)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Source refus", r.stdout)

    def test_custom_hf_source_still_needs_a_known_licence(self):
        import downloader
        inconnue = "essai_custom_sans_licence"
        connue = "essai_custom_licence_connue"
        downloader.SOURCES[inconnue] = {"_custom": True, "type": "hf", "hf_path": "someone/unknown-dataset"}
        downloader.SOURCES[connue] = {"_custom": True, "type": "hf", "hf_path": "fr_wiki"}
        try:
            self.assertFalse(downloader._autorisee(inconnue))
            self.assertTrue(downloader._autorisee(connue))
            self.assertTrue(downloader._autorisee("fr_wiki"))
        finally:
            downloader.SOURCES.pop(inconnue, None)
            downloader.SOURCES.pop(connue, None)

    @staticmethod
    def _source(*chemin):
        with open(os.path.join(ROOT, *chemin), encoding="utf-8") as f:
            return f.read()

    def test_console_export_leaves_the_tokenizer_alone(self):
        source = self._source("scripts", "Config", "models.py")
        self.assertNotIn("shutil.copy", source.split("def exporter_modele", 1)[1])

    def test_fine_tuning_refuses_an_existing_name_in_both_modes(self):
        source = self._source("src", "sft_train.py")
        ligne = next(l for l in source.splitlines() if "nom_sortie == nom_base" in l)
        self.assertNotIn("_ARGS", ligne)
        self.assertTrue(ligne.startswith("    if "))

    def test_any_text_file_counts_as_data(self):
        source = self._source("scripts", "quick.py")
        self.assertIn('"*.txt"', source.split("def donnees_existent", 1)[1][:600])

    def test_inherited_lock_mark_is_ignored_once_the_lock_is_free(self):
        from core import locks
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict(os.environ, {locks._HERITE: "1"}):
            chemin = os.path.join(tmp, "training.lock")
            locks.reserver_entrainement(chemin)
            try:
                self.assertTrue(locks.entrainement_en_cours(chemin))
            finally:
                locks._garde.pop().close()

    def test_only_one_training_at_a_time(self):
        from core import locks
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "training.lock")
            self.assertFalse(locks.entrainement_en_cours(chemin))
            with locks.exclusif(chemin):
                self.assertTrue(locks.entrainement_en_cours(chemin))
            self.assertFalse(locks.entrainement_en_cours(chemin))


class TestDependencies(unittest.TestCase):
    @staticmethod
    def _dicts_require():
        with open(os.path.join(SRC, "require.py"), encoding="utf-8") as f:
            arbre = ast.parse(f.read())
        out = {}
        for n in arbre.body:
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) \
                    and n.targets[0].id in ("PAQUETS_BASE", "PAQUETS_GPU"):
                out[n.targets[0].id] = ast.literal_eval(n.value)
        return out

    def test_require_py_and_requirements_txt_list_the_same_packages(self):
        d = self._dicts_require()
        nom = lambda exigence: re.split(r"[<>=!~ ]", exigence, maxsplit=1)[0].lower()
        attendus = {nom(v) for dico in d.values() for v in dico.values()} | {"torch"}
        with open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") as f:
            reels = {nom(l.strip())
                     for l in f if l.strip() and not l.lstrip().startswith("#")}
        self.assertEqual(attendus, reels)

    def test_only_torch_is_installed_not_torchvision_or_torchaudio(self):
        with open(os.path.join(SRC, "require.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn('TORCH_PKGS = "torch>=2.10"', src)
        self.assertNotIn("torchvision torchaudio", src.replace("uninstall torch torchvision torchaudio -y", ""))


if __name__ == "__main__":
    unittest.main()
