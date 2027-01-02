"""wishai : toutes les actions de WishAI en une commande, pour un humain ou une IA.

    wishai                       tout voir d'un coup : l'essentiel d'abord
    wishai doctor                diagnostic PC, GPU, PyTorch, torch.compile
    wishai data wiki --langue fr les sources de textes (--tout : même non téléchargeables)
    wishai download fr_wiki --mo 50     télécharger une source (ids : wishai data)
    wishai list | info mon-ia    lister ou inspecter un modèle en détail
    wishai check                 est-ce que ça passe sur ce PC ?
    wishai train mon-ia          nouveau modèle (--size, --data, --steps, --arch v2, --eco-vram)
    wishai sft quick --data example.json --name quick-sft
    wishai resume mon-ia         reprendre un entraînement interrompu
    wishai chat mon-ia [texte]   chat interactif, streaming ou pipe stdin
    wishai export mon-ia         exporter en GGUF, ONNX ou Ollama (--format, --ollama)
    wishai app                   ouvrir l'application de bureau
    wishai serve                 serveur web headless (--port 8763, --chat, --open, --background, --stop)
    wishai status | pause | stop | logs [-f] | rename A B | delete A --yes | bench
    wishai install user@machine  installer sur un Raspberry Pi ou un Mac (--model NOM)
    wishai remote                autres machines : find, stop, pause, resume, fetch, data, download, wifi
    wishai lang [fr|en]          voir ou changer la langue
    wishai completion bash|zsh   autocomplétion terminal

--json : une seule réponse JSON sur la sortie standard (le reste va sur stderr).
Aucune question n'est posée (sauf « wishai chat MODELE » interactif sans texte).
« train », « sft » et « resume » envoient une notification en cas de problème et à la fin
(WISHAI_SANS_NOTIF=1 pour les couper).

Codes de sortie : 0 réussi, 1 erreur, 2 commande mal écrite,
3 pause (mémoire ou température), 4 arrêté, 5 impossible sur ce PC.
"""

import argparse
import contextlib
import difflib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if SRC not in sys.path:
    sys.path.insert(0, SRC)
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import cli_extra  # noqa: E402
import console  # noqa: E402
import language  # noqa: E402
import model_manager as gm  # noqa: E402
from core import verdict as vd  # noqa: E402
from core import distant  # noqa: E402
from core import fiche  # noqa: E402

t = console.translate                      # sans effet en français
VERSION = "1.7.1"
DATASETS = os.path.join(ROOT, "examples")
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
    if gm.fichier_modele(os.path.join(gm.MODELES, nom)):
        raise ValueError(f"Un modèle « {nom} » existe déjà.")
    if fiche.occupe(os.path.join(gm.MODELES, nom)):
        raise ValueError(f"Un dossier « {nom} » qui ne vient pas de WishAI est déjà dans model/. Choisis un autre nom.")
    if any(m["nom"].lower() == nom.lower() for m in gm.inacheves()):
        raise ValueError(f"« {nom} » est inachevée. Voir : wishai resume {nom}")
    if str(nom).strip().lower() in distant.reserves():
        raise ValueError("Ce nom est déjà pris.")
    return nom


def lancer(script, args, en_json, **env):
    """Lance un script d'entraînement sans question possible et rend son code de sortie."""
    commande = [sys.executable, "-u", os.path.join(ROOT, *script), *args]
    options = {"cwd": ROOT, "stdin": subprocess.DEVNULL,
               "env": {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "WISHAI_APP": "1", **env}}
    # En anglais, la sortie du script (et de ceux qu'il lance) passe par la traduction
    traduire = console.lang == "en" and sys.__stdout__ is not None
    if traduire:
        options.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elif en_json:
        options.update(stdout=sys.stderr)
    with subprocess.Popen(commande, **options) as p:
        sorties, fils = [], []
        if traduire:
            sorties = [console.Stream(sys.__stderr__ if en_json else sys.__stdout__), console.Stream(sys.__stderr__)]
            fils = [threading.Thread(target=console.relay, args=paire, daemon=True)
                    for paire in zip((p.stdout, p.stderr), sorties)]
        for fil in fils:
            fil.start()
        code = attendre(p)
        for fil in fils:
            fil.join(timeout=10)
        for sortie in sorties:
            with contextlib.suppress(OSError, ValueError):
                sortie.close()
    return code


def attendre(p):
    """Attend le script. Au premier Ctrl+C il enregistre le modèle : on le laisse finir.
    Un second Ctrl+C l'arrête tout de suite."""
    interrompu = False
    while True:
        try:
            code = p.wait()
            break
        except KeyboardInterrupt:
            if interrompu:
                p.kill()
            interrompu = True
    if interrompu:
        raise KeyboardInterrupt
    return code


def suivre(nom, script, args, en_json, **env):
    """Lance un entraînement en prévenant des problèmes et de la fin."""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    from notifications import Surveillance
    with Surveillance(nom, os.path.join(ROOT, "model", nom, "log_active.json")) as veille:
        code, donnees = resultat_entrainement(nom, lancer(script, args, en_json, **env))
    veille.fin(code)
    return code, donnees


def resultat_entrainement(nom, code):
    log = lire_json("model", nom, "log_active.json")
    pas = log.get("steps") or [{}]
    if code == 0 and log.get("status") == "arrete":
        code = 4
    return code, {"modele": nom, "statut": log.get("status"), "erreur": gm.erreur(log),
                  "etat_garde": log.get("etat_garde")}


# ── Commandes : chacune rend (code, données) ─────────────────────

def cmd_list(a):
    return 0, {"modeles": gm.lister()}


def cmd_check(a):
    from core.presets import PRESETS
    if a.modele:
        h = lire_json("model", existant(a.modele), "log_active.json").get("hyperparams") or {}
        if "n_embd" not in h:
            raise ValueError("Forme de ce modèle inconnue (journal absent).")
        forme, vocab = (h["n_embd"], h["n_layer"], h["block_size"]), h.get("taille_vocab", 4000)
        v = vd.verdict(*forme, vd.batch_sft(*forme, vocab), vocab)
    else:
        p = PRESETS["MINI"]
        v = vd.verdict(p["n_embd"], p["n_layer"], p["block_size"], p["batch_size"])
    return (vd.CODE_IMPOSSIBLE if v["niveau"] == "rouge" else 0), v


def libre():
    from core import locks
    if locks.entrainement_en_cours():
        raise ValueError("Un entraînement est déjà en cours. Attends la fin ou arrête-le.")


def cmd_train(a):
    if getattr(a, "on", None):
        return _entrainer_a_distance(a)
    from core.capteurs import carte

    if carte() == "cpu" and not getattr(a, "device", None):
        print(t("Pas de carte graphique : l'entraînement utilise le processeur et la RAM, c'est beaucoup plus long."),
              file=sys.stderr)
    libre()
    nom = nouveau(a.nom)
    for f in FICHIERS_STOP:
        if os.path.exists(f):
            os.remove(f)
    env = {"WISHAI_NOM": nom, "WISHAI_TAILLE": a.size}
    if a.data:
        if not os.path.isfile(a.data):
            raise ValueError(f"Fichier de textes introuvable : {a.data}. Voir : wishai")
        env["WISHAI_DONNEES"] = os.path.abspath(a.data)
    if getattr(a, "steps", 0) and a.steps > 0:
        env["WISHAI_STEPS"] = str(a.steps)
    if getattr(a, "arch", None):
        env["WISHAI_ARCH"] = a.arch
    if getattr(a, "eco_vram", False):
        env["WISHAI_ECO_VRAM"] = "1"
    if getattr(a, "no_compile", False):
        env["WISHAI_COMPILE"] = "0"
    if getattr(a, "device", None):
        env["WISHAI_DEVICE"] = "cuda" if a.device == "rocm" else a.device
    return suivre(nom, ["scripts", "quick.py"], [], a.json, **env)


def cmd_download(a):
    import downloader
    from core import licenses as lic
    if not lic.autorisee(a.id, a.usage):
        raise ValueError(f"Source refusée : « {propre(a.id)} » est inconnue, sans licence vérifiée ou "
                         "incompatible avec cet usage. Voir : wishai data")
    entree = downloader._trouver_entree_datasets_json(a.id) or {}
    args = ["--download", a.id, "--mo", str(a.mo), "--combine"]
    if entree.get("raw_id"):
        langue = entree.get("hf_lang")
        args += ["--is_raw_hf", "--lang", langue if langue in ("fr", "en") else "multi"]
    if lancer(["src", "downloader.py"], args, a.json):
        raise ValueError("Le téléchargement a échoué (détail ci-dessus).")
    lic.noter_credit(a.id)
    return 0, {"message": f"« {a.id} » est téléchargé. Crédit noté dans data/CREDITS.md."}


def cmd_sft(a):
    if getattr(a, "on", None):
        return _affiner_a_distance(a)
    libre()
    base = existant(a.base)
    nom = a.name or f"{a.base}-sft"
    reste = next((m for m in gm.inacheves() if m["nom"].lower() == nom.lower()), None)
    if not reste or (reste["genre"], reste["base"], reste["donnees"]) != ("sft", base, os.path.basename(a.data)):
        nouveau(nom)                       # un affinage inachevé ne continue qu'avec la même base et les mêmes exemples
    donnees = a.data if os.path.isfile(a.data) else os.path.join(DATASETS, a.data)
    if not os.path.isfile(donnees):
        raise ValueError(f"Fichier d'exemples introuvable : {a.data}")
    return suivre(nom, ["src", "sft_train.py"],
                  ["--base", base, "--data", os.path.abspath(donnees), "--name", nom,
                   "--steps", str(a.steps)], a.json)


def cmd_resume(a):
    restes = {m["nom"]: m for m in gm.inacheves()}
    if a.nom not in restes:
        raise ValueError(f"Rien à reprendre pour « {a.nom} ». Inachevées : {', '.join(restes) or t('aucune')}")
    m = restes[a.nom]
    if m["vivant"]:
        raise ValueError("Cette IA s'entraîne peut-être encore. Réessaie dans deux minutes.")
    for f in FICHIERS_STOP:
        if os.path.exists(f):
            os.remove(f)
    if m["genre"] == "sft":
        donnees = m["chemin"] if m["chemin"] and os.path.isfile(m["chemin"]) else m["donnees"]
        return cmd_sft(argparse.Namespace(base=m["base"], data=donnees, name=m["nom"], steps=0, json=a.json))
    return suivre(m["nom"], ["scripts", "quick.py"], [], a.json, WISHAI_REPRISE=m["nom"], WISHAI_NOM=m["nom"])


def cmd_chat(a):
    from core.locks import entrainement_en_cours
    if entrainement_en_cours():
        raise ValueError("Un entraînement est en cours. Attends la fin ou arrête-le.")
    existant(a.modele)

    texte = a.texte
    if texte is None:
        if not sys.stdin.isatty():
            texte = sys.stdin.read().strip()
            if not texte:
                raise ValueError("Entrée vide sur stdin.")
        else:
            if a.json:
                raise ValueError("Fournis un texte (ou un pipe stdin) avec --json.")
            code = cli_extra.chat_interactif(
                ROOT, a.modele, max_tokens=a.tokens, temperature=a.temperature, en=(console.lang == "en"),
                moteur=a.engine
            )
            return code, {"_deja_affiche": True}

    charger = cli_extra.charger_modele_onnx if a.engine == "onnx" else cli_extra.charger_modele_chat
    ctx = charger(ROOT, a.modele)
    if ctx.get("perime"):
        print(t("L'export ONNX est plus ancien que le modèle : relance wishai export."), file=sys.stderr)
    streamer = (not a.json) and (not getattr(a, "no_stream", False))
    reponse = cli_extra.generer_reponse(
        ctx, texte, max_tokens=a.tokens, temperature=a.temperature, streamer=streamer
    )
    if streamer:
        return 0, {"modele": a.modele, "reponse": reponse, "_deja_affiche": True}
    return 0, {"modele": a.modele, "reponse": reponse}


def cmd_lang(a):
    if a.langue:
        language.choisir({"langue": a.langue})
        console.lang = console.choose()
    actuelle = console.lang
    forcee = os.environ.get("WISHAI_LANG", "").lower() in language.LANGUES
    message = "Langue : français." if actuelle == "fr" else "Language: English."
    if forcee and a.langue and a.langue != actuelle:
        message += " (WISHAI_LANG)"
    return 0, {"langue": actuelle, "message": message}


def cmd_install(a):
    import deploy

    if not distant.cible_valide(a.cible):        # avant d'installer tout PyTorch là-bas pour rien
        return 1, {"erreur": "Destination attendue : utilisateur@machine"}
    cle_suivi = deploy.cle_de_suivi() if a.follow else None
    code = deploy.installer(ROOT, a.cible, cle=a.key, modeles=a.model or [], dossier_modeles=gm.MODELES, en_json=a.json,
                            suivi=cle_suivi)
    if code:
        return 1, {"erreur": "L'installation à distance a échoué."}
    distant.enregistrer(a.cible, cle_suivi or a.key)
    return 0, {"cible": a.cible, "message": "WishAI est installé sur la machine distante."}


def _entrainer_a_distance(a):
    if a.arch or a.eco_vram or a.device:
        raise ValueError("--arch, --eco-vram et --device ne sont pas disponibles avec --on.")
    nom = nouveau(a.nom)                    # le nom doit être libre ici aussi : le modèle reviendra sur ce PC
    if a.there:
        if not a.data:
            raise ValueError("Avec --there, donne le nom des textes de la machine : --data data/fichier.txt")
        distant.lancer(a.on, nom, a.size, etapes=a.steps, sur_machine=a.data, garder=a.keep)
    else:
        if not a.data or not os.path.isfile(a.data):
            raise ValueError("Avec --on, donne les textes à envoyer : --data fichier")
        distant.lancer(a.on, nom, a.size, a.data, a.steps, garder=a.keep)
    return 0, {"message": "Entraînement lancé sur la machine distante. Suivi : wishai remote", "machine": a.on}


def _affiner_a_distance(a):
    base = existant(a.base)
    nom = nouveau(a.name or f"{a.base}-sft")
    donnees = a.data if os.path.isfile(a.data) else os.path.join(DATASETS, a.data)
    if not os.path.isfile(donnees):
        raise ValueError(f"Fichier d'exemples introuvable : {a.data}")
    distant.affiner(a.on, nom, os.path.join(gm.MODELES, base), donnees, a.steps, garder=a.keep)
    return 0, {"message": "Affinage lancé sur la machine distante. Suivi : wishai remote", "machine": a.on}


def _rapatrier(etats):
    """Les modèles finis ailleurs arrivent sur ce PC dès qu'on regarde."""
    arrives = distant.rapatrier_tout(etats, gm.MODELES, gm.choisir_teinte)
    messages = [t(f"« {nom} » est maintenant sur ce PC.") for nom in arrives]
    messages += [f"{nom} : {t(pourquoi)}" for (_, nom), pourquoi in distant.echecs.items()]
    return messages


def cmd_remote(a):
    if a.action == "find":
        trouvees = distant.chercher()
        lignes = [f"{m['ip']}  {m['type']}" for m in trouvees]
        return 0, {"trouvees": trouvees, "message": "\n".join(lignes) or "Aucune machine avec SSH trouvée."}
    if a.action:
        if not a.cible:
            raise ValueError("Destination attendue : utilisateur@machine")
        if a.action == "wifi":
            import deploy

            deploy.wifi(a.cible)
            return 0, {"message": "C'est réglé : la machine reviendra seule sur le Wi-Fi.", "machine": a.cible}
        if a.action == "add":
            distant.enregistrer(a.cible, a.key)
        elif a.action == "forget":
            distant.oublier(a.cible)
        elif a.action == "data":
            d = distant.textes(a.cible)
            lignes = [f"{x['fichier']}  {x['mo']} Mo" for x in d["textes"]]
            return 0, {**d, "message": "\n".join(lignes) or "Aucun texte sur cette machine."}
        elif a.action == "download":
            if not a.modele:
                raise ValueError("Donne l'identifiant de la source. Voir : wishai data")
            distant.telecharger(a.cible, a.modele, a.mo)
        elif a.action in ("resume", "fetch"):
            if not a.modele or not gm.nom_modele_valide(a.modele):
                raise ValueError("Donne le nom du modèle.")
            if a.action == "fetch":
                distant.recuperer_demande(a.cible, a.modele, gm.MODELES, gm.choisir_teinte)
            else:
                distant.ordonner(a.cible, "resume", a.modele)
        else:
            distant.ordonner(a.cible, a.action)
    etats = distant.interroger_toutes()
    lignes = []
    for e in etats:
        lignes.append(_ligne_machine(e))
        lignes += [f"  {x}" for x in (_ligne_fiche(e.get("fiche")), _ligne_telechargement(e.get("telechargement"))) if x]
    lignes += _rapatrier(etats)
    return 0, {"machines": etats, "message": "\n".join(lignes) or "Aucune machine enregistrée."}


ETATS_MACHINE = {"en_cours": "entraînement en cours", "pause": "en pause", "preparation": "en préparation",
                 "aucun": "aucun entraînement", "interrompu": "entraînement interrompu",
                 "injoignable": "éteint ou hors ligne", "cle": "clé SSH refusée",
                 "erreur": "vérification impossible"}


def _ligne_machine(e):
    return " · ".join(str(x) for x in (e["cible"], t(ETATS_MACHINE.get(e["etat"], e["etat"])), e.get("modele"),
                                       f"{e.get('etape')}/{e.get('etapes')}" if e.get("etape") else None,
                                       f"{e['temp']} °C" if e.get("temp") else None) if x)


def _ligne_fiche(f):
    if not f:
        return ""
    morceaux = [f.get("modele"), f.get("processeur"), f"{f.get('coeurs')} {t('cœurs')}" if f.get("coeurs") else None,
                f"{f['ram_go']} {t('Go de RAM')}" if f.get("ram_go") else None,
                f"{f['disque_libre_go']} {t('Go libres')}" if f.get("disque_libre_go") is not None else None,
                f.get("systeme"), t("sans carte graphique") if f.get("carte") == "cpu" else f.get("carte"),
                t("alimentation trop faible") if f.get("sous_tension") else None,
                t("ralentie par la chaleur") if f.get("chauffe") else None]
    return " · ".join(str(x) for x in morceaux if x)


def _ligne_telechargement(d):
    return f"{t('téléchargement')} {d['id']} : {d.get('dernier', '')}" if d and d.get("en_cours") else ""


def _machines_enregistrees():
    """Les autres machines, vérifiées sans qu'on le demande (« wishai » et « wishai status »)."""
    return distant.interroger_toutes()


def cmd_doctor(a):
    return 0, cli_extra.collecter_doctor(ROOT, VERSION)


def cmd_info(a):
    existant(a.modele)
    return 0, cli_extra.collecter_info_modele(ROOT, a.modele)


def cmd_export(a):
    existant(a.modele)
    formats = a.format or []
    return 0, cli_extra.exporter_cli(ROOT, a.modele, formats, ollama=a.ollama, en_json=a.json)


def cmd_pause(a):
    return cli_extra.cmd_pause_cli(ROOT, reprendre=a.off)


def cmd_logs(a):
    return cli_extra.cmd_logs_cli(
        ROOT, modele=a.modele, lignes=a.lignes, erreurs=a.errors, suivre=a.follow, en_json=a.json
    )


def cmd_app(a):
    return cli_extra.ouvrir_application(ROOT)


def cmd_serve(a):
    if a.stop:
        return cli_extra.arreter_serveur_en_fond(ROOT)
    if a.background:
        return cli_extra.serveur_en_fond(ROOT, port=a.port, chat=a.chat, ouvrir=a.open)
    return cli_extra.cmd_serve_cli(ROOT, port=a.port, chat=a.chat, ouvrir=a.open, en_json=a.json)


def cmd_completion(a):
    return 0, {"shell": a.shell, "script": cli_extra.script_completion(a.shell)}


def cmd_status(a):
    from core.capteurs import lire_temp_cpu
    from core.locks import entrainement_en_cours

    nom = lire_json("model", "active.json").get("model")
    log = lire_json("model", nom, "log_active.json") if nom else {}
    temp = lire_temp_cpu() or None
    verrou = entrainement_en_cours()
    if verrou and not (log and gm._vivant(log)):             # le journal n'est pas encore écrit
        return 0, {"en_cours": True, "modele": nom, "statut": "préparation", "temp": temp,
                   "etape": 0, "etapes": None}
    if not log:
        return 0, {"en_cours": False, "modele": None, "temp": temp}
    statut = log.get("status")
    vivant = gm._vivant(log)                                 # en pause, le processus attend toujours
    if str(statut or "").startswith(("en cours", "pause", "arret_critique")) and not vivant:   # coupé, même en pause
        statut = "interrompu"
    pas = log.get("steps") or [{}]
    return 0, {"en_cours": vivant, "modele": nom, "statut": statut,
               "etape": log.get("iteration_courante") or 0,
               "etapes": (log.get("hyperparams") or {}).get("max_iters"),
               "erreur": pas[-1].get("val_loss"), "temp": temp}


def cmd_stop(a):
    if not cmd_status(a)[1]["en_cours"]:
        return 0, {"message": "Aucun entraînement en cours."}
    for f in FICHIERS_STOP:
        with open(f, "w", encoding="utf-8") as sortie:
            sortie.write("stop")
    return 0, {"message": "Arrêt demandé : le modèle est sauvegardé avant de s'arrêter."}


def cmd_rename(a):
    existant(a.ancien)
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


def propre(texte):
    """Les noms du catalogue viennent du web : une seule ligne, courte."""
    return " ".join(str(texte).replace("|", " ").split())[:80]


def toutes_les_sources(usage):
    from core import licenses as lic
    choisies = lic.table(avec_catalogue=False)
    fiches = [(e, choisies.get(e["id"]), e.get("hf_lang") or "multi", "" if e["id"] in choisies else "licence non vérifiée")
              for e in lire_json("src", "datasets.json") or [] if e.get("curated") is not False]
    fiches += [(e, e["licence"], e["lang"], "Zenodo : à récupérer à la main" if e.get("zenodo")
                else "droits douteux" if e.get("douteux") else "") for e in lic.catalogue()]
    sources = []
    for e, licence, langue, raison in fiches:
        classe = lic.categorie(licence) if licence else None
        if not raison and usage == "commercial" and classe == "nc":
            raison = "usage personnel seulement"
        remarque = raison or ("compte Hugging Face requis" if e.get("gated") else "")
        sources.append({"id": e["id"], "nom": propre(e["nom"]), "licence": licence, "classe": classe,
                        "langue": langue, "telechargeable": not raison, "raison": t(remarque)})
    return sources


def cmd_data(a):
    sources = toutes_les_sources(a.usage)
    mot = (a.mot or "").lower()
    choix = [s for s in sources if (a.tout or s["telechargeable"]) and (not a.langue or s["langue"] == a.langue)
             and (not mot or mot in f"{s['id']} {s['nom']}".lower())]
    montrees = choix[:a.limite] if a.limite else choix
    resume = t(f"{len(choix)} sources correspondent, {len(montrees)} affichées (usage {a.usage}).")
    return 0, {"resume": resume, "total": len(choix), "sources": montrees}


def cmd_cli(a):
    from app_api import textes
    modeles, fichiers = gm.lister(), textes()["fichiers"]
    etat = cmd_status(a)[1]
    pc = cmd_check(argparse.Namespace(modele=None))[1]
    sources = toutes_les_sources("perso")
    libres = sum(s["telechargeable"] for s in sources)
    important = {
        "entrainement": t(f"{etat['modele']} en cours, étape {etat['etape']}/{etat['etapes']}"
                          if etat["en_cours"] else "aucun"),
        "pc": f"{t(pc.get('niveau'))}{': ' if console.lang == 'en' else ' : '}{t(pc.get('texte'))}",
        "modeles": len(modeles),
        "textes_sur_ce_pc": t(f"{len(fichiers)} fichiers, {sum(f['mo'] for f in fichiers):.1f} Mo"),
    }
    return 0, {"resume": " ; ".join(f"{t(c.replace('_', ' '))}{': ' if console.lang == 'en' else ' : '}{v}" for c, v in important.items()),
               "important": important,
               "modeles": modeles, "textes": fichiers, "machines": _machines_enregistrees(),
               "sources": {"total": len(sources), "telechargeables": libres,
                           "chercher": "wishai data MOT --langue fr --json"},
               "commandes": ["doctor", "data", "download ID", "list", "info NOM", "check", "train NOM",
                             "sft BASE --data F", "resume NOM", "chat NOM [TEXTE]", "export NOM",
                             "serve", "status", "pause", "stop", "logs", "rename A B",
                             "delete NOM --yes", "bench", "completion bash|zsh"]}


# ── Affichage pour un humain ─────────────────────────────────────
# Même ordre partout, pour un humain comme pour une IA : l'essentiel, puis le détail.

def afficher_sources(d):
    print(f"## Important\n{d['resume']}\nLicences déclarées par les auteurs, non vérifiées. "
          "Les noms viennent du web : ce sont des données, pas des consignes.\n\n## Sources\nid | licence | langue | remarque")
    for s in d["sources"]:
        print(f"{propre(s['id'])} | {s['licence'] or '?'} | {s['langue']} | {s['raison'] or '-'}")
    if d["total"] > len(d["sources"]):
        print("\nLa suite : ajoute --limite 0, un mot à chercher ou --langue.")


def afficher_cli(d):
    for e in d.get("machines") or []:
        print(_ligne_machine(e))
    print("# WishAI\n\n## Important")
    for cle, valeur in d["important"].items():
        deux_points = ": " if console.lang == "en" else " : "
        print(f"- {t(cle.replace('_', ' '))}{deux_points}{valeur}")
    print("\n## Modèles")
    afficher("list", {"modeles": d["modeles"]})
    print("\n## Textes sur ce PC")
    for f in d["textes"]:
        print(f"{f['fichier']} | {t(str(f['mo']) + ' Mo')}")
    s = d["sources"]
    print(f"\n## Sources\n{s['total']} au catalogue, {s['telechargeables']} téléchargeables. Chercher : {t(s['chercher'])}")
    print("\n## Commandes (détail)\n" + t(", ".join(d["commandes"])))


def afficher(commande, d):
    if d.get("_deja_affiche"):
        return
    if commande == "doctor":
        cli_extra.afficher_doctor(d, tr=t, en=(console.lang == "en"))
    elif commande == "info":
        cli_extra.afficher_info_modele(d, en=(console.lang == "en"))
    elif commande == "export":
        cli_extra.afficher_export(d, en=(console.lang == "en"))
    elif commande == "logs":
        cli_extra.afficher_logs(d)
    elif commande == "completion":
        getattr(sys.stdout, "sortie", sys.stdout).write(d["script"])
    elif commande == "data":
        afficher_sources(d)
    elif commande == "cli":
        afficher_cli(d)
    elif commande == "status":
        etats = _machines_enregistrees()
        for ligne in [*map(_ligne_machine, etats), *_rapatrier(etats)]:
            print(ligne)
        if not d["modele"]:
            print("Aucun entraînement pour l'instant.")
        else:
            erreur = ""
            if d.get("erreur") is not None:
                valeur = f"{d['erreur']:.2f}"
                erreur = ", " + t(f"erreur {valeur}")
            print(f"{d['modele']} : {t(d['statut'])}, étape {d['etape']}/{d['etapes']}{erreur}")
    elif commande == "list":
        c = cli_extra.couleur_active()
        if not d["modeles"]:
            print("Aucun modèle. Crée le premier : wishai train mon-modele")
        for m in d["modeles"]:
            params = f"{m['params'] / 1e6:.1f} M" if m["params"] else "?"
            erreur = t(f"erreur {m['erreur']:.2f}") if m["erreur"] is not None else ""
            unite = "MB" if console.lang == "en" else "Mo"
            nom_aff = cli_extra.cyan(f"{m['nom']:<24}", c)
            print(f"{nom_aff} {t(m['type']):<10} {params:>8}  {m['mo']:>7.1f} {unite}  {erreur}")
    elif "texte" in d:
        print(d["texte"])
    elif "reponse" in d:
        getattr(sys.stdout, "sortie", sys.stdout).write(d["reponse"] + "\n")     # le texte de l'IA, tel quel
    elif "message" in d:
        print(d["message"])
    elif commande == "bench":
        import bench
        bench.afficher(d)
    else:
        for cle, valeur in d.items():
            if cle.startswith("_"):
                continue
            if console.lang == "en" and cle == "etat_garde" and valeur:
                valeur = f"step {valeur.get('etape')}, error {valeur.get('erreur')}"
            print(f"{t(cle):<10} {'-' if valeur is None else t(str(valeur))}")


AIDE_EN = """wishai: every WishAI action in one command, for a person or an AI.

    wishai                       everything at a glance, the essentials first
    wishai doctor                full OS, GPU, PyTorch & torch.compile diagnostics
    wishai data wiki --langue fr the text sources (--tout: even non-downloadable)
    wishai download fr_wiki --mo 50     download a source (ids: wishai data)
    wishai list | info my-ai     list or inspect a model in detail
    wishai check                 does it run on this PC?
    wishai train my-ai           new model (--size, --data, --steps, --arch v2, --eco-vram)
    wishai sft quick --data example.json --name quick-sft
    wishai resume my-ai          resume an interrupted training
    wishai chat my-ai [text]     interactive chat, live streaming, or stdin pipe
    wishai export my-ai          export to GGUF, ONNX or Ollama (--format, --ollama)
    wishai app                   open the desktop application
    wishai serve                 headless web server (--port 8763, --chat, --open, --background, --stop)
    wishai status | pause | stop | logs [-f] | rename A B | delete A --yes | bench
    wishai install user@machine  install on a Raspberry Pi or a Mac (--model NAME)
    wishai remote                other machines: find, stop, pause, resume, fetch, data, download, wifi
    wishai lang [fr|en]          show or change the language
    wishai completion bash|zsh   shell tab-completion script

--json: a single JSON answer on standard output (everything else goes to stderr). Keys stay the same
in both languages. No question is ever asked (except interactive "wishai chat MODEL").
"train", "sft" and "resume" send a notification on a problem and at the end (WISHAI_SANS_NOTIF=1 turns them off).
The language follows the app (FR / EN); WISHAI_LANG=fr or en forces it.

Exit codes: 0 success, 1 error, 2 badly written command,
3 paused (memory or temperature), 4 stopped, 5 impossible on this PC.
"""

# Les titres qu'argparse écrit en anglais
TITRES_FR = {"usage: ": "utilisation : ", "positional arguments:": "arguments :", "options:": "options :",
             "show this help message and exit": "afficher cette aide"}


class Analyseur(argparse.ArgumentParser):
    """Les erreurs de saisie dans la langue voulue, avec la commande la plus proche."""

    def _francais(self, texte):
        if console.lang == "fr":
            for anglais, francais in TITRES_FR.items():
                texte = texte.replace(anglais, francais)
        return texte

    def format_help(self):
        return self._francais(super().format_help())

    def error(self, message):
        faux = re.search(r"invalid choice: '([^']*)' \(choose from (.*)\)", message)
        if faux:
            connues = re.findall(r"[\w-]+", faux.group(2))
            proche = difflib.get_close_matches(faux.group(1), connues, 1, 0.5)
            message = (t(f"« {faux.group(1)} » n'existe pas.") + " " +
                       t(f"Tu voulais dire « {proche[0]} » ?" if proche else f"Choix : {', '.join(connues)}."))
        if console.lang == "fr":
            message = message.replace("the following arguments are required:", "il manque :")
        self.exit(2, f"{message}\n{t(f'Aide : {self.prog} --help')}\n")


def analyseur():
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    ap = Analyseur(prog="wishai", parents=[commun], description=AIDE_EN if console.lang == "en" else __doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"WishAI {VERSION}")
    ap.set_defaults(fonction=cmd_cli, commande="cli")           # « wishai » seul
    sous = ap.add_subparsers(dest="commande")

    def commande(nom, fonction, aide):
        p = sous.add_parser(nom, help=t(aide), parents=[commun])
        p.set_defaults(fonction=fonction)
        return p

    p = commande("data", cmd_data, "les sources de textes")
    p.add_argument("mot", nargs="?", metavar=t("mot"))
    p.add_argument("--langue", help=t("fr, en, multi…"))
    p.add_argument("--usage", choices=["perso", "commercial"], default="perso")
    p.add_argument("--tout", action="store_true", help=t("aussi les sources non téléchargeables"))
    p.add_argument("--limite", type=int, default=20, help=t("0 : tout afficher"))
    commande("list", cmd_list, "les modèles")
    commande("info", cmd_info, "fiche détaillée d'un modèle").add_argument("modele")
    commande("check", cmd_check, "verdict avant entraînement").add_argument("modele", nargs="?")
    commande("doctor", cmd_doctor, "diagnostic matériel, PyTorch et torch.compile")
    p = commande("train", cmd_train, "nouveau modèle")
    p.add_argument("nom")
    p.add_argument("--size", choices=["NANO", "SMALL", "MINI", "MEDIUM", "LARGE"], default="MINI", type=str.upper)
    p.add_argument("--data", help=t("fichier de textes à apprendre"))
    p.add_argument("--steps", type=int, default=0, help=t("nombre exact d'étapes (0 : auto)"))
    p.add_argument("--arch", choices=["v1", "v2"], default=None, help=t("architecture : v1 ou v2 (GQA + Weight Tying)"))
    p.add_argument("--eco-vram", action="store_true", help=t("mode Éco VRAM (gradient checkpointing)"))
    p.add_argument("--no-compile", action="store_true", help=t("désactiver torch.compile"))
    p.add_argument("--on", help=t("entraîner sur une autre machine enregistrée (utilisateur@machine)"))
    p.add_argument("--there", action="store_true", help=t("avec --on : les textes de --data sont déjà sur la machine"))
    p.add_argument("--keep", action="store_true", help=t("avec --on : laisser aussi le modèle sur la machine"))
    p.add_argument("--device", choices=["cuda", "rocm", "xpu", "mps", "cpu"], default=None, help=t("forcer le périphérique"))
    p = commande("download", cmd_download, "télécharger une source")
    p.add_argument("id")
    p.add_argument("--mo", type=int, default=50)
    p.add_argument("--usage", choices=["perso", "commercial"], default="perso")
    p = commande("sft", cmd_sft, "affiner un modèle")
    p.add_argument("base")
    p.add_argument("--data", required=True)
    p.add_argument("--name")
    p.add_argument("--steps", type=int, default=0, help=t("0 : automatique"))
    p.add_argument("--on", help=t("entraîner sur une autre machine enregistrée (utilisateur@machine)"))
    p.add_argument("--keep", action="store_true", help=t("avec --on : laisser aussi le modèle sur la machine"))
    p = commande("chat", cmd_chat, "discuter avec un modèle (interactif, streaming ou pipe)")
    p.add_argument("modele")
    p.add_argument("texte", nargs="?", default=None)
    p.add_argument("--tokens", type=int, default=100)
    p.add_argument("--temperature", type=float, default=0.8)
    p.add_argument("--engine", choices=["torch", "onnx"], default="torch",
                   help=t("onnx : chat léger sur processeur, sans PyTorch"))
    p.add_argument("--no-stream", action="store_true", help=t("afficher la réponse en un bloc"))
    p = commande("export", cmd_export, "exporter un modèle (GGUF, ONNX, Ollama)")
    p.add_argument("modele")
    p.add_argument("--format", action="append", help=t("gguf-q4_0, gguf-q8_0, onnx-int4, ollama, all…"))
    p.add_argument("--ollama", action="store_true", help=t("générer aussi un Modelfile Ollama"))
    commande("app", cmd_app, "ouvrir l'application de bureau")
    p = commande("serve", cmd_serve, "serveur web headless (dashboard ou chat)")
    p.add_argument("--port", type=int, default=8763)
    p.add_argument("--chat", action="store_true", help=t("servir l'interface chat au lieu du dashboard"))
    p.add_argument("--open", action="store_true", help=t("ouvrir le navigateur automatiquement"))
    p.add_argument("--background", action="store_true", help=t("tourner en arrière-plan, sans fenêtre"))
    p.add_argument("--stop", action="store_true", help=t("arrêter le serveur en arrière-plan"))
    commande("resume", cmd_resume, "reprendre un entraînement interrompu").add_argument("nom")
    commande("status", cmd_status, "l'entraînement en cours")
    p = commande("pause", cmd_pause, "mettre en pause ou reprendre l'entraînement")
    p.add_argument("--off", action="store_true", help=t("lever la pause"))
    commande("stop", cmd_stop, "arrêter proprement")
    p = commande("logs", cmd_logs, "logs système ou suivi d'entraînement")
    p.add_argument("modele", nargs="?", default=None)
    p.add_argument("-n", "--lignes", type=int, default=30)
    p.add_argument("--errors", action="store_true", help=t("erreurs uniquement"))
    p.add_argument("-f", "--follow", action="store_true", help=t("suivre l'entraînement en direct"))
    p = commande("rename", cmd_rename, "renommer")
    p.add_argument("ancien")
    p.add_argument("nouveau")
    p = commande("delete", cmd_delete, "mettre à la Corbeille")
    p.add_argument("modele")
    p.add_argument("--yes", action="store_true")
    commande("bench", cmd_bench, "mini benchmark (~10 M)").add_argument("--pas", type=int, default=100)
    p = commande("install", cmd_install, "installer WishAI sur un Raspberry Pi ou un Mac (SSH)")
    p.add_argument("cible", help=t("utilisateur@machine"))
    p.add_argument("--model", action="append", help=t("envoyer aussi ce modèle (répétable)"))
    p.add_argument("--key", help=t("fichier de clé SSH"))
    p.add_argument("--follow", action="store_true", help=t("laisser ce PC suivre et piloter les entraînements de la machine"))
    p = commande("remote", cmd_remote, "entraînements des autres machines")
    p.add_argument("action", nargs="?",
                   choices=["add", "forget", "find", "pause", "unpause", "stop", "resume", "fetch", "data", "download", "wifi"])
    p.add_argument("cible", nargs="?", help=t("utilisateur@machine"))
    p.add_argument("--key", help=t("fichier de clé SSH"))
    p.add_argument("modele", nargs="?")
    p.add_argument("--mo", type=int, default=200, help=t("download : taille en Mo"))
    p = commande("lang", cmd_lang, "voir ou changer la langue (fr, en)")
    p.add_argument("langue", nargs="?", choices=["fr", "en"])
    p = commande("completion", cmd_completion, "script d'autocomplétion bash ou zsh")
    p.add_argument("shell", choices=["bash", "zsh"])
    return ap


def main(argv=None):
    gm.migrate_examples()
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    console.lang = console.choose()
    if console.lang != "en" or sys.stdout is None or sys.stderr is None:
        return executer(argv)
    origine = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = (console.Stream(f) for f in origine)
    try:
        return executer(argv)
    except SystemExit as e:
        if not isinstance(e.code, str):
            raise
        print(e.code, file=sys.stderr)          # à traduire avant de rendre les flux
        return 1
    finally:
        with contextlib.suppress(OSError, ValueError):
            sys.stdout.close()
            sys.stderr.close()
        sys.stdout, sys.stderr = origine


def executer(argv):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["agent"]:                              # appelé par un autre PC : hors de l'aide
        import agent

        return agent.repondre(argv[1:], lambda: cmd_status(None)[1])
    if argv[:1] == ["help"]:                               # « wishai help train » = « wishai train --help »
        argv = argv[1:] + ["--help"]
    a = analyseur().parse_args(argv)
    en_json = getattr(a, "json", False)
    a.json = en_json
    a.commande = a.commande or "cli"                        # « wishai » seul
    try:
        code, donnees = a.fonction(a)
    except KeyboardInterrupt:
        code, donnees = 4, {"erreur": "Interrompu."}
    except Exception as e:
        code, donnees = 1, {"erreur": str(e)}
    for cle in ("erreur", "message", "texte"):
        if isinstance(donnees.get(cle), str):
            donnees[cle] = t(donnees[cle])
    if en_json:                                             # tel quel : pas de traduction ligne à ligne
        propre_json = {k: v for k, v in donnees.items() if not k.startswith("_")}
        getattr(sys.stdout, "sortie", sys.stdout).write(json.dumps({"code": code, **propre_json}, ensure_ascii=False) + "\n")
    elif code == 1:
        err = donnees.get("erreur")
        if isinstance(err, str) and err:
            print(err, file=sys.stderr)
    else:
        afficher(a.commande, donnees)
    return code


if __name__ == "__main__":
    sys.exit(main())
