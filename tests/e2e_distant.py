"""Essai réel de bout en bout contre une autre machine (CI, ou à la main) : python tests/e2e_distant.py user@machine

Lance un entraînement, le rapatrie, affine, met en pause, reprend, arrête et vérifie les refus.
Les modèles rapatriés vont dans un dossier temporaire : model/ de ce PC n'est pas touché.
Ce que l'essai crée sur la machine est retiré par la purge prévue pour ça.
"""

import argparse
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from core import distant  # noqa: E402


def attendre(cible, condition, quoi, delai=1800):
    fin = time.time() + delai
    while time.time() < fin:
        e = distant.interroger(distant.machine(cible))
        if condition(e):
            return e
        time.sleep(10)
    raise SystemExit(f"ÉCHEC : {quoi} (dernier état : {e})")


def refuse(quoi, action):
    try:
        action()
    except ValueError as e:
        print(f"  refusé comme prévu ({quoi}) : {e}")
    else:
        raise SystemExit(f"ÉCHEC : {quoi} aurait dû être refusé")


def etape(texte):
    print(f"== {texte}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cible")
    ap.add_argument("--key")
    ap.add_argument("--steps", type=int, default=30)
    a = ap.parse_args()
    cible, suffixe = a.cible, str(int(time.time()))[-6:]
    nom, affine, long_ = f"e2e-{suffixe}", f"e2e-sft-{suffixe}", f"e2e-long-{suffixe}"
    with tempfile.TemporaryDirectory() as d:
        distant.FICHIER = os.path.join(d, "machines.json")
        distant.TRAVAUX = os.path.join(d, "travaux.json")
        modeles = os.path.join(d, "model")
        distant.enregistrer(cible, a.key)
        textes = os.path.join(d, "textes.txt")
        with open(textes, "w", encoding="utf-8") as f:
            f.write("Once upon a time a small frog lived near the river and played every morning. " * 4000)

        etape("état")
        e = distant.interroger(distant.machine(cible))
        assert e["pilotable"], e
        print("  ", e["fiche"])

        etape("entraînement")
        distant.lancer(cible, nom, "NANO", textes, a.steps)
        refuse("machine occupée", lambda: distant.lancer(cible, "autre", "NANO", textes, a.steps))
        attendre(cible, lambda e: distant.finis([e]), "fin de l'entraînement")
        etape("un homonyme n'est ni copié ni supprimé")
        travail = distant.travaux()[0]
        distant._noter_travail({**travail, "jeton": "0" * 16})
        assert not distant.finis([distant.interroger(distant.machine(cible))]), "homonyme pris pour le nôtre"
        distant._noter_travail(travail)

        etape("rapatriement et suppression sur la machine")
        arrives = distant.rapatrier_tout([distant.interroger(distant.machine(cible))], modeles)
        assert arrives == [nom], (arrives, distant.echecs)
        assert distant.empreinte_poids(os.path.join(modeles, nom))
        assert nom not in distant.interroger(distant.machine(cible))["modeles"], "modèle resté sur la machine"

        etape("affinage")
        distant.affiner(cible, affine, os.path.join(modeles, nom), os.path.join(ROOT, "examples", "english_basics.json"),
                        a.steps)
        # Un affinage court peut finir entre deux vérifications : son journal reste là-bas jusqu'à la copie
        attendre(cible, lambda e: e["etat"] == "en_cours" and e.get("etape") or distant.finis([e]), "affinage commencé")
        suivi = distant.journal(cible)
        assert suivi["journal"]["mode"] == "sft" and suivi["journal"]["nom_modele"] == affine, suivi
        attendre(cible, lambda e: distant.finis([e]), "fin de l'affinage")
        arrives = distant.rapatrier_tout([distant.interroger(distant.machine(cible))], modeles)
        assert arrives == [affine], (arrives, distant.echecs)
        restes = distant.interroger(distant.machine(cible))["modeles"]
        assert affine not in restes and nom not in restes, restes

        etape("pause, reprise, arrêt")
        distant.lancer(cible, long_, "NANO", textes, 20_000)
        attendre(cible, lambda e: e["etat"] == "en_cours" and e.get("etape"), "apprentissage commencé")
        suivi = distant.journal(cible)
        assert suivi["en_cours"] and suivi["journal"]["hyperparams"]["nb_params"] and suivi["journal"]["nom_modele"] == long_, suivi
        assert distant.interroger(distant.machine(cible))["parametres"]
        distant.ordonner(cible, "pause")
        attendre(cible, lambda e: e["etat"] == "pause", "pause", 600)
        distant.ordonner(cible, "unpause")
        attendre(cible, lambda e: e["etat"] == "en_cours", "reprise", 600)
        distant.ordonner(cible, "stop")
        attendre(cible, lambda e: e["etat"] in ("aucun", "interrompu"), "arrêt", 900)
        etat = distant.interroger(distant.machine(cible))
        assert not (etat.get("reprenable") and distant.finis([etat])), "un modèle reprenable ne part pas tout seul"
        refuse("mauvaise empreinte", lambda: distant._agir(cible, ["purge", long_, "0" * 64]))
        distant.recuperer_demande(cible, long_, modeles)
        assert long_ not in distant.interroger(distant.machine(cible))["modeles"], "modèle resté sur la machine"
        assert not distant.travaux(), distant.travaux()

        etape("refus")
        refuse("action inconnue", lambda: distant._agir(cible, ["delete", "x"]))
        refuse("source inconnue", lambda: distant.telecharger(cible, "inconnue", 1))
        print("  textes sur la machine :", len(distant.textes(cible)["textes"]))
    print("OK : tout est passé")


if __name__ == "__main__":
    main()
