import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import model_manager as gm  # noqa: E402
from core import fiche  # noqa: E402


def _poser(dossier, **fichiers):
    os.makedirs(dossier)
    for nom, contenu in fichiers.items():
        with open(os.path.join(dossier, nom.replace("__", ".")), "w", encoding="utf-8") as f:
            f.write(contenu)


class TestFiche(unittest.TestCase):
    def test_ia_de_wishai_signee_et_ia_d_ailleurs_gardee(self):
        with tempfile.TemporaryDirectory() as racine, mock.patch.object(gm, "MODELES", os.path.join(racine, "model")):
            os.makedirs(os.path.join(racine, "data"))
            with open(os.path.join(racine, "data", "CREDITS.md"), "w", encoding="utf-8") as f:
                f.write("- Wikipedia : licence cc-by-sa-3.0\n- Autre source : licence mit\n")
            log = json.dumps({"hyperparams": {"n_embd": 8, "nb_params": 100}, "textes": "wikipedia.txt"})
            _poser(os.path.join(gm.MODELES, "a-moi"), modele__pt="x", log_active__json=log)
            _poser(os.path.join(gm.MODELES, "ailleurs"), modele__pt="x")
            vus = {m["nom"]: m["wishai"] for m in gm.lister()}
            self.assertEqual(vus, {"a-moi": True, "ailleurs": False})
            with open(os.path.join(gm.MODELES, "a-moi", fiche.NOM), encoding="utf-8") as f:
                d = json.load(f)
            self.assertEqual((d["signature"], d["donnees"], d["credits"]),
                             (fiche.SIGNATURE, "wikipedia.txt", ["Wikipedia : licence cc-by-sa-3.0"]))
            self.assertFalse(os.path.exists(os.path.join(gm.MODELES, "ailleurs", fiche.NOM)))
            with self.assertRaises(ValueError):
                gm.supprimer("ailleurs")
            self.assertTrue(os.path.isdir(os.path.join(gm.MODELES, "ailleurs")))

    def test_credits_par_fichier_et_base_avant_l_affinage(self):
        import downloader
        with tempfile.TemporaryDirectory() as racine:
            model = os.path.join(racine, "model")
            os.makedirs(os.path.join(racine, "data"))
            with open(os.path.join(racine, "data", "CREDITS.md"), "w", encoding="utf-8") as f:
                f.write("- mC4 Français : licence odc-by · c4_francais.txt (téléchargé le 01/01/2027)\n"
                        "- Wikipedia Anglais : licence cc-by-sa-3.0 (téléchargé le 25/12/2026)\n")
            self.assertEqual(downloader.slug_source(downloader.SOURCES["fr_mc4"]["nom"]), "c4_francais")
            _poser(os.path.join(model, "z-base"), log_active__json=json.dumps(
                {"hyperparams": {"n_embd": 8}, "textes": "c4_francais.txt, wikipedia_anglais.txt"}))
            _poser(os.path.join(model, "a-sft"), log_active__json=json.dumps(
                {"hyperparams": {"n_embd": 8}, "mode": "sft", "dataset": "example.json", "modele_base": "z-base"}))
            fiche.ecrire(os.path.join(model, "a-sft"), racine)
            with open(os.path.join(model, "a-sft", fiche.NOM), encoding="utf-8") as f:
                self.assertEqual(len(json.load(f)["credits"]), 2)

    def test_un_data_txt_lie_a_une_source_ne_la_vide_pas(self):
        import downloader
        with tempfile.TemporaryDirectory() as data, mock.patch.object(downloader, "DATA_ROOT", data):
            sources = os.path.join(data, "en", "sources")
            os.makedirs(sources)
            for nom, texte in (("a.txt", "a" * 500), ("b.txt", "b" * 50)):
                with open(os.path.join(sources, nom), "w", encoding="utf-8") as f:
                    f.write(texte)
            os.link(os.path.join(sources, "a.txt"), os.path.join(data, "en", "data.txt"))
            downloader._combiner_et_copier(["en_wiki"])
            self.assertEqual([os.path.getsize(os.path.join(sources, n)) for n in ("a.txt", "b.txt")], [500, 50])
            self.assertEqual(os.path.getsize(os.path.join(data, "en", "data.txt")), 550)

    def test_un_nom_pris_par_un_dossier_d_ailleurs_est_refuse(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        import app_api
        import cli
        with tempfile.TemporaryDirectory() as racine, mock.patch.object(gm, "MODELES", racine):
            _poser(os.path.join(racine, "x"), config__json="{}", model__safetensors="poids")
            for demande in (lambda: cli.nouveau("x"), lambda: app_api.premier_modele({"nom": "x"})):
                with mock.patch.object(app_api, "_libre"), self.assertRaisesRegex(ValueError, "x"):
                    demande()
            self.assertEqual(sorted(os.listdir(os.path.join(racine, "x"))), ["config.json", "model.safetensors"])


if __name__ == "__main__":
    unittest.main()
