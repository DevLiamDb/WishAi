"""Textes ajoutés, réglages généraux, copie d'une IA."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import model_manager as gm
import custom_data
import downloader
from core import estimation


class Textes(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.racine = t.name

    def test_envoi_en_morceaux_et_index(self):
        custom_data.ajouter({"nom": "ma famille", "contenu": "Bonjour ", "fin": False, "genre": "écrit"}, self.racine)
        custom_data.ajouter({"nom": "ma famille", "contenu": "à tous.", "debut": False, "genre": "écrit"}, self.racine)
        chemin = Path(self.racine, "data", "mes_textes", "ma famille.txt")
        self.assertEqual(chemin.read_text(encoding="utf-8"), "Bonjour à tous.")
        index = json.loads(Path(self.racine, "data", "mes_donnees.json").read_text(encoding="utf-8"))
        self.assertEqual(index["textes"][0]["genre"], "écrit")
        self.assertEqual([s["fichier"] for s in estimation.sources(self.racine)], ["data/mes_textes/ma famille.txt"])

    def test_refus(self):
        for faux in ({"nom": "../x", "contenu": "a"}, {"nom": "x", "contenu": "  "}, {"nom": "x", "contenu": "a\x00"},
                     {"nom": "x", "contenu": "a", "debut": False}):
            with self.assertRaises(ValueError):
                custom_data.ajouter(faux, self.racine)
        custom_data.ajouter({"nom": "x", "contenu": "a"}, self.racine)
        with self.assertRaises(ValueError):
            custom_data.ajouter({"nom": "x", "contenu": "b"}, self.racine)

    def test_melange(self):
        with self.assertRaises(ValueError):
            custom_data.melanger("", "ia", self.racine)
        Path(self.racine, "data").mkdir()
        Path(self.racine, "data", "base.txt").write_text("base", encoding="utf-8")
        custom_data.ajouter({"nom": "moi", "contenu": "moi"}, self.racine)
        sortie = custom_data.melanger("data/base.txt", "ia", self.racine)
        self.assertEqual(Path(sortie).read_text(encoding="utf-8").split(), ["moi", "base"])
        self.assertNotIn("data/_melanges/ia.txt", [s["fichier"] for s in estimation.sources(self.racine)])

    def test_nettoyage(self):
        custom_data.ajouter({"nom": "moi", "contenu": "moi"}, self.racine)
        custom_data.ajouter({"nom": "coupe", "contenu": "a", "fin": False}, self.racine)
        sortie = custom_data.melanger("", "ia", self.racine)
        custom_data.nettoyer("ia", self.racine)
        custom_data.purger(self.racine)
        self.assertFalse(os.path.exists(sortie))
        self.assertEqual(os.listdir(os.path.join(self.racine, "data", "mes_textes")), ["moi.txt"])

    def test_reglages(self):
        self.assertEqual(custom_data.reglages(self.racine)["protection"], "auto")
        r = custom_data.regler({"protection": "max", "hf_token": "hf_abc123"}, self.racine)
        self.assertEqual((r["protection"], r["hf"]), ("max", True))
        self.assertNotIn("hf_abc123", json.dumps(r))
        self.assertFalse(custom_data.regler({"hf_token": ""}, self.racine)["hf"])
        for faux in ({"protection": "aucune"}, {"hf_token": "abc"}):
            with self.assertRaises(ValueError):
                custom_data.regler(faux, self.racine)


class Catalogue(unittest.TestCase):
    def test_maximum_identique_au_telechargeur(self):
        chemin = Path(__file__).resolve().parent.parent / "src" / "datasets.json"
        for d in json.loads(chemin.read_text(encoding="utf-8")):
            if "max_mo" in d:
                self.assertEqual(d["max_mo"], downloader.SOURCES[d["id"]]["taille_max_mo"], d["id"])


class Copie(unittest.TestCase):
    def test_dupliquer(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(gm, "MODELES", t):
            Path(t, "a", "export").mkdir(parents=True)
            Path(t, "a", "log_active.json").write_text('{"nom_modele": "a"}', encoding="utf-8")
            gm.dupliquer("a", "b")
            self.assertEqual(json.loads(Path(t, "b", "log_active.json").read_text(encoding="utf-8"))["nom_modele"], "b")
            self.assertFalse(Path(t, "b", "export").exists())
            for faux in (("a", "b"), ("absente", "c"), ("a", "../c")):
                with self.assertRaises(ValueError):
                    gm.dupliquer(*faux)


if __name__ == "__main__":
    unittest.main()
