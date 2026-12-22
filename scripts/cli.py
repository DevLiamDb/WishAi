"""wishai : toutes les actions de WishAI en une commande, pour un humain ou une IA.

    wishai list
    wishai check                 est-ce que ça passe sur ce PC ?
    wishai train mon-modele      nouveau modèle (MINI, 30 minutes max)
    wishai sft quick --data exemple.json --name quick-sft
    wishai chat quick "One day"
    wishai status | stop | rename A B | delete A --yes | bench

--json : une seule réponse JSON sur la sortie standard (le reste va sur stderr).
Aucune question n'est posée.

Codes de sortie : 0 réussi, 1 erreur, 2 commande mal écrite,
3 pause (mémoire ou température), 4 arrêté, 5 impossible sur ce PC.
"""

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

import gestion_modeles as gm  # noqa: E402
from core import verdict as vd  # noqa: E402

DATASETS = os.path.join(ROOT, "SFT", "datasets")
FICHIERS_STOP = [os.path.join(ROOT, "system", n) for n in ("stop", "sft_stop")]


def lire_json(*chemin):
    try:
        with open(os.path.join(ROOT, *chemin), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def existant(nom):
    if nom not in [m["nom"] for m in gm.lister()]:
        raise ValueError(f"Modèle introuvable : {nom}. Voir : wishai list")
    return nom


def nouveau(nom):
    if not gm.nom_modele_valide(nom):
        raise ValueError("Nom invalide : lettres, chiffres, espaces, - et _ seulement.")
    if os.path.isfile(os.path.join(gm.MODELES, nom, "modele.pt")):
        raise ValueError(f"Un modèle « {nom} » existe déjà.")
    return nom


def lancer(script, args, en_json, **env):
    """Lance un script d'entraînement sans question possible et rend son code de sortie."""
    return subprocess.run(
        [sys.executable, "-u", os.path.join(ROOT, *script), *args], cwd=ROOT, stdin=subprocess.DEVNULL,
        stdout=sys.stderr if en_json else None,
        env={**os.environ, "PYTHONUTF8": "1", "WISHAI_APP": "1", **env}).returncode


def resultat_entrainement(nom, code):
    log = lire_json("model", nom, "log_active.json")
    pas = log.get("steps") or [{}]
    if code == 0 and log.get("status") == "arrete":
        code = 4
    return code, {"modele": nom, "statut": log.get("status"), "erreur": pas[-1].get("val_loss")}


# ── Commandes : chacune rend (code, données) ─────────────────────

def cmd_list(a):
    return 0, {"modeles": gm.lister()}


def cmd_check(a):
    from core.presets import PRESETS
    if a.modele:
        h = lire_json("model", existant(a.modele), "log_active.json").get("hyperparams") or {}
        if "n_embd" not in h:
            raise ValueError("Forme de ce modèle inconnue (journal absent).")
        v = vd.verdict(h["n_embd"], h["n_layer"], h["block_size"], 4, h.get("taille_vocab", 4000))
    else:
        p = PRESETS["MINI"]
        v = vd.verdict(p["n_embd"], p["n_layer"], p["block_size"], p["batch_size"])
    return (vd.CODE_IMPOSSIBLE if v["niveau"] == "rouge" else 0), v


def cmd_train(a):
    nom = nouveau(a.nom)
    for f in FICHIERS_STOP:
        if os.path.exists(f):
            os.remove(f)
    code = lancer(["scripts", "quick.py"], [], a.json, WISHAI_NOM=nom)
    return resultat_entrainement(nom, code)


def cmd_sft(a):
    base, nom = existant(a.base), nouveau(a.name or f"{a.base}-sft")
    donnees = a.data if os.path.isfile(a.data) else os.path.join(DATASETS, a.data)
    if not os.path.isfile(donnees):
        raise ValueError(f"Fichier d'exemples introuvable : {a.data}")
    code = lancer(["SFT", "sft_train.py"],
                  ["--base", base, "--data", os.path.abspath(donnees), "--name", nom,
                   "--steps", str(a.steps), "--eval", str(max(1, min(50, a.steps // 10)))], a.json)
    return resultat_entrainement(nom, code)


def cmd_chat(a):
    existant(a.modele)
    import torch
    from core.safe_load import charger_checkpoint
    from model import ConfigModele, WishAI_BPE
    from tokenizer import TokenizerBPE

    device = "cuda" if torch.cuda.is_available() else "cpu"
    ckpt = charger_checkpoint(os.path.join(gm.MODELES, a.modele, "modele.pt"), map_location=device)
    arch = ckpt["architecture"]
    modele = WishAI_BPE(ConfigModele(**{c: arch[c] for c in
                                        ("vocab_size", "n_embd", "n_head", "n_layer", "block_size")})).to(device)
    modele.load_state_dict(ckpt["modele_state"])
    modele.eval()

    chemin = os.path.join(gm.MODELES, a.modele, "tokenizer.json")
    tok = TokenizerBPE()
    with contextlib.redirect_stdout(sys.stderr):
        tok.charger(chemin if os.path.exists(chemin) else os.path.join(ROOT, "system", "tokenizer.json"))
    ids = tok.encoder(" ".join(a.texte.split()))
    t2i = tok.token_vers_id
    fin = None
    if all(k in t2i for k in ("<|prompt|>", "<|response|>", "<|end|>")):   # modèle SFT
        ids = [t2i["<|prompt|>"]] + ids + [t2i["<|response|>"]]
        fin = t2i["<|end|>"]
    if not ids:
        raise ValueError("Écris au moins un mot.")

    idx, sortie = torch.tensor([ids], device=device), []
    with torch.no_grad():
        for _ in range(a.tokens):
            logits, _perte = modele(idx[:, -arch["block_size"]:])
            suivant = torch.multinomial(torch.softmax(logits[:, -1, :] / a.temperature, dim=-1), 1)
            if suivant.item() == fin:
                break
            sortie.append(suivant.item())
            idx = torch.cat((idx, suivant), dim=1)
    return 0, {"modele": a.modele, "reponse": tok.decoder(sortie).strip()}


def cmd_status(a):
    nom = lire_json("model", "active.json").get("model")
    log = lire_json("model", nom, "log_active.json") if nom else {}
    if not log:
        return 0, {"en_cours": False, "modele": None}
    statut = log.get("status")
    vivant = statut == "en cours" and time.time() - log.get("last_update", 0) < 120
    if statut == "en cours" and not vivant:
        statut = "interrompu"
    pas = log.get("steps") or [{}]
    return 0, {"en_cours": vivant, "modele": nom, "statut": statut,
               "etape": log.get("iteration_courante"),
               "etapes": (log.get("hyperparams") or {}).get("max_iters"),
               "erreur": pas[-1].get("val_loss")}


def cmd_stop(a):
    if not cmd_status(a)[1]["en_cours"]:
        return 0, {"message": "Aucun entraînement en cours."}
    for f in FICHIERS_STOP:
        with open(f, "w", encoding="utf-8") as sortie:
            sortie.write("stop")
    return 0, {"message": "Arrêt demandé : le modèle est sauvegardé avant de s'arrêter."}


def cmd_rename(a):
    gm.renommer(a.ancien, a.nouveau)
    return 0, {"message": f"« {a.ancien} » s'appelle maintenant « {a.nouveau} »."}


def cmd_delete(a):
    existant(a.modele)
    if not a.yes:
        raise ValueError(f"Ajoute --yes pour mettre « {a.modele} » à la Corbeille.")
    gm.supprimer(a.modele)
    return 0, {"message": f"« {a.modele} » est dans la Corbeille."}


def cmd_bench(a):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import bench
    return 0, bench.mesurer(a.pas)


# ── Affichage pour un humain ─────────────────────────────────────

def afficher(commande, d):
    if commande == "list":
        if not d["modeles"]:
            print("Aucun modèle. Crée le premier : wishai train mon-modele")
        for m in d["modeles"]:
            params = f"{m['params'] / 1e6:.1f} M" if m["params"] else "?"
            erreur = f"erreur {m['erreur']:.2f}" if m["erreur"] is not None else ""
            print(f"{m['nom']:<24} {m['type']:<10} {params:>8}  {m['mo']:>7.1f} Mo  {erreur}")
    elif "texte" in d:
        print(d["texte"])
    elif "reponse" in d:
        print(d["reponse"])
    elif "message" in d:
        print(d["message"])
    elif commande == "bench":
        import bench
        bench.afficher(d)
    else:
        for cle, valeur in d.items():
            print(f"{cle:<10} {'-' if valeur is None else valeur}")


def analyseur():
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(prog="wishai", parents=[commun], description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = ap.add_subparsers(dest="commande", required=True)

    def commande(nom, fonction, aide):
        p = sous.add_parser(nom, help=aide, parents=[commun])
        p.set_defaults(fonction=fonction)
        return p

    commande("list", cmd_list, "les modèles")
    commande("check", cmd_check, "verdict avant entraînement").add_argument("modele", nargs="?")
    commande("train", cmd_train, "nouveau modèle").add_argument("nom")
    p = commande("sft", cmd_sft, "affiner un modèle")
    p.add_argument("base")
    p.add_argument("--data", required=True)
    p.add_argument("--name")
    p.add_argument("--steps", type=int, default=300)
    p = commande("chat", cmd_chat, "une réponse d'un modèle")
    p.add_argument("modele")
    p.add_argument("texte")
    p.add_argument("--tokens", type=int, default=100)
    p.add_argument("--temperature", type=float, default=0.8)
    commande("status", cmd_status, "l'entraînement en cours")
    commande("stop", cmd_stop, "arrêter proprement")
    p = commande("rename", cmd_rename, "renommer")
    p.add_argument("ancien")
    p.add_argument("nouveau")
    p = commande("delete", cmd_delete, "mettre à la Corbeille")
    p.add_argument("modele")
    p.add_argument("--yes", action="store_true")
    commande("bench", cmd_bench, "mini benchmark (~10 M)").add_argument("--pas", type=int, default=100)
    return ap


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    a = analyseur().parse_args(argv)
    en_json = getattr(a, "json", False)
    a.json = en_json
    try:
        code, donnees = a.fonction(a)
    except KeyboardInterrupt:
        code, donnees = 4, {"erreur": "Interrompu."}
    except Exception as e:
        code, donnees = 1, {"erreur": str(e)}
    if en_json:
        print(json.dumps({"code": code, **donnees}, ensure_ascii=False))
    elif code == 1:
        print(donnees["erreur"], file=sys.stderr)
    else:
        afficher(a.commande, donnees)
    return code


if __name__ == "__main__":
    sys.exit(main())
