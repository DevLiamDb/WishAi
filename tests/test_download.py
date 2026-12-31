import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "installer"))
import components
import downloader

TEXTES = [f"Phrase numéro {i} assez longue pour être gardée." for i in range(30)]
TEXTES[3::5] = ["court"] * len(TEXTES[3::5])      # des exemples écartés avant la coupure


def coupe(apres):
    yield from TEXTES[:apres]
    raise ConnectionError("connection reset")


class TestCoupure(unittest.TestCase):
    def test_ni_doublon_ni_trou(self):
        flux = iter([coupe(17), iter(TEXTES)])
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(downloader, "_charger_dataset_hf", lambda src: next(flux)), \
                mock.patch.object(downloader, "_extraire_texte", lambda ex, src: ex), \
                mock.patch.object(downloader, "log_telechargement"), \
                mock.patch.object(downloader, "log"), \
                mock.patch.object(downloader.time, "sleep"):
            sortie = os.path.join(d, "t.txt")
            downloader.telecharger_hf({"hf_path": "essai", "nom": "essai"}, sortie, 10**6)
            with open(sortie, encoding="utf-8") as f:
                ecrit = f.read().split("\n\n")[:-1]
        self.assertEqual(ecrit, [downloader.nettoyer_texte(t) for t in TEXTES if len(t) >= 20])


class TestIncomplet(unittest.TestCase):
    """Un flux qui casse ne doit jamais passer pour un téléchargement réussi."""

    def telecharger(self, sortie, flux):
        with mock.patch.object(downloader, "_charger_dataset_hf", lambda src: flux()), \
                mock.patch.object(downloader, "_extraire_texte", lambda ex, src: ex), \
                mock.patch.object(downloader, "log_telechargement"), \
                mock.patch.object(downloader, "log"), \
                mock.patch.object(downloader.time, "sleep"):
            return downloader.telecharger_hf({"hf_path": "essai", "nom": "essai"}, sortie, 10**6)

    def test_echec_signale_et_ancien_fichier_garde(self):
        def casse():
            yield TEXTES[0]
            raise TimeoutError("The read operation timed out")   # pas un « connection reset »
        with tempfile.TemporaryDirectory() as d:
            sortie = os.path.join(d, "t.txt")
            with open(sortie, "w", encoding="utf-8") as f:
                f.write("ancien")
            self.assertFalse(self.telecharger(sortie, casse))
            with open(sortie, encoding="utf-8") as f:
                self.assertEqual(f.read(), "ancien")
            self.assertEqual(os.listdir(d), ["t.txt"])

    def test_ajouter_sans_copier_l_ancien(self):
        with tempfile.TemporaryDirectory() as d:
            sortie = os.path.join(d, "t.txt")
            with open(sortie, "w", encoding="utf-8") as f:
                f.write("ancien\n")
            with downloader._fichier_sur(sortie, "a") as f:
                f.write("été\n")
                f.flush()
                self.assertLess(os.path.getsize(sortie + ".part"), os.path.getsize(sortie))
            with open(sortie, encoding="utf-8") as f:
                self.assertEqual(f.read(), "ancien\nété\n")
            self.assertEqual(os.listdir(d), ["t.txt"])

    def test_ajouter_disque_plein(self):
        def plein(source, cible, taille):
            cible.write(source.read(3))
            raise OSError(28, "No space left on device")
        with tempfile.TemporaryDirectory() as d:
            sortie = os.path.join(d, "t.txt")
            with open(sortie, "w", encoding="utf-8") as f:
                f.write("ancien")
            with mock.patch.object(downloader.shutil, "copyfileobj", plein), self.assertRaises(OSError):
                with downloader._fichier_sur(sortie, "a") as f:
                    f.write("nouveau")
            with open(sortie, encoding="utf-8") as f:
                self.assertEqual(f.read(), "ancien")
            self.assertEqual(os.listdir(d), ["t.txt"])

    def test_erreur_passagere_reprise(self):
        def casse():
            yield TEXTES[0]
            raise RuntimeError("Server disconnected without sending a response.")
        flux = iter([casse(), iter(TEXTES[:3])])
        with tempfile.TemporaryDirectory() as d:
            sortie = os.path.join(d, "t.txt")
            self.assertTrue(self.telecharger(sortie, lambda: next(flux)))
            with open(sortie, encoding="utf-8") as f:
                self.assertEqual(f.read().count("\n\n"), 3)

    def test_common_crawl_bot_en_echec(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(downloader, "get_liste_wet", lambda: ["a", "b"]), \
                mock.patch.object(downloader, "bot_cc", lambda a: None if a[0] == "a" else ["x" * 300]), \
                mock.patch.object(downloader, "TEMP_DIR", os.path.join(d, "temp")):
            sortie = os.path.join(d, "cc.txt")
            self.assertFalse(downloader.telecharger_common_crawl(sortie, None, 10**6))
            self.assertFalse(os.path.exists(sortie))

    def test_nettoyer_texte_garde_ecritures_et_symboles(self):
        ligne = "Привет мир 日本語 مرحبا — x + y = z et prix 10$ pour tester le filtre proprement."
        propre = downloader.nettoyer_texte(ligne)
        for morceau in ("Привет", "日本語", "مرحبا", "+", "=", "$"):
            self.assertIn(morceau, propre)


class TestVisualCpp(unittest.TestCase):
    def test_message_et_arret_sans_autre_telechargement(self):
        essais = []
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(components, "JOURNAL", os.path.join(d, "journal.log")), \
                mock.patch.object(components, "installer", lambda uv, moteur, *o: essais.append(moteur) or 0), \
                mock.patch.object(components, "lancer", lambda commande: 1), \
                mock.patch.object(components, "runtime_absent", lambda: True), \
                mock.patch.object(components, "abimes", lambda site: []), \
                mock.patch.object(components, "ecrire") as ecrire:
            self.assertEqual(components.main("uv", "fr"), 1)
        self.assertEqual(essais, ["auto"])
        self.assertIn("vc_redist", str(ecrire.call_args_list))


if __name__ == "__main__":
    unittest.main()
