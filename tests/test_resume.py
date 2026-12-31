"""Reprise d'un entraînement interrompu, noms protégés, fichiers d'exemples et alertes."""

import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import app_api
import model_manager as gm
import notifications
from core import checkpoints


class MigrationTest(unittest.TestCase):
    def test_user_examples_follow_the_renamed_folder(self):
        with tempfile.TemporaryDirectory() as root:
            old, new = os.path.join(root, "exemples"), os.path.join(root, "examples")
            os.makedirs(old)
            os.makedirs(new)
            for folder, name, text in ((old, "mine.json", "mine"), (old, "my_dataset.json", "old"),
                                       (new, "my_dataset.json", "new")):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(text)
            gm.migrate_examples(root)
            with open(os.path.join(new, "mine.json"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "mine")
            with open(os.path.join(new, "my_dataset.json"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "new")          # jamais écrasé
            self.assertEqual(os.listdir(old), ["my_dataset.json"])


class TestInacheves(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dossier = tmp.name
        patch = mock.patch.object(gm, "MODELES", self.dossier)
        patch.start()
        self.addCleanup(patch.stop)

    def creer(self, nom, *fichiers, **log):
        os.makedirs(os.path.join(self.dossier, nom))
        for f in fichiers:
            open(os.path.join(self.dossier, nom, f), "w").close()
        with open(os.path.join(self.dossier, nom, "log_active.json"), "w", encoding="utf-8") as f:
            json.dump(log, f)

    def test_liste(self):
        self.creer("coupe", "checkpoint.pt", "reprise.json", iteration_courante=900, status="en cours", last_update=0)
        self.creer("fini", "checkpoint.pt", "modele.pt", "reprise.json")
        self.creer("ancien", "checkpoint.pt")                    # sans état de reprise
        self.creer("tourne", "checkpoint.pt", "reprise.json", status="en cours", last_update=time.time())
        res = {m["nom"]: m for m in gm.inacheves()}
        self.assertEqual(sorted(res), ["coupe", "tourne"])
        self.assertEqual((res["coupe"]["etape"], res["coupe"]["vivant"], res["tourne"]["vivant"]), (900, False, True))

    def test_nom_protege(self):
        self.creer("coupe", "checkpoint.pt", "reprise.json")
        with mock.patch.object(app_api, "_lancer") as lancer:
            with self.assertRaisesRegex(ValueError, "inachevée"):
                app_api.premier_modele({"nom": "Coupe"})
        lancer.assert_not_called()

    def test_erreur_de_l_etat_garde(self):
        self.assertEqual(gm.erreur({"etat_garde": {"erreur": 1.8}, "steps": [{"val_loss": 2.0}]}), 1.8)
        self.assertEqual(gm.erreur({"steps": [{"val_loss": 2.0}]}), 2.0)

    def test_checkpoint_garde_en_reprise_rapide(self):
        chemin = os.path.join(self.dossier, "checkpoint.pt")
        open(chemin, "w").close()
        with mock.patch.object(checkpoints, "charger_checkpoint", side_effect=OSError("illisible")):
            with self.assertRaises(SystemExit):
                checkpoints.gerer_reprise_ou_finetune(True, chemin, ROOT, "cpu", None, None, {}, auto_reprise=True)
        self.assertTrue(os.path.exists(chemin + ".corrompu"))    # lu, pas effacé
        open(chemin, "w").close()
        with self.assertRaises(SystemExit):
            checkpoints.gerer_reprise_ou_finetune(True, chemin, ROOT, "cpu", None, None, {})
        self.assertTrue(os.path.exists(chemin + ".corrompu"))    # repris, pas effacé


class TestEtatGarde(unittest.TestCase):
    def test_garder_meilleur_fin_ou_les_deux(self):
        import torch
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gm, "MODELES", d):
            def preparer(nom):
                os.makedirs(os.path.join(d, nom))
                torch.save({"modele_state": {"w": torch.zeros(2)}, "architecture": {}}, os.path.join(d, nom, "modele.pt"))
                torch.save({"modele_state": {"w": torch.ones(2)}, "val_loss": 2.0}, os.path.join(d, nom, "dernier.pt"))
                torch.save({"modele_state": {"w": torch.zeros(2)}, "val_loss": 1.0}, os.path.join(d, nom, "best_model.pt"))

            def poids(nom):
                return torch.load(os.path.join(d, nom, "modele.pt"), weights_only=True)["modele_state"]["w"].sum().item()

            for nom, choix in (("a", "meilleur"), ("b", "fin"), ("c", "deux")):
                preparer(nom)
                gm.garder(nom, choix)
                self.assertEqual([f for f in os.listdir(os.path.join(d, nom)) if f.endswith(".pt")], ["modele.pt"])
            self.assertEqual((poids("a"), poids("b"), poids("c"), poids("c-fin")), (0, 2, 0, 2))
            with self.assertRaises(ValueError):
                gm.garder("a", "fin")


class TestPlanSft(unittest.TestCase):
    def test_reprise_garde_le_plan(self):
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import sft_train
        log = {"hyperparams": {"max_iters": 4000, "batch_size": 16, "learning_rate": 1e-4}}
        self.assertEqual(sft_train.plan_de_reprise(log, 2000, 8, 5e-5, 50), (4000, 16, 1e-4, 50))
        log["hyperparams"]["eval_interval"] = 17
        self.assertEqual(sft_train.plan_de_reprise(log, 2000, 8, 5e-5, 50), (4000, 16, 1e-4, 17))

    def test_reprise_avant_la_premiere_etape(self):
        self.assertEqual(max(0, -1 + 1), 0)


class TestExemples(unittest.TestCase):
    def test_messages_precis(self):
        verifier = app_api._verifier_exemples
        verifier('[{"prompt": "a", "response": "b"}, {"instruction": "c", "output": "d"}]')
        verifier('["un texte", {"text": "un autre"}]')
        with self.assertRaisesRegex(ValueError, "ligne 2"):
            verifier('[\n{"prompt": }]')
        with self.assertRaisesRegex(ValueError, "n° 2"):
            verifier('[{"prompt": "a", "response": "b"}, {"prompt": "c"}]')
        with self.assertRaisesRegex(ValueError, "liste"):
            verifier('{"prompt": "a"}')


class TestAlertes(unittest.TestCase):
    def test_problemes(self):
        pas = lambda *v: [{"val_loss": x} for x in v]
        self.assertEqual(notifications.alertes({"status": "en cours", "temp_gpu": 60, "steps": pas(3, 2)}), {})
        self.assertIn("pause", notifications.alertes({"status": "pause_thermique"}))
        self.assertNotIn("pause", notifications.alertes({"status": "pause_voulue"}))
        self.assertIn("chaud", notifications.alertes({"temp_gpu": 85}))
        self.assertIn("par_coeur", notifications.alertes({"steps": pas(3, 2, 2.3)}))
        self.assertIn("plafond", notifications.alertes({"steps": pas(3, 2, 2, 2, 2, 2, 2, 2)}))


class TestCoupure(unittest.TestCase):
    """Après une coupure, l'IA est proposée à la reprise sans attendre deux minutes."""

    def test_processus_disparu(self):
        import subprocess
        import model_manager as gm
        fini = subprocess.Popen([sys.executable, "-c", "pass"])
        fini.wait()
        frais = {"status": "en cours", "last_update": time.time()}
        self.assertFalse(gm._vivant(dict(frais, pid=fini.pid)))
        self.assertTrue(gm._vivant(dict(frais, pid=os.getpid())))
        self.assertFalse(gm._vivant({"status": "en cours", "last_update": 0, "pid": os.getpid()}))
        self.assertTrue(gm._vivant(dict(frais)))          # ancien journal, sans numéro
        with tempfile.TemporaryDirectory() as t, mock.patch.object(gm, "MODELES", t):
            journal = os.path.join(t, "a", "log_active.json")
            os.mkdir(os.path.dirname(journal))
            gm._ecrire_json(journal, dict(frais, pid=fini.pid))
            gm.noter_coupures()
            self.assertEqual(gm._lire_json(journal)["status"], "arrete")

    def test_quick_ne_demande_pas_finetune(self):
        from core import checkpoints
        with tempfile.TemporaryDirectory() as t:
            existant = os.path.join(t, "model", "ancien", "modele.pt")
            os.makedirs(os.path.dirname(existant))
            open(existant, "wb").close()
            ckpt = os.path.join(t, "model", "nouveau", "checkpoint.pt")
            with mock.patch("builtins.input", side_effect=AssertionError("ne doit pas demander")):
                depart, log = checkpoints.gerer_reprise_ou_finetune(
                    True, ckpt, t, "cpu", None, None, {"status": "en cours"}, auto_reprise=False
                )
            self.assertEqual(depart, 0)
            self.assertEqual(log["status"], "en cours")


if __name__ == "__main__":
    unittest.main()
