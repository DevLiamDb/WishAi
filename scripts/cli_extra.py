"""Fonctions CLI avancées et ergonomie terminal pour WishAI (Linux / macOS / Windows).

Regroupe :
  • doctor      : diagnostic complet (OS, GPU, PyTorch, Triton, g++, torch.compile, disque)
  • info        : fiche détaillée d'un modèle (architecture v1/v2, params, format, exports)
  • export      : export GGUF / ONNX + génération Modelfile Ollama
  • chat        : streaming token par token + mode interactif REPL (type ollama run)
  • serve       : serveur web dashboard / chat en mode headless (sans navigateur)
  • pause/logs  : contrôle et suivi d'entraînement en direct dans le terminal
  • completion  : scripts d'autocomplétion bash et zsh
  • ANSI        : couleurs discrètes désactivées automatiquement si NO_COLOR ou pipe
"""

import contextlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import time

# ── Couleurs ANSI discrètes (jamais en pipe ni si NO_COLOR) ──────

def couleur_active(flux=None):
    flux = flux or sys.stdout
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    try:
        return bool(flux.isatty())
    except Exception:
        return False


def style(texte, code, actif=None):
    if actif is None:
        actif = couleur_active()
    return f"\033[{code}m{texte}\033[0m" if actif else str(texte)


def gras(t, actif=None):  return style(t, "1", actif)
def dim(t, actif=None):   return style(t, "2", actif)
def cyan(t, actif=None):  return style(t, "36", actif)
def vert(t, actif=None):  return style(t, "32", actif)
def jaune(t, actif=None): return style(t, "33", actif)
def rouge(t, actif=None): return style(t, "31", actif)


# ── Helpers internes ─────────────────────────────────────────────

def _lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _est_wsl():
    if not sys.platform.startswith("linux"):
        return False
    try:
        with open("/proc/version", encoding="utf-8", errors="ignore") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


# ── wishai doctor ────────────────────────────────────────────────

def collecter_doctor(root, version):
    """Diagnostic matériel et logiciel complet (sans effet de bord)."""
    from core import locks
    from core.capteurs import lire_temp_cpu

    try:
        import torch
        torch_ver = torch.__version__
        cuda_ver = getattr(torch.version, "cuda", None)
        hip_ver = getattr(torch.version, "hip", None)
        torch_ok = True
    except Exception as e:
        torch_ver, cuda_ver, hip_ver = f"absent ({e})", None, None
        torch_ok = False

    if torch_ok:
        from core import hardware as hw
        info_hw = hw.infos_materiel()
        device = info_hw["device"]
        amp_on, _, _, _, amp_label = hw.configurer_amp(device)
        compile_ok = hw.peut_compiler(device)
    else:
        info_hw = {"device": "cpu", "backend": "cpu", "nom": "PyTorch absent", "vram_go": 0.0}
        device = "cpu"
        amp_on, amp_label, compile_ok = False, "float32", False

    try:
        import triton
        triton_ver = getattr(triton, "__version__", "ok")
    except Exception:
        triton_ver = None

    compilateur = next((shutil.which(c) for c in ("g++", "gcc", "clang++", "clang") if shutil.which(c)), None)

    try:
        disque = shutil.disk_usage(root)
        disque_libre_go = round(disque.free / 1e9, 1)
        disque_total_go = round(disque.total / 1e9, 1)
    except OSError:
        disque_libre_go, disque_total_go = None, None

    venv_py = os.path.join(root, ".venv", "Scripts" if os.name == "nt" else "bin",
                           "python.exe" if os.name == "nt" else "python")
    gui_bin = os.path.join(root, "wishai.exe" if os.name == "nt" else "wishai-app")

    os_label = f"{platform.system()} {platform.release()} ({platform.machine()})"
    if _est_wsl():
        os_label += " [WSL2]"

    conseils = []
    if not torch_ok:
        conseils.append("PyTorch n'est pas installé dans cet environnement : relance ./installer/install.sh.")
    elif sys.platform.startswith("linux") and device in ("cuda", "xpu") and not compilateur:
        conseils.append("Installe g++ (ex. sudo apt install build-essential) pour activer torch.compile (+30 % vitesse).")
    if disque_libre_go is not None and disque_libre_go < 2.0:
        conseils.append(f"Espace disque faible ({disque_libre_go} Go libres) : libère de la place avant d'entraîner.")
    if torch_ok and device == "cpu":
        conseils.append("Aucun GPU détecté : utilise --size NANO pour des essais rapides sur CPU.")

    return {
        "wishai_version": version,
        "os": os_label,
        "wsl": _est_wsl(),
        "python": platform.python_version(),
        "python_exe": sys.executable,
        "venv_present": os.path.isfile(venv_py),
        "gui_present": os.path.isfile(gui_bin),
        "torch": torch_ver,
        "cuda": cuda_ver,
        "rocm": hip_ver,
        "triton": triton_ver,
        "compilateur_cpp": compilateur,
        "torch_compile": compile_ok,
        "device": device,
        "backend": info_hw["backend"],
        "gpu": info_hw["nom"],
        "vram_go": round(info_hw["vram_go"], 1),
        "amp": amp_label if amp_on else "float32",
        "disque_libre_go": disque_libre_go,
        "disque_total_go": disque_total_go,
        "entrainement_actif": locks.entrainement_en_cours(),
        "temp_cpu": lire_temp_cpu() or None,
        "conseils": conseils,
    }


def afficher_doctor(d, tr=lambda s: s, en=False):
    c = couleur_active()
    ok_b = vert("OK", c)
    non_b = dim("non" if not en else "no", c)
    unite = "GB" if en else "Go"
    manque_gpp = sys.platform.startswith("linux") and d["device"] in ("cuda", "xpu") and not d["compilateur_cpp"]
    compile_txt = ok_b if d["torch_compile"] else (f"{non_b} (g++ absent)" if manque_gpp else non_b)
    print(gras(f"WishAI {d['wishai_version']} — Doctor", c))
    print(dim("-" * 48, c))
    lignes = [
        ("OS", d["os"]),
        ("Python", f"{d['python']} ({d['python_exe']})"),
        ("PyTorch", f"{d['torch']}" + (f" | Triton {d['triton']}" if d["triton"] else "")),
        ("GPU", f"{d['gpu']} [{d['backend'].upper()}]" + (f" — {d['vram_go']} {unite}" if d["vram_go"] else "")),
        ("AMP", d["amp"]),
        ("torch.compile", compile_txt),
        ("Disque" if not en else "Disk",
         f"{d['disque_libre_go']} / {d['disque_total_go']} {unite} " + ("free" if en else "libres")),
        ("CLI / GUI", f"CLI {ok_b} | GUI ({'wishai.exe' if os.name == 'nt' else 'wishai-app'}) " + (ok_b if d["gui_present"] else non_b)),
    ]
    if d.get("temp_cpu"):
        lignes.insert(4, ("CPU temp" if en else "Temp. CPU", f"{d['temp_cpu']} °C"))
    for cle, val in lignes:
        print(f"  {cyan(f'{cle:<14}', c)} {val}")
    if d.get("conseils"):
        print()
        for tip in d["conseils"]:
            print(f"  {jaune('!', c)} {tr(tip)}")


# ── wishai info <modele> ─────────────────────────────────────────

def collecter_info_modele(root, nom):
    """Retourne la fiche complète d'un modèle enregistré."""
    import model_manager as gm

    dossier = os.path.join(gm.MODELES, nom)
    if not os.path.isdir(dossier):
        raise ValueError(f"Modèle introuvable : {nom}. Voir : wishai list")

    st_path = os.path.join(dossier, "modele.safetensors")
    pt_path = os.path.join(dossier, "modele.pt")
    if os.path.isfile(st_path):
        format_fichier = "safetensors (bfloat16)"
        taille_mo = round(os.path.getsize(st_path) / 1e6, 2)
    elif os.path.isfile(pt_path):
        format_fichier = "pt (PyTorch)"
        taille_mo = round(os.path.getsize(pt_path) / 1e6, 2)
    else:
        format_fichier = "inachevé"
        taille_mo = 0.0

    log = _lire_json(os.path.join(dossier, "log_active.json"))
    hp = log.get("hyperparams") or {}
    # Compléter depuis le header safetensors si log_active.json est absent ou ancien
    if not hp and os.path.isfile(st_path):
        try:
            from safetensors import safe_open
            from core.checkpoints import _meta_vers_dict
            with safe_open(st_path, framework="pt", device="cpu") as f:
                meta = f.metadata() or {}
            arch_meta, _ = _meta_vers_dict(meta)
            if arch_meta:
                hp = arch_meta
        except Exception:
            pass

    steps = log.get("steps") or []
    val_loss = steps[-1].get("val_loss") if steps else None
    export_dir = os.path.join(dossier, "export")
    exports = sorted(os.listdir(export_dir)) if os.path.isdir(export_dir) else []

    arch_v = int(hp.get("arch_version") or 1)
    n_head = hp.get("n_head")
    n_kv = hp.get("n_kv_head") or n_head

    return {
        "nom": nom,
        "genre": log.get("genre") or "texte",
        "statut": log.get("status") or ("terminé" if taille_mo > 0 else "inconnu"),
        "format": format_fichier,
        "mo": taille_mo,
        "architecture_version": f"v{arch_v}",
        "params": hp.get("nb_params"),
        "n_layer": hp.get("n_layer"),
        "n_head": n_head,
        "n_kv_head": n_kv,
        "n_embd": hp.get("n_embd"),
        "contexte": hp.get("block_size"),
        "vocab": hp.get("taille_vocab") or hp.get("vocab_size"),
        "weight_tying": bool(hp.get("weight_tying", arch_v >= 2)),
        "qk_norm": bool(hp.get("qk_norm", arch_v >= 2)),
        "etape": log.get("iteration_courante") or (steps[-1].get("step") if steps else 0),
        "etapes_max": hp.get("max_iters"),
        "val_loss": round(val_loss, 4) if isinstance(val_loss, (int, float)) else None,
        "exports": exports,
        "dossier": dossier,
    }


def afficher_info_modele(d, en=False):
    c = couleur_active()
    unite = "MB" if en else "Mo"
    params = f"{d['params'] / 1e6:.2f} M ({d['params']:,})" if d.get("params") else "?"
    arch = f"{d['architecture_version']}"
    if d.get("n_layer") and d.get("n_head") and d.get("n_embd"):
        arch += f" — {d['n_layer']}L × {d['n_head']}H"
        if d.get("n_kv_head") and d["n_kv_head"] != d["n_head"]:
            arch += f" (GQA {d['n_kv_head']} KV)"
        arch += f" × {d['n_embd']}d"
    if d.get("weight_tying"):
        arch += " · Weight Tying"
    if d.get("qk_norm"):
        arch += " · QK-Norm"

    print(gras(d["nom"], c) + "  " + dim(f"[{d['genre']} · {d['statut']}]", c))
    print(dim("-" * 48, c))
    lignes = [
        ("Format", f"{d['format']} — {d['mo']} {unite}"),
        ("Architecture", arch),
        ("Paramètres" if not en else "Parameters", params),
        ("Contexte" if not en else "Context", f"{d['contexte'] or '?'} tokens · vocab {d['vocab'] or '?'}"),
        ("Progression" if not en else "Progress",
         f"{d['etape']} / {d['etapes_max'] or '?'}" + (f" · val_loss {d['val_loss']}" if d.get("val_loss") is not None else "")),
        ("Exports", ", ".join(d["exports"]) if d["exports"] else dim("aucun" if not en else "none", c)),
        ("Dossier" if not en else "Folder", d["dossier"]),
    ]
    for cle, val in lignes:
        print(f"  {cyan(f'{cle:<14}', c)} {val}")


# ── wishai export ────────────────────────────────────────────────

def exporter_cli(root, nom, formats, ollama=False, en_json=False):
    """Exporte un modèle vers un ou plusieurs formats (+ Modelfile Ollama optionnel)."""
    import shlex
    import exporter as exp

    if not formats:
        formats = ["gguf-q8_0"]

    demande_all = False
    resolues = []
    for f in formats:
        fl = f.lower().strip()
        if fl == "all":
            demande_all = True
            cibles = ["gguf-q8_0", "onnx-int8"]
        elif fl == "ollama":
            ollama = True
            cibles = ["gguf-q8_0"]
        elif fl == "gguf":
            cibles = ["gguf-q8_0"]
        elif fl == "onnx":
            cibles = ["onnx-int8"]
        else:
            cibles = [fl]
        for c_fmt in cibles:
            if c_fmt not in exp.FORMATS:
                raise ValueError(f"Format inconnu : {f}. Choix : {', '.join(exp.FORMATS)}, gguf, onnx, ollama, all.")
            if c_fmt not in resolues:
                resolues.append(c_fmt)

    resultats = []
    ignores = []
    gguf_principal = None
    ctx_sortie = contextlib.redirect_stdout(sys.stderr) if en_json else contextlib.nullcontext()
    with ctx_sortie:
        for fmt in resolues:
            try:
                r = exp.exporter(nom, fmt)
            except ValueError as e:
                if demande_all and fmt.startswith("gguf-") and "QK-Norm" in str(e):
                    ignores.append({"format": fmt, "raison": str(e)})
                    continue
                raise
            r["format"] = fmt
            r["chemin"] = os.path.join(r["dossier"], r["fichier"])
            resultats.append(r)
            if fmt.startswith("gguf-") and gguf_principal is None:
                gguf_principal = r

        modelfile_path = None
        if ollama:
            if gguf_principal is None:
                r = exp.exporter(nom, "gguf-q8_0")
                r["format"] = "gguf-q8_0"
                r["chemin"] = os.path.join(r["dossier"], r["fichier"])
                resultats.append(r)
                gguf_principal = r
            modelfile_path = os.path.join(gguf_principal["dossier"], "Modelfile")
            contenu = (
                f"FROM ./{gguf_principal['fichier']}\n"
                "PARAMETER temperature 0.8\n"
                "PARAMETER top_p 0.9\n"
                "PARAMETER repeat_penalty 1.1\n"
            )
            with open(modelfile_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(contenu)

    def _quote(s):
        return f'"{s}"' if os.name == "nt" else shlex.quote(s)

    return {
        "modele": nom,
        "exports": resultats,
        "ignores": ignores,
        "modelfile": modelfile_path,
        "commande_ollama": f"ollama create {_quote(nom)} -f {_quote(modelfile_path)}" if modelfile_path else None,
    }


def afficher_export(d, en=False):
    c = couleur_active()
    unite = "MB" if en else "Mo"
    for r in d["exports"]:
        print(f"  {vert('OK', c)} [{r['format']}] {r['chemin']} ({r['mo']} {unite})")
    if d.get("modelfile"):
        print(f"  {cyan('Ollama', c)} Modelfile : {d['modelfile']}")
        print(f"         -> {d['commande_ollama']}")


# ── wishai chat : streaming + REPL interactif ────────────────────

def _contexte_chat(dossier):
    """Tokenizer et réglages communs aux deux moteurs de chat (PyTorch et ONNX)."""
    from tokenizer import TokenizerBPE

    chemin_tok = os.path.join(dossier, "tokenizer.json")
    if not os.path.exists(chemin_tok):
        raise ValueError("Tokenizer introuvable pour ce modèle.")
    tok = TokenizerBPE()
    with contextlib.redirect_stdout(io.StringIO()):
        tok.charger(chemin_tok)

    log = _lire_json(os.path.join(dossier, "log_active.json"))
    t2i = tok.token_vers_id
    est_sft = log.get("genre") != "texte" and all(k in t2i for k in ("<|prompt|>", "<|response|>", "<|end|>"))
    sp_ids = {t2i[k] for k in ("<|prompt|>", "<|response|>", "<|end|>", "<|pad|>") if k in t2i}

    def decode_token(id_tok, _m=tok.id_vers_token, _sp=sp_ids):
        if id_tok in _sp:
            return ""
        s = _m.get(id_tok, "")
        return (s[:-4] + " ") if s.endswith("</w>") else s

    return {"tok": tok, "t2i": t2i, "est_sft": est_sft,
            "fin": t2i["<|end|>"] if est_sft else None, "decode_token": decode_token}


def charger_modele_onnx(root, nom):
    """Comme charger_modele_chat, avec l'export ONNX : PyTorch n'est pas chargé."""
    import model_manager as gm
    from core import chat_onnx

    dossier = os.path.join(gm.MODELES, nom)
    chemin = chat_onnx.trouver_export(dossier, nom)
    if not chemin:
        raise ValueError(f"Pas d'export ONNX pour cette IA. Lance d'abord : wishai export {nom} --format onnx-int8")
    ctx = _contexte_chat(dossier)
    ctx.update(session=chat_onnx.ouvrir_session(chemin), device="onnx",
               block_size=chat_onnx.taille_contexte(dossier), perime=chat_onnx.export_perime(dossier, chemin))
    return ctx


def charger_modele_chat(root, nom):
    """Charge un modèle + tokenizer prêt pour la génération rapide sur GPU/CPU."""
    import torch
    import model_manager as gm
    from core import hardware as hw
    from core.checkpoints import charger_modele_dossier
    from model import WishAI_BPE, config_depuis_dict

    device = hw.detecter_device()
    hw.activer_optimisations(device)
    dossier = os.path.join(gm.MODELES, nom)
    ckpt = charger_modele_dossier(dossier, map_location="cpu")
    if "char_vers_int" in ckpt:
        raise ValueError("Ce modèle utilise l'ancien format caractère (non supporté par wishai chat).")
    arch = ckpt.get("architecture") or ckpt.get("hyperparams")
    if not isinstance(arch, dict):
        raise ValueError("Architecture introuvable dans ce modèle.")
    vocab = arch.get("vocab_size") or ckpt.get("taille_vocab") or arch.get("taille_vocab")
    modele = WishAI_BPE(config_depuis_dict(arch, vocab_size=vocab, dropout=0.0))
    try:
        modele.load_state_dict(ckpt["modele_state"], assign=True)
    except TypeError:
        modele.load_state_dict(ckpt["modele_state"])
    del ckpt
    modele = modele.to(device=device, dtype=hw.dtype_inference(device))
    modele.eval()
    modele.activer_fusion_eval(True)

    ctx = _contexte_chat(dossier)
    ctx.update(modele=modele, device=device, block_size=modele.cfg.block_size)
    return ctx


def _construire_ids(ctx, texte, historique=None):
    tok, t2i = ctx["tok"], ctx["t2i"]
    if ctx["est_sft"]:
        ids = []
        for role, msg in (historique or []):
            m = tok.encoder(" ".join(msg.split()))
            if role == "user":
                ids += [t2i["<|prompt|>"]] + m + [t2i["<|response|>"]]
            else:
                ids += m + [t2i["<|end|>"]]
        ids += [t2i["<|prompt|>"]] + tok.encoder(" ".join(texte.split())) + [t2i["<|response|>"]]
        return ids[-max(1, ctx["block_size"]):]
    if historique:
        bloc = "\n".join(msg for _, msg in historique[-4:]) + "\n" + texte
        ids = tok.encoder(" ".join(bloc.split()))
        return ids[-max(1, ctx["block_size"]):]
    return tok.encoder(" ".join(texte.split()))


def generer_reponse(ctx, texte, max_tokens=100, temperature=0.8, streamer=False, historique=None):
    """Génère la réponse, avec streaming direct sur stdout si streamer=True."""
    ids = _construire_ids(ctx, texte, historique=historique)
    if not ids:
        raise ValueError("Écris au moins un mot.")

    sortie = []
    out = getattr(sys.stdout, "sortie", sys.stdout)
    dec = ctx["decode_token"]

    def _tokens():
        if "session" in ctx:
            from core import chat_onnx
            yield from chat_onnx.flux(ctx["session"], ids, max_tokens, temperature, ctx["block_size"], fin=ctx["fin"])
            return
        import torch
        from model import REGLAGES_CHAT
        idx = torch.tensor([ids], device=ctx["device"])
        with torch.inference_mode():
            for t in ctx["modele"].flux(idx, max_tokens, temperature, fin=ctx["fin"], **REGLAGES_CHAT):
                yield t.item()

    try:
        for tid in _tokens():
            sortie.append(tid)
            if streamer:
                morceau = dec(tid)
                if morceau:
                    out.write(morceau)
                    out.flush()
    except KeyboardInterrupt:
        if streamer:
            out.write("\n")
            out.flush()
        return ctx["tok"].decoder(sortie).strip()
    if streamer:
        out.write("\n")
        out.flush()
    return ctx["tok"].decoder(sortie).strip()


def chat_interactif(root, nom, max_tokens=120, temperature=0.8, en=False, moteur="torch"):
    """Session de chat interactive dans le terminal (style ollama run)."""
    c = couleur_active()
    out = getattr(sys.stdout, "sortie", sys.stdout)
    ctx = (charger_modele_onnx if moteur == "onnx" else charger_modele_chat)(root, nom)
    if ctx.get("perime"):
        out.write(jaune("Export is older than the model: run wishai export again.\n" if en else
                        "L'export est plus ancien que le modèle : relance wishai export.\n", c))
    historique = []
    mode_lbl = "SFT" if ctx["est_sft"] else ("texte" if not en else "text")
    aide = (
        "Commands: /reset, /temp <0.1-2.0>, /tokens <N>, /quit (Ctrl+D)"
        if en else
        "Commandes : /reset, /temp <0.1-2.0>, /tokens <N>, /quit (Ctrl+D)"
    )
    out.write(f"\n{gras('WishAI Chat', c)} · {cyan(nom, c)} ({mode_lbl}, {ctx['device'].upper()})\n")
    out.write(f"{dim(aide, c)}\n\n")
    out.flush()

    while True:
        try:
            invite = input(cyan(">>> ", c)).strip()
        except (EOFError, KeyboardInterrupt):
            out.write("\n")
            break
        if not invite:
            continue
        if invite in ("/quit", "/exit", "/q"):
            break
        if invite == "/help":
            out.write(dim(aide, c) + "\n")
            continue
        if invite == "/reset":
            historique.clear()
            out.write(dim("Conversation réinitialisée.\n" if not en else "Conversation cleared.\n", c))
            continue
        if invite == "/temp":
            out.write(dim(f"temperature = {temperature} (ex. /temp 0.7)\n", c))
            continue
        if invite.startswith("/temp "):
            try:
                temperature = max(0.05, min(2.0, float(invite.split(None, 1)[1])))
                out.write(dim(f"temperature = {temperature}\n", c))
            except ValueError:
                out.write(rouge("Valeur invalide (ex. /temp 0.7)\n", c))
            continue
        if invite == "/tokens":
            out.write(dim(f"tokens = {max_tokens} (ex. /tokens 200)\n", c))
            continue
        if invite.startswith("/tokens "):
            try:
                max_tokens = max(1, min(2048, int(invite.split(None, 1)[1])))
                out.write(dim(f"tokens = {max_tokens}\n", c))
            except ValueError:
                out.write(rouge("Valeur invalide (ex. /tokens 200)\n", c))
            continue

        rep = generer_reponse(ctx, invite, max_tokens=max_tokens, temperature=temperature,
                              streamer=True, historique=historique)
        historique.append(("user", invite))
        historique.append(("assistant", rep))
        if len(historique) > 12:
            historique = historique[-12:]
        out.write("\n")
        out.flush()
    return 0


# ── wishai pause / logs / serve ──────────────────────────────────

def cmd_pause_cli(root, reprendre=False):
    """Met en pause ou reprend un entraînement en cours via system/pause."""
    from core import locks

    pause_file = os.path.join(root, "system", "pause")
    if reprendre:
        if os.path.exists(pause_file):
            os.remove(pause_file)
            return 0, {"pause": False, "message": "Reprise demandée."}
        return 0, {"pause": False, "message": "Aucune pause active."}

    if not locks.entrainement_en_cours():
        return 0, {"pause": False, "message": "Aucun entraînement en cours."}
    os.makedirs(os.path.dirname(pause_file), exist_ok=True)
    with open(pause_file, "w", encoding="utf-8") as f:
        f.write("pause")
    return 0, {"pause": True, "message": "Pause demandée : l'entraînement attendra jusqu'à « wishai pause --off »."}


def cmd_logs_cli(root, modele=None, lignes=30, erreurs=False, suivre=False, en_json=False):
    """Affiche les logs système ou les étapes d'un modèle (avec suivi -f)."""
    import model_manager as gm

    if not modele and suivre:
        modele = _lire_json(os.path.join(root, "model", "active.json")).get("model")
        if not modele:
            raise ValueError("Aucun entraînement actif à suivre. Précise un nom : wishai logs NOM -f")

    if modele:
        if not gm.nom_modele_valide(modele):
            raise ValueError("Nom de modèle invalide.")
        log_path = os.path.join(gm.MODELES, modele, "log_active.json")
        if not os.path.isfile(log_path):
            raise ValueError(f"Journal introuvable pour « {modele} ».")
        if suivre and not en_json:
            deja = 0
            c = couleur_active()
            print(gras(f"Suivi en direct : {modele}", c) + dim("  (Ctrl+C pour quitter)", c))
            try:
                while True:
                    d = _lire_json(log_path)
                    steps = d.get("steps") or []
                    for s in steps[deja:]:
                        st = s.get("step", "?")
                        tl = s.get("train_loss")
                        vl = s.get("val_loss")
                        tm = s.get("temps", 0)
                        tl_s = f"{tl:.4f}" if isinstance(tl, (int, float)) else "-"
                        vl_s = f"{vl:.4f}" if isinstance(vl, (int, float)) else "-"
                        print(f"  step {st:>6}  │  train {tl_s}  │  val {vl_s}  │  {tm}s", flush=True)
                    deja = len(steps)
                    if not gm._vivant(d):
                        st_fin = d.get("status")
                        if st_fin == "en cours":
                            st_fin = "interrompu"
                        print(dim(f"  Fin ({st_fin}).", c))
                        break
                    time.sleep(2)
            except KeyboardInterrupt:
                pass
            return 0, {"modele": modele, "suivi": True}

        d = _lire_json(log_path)
        steps = (d.get("steps") or [])[-max(1, lignes):]
        return 0, {"modele": modele, "statut": d.get("status"), "steps": steps}

    from bot_logger import lire_derniers_logs
    niveau = "ERROR" if erreurs else "INFO"
    entrees = lire_derniers_logs(n=max(1, lignes), niveau_min=niveau)
    return 0, {"niveau": niveau, "lignes": entrees}


def afficher_logs(d):
    c = couleur_active()
    if d.get("suivi"):
        return
    if "steps" in d:
        steps = d["steps"]
        if not steps:
            print(dim("Aucune étape enregistrée.", c))
            return
        print(gras(f"{d['modele']} ({d.get('statut', '?')})", c))
        for s in steps:
            tl = f"{s['train_loss']:.4f}" if isinstance(s.get("train_loss"), (int, float)) else "-"
            vl = f"{s['val_loss']:.4f}" if isinstance(s.get("val_loss"), (int, float)) else "-"
            print(f"  step {str(s.get('step', '?')):>6}  │  train {tl}  │  val {vl}  │  {s.get('temps', 0)}s")
        return
    lignes = d.get("lignes") or []
    if not lignes:
        print(dim("Aucun log disponible.", c))
        return
    for l in lignes:
        print(l)


def _port_ouvert(port):
    import socket

    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except OSError:
        return False


def serveur_en_fond(root, port=8763, chat=False, ouvrir=False):
    """Lance le serveur sans fenêtre : il continue après la fermeture du terminal."""
    import time
    import webbrowser

    import psutil

    if _port_ouvert(port):
        return 1, {"erreur": f"Le port {port} est déjà utilisé."}
    systeme = os.path.join(root, "system")
    os.makedirs(systeme, exist_ok=True)
    journal = os.path.join(systeme, "serveur_fond.log")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "WISHAI_PORT": str(port),
           "WISHAI_NO_BROWSER": "1"}
    if chat:
        env["WISHAI_CHAT_INACTIF_S"] = "0"
    detache = ({"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
               if os.name == "nt" else {"start_new_session": True})
    with open(journal, "ab") as sortie:
        proc = subprocess.Popen([sys.executable, "-u", os.path.join(root, "src", "chat_server.py" if chat else "dashboard.py")],
                                cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=sortie, stderr=sortie, **detache)
    for _ in range(100):
        if proc.poll() is not None or _port_ouvert(port):
            break
        time.sleep(0.3)
    if proc.poll() is not None or not _port_ouvert(port):
        return 1, {"erreur": f"Le serveur n'a pas démarré : voir {journal}"}
    with open(os.path.join(systeme, "serveur_fond.json"), "w", encoding="utf-8") as f:
        json.dump({"pid": proc.pid, "depuis": psutil.Process(proc.pid).create_time(), "port": port}, f)
    url = f"http://localhost:{port}/ui/" + ("chat/index.html" if chat else "index.html")
    if ouvrir:
        webbrowser.open(url)
    return 0, {"port": port, "url": url, "message": f"WishAI tourne en arrière-plan : {url} (arrêt : wishai serve --stop)"}


def arreter_serveur_en_fond(root):
    import psutil

    fiche = os.path.join(root, "system", "serveur_fond.json")
    infos = _lire_json(fiche)
    try:
        processus = psutil.Process(infos["pid"])
        # Même numéro mais autre date : le système a redonné ce numéro à un autre programme
        if abs(processus.create_time() - infos["depuis"]) > 1:
            raise KeyError
        processus.terminate()
        processus.wait(timeout=5)
    except (KeyError, TypeError, ValueError, psutil.NoSuchProcess):
        return 0, {"message": "Aucun serveur en arrière-plan."}
    except psutil.TimeoutExpired:
        processus.kill()
    os.remove(fiche)
    return 0, {"message": "Serveur arrêté."}


def ouvrir_application(root):
    """Ouvre la fenêtre de bureau WishAI (installée, ou compilée dans le projet)."""
    noms = (("wishai.exe", "app/target/release/wishai.exe") if os.name == "nt"
            else ("wishai-app", "app/target/release/wishai"))
    chemin = next((c for c in (os.path.join(root, n) for n in noms) if os.path.isfile(c)), None)
    if not chemin:
        return 1, {"erreur": "L'application de bureau n'est pas installée ici : utilise « wishai serve --open »."}
    detache = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    subprocess.Popen([chemin], cwd=root, env={**os.environ, "WISHAI_PYTHON": sys.executable},
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **detache)
    return 0, {"message": "Application ouverte."}


def cmd_serve_cli(root, port=8763, chat=False, ouvrir=False, en_json=False):
    """Lance le serveur web WishAI (dashboard ou chat) en mode headless par défaut."""
    import signal

    # « --open » ouvre l'application de bureau quand elle est là, le navigateur sinon
    if ouvrir and not chat and ouvrir_application(root)[0] == 0:
        return 0, {"message": "Application ouverte."}

    if _port_ouvert(port):
        return 1, {"erreur": f"Le port {port} est déjà utilisé."}
    cible = os.path.join(root, "src", "chat_server.py" if chat else "dashboard.py")
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONUNBUFFERED": "1",
        "WISHAI_PORT": str(port),
    }
    if not ouvrir:
        env["WISHAI_NO_BROWSER"] = "1"
    kwargs = {"cwd": root, "env": env}
    if en_json:
        kwargs["stdout"] = sys.stderr
    proc = subprocess.Popen([sys.executable, "-u", cible], **kwargs)

    def _arreter_enfant():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    ancien_sigterm = None
    if hasattr(signal, "SIGTERM"):
        def _sur_sigterm(_signum, _frame):
            _arreter_enfant()
            raise KeyboardInterrupt
        ancien_sigterm = signal.signal(signal.SIGTERM, _sur_sigterm)

    try:
        rc = proc.wait()
        if rc != 0:
            return rc, {"serveur": "chat" if chat else "dashboard", "port": port,
                        "erreur": f"Le serveur s'est arrêté avec le code {rc}."}
        return 0, {"serveur": "chat" if chat else "dashboard", "port": port}
    except KeyboardInterrupt:
        _arreter_enfant()
        return 0, {"message": "Serveur arrêté."}
    finally:
        if ancien_sigterm is not None:
            signal.signal(signal.SIGTERM, ancien_sigterm)


# ── wishai completion bash|zsh ───────────────────────────────────

_COMMANDS_LIST = (
    "data download list info check doctor train sft resume chat export "
    "serve status pause stop logs rename delete bench lang install remote app completion help"
)

def script_completion(shell):
    shell = shell.lower().strip()
    if shell == "bash":
        return f'''# Autocompletion bash pour WishAI — installer dans ~/.local/share/bash-completion/completions/wishai
_wishai_completions() {{
    local cur prev cmd
    COMPREPLY=()
    cur="${{COMP_WORDS[COMP_CWORD]}}"
    prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    cmd="${{COMP_WORDS[1]}}"

    if [[ $COMP_CWORD -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "{_COMMANDS_LIST} --help --version --json" -- "$cur") )
        return 0
    fi

    case "$prev" in
        --size) COMPREPLY=( $(compgen -W "NANO SMALL MINI MEDIUM LARGE" -- "$cur") ); return 0 ;;
        --arch) COMPREPLY=( $(compgen -W "v1 v2" -- "$cur") ); return 0 ;;
        --device) COMPREPLY=( $(compgen -W "cuda rocm xpu mps cpu" -- "$cur") ); return 0 ;;
        --engine) COMPREPLY=( $(compgen -W "torch onnx" -- "$cur") ); return 0 ;;
        --format) COMPREPLY=( $(compgen -W "gguf-q4_0 gguf-q8_0 gguf-f16 gguf-f32 onnx-int4 onnx-int8 onnx-fp16 onnx-fp32 gguf onnx ollama all" -- "$cur") ); return 0 ;;
        --usage) COMPREPLY=( $(compgen -W "perso commercial" -- "$cur") ); return 0 ;;
    esac

    case "$cmd" in
        chat|info|export|sft|resume|rename|delete|check|logs)
            if [[ "$cur" == -* ]]; then
                COMPREPLY=( $(compgen -W "--help --json" -- "$cur") )
            else
                local models
                models=$(wishai list --json 2>/dev/null | python3 -c "import json,sys; print('\\n'.join(m['nom'] for m in json.load(sys.stdin).get('modeles', [])))" 2>/dev/null)
                local IFS=$'\\n'
                COMPREPLY=( $(compgen -W "$models" -- "$cur") )
            fi
            ;;
        train)
            COMPREPLY=( $(compgen -W "--size --data --steps --arch --eco-vram --no-compile --device --json --help" -- "$cur") )
            ;;
        completion)
            COMPREPLY=( $(compgen -W "bash zsh" -- "$cur") )
            ;;
        *)
            COMPREPLY=( $(compgen -W "--help --json" -- "$cur") )
            ;;
    esac
}}
complete -F _wishai_completions wishai
'''
    if shell == "zsh":
        return f'''#compdef wishai
# Autocompletion zsh pour WishAI — installer dans ~/.zfunc/_wishai
_wishai() {{
    local -a commands
    commands=(
        'data:Browse text datasets'
        'download:Download a dataset'
        'list:List models'
        'info:Show detailed model info'
        'check:Check hardware compatibility'
        'doctor:Full system and GPU diagnostics'
        'train:Train a new model'
        'sft:Fine-tune an existing model'
        'resume:Resume an interrupted training'
        'chat:Chat with a model (interactive or one-shot)'
        'export:Export a model to GGUF, ONNX or Ollama'
        'serve:Start headless web dashboard or chat server'
        'status:Show current training status'
        'pause:Pause or unpause training'
        'stop:Stop training cleanly and save'
        'logs:Show system or live training logs'
        'rename:Rename a model'
        'delete:Move a model to Trash'
        'bench:Run speed benchmark'
        'install:Install WishAI on a Raspberry Pi or a Mac over SSH'
        'remote:Trainings on your other machines'
        'app:Open the desktop application'
        'lang:Show or change the language'
        'completion:Print bash or zsh completion script'
    )
    if (( CURRENT == 2 )); then
        _describe 'command' commands
        return
    fi
    case "$words[2]" in
        chat|info|export|sft|resume|rename|delete|check|logs)
            local -a models
            models=(${{(f)"$(wishai list --json 2>/dev/null | python3 -c "import json,sys; print('\\n'.join(m['nom'] for m in json.load(sys.stdin).get('modeles', [])))" 2>/dev/null)"}})
            _describe 'model' models
            ;;
        completion)
            compadd bash zsh
            ;;
    esac
}}
_wishai "$@"
'''
    raise ValueError(f"Shell non supporté : {shell}. Choix : bash, zsh.")
