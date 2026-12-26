import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import language

RACINE = Path(__file__).resolve().parents[1]
TEXTES = json.loads((RACINE / "src/languages/en.json").read_text(encoding="utf-8"))
TROUS = re.compile(r"\{\d\}|<[^>]+>")


class TestTraductions(unittest.TestCase):
    def test_trous_et_balises_gardes(self):
        for cle, texte in TEXTES.items():
            self.assertEqual(sorted(TROUS.findall(cle)), sorted(TROUS.findall(texte)), cle)

    def test_textes_des_pages_et_de_l_application_traduits(self):
        sources = {f: r"\btr\('((?:[^'\\]|\\.)*)'\)" for f in (RACINE / "ui").rglob("*.js")}
        sources[RACINE / "app/src/main.rs"] = r'\btrf?\("([^"]*)"'
        for fichier, motif in sources.items():
            for cle in re.findall(motif, fichier.read_text(encoding="utf-8")):
                cle = cle.replace("\\'", "'")
                if cle and re.search(r"[à-ÿ’]| (le|la|les|de|des|un|une) ", cle):
                    self.assertIn(cle, TEXTES, fichier.name)


class TestTraduire(unittest.TestCase):
    def en_anglais(self, message):
        with mock.patch.object(language, "courante", return_value="en"):
            return language.traduire(message)

    def test_valeurs_replacees(self):
        self.assertEqual(self.en_anglais("🟢 Ça passe sur ce PC (environ 2,2 Go de mémoire graphique)."),
                         "🟢 Runs on this PC (about 2.2 GB of graphics memory).")
        self.assertEqual(self.en_anglais("Une IA « Luna » existe déjà. Choisis un autre nom."),
                         "An AI called “Luna” already exists. Pick another name.")
        self.assertEqual(self.en_anglais("Erreur : Le fichier est vide."), "Error: The file is empty.")

    def test_inconnu_inchange(self):
        self.assertEqual(self.en_anglais("iter 10 | loss 2.31"), "iter 10 | loss 2.31")
        self.assertEqual(self.en_anglais(""), "")

    def test_commande_toujours_en_francais(self):
        with mock.patch.object(language, "_actif", False):
            self.assertEqual(language.courante(), "fr")

    def test_choix_invalide_refuse(self):
        for d in (None, {}, {"langue": "de"}):
            with self.assertRaises(ValueError):
                language.choisir(d)


if __name__ == "__main__":
    unittest.main()
