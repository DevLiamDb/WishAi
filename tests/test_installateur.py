"""Ce que l'installateur emporte, et les notes de version."""

import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installateur"))

import composants
import construire


class TestInstallateur(unittest.TestCase):
    def test_versions_identiques_partout(self):
        self.assertRegex(construire.verifier(), r"^\d+\.\d+\.\d+$")

    def test_mauvais_tag_refuse(self):
        with self.assertRaises(SystemExit):
            construire.verifier("v0.0.1")

    def test_rien_de_personnel_dans_les_fichiers(self):
        noms = construire.fichiers()
        self.assertIn("src/dashboard.py", noms)
        self.assertIn("src/langues/en.json", noms)
        for nom in noms:
            self.assertNotRegex(nom, r"^(model|data|system|TEMP|tests|outils|docs|assets|app)/|token\.txt|my_dataset|\.pt$|\.git")

    def test_notes_avec_les_deux_langues(self):
        notes = construire.notes()
        self.assertIn("## ⭐ Highlights", notes)
        self.assertIn("## ⭐ À retenir", notes)
        self.assertGreaterEqual(len(re.findall(r"(?m)^- \*\*", notes)), 6)

    def test_versions_figees(self):
        """Mêmes paquets que requirements.txt, avec une version exacte sauf torch."""
        with open(os.path.join(ROOT, "installateur", "versions.txt"), encoding="utf-8") as f:
            lignes = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        figes = {l.split("==")[0] for l in lignes if "==" in l}
        self.assertEqual([l for l in lignes if "==" not in l], ["torch>=2.9"])
        with open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8") as f:
            demandes = {re.split(r"[<>=]", l.strip())[0].lower().replace("_", "-")
                        for l in f if l.strip() and not l.startswith("#")}
        self.assertEqual(demandes - figes, {"torch"})

    def test_reperer_les_composants_abimes(self):
        with tempfile.TemporaryDirectory() as site:
            def ecrire(nom, texte):
                os.makedirs(os.path.dirname(os.path.join(site, nom)), exist_ok=True)
                with open(os.path.join(site, nom), "w", encoding="utf-8", newline="") as f:
                    f.write(texte)
            for nom in ("bon", "change", "manquant", "sans_liste"):
                ecrire(f"{nom}/a.py", "x = 1")
                ecrire(f"{nom}-1.0.dist-info/METADATA", "")
                if nom != "sans_liste":
                    e = composants.empreinte(os.path.join(site, nom, "a.py"))
                    ecrire(f"{nom}-1.0.dist-info/RECORD", f"{nom}/a.py,sha256={e},5\n{nom}-1.0.dist-info/RECORD,,\n")
            ecrire("change/a.py", "x = 2")
            os.remove(os.path.join(site, "manquant", "a.py"))
            self.assertEqual(composants.abimes(site), ["change", "manquant", "sans_liste"])


if __name__ == "__main__":
    unittest.main()
