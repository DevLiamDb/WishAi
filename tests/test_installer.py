"""Ce que l'installateur emporte, et les notes de version."""

import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installer"))

import components
import build_installer


class TestInstallateur(unittest.TestCase):
    def test_versions_identiques_partout(self):
        self.assertRegex(build_installer.verifier(), r"^\d+\.\d+\.\d+$")

    def test_mauvais_tag_refuse(self):
        with self.assertRaises(SystemExit):
            build_installer.verifier("v0.0.1")

    def test_rien_de_personnel_dans_les_fichiers(self):
        noms = build_installer.fichiers()
        self.assertIn("src/dashboard.py", noms)
        self.assertIn("src/languages/en.json", noms)
        for nom in noms:
            self.assertNotRegex(nom, r"^(model|data|system|TEMP|tests|outils|docs|assets|app)/|token\.txt|my_dataset|\.pt$|\.git")

    def test_licences_du_code_tiers(self):
        """Le fichier part avec l'installateur et suit app/Cargo.lock et la version de uv."""
        nom = "THIRD-PARTY-LICENSES.txt"
        self.assertIn(nom, build_installer.fichiers())
        self.assertIn(nom, build_installer.lire("NOTICE"))
        fiches, *textes = re.split(r"(?m)^=+\n\[(\d+)\]\n=+\n", build_installer.lire(nom))
        textes = dict(zip(textes[::2], textes[1::2]))
        listes = {}
        for bloc in fiches.split("\n\n"):
            if "\n  License: " in bloc:
                titre = bloc.split("\n")[0]
                listes[titre] = bloc
                self.assertRegex(bloc, r"\n  Source: https://", titre)
                refs = re.findall(r"\[(\d+)\]", bloc)
                self.assertTrue(refs, titre)
                for n in refs:
                    self.assertGreater(len(textes[n].strip()), 100, f"{titre}, texte {n}")

        uv = re.search(r"UV_VERSION: (\S+)", build_installer.lire(".github", "workflows", "release.yml"))[1]
        autres = {f"uv {uv}", "Microsoft Edge WebView2 Loader", "Rust standard library"}
        self.assertLessEqual(autres, set(listes), "relance python tools/third_party_licenses.py")
        rust = set(listes) - autres
        verrou = {f"{n} {v}" for n, v in re.findall(r'(?m)^name = "(.+)"\nversion = "(.+)"',
                                                    build_installer.lire("app", "Cargo.lock"))}
        self.assertEqual(rust - verrou, set(), "relance python tools/third_party_licenses.py")
        self.assertGreater(len(rust), 150)
        for n in ("alloc-stdlib", "selectors", "webview2-com", "webview2-com-macros", "webview2-com-sys"):
            self.assertTrue(any(t.startswith(n + " ") and "\n  Authors: " in b for t, b in listes.items()), n)

    def test_notes_avec_les_deux_langues(self):
        notes = build_installer.notes()
        self.assertIn("## ⭐ Highlights", notes)
        self.assertIn("## ⭐ À retenir", notes)
        self.assertGreaterEqual(len(re.findall(r"(?m)^- \*\*", notes)), 6)

    def test_versions_figees(self):
        """Mêmes paquets que requirements.txt, avec une version exacte sauf torch."""
        with open(os.path.join(ROOT, "installer", "versions.txt"), encoding="utf-8") as f:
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
                    e = components.empreinte(os.path.join(site, nom, "a.py"))
                    ecrire(f"{nom}-1.0.dist-info/RECORD", f"{nom}/a.py,sha256={e},5\n{nom}-1.0.dist-info/RECORD,,\n")
            ecrire("change/a.py", "x = 2")
            os.remove(os.path.join(site, "manquant", "a.py"))
            self.assertEqual(components.abimes(site), ["change", "manquant", "sans_liste"])


if __name__ == "__main__":
    unittest.main()
