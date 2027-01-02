"""État des machines distantes : chaque réponse de ssh donne un état, jamais « aucun » par défaut."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from core import distant


def _ssh(code=0, sortie=b"", erreur=b""):
    return mock.patch.object(distant.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], code, sortie, erreur))


def _status(**d):
    return json.dumps({"code": 0, "modele": "ia", **d}).encode()


class TestEtats(unittest.TestCase):
    def etat(self, **reponse):
        with _ssh(**reponse):
            return distant.interroger({"cible": "moi@pi", "cle": None})["etat"]

    def test_reponses(self):
        self.assertEqual(self.etat(sortie=_status(en_cours=True, statut="en cours")), "en_cours")
        self.assertEqual(self.etat(sortie=_status(en_cours=True, statut="pause_voulue")), "pause")
        self.assertEqual(self.etat(sortie=_status(en_cours=True, statut="préparation")), "preparation")
        self.assertEqual(self.etat(sortie=_status(en_cours=False, statut="termine")), "aucun")
        self.assertEqual(self.etat(sortie=_status(en_cours=False, statut="interrompu")), "interrompu")

    def test_echecs_jamais_aucun(self):
        self.assertEqual(self.etat(code=255, erreur=b"Permission denied (publickey)."), "cle")
        self.assertEqual(self.etat(code=255, erreur=b"Connection timed out"), "injoignable")
        self.assertEqual(self.etat(code=255, erreur=b"Host key verification failed."), "erreur")
        self.assertEqual(self.etat(code=127, erreur=b"wishai: not found"), "erreur")
        self.assertEqual(self.etat(sortie=b"bonjour"), "erreur")
        with mock.patch.object(distant.subprocess, "run", side_effect=subprocess.TimeoutExpired("ssh", 30)):
            self.assertEqual(distant.interroger({"cible": "moi@pi"})["etat"], "injoignable")

    def test_liste(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(distant, "FICHIER", os.path.join(d, "m.json")):
            distant.enregistrer("moi@pi")
            distant.enregistrer("moi@pi", "cle")
            self.assertEqual([m["cible"] for m in distant.machines()], ["moi@pi"])
            with self.assertRaises(ValueError):
                distant.enregistrer("-oProxyCommand=x")
            distant.oublier("moi@pi")
            self.assertEqual(distant.machines(), [])


class TestAgent(unittest.TestCase):
    def test_seules_les_actions_prevues(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import agent

        cle = '"$HOME/.local/bin/wishai" agent stop'
        self.assertEqual(agent.demande([], cle), ("stop", []))
        self.assertEqual(agent.demande(["status"], ""), ("status", []))
        self.assertEqual(agent.demande([], '"$HOME/.local/bin/wishai" status --json'), ("status", []))
        for refusee in ("ls /home", "wishai agent delete x", "wishai agent", "bash -i"):
            with self.assertRaises(ValueError):
                agent.demande([], refusee)

    def test_textes_tronques_refuses(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import gzip
        import io

        import agent

        entete = json.dumps({"nom": "zz-test", "taille": "NANO", "octets": 100, "sha256": "x"}).encode() + b"\n"
        with tempfile.TemporaryDirectory() as d, mock.patch.object(agent, "ROOT", d), \
                mock.patch.object(agent.locks, "entrainement_en_cours", return_value=False), \
                mock.patch.object(agent, "_lancer") as lancer:
            with self.assertRaises(ValueError):
                agent.entrainer(io.BytesIO(entete + gzip.compress(b"a" * 100)[:12]))
            lancer.assert_not_called()

    def test_ancienne_machine_non_pilotable(self):
        with _ssh(sortie=_status(en_cours=False)):
            self.assertFalse(distant.interroger({"cible": "moi@pi"})["pilotable"])
            with mock.patch.object(distant, "machine", return_value={"cible": "moi@pi"}), self.assertRaises(ValueError):
                distant.ordonner("moi@pi", "stop")


if __name__ == "__main__":
    unittest.main()
