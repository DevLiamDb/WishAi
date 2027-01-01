# chat_server.py -- serveur de chat WishAI
# Lance via : python chat.py  (depuis la racine)

import os, sys, json, socket, threading, time, glob, webbrowser
from http.server import SimpleHTTPRequestHandler
from urllib.parse import urlparse
import mimetypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC  = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC)

from protection import lire_nvidia_sante
import model_manager
import language
from core.local_server import ServeurLocal
from core.locks import entrainement_en_cours
from core.web_security import (
    requete_locale_ok, chemin_statique_ok, chemin_normalise, nom_modele_valide, chemin_dans, entetes_securite, est_json,
)

# PyTorch est chargé à la demande (ou en arrière-plan dès que le serveur HTTP répond)
# → l'interface du chat s'ouvre 2 à 4 s plus vite.
torch = None
_hw = None
device = "cpu"
_torch_lock = threading.Lock()
_derniere_activite = time.monotonic()
_INACTIF_DEFAUT_S = 600   # 10 min sans activité → fermeture propre (libère RAM/VRAM)


def _assurer_torch():
    """Importe PyTorch une seule fois et détecte le matériel (thread-safe)."""
    global torch, _hw, device
    if torch is not None:
        return torch
    with _torch_lock:
        if torch is not None:
            return torch
        if sys.platform.startswith("linux"):
            os.environ.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
        elif sys.platform == "win32":
            os.environ.setdefault("PYTORCH_ALLOC_CONF", "max_split_size_mb:128")
        import torch as _t
        from core import hardware as _hardware
        _dev = _hardware.detecter_device()
        _hardware.activer_optimisations(_dev)
        _hw = _hardware
        device = _dev
        torch = _t
        return torch

_MAX_BODY   = 1_000_000     # 1 Mo
_MAX_PROMPT = 20_000        # caracteres

# Une seule generation a la fois sur le modele partage ; les autres requetes
# (status, models, load) restent servies par leur propre thread.
_gen_lock = threading.Lock()


class ThreadingHTTPServer(ServeurLocal):
    request_queue_size = 128   # 5 par défaut : une page qui demande 12 fichiers était à moitié refusée
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError)):
            return   # navigateur ferme pendant un streaming : normal
        super().handle_error(request, client_address)

# ── Etat global ────────────────────────────────────────────────────
_st = {
    "model":        None,
    "encoder":      None,
    "decoder":      None,
    "decode_token": None,   # décode 1 token sans strip (pour le streaming)
    "sft_tokens":   None,   # dict {prompt, response, end, pad} si modèle SFT
    "hp":           None,
    "name":         None,
    "type":         None,
    "loading":      False,
    "error":        None,
}

_temp = {"valeur": 0, "lue": 0.0}

def _temp_gpu():
    """Temperature du GPU en degres (0 si inconnue), relue au plus toutes les 5 s :
    la page demande le statut toutes les 2 s et nvidia-smi est un processus a lancer."""
    if device == "cuda" and time.time() - _temp["lue"] > 5:
        _temp["lue"] = time.time()
        if _hw is not None and _hw.est_rocm():
            _temp["valeur"] = int(_hw.lire_rocm_temp() or 0)
        else:
            _, t_gpu = lire_nvidia_sante(ttl=5.0)
            _temp["valeur"] = int(t_gpu or 0)
    return _temp["valeur"]


_un_chargement = threading.Lock()
_voulu = []                              # la dernière IA demandée, pas encore chargée


def _demander_modele(nom):
    """Un seul chargement à la fois ; si plusieurs IA sont demandées, la dernière gagne."""
    _voulu[:] = [nom]
    _st["loading"] = True
    threading.Thread(target=_charger_voulu, daemon=True).start()


def _charger_voulu():
    with _un_chargement:
        if _voulu:
            _charger_modele(_voulu.pop())


def _charger_modele(nom):
    _st["loading"] = True
    _st["error"]   = None
    try:
        _assurer_torch()
        from model import WishAI_BPE, ConfigModele
        from core.checkpoints import charger_modele_dossier

        if not nom_modele_valide(nom):
            raise ValueError(f"nom de modele invalide : {nom!r}")
        dossier = chemin_dans(os.path.join(ROOT, "model"), nom)
        if dossier is None or not os.path.isdir(dossier):
            raise FileNotFoundError(f"Modele introuvable : '{nom}'")

        # Chargement sur CPU (safetensors ou ancien .pt) puis assign=True : évite les pics 2×–3× VRAM
        ckpt = charger_modele_dossier(dossier, map_location="cpu")

        sft_tokens = None
        if "char_vers_int" in ckpt:
            # Modele char-level
            c2i = ckpt["char_vers_int"]
            i2c = ckpt["int_vers_char"]
            enc          = lambda t: [c2i.get(c, 0) for c in t]
            dec          = lambda ids: ''.join([i2c.get(i, '?') for i in ids])
            decode_token = lambda id_tok: i2c.get(id_tok, '?')
            _type = "CHAR"
        else:
            # Modele BPE
            from tokenizer import TokenizerBPE
            tok_path = os.path.join(ROOT, "model", nom, "tokenizer.json")
            if not os.path.exists(tok_path):
                raise FileNotFoundError(f"tokenizer.json introuvable pour '{nom}'")
            tok = TokenizerBPE()
            tok.charger(tok_path)
            # Meme pre-tokenisation qu'a l'entrainement (split() : espaces ET retours
            # a la ligne). Sinon "a\nb" serait encode comme un seul mot inconnu.
            enc = lambda t, _e=tok.encoder: _e(" ".join(t.split()))
            dec = tok.decoder
            # Détection automatique d'un modèle SFT (tokens spéciaux présents dans le vocab)
            t2i = tok.token_vers_id
            genre = None
            try:
                with open(os.path.join(ROOT, "model", nom, "log_active.json"), encoding="utf-8") as f:
                    genre = json.load(f).get("genre")
            except (OSError, ValueError):
                genre = None
            if genre != "texte" and all(k in t2i for k in ("<|prompt|>", "<|response|>", "<|end|>")):
                sft_tokens = {
                    "prompt":   t2i["<|prompt|>"],
                    "response": t2i["<|response|>"],
                    "end":      t2i["<|end|>"],
                    "pad":      t2i.get("<|pad|>"),
                    "specials": {t2i[k] for k in ("<|prompt|>", "<|response|>", "<|end|>", "<|pad|>") if k in t2i},
                }
            # Décodeur de streaming : </w> → espace, SANS strip()
            _i2t = tok.id_vers_token
            _sp_ids = sft_tokens["specials"] if sft_tokens else set()
            def decode_token(id_tok, _m=_i2t, _sp=_sp_ids):
                if id_tok in _sp:
                    return ''
                t = _m.get(id_tok, '')
                if t.endswith('</w>'):
                    return t[:-4] + ' '
                return t
            _type = "BPE"

        # Compatibilite ancien format (hyperparams/taille_vocab)
        # et nouveau format (architecture avec vocab_size dedans)
        if "hyperparams" in ckpt:
            hp = ckpt["hyperparams"]
            tv = ckpt["taille_vocab"]
        else:
            arch = ckpt["architecture"]
            hp = {
                "n_embd"    : arch["n_embd"],
                "n_head"    : arch["n_head"],
                "n_layer"   : arch["n_layer"],
                "block_size": arch["block_size"],
                "dropout"   : arch.get("dropout", 0.0),
            }
            tv = arch["vocab_size"]

        cfg  = ConfigModele(
            vocab_size = tv,
            n_embd     = hp["n_embd"],
            n_head     = hp["n_head"],
            n_layer    = hp["n_layer"],
            block_size = hp["block_size"],
            dropout    = hp.get("dropout", 0.0),
        )
        mdl = WishAI_BPE(cfg)
        try:
            mdl.load_state_dict(ckpt["modele_state"], assign=True)
        except TypeError:
            mdl.load_state_dict(ckpt["modele_state"])
        del ckpt
        mdl.eval()

        # Libère l'ancien modèle avant de transférer le nouveau sur le GPU (en bf16/fp16 : -50 % VRAM)
        dtype_inf = _hw.dtype_inference(device)
        with _gen_lock:
            _st.update({
                "model": None, "encoder": None, "decoder": None,
                "decode_token": None, "sft_tokens": None,
                "hp": None, "name": None, "type": None,
            })
            _hw.vider_cache(device)
            try:
                mdl = mdl.to(device=device, dtype=dtype_inf)
            except Exception:
                del mdl
                _hw.vider_cache(device)
                raise
            _st.update({
                "model":        mdl,
                "encoder":      enc,
                "decoder":      dec,
                "decode_token": decode_token,
                "sft_tokens":   sft_tokens,
                "hp":           hp,
                "name":         nom,
                "type":         _type,
                "loading":      False,
                "error":        None,
            })
        sft_tag = " [SFT]" if sft_tokens else ""
        print(f"  Modele charge : {nom}  ({_type}{sft_tag})  {sum(p.numel() for p in mdl.parameters()):,} params")

    except Exception as e:
        _st["loading"] = False
        _st["error"]   = str(e)
        print(f"  Erreur chargement : {e}")

def _lister_modeles():
    out = []
    racine = os.path.join(ROOT, "model")
    for nom in sorted(os.listdir(racine)) if os.path.isdir(racine) else []:
        path = model_manager.fichier_modele(os.path.join(racine, nom))
        if not path:
            continue
        size = round(os.path.getsize(path) / 1e6, 1)
        out.append({"name": nom, "size_mb": size})
    return out

# ── Handler HTTP ───────────────────────────────────────────────────
# Windows peut ne pas connaître .svg ; avec nosniff, un type absent bloque les icônes.
mimetypes.add_type("image/svg+xml", ".svg")

def _repond(port):
    try:
        socket.create_connection(("localhost", port), timeout=0.3).close()
        return True
    except (OSError, OverflowError):
        return False


def _adresse_appli():
    """Adresse du tableau de bord qui a ouvert ce chat, sinon du dernier lancé. None si aucun ne répond."""
    ports = [os.environ.get("WISHAI_DASHBOARD")]
    try:
        with open(os.path.join(ROOT, "system", "dashboard_url.json"), encoding="utf-8") as f:
            ports.append(json.load(f)["port"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for port in ports:
        try:
            port = int(port)
        except (ValueError, TypeError):
            continue
        if _repond(port):
            return f"http://localhost:{port}/"
    return None


def _statique_chat_ok(chemin):
    """Le chat ne sert que son interface (/ui/chat/ et /ui/common/), rien d'autre."""
    return chemin_statique_ok(chemin) and chemin_normalise(chemin).startswith(("/ui/chat/", "/ui/common/"))


class ChatHandler(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def end_headers(self):
        entetes_securite(self)
        super().end_headers()

    def _garde(self):
        """Refuse Host/Origin non locaux (CSRF, DNS rebinding). True si OK."""
        global _derniere_activite
        _derniere_activite = time.monotonic()
        if requete_locale_ok(self.headers):
            return True
        self._json({"error": "Requete refusee (origine non locale)"}, 403)
        return False

    def do_HEAD(self):
        if not self._garde():
            return
        if not _statique_chat_ok(self.path):
            self._json({"error": "introuvable"}, 404)
            return
        super().do_HEAD()

    def do_GET(self):
        if not self._garde():
            return
        p = urlparse(self.path).path.rstrip("/")
        if p == "/api/models":
            self._json(_lister_modeles())
        elif p == "/api/status":
            mdl = _st["model"]
            self._json({
                "loaded":  mdl is not None,
                "loading": _st["loading"],
                "name":    _st["name"],
                "type":    _st["type"],
                "sft":     _st["sft_tokens"] is not None,
                "error":   _st["error"],
                "params":  sum(x.numel() for x in mdl.parameters()) if mdl else 0,
                "device":  device,
                "temp":    _temp_gpu(),
                "couleurs": [{c: m[c] for c in ("nom", "teinte", "date")} for m in model_manager.lister()],
                "appli":   _adresse_appli(),
            })
        elif p in ("", "/"):
            self.send_response(302)
            self.send_header("Location", "/ui/chat/index.html")
            self.end_headers()
        elif p == "/language.js":
            language.envoyer_script(self)
        elif _statique_chat_ok(self.path):
            super().do_GET()
        else:
            self._json({"error": "introuvable"}, 404)

    def do_POST(self):
        if not self._garde():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = -1
        if length < 0 or length > _MAX_BODY:
            self._json({"error": "corps de requete invalide ou trop gros"}, 413); return
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("objet JSON attendu")
        except Exception:
            self._json({"error": "JSON invalide"}, 400); return
        if not est_json(self.headers):
            self._json({"error": "JSON attendu"}, 415); return
        p = urlparse(self.path).path.rstrip("/")

        if p == "/api/app/lang":
            try:
                self._json(language.choisir(payload))
            except ValueError as e:
                self._json({"error": str(e)}, 400)
            return

        if entrainement_en_cours():
            self._json({"error": language.traduire("Un entraînement est en cours. Attends la fin ou arrête-le.")}, 409); return

        if p == "/api/load":
            nom = str(payload.get("name", "")).strip()
            if not nom:
                self._json({"error": "name manquant"}, 400); return
            if not nom_modele_valide(nom):
                self._json({"error": "nom de modele invalide"}, 400); return
            _demander_modele(nom)
            self._json({"status": "loading", "name": nom})

        elif p == "/api/chat":
            if not _st["model"]:
                self._json({"error": "Aucun modele charge"}, 400); return
            try:
                prompt  = str(payload.get("prompt", ""))[:_MAX_PROMPT]
                temp    = max(0.1, min(2.0, float(payload.get("temperature", 0.8))))
                max_tok = max(10,  min(500,  int(payload.get("max_tokens", 200))))
                messages = payload.get("messages")
            except (TypeError, ValueError):
                self._json({"error": "parametres invalides"}, 400); return
            self._stream(prompt, temp, max_tok, messages)
        else:
            self._json({"error": "route inconnue"}, 404)

    def _stream(self, prompt, temperature, max_tokens, messages=None):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        def emit(data):
            """Envoie un evenement SSE. Retourne False si le navigateur est parti."""
            try:
                self.wfile.write(("data: " + json.dumps(data, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()
                return True
            except Exception:
                return False

        with _gen_lock:
            try:
                _t = _assurer_torch()
                from model import REGLAGES_CHAT
                mdl          = _st["model"]
                enc          = _st["encoder"]
                decode_token = _st["decode_token"]
                sft          = _st["sft_tokens"]
                if mdl is None:
                    emit({"error": "Aucun modele charge", "done": True})
                    return

                ids = _ids_conversation(prompt, messages, enc, sft, (_st.get("hp") or {}).get("block_size") or 256)
                if not ids:
                    ids = [0]
                idx = _t.tensor([ids], dtype=_t.long, device=device)
                end_id = sft["end"] if sft is not None else None

                with _t.inference_mode():
                    for next_t in mdl.flux(idx, max_tokens, temperature, fin=end_id, **REGLAGES_CHAT):
                        tok_text = decode_token(next_t[0].item())
                        if tok_text and not emit({"token": tok_text, "done": False}):
                            return   # client deconnecte : on arrete de calculer

                emit({"token": "", "done": True})

            except Exception as e:
                emit({"error": str(e), "done": True})

    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

_PORT_HABITUEL = 8764      # l'historique du chat est rangé par adresse : elle doit rester la même


def _port_libre():
    for port in (_PORT_HABITUEL, 0):
        with socket.socket() as s:
            try:
                s.bind(("localhost", port))
            except OSError:
                continue
            return s.getsockname()[1]

def _ids_conversation(prompt, messages, enc, sft, block):
    """Construit les ids du contexte : historique + dernier message, tronqué à block_size."""
    tours = []
    if isinstance(messages, list):
        for m in messages:
            if not isinstance(m, dict):
                continue
            texte = str(m.get("text") or "")
            piece = m.get("att") if isinstance(m.get("att"), dict) else {}
            extra = str(piece.get("texte") or "").strip()
            if extra:
                texte = (texte + "\n" + extra).strip()
            role = "ai" if m.get("role") in ("ai", "assistant") else "user"
            if texte.strip():
                tours.append((role, texte[:_MAX_PROMPT]))
    if not tours and prompt.strip():
        tours = [("user", prompt)]
    ids = []
    if sft is not None:
        for role, texte in tours:
            morceau = enc(texte) if texte.strip() else []
            if role == "user":
                ids += [sft["prompt"]] + morceau + [sft["response"]]
            else:
                ids += morceau + ([sft["end"]] if sft.get("end") is not None else [])
    else:
        texte = "\n".join(t for _, t in tours)
        ids = enc(texte) if texte.strip() else []
    return ids[-max(1, int(block)):]


def main():
    os.chdir(ROOT)
    language.activer()
    if entrainement_en_cours():
        raise SystemExit("Un entraînement est en cours. Attends la fin ou arrête-le.")
    port = _port_libre()
    srv  = ThreadingHTTPServer(("localhost", port), ChatHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url = "http://localhost:" + str(port) + "/ui/chat/index.html"
    print("\n  WishAI Chat -> " + url)
    print("  Ctrl+C pour quitter\n")

    url_file = os.path.join(ROOT, "system", "chat_url.json")
    tmp_url = url_file + ".tmp"
    with open(tmp_url, "w", encoding="utf-8") as f:
        json.dump({"port": port, "url": url}, f)
    os.replace(tmp_url, url_file)

    # Préchauffe PyTorch en arrière-plan pendant que le navigateur charge la page
    threading.Thread(target=_assurer_torch, daemon=True).start()

    if not os.environ.get("WISHAI_APP"):
        webbrowser.open(url)

    try:
        delai_inactif = int(os.environ.get("WISHAI_CHAT_INACTIF_S", _INACTIF_DEFAUT_S))
    except ValueError:
        delai_inactif = _INACTIF_DEFAUT_S
    global _derniere_activite
    _derniere_activite = time.monotonic()

    try:
        while True:
            time.sleep(1)
            if delai_inactif > 0 and (time.monotonic() - _derniere_activite) >= delai_inactif:
                if not _st["loading"] and not _gen_lock.locked():
                    print("  Chat inactif — fermeture automatique pour libérer la mémoire.")
                    break
    except KeyboardInterrupt:
        pass

    srv.shutdown()

if __name__ == "__main__":
    main()
