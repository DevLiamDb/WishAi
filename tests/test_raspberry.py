"""Chat ONNX (sans PyTorch) et température des cartes ARM."""

import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from core import capteurs, chat_onnx


class _Session:
    """Session factice : répond toujours `suivant`, et note la longueur reçue."""

    def __init__(self, suivant, vocab=8):
        self.suivant, self.vocab, self.longueurs = suivant, vocab, []

    def run(self, _sorties, entrees):
        n = entrees["input_ids"].shape[1]
        self.longueurs.append(n)
        logits = np.zeros((1, n, self.vocab), np.float32)
        logits[0, -1, self.suivant] = 50
        return [logits]


class TestChatOnnx(unittest.TestCase):
    def test_arret_sur_le_token_de_fin(self):
        self.assertEqual(list(chat_onnx.flux(_Session(7), [1, 2], 10, 0.8, 16, fin=7)), [])

    def test_fenetre_limitee_au_contexte(self):
        session = _Session(3)
        self.assertEqual(len(list(chat_onnx.flux(session, [1] * 20, 12, 0.8, 8))), 12)
        self.assertLessEqual(max(session.longueurs), 8)

    def test_penalite_et_fin_preservee(self):
        alea = np.random.default_rng(0)
        # 0 et 1 à égalité ; 0 vient d'être écrit, donc pénalisé
        logits = np.array([5.0, 5.0, -20.0])
        self.assertEqual(chat_onnx.tirer_token(logits, [0], 0.01, alea=alea), 1)
        # le token de fin n'est jamais pénalisé : il l'emporte sur 0, qui l'est
        self.assertEqual(chat_onnx.tirer_token(logits, [0, 1], 0.01, fin=1, alea=alea), 1)

    def test_export_choisi_et_perime(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(chat_onnx.trouver_export(d, "ia"))
            os.mkdir(os.path.join(d, "export"))
            for p in ("int4", "int8"):
                open(os.path.join(d, "export", f"ia-{p}.onnx"), "w").close()
            chemin = chat_onnx.trouver_export(d, "ia")
            self.assertTrue(chemin.endswith("ia-int8.onnx"))
            modele = os.path.join(d, "modele.safetensors")
            open(modele, "w").close()
            plus_tard = os.path.getmtime(chemin) + 100
            os.utime(modele, (plus_tard, plus_tard))
            self.assertTrue(chat_onnx.export_perime(d, chemin))


class TestTemperatureArm(unittest.TestCase):
    def _lire(self, contenu, machine="aarch64", systeme="linux"):
        with tempfile.TemporaryDirectory() as d:
            zone = os.path.join(d, "temp")
            with open(zone, "w") as f:
                f.write(contenu)
            with mock.patch.object(capteurs.sys, "platform", systeme), \
                    mock.patch.object(capteurs.platform, "machine", return_value=machine):
                return capteurs.lire_temp_cpu(zone)

    def test_millidegres(self):
        self.assertEqual(self._lire("48312\n"), 48)

    def test_ignoree_hors_arm_linux_ou_illisible(self):
        self.assertEqual(self._lire("48312", machine="x86_64"), 0)
        self.assertEqual(self._lire("48312", systeme="darwin"), 0)
        self.assertEqual(self._lire("pas un nombre"), 0)


class TestCommandeLang(unittest.TestCase):
    def test_choix_enregistre(self):
        import contextlib
        import io
        import json

        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import cli
        import language

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(language, "CHOIX", os.path.join(d, "langue.json")), \
                mock.patch.dict(os.environ, {"WISHAI_LANG": ""}):
            for langue in ("fr", "en"):
                sortie = io.StringIO()
                with contextlib.redirect_stdout(sortie):
                    self.assertEqual(cli.main(["lang", langue, "--json"]), 0)
                self.assertEqual(json.loads(sortie.getvalue())["langue"], langue)
                self.assertEqual(language.preferee(), langue)


if __name__ == "__main__":
    unittest.main()
