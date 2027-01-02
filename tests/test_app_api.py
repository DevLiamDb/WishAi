"""Actions de l'application : liste des exemples et création d'une IA."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import app_api
import word_map


class TestDatasets(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dossier = tmp.name
        patch = mock.patch.object(app_api, "DATASETS", self.dossier)
        patch.start()
        self.addCleanup(patch.stop)

    def ecrire(self, nom, contenu):
        with open(os.path.join(self.dossier, nom), "w", encoding="utf-8") as f:
            f.write(contenu)

    def test_infos(self):
        paires = [{"prompt": f"q{i}", "response": "r"} for i in range(5)]
        self.ecrire("qa.json", json.dumps(paires))
        self.ecrire("alpaca.json", json.dumps([{"instruction": "a", "output": "b"}]))
        self.ecrire("texte.txt", "un\n\ndeux\n\n")
        self.ecrire("casse.json", "{")
        self.ecrire(app_api.MES_EXEMPLES, json.dumps(paires))
        d = app_api.datasets()
        self.assertEqual(len(d["fichiers"]), 5)
        self.assertEqual((d["infos"]["qa.json"]["nombre"], d["infos"]["qa.json"]["genre"]), (5, "qa"))
        self.assertEqual(len(d["infos"]["qa.json"]["apercu"]), 3)
        self.assertNotIn("exemples", d["infos"]["qa.json"])
        self.assertEqual(d["infos"]["alpaca.json"]["genre"], "qa")
        self.assertEqual((d["infos"]["texte.txt"]["nombre"], d["infos"]["texte.txt"]["genre"]), (2, "texte"))
        self.assertIsNone(d["infos"]["casse.json"])
        self.assertEqual(d["infos"][app_api.MES_EXEMPLES]["exemples"], paires)


class TestCreation(unittest.TestCase):
    def creer(self, nom, **options):
        with mock.patch.object(app_api.gm, "lister", return_value=[{"nom": "quick"}]), \
             mock.patch.object(app_api, "_verdict_premier", return_value=None), \
             mock.patch.object(app_api, "_lancer") as lancer:
            app_api.premier_modele({"nom": nom, **options})
        return lancer.call_args.kwargs

    def test_nom_transmis(self):
        self.assertEqual(self.creer("mon-ia"), {"WISHAI_NOM": "mon-ia", "WISHAI_TAILLE": "MINI"})

    def test_taille_et_textes(self):
        with mock.patch.object(app_api.estimation, "sources", return_value=[{"fichier": "data/a.txt", "mo": 1}]):
            env = self.creer("x", taille="SMALL", donnees="data/a.txt")
            self.assertEqual(env["WISHAI_TAILLE"], "SMALL")
            self.assertTrue(env["WISHAI_DONNEES"].endswith("a.txt"))
            for faux in ({"taille": "ENORME"}, {"donnees": "../secret.txt"}):
                with self.assertRaises(ValueError):
                    self.creer("y", **faux)

    def test_couleur(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(app_api.gm, "MODELES", d):
            self.creer("mon-ia", teinte=278)
            self.assertEqual(app_api.gm.teinte("mon-ia"), 278)
            self.creer("sans")
            self.assertIsNone(app_api.gm.teinte("sans"))
            for mauvaise in (5, "278", True, 278.0, [278]):
                with self.assertRaises(ValueError, msg=mauvaise):
                    self.creer("autre", teinte=mauvaise)
            self.assertFalse(os.path.exists(os.path.join(d, "autre")))

    def test_noms_refuses(self):
        for nom in ("Quick", "../x", "", None):          # vide : « quick », déjà pris ici
            with self.assertRaises(ValueError, msg=nom):
                self.creer(nom)


class TestCarteDesMots(unittest.TestCase):
    def test_voisins(self):
        import numpy as np
        p = np.array([[1, 0], [.9, .1], [0, 1], [.1, .9]], dtype="float32")
        proches, scores = word_map.voisins(p, 2)
        self.assertEqual([v[0] for v in proches], [1, 0, 3, 2])
        self.assertTrue(all(a >= b for a, b in scores))

    def test_niveaux(self):
        self.assertEqual(word_map.niveaux([[.9, .1], [.5, .3], [.2, .15]]), [[3, 1], [3, 2], [2, 1]])

    def test_mots_entiers(self):
        vocab = {"ing</w>": 0, "Mom</w>": 1, "mom</w>": 2, "th": 3, "été</w>": 4, "12</w>": 5, "a</w>": 6, "Letâs</w>": 7}
        compte = Counter({"mom": 90, "Mom": 50, "été": 60, "Letâs": 70})
        self.assertEqual(word_map._mots_entiers(vocab, compte), [("mom", 2), ("été", 4)])
        self.assertEqual(len(word_map._mots_entiers(vocab, Counter())), 3)     # texte absent : on garde tout

    def test_groupes_separes(self):
        import numpy as np
        rng = np.random.default_rng(0)
        centres = np.eye(3, 16) * 6
        poids = np.concatenate([c + rng.normal(size=(30, 16)) for c in centres]).astype("float32")
        y = word_map.placer(poids)
        self.assertEqual(y.shape, (90, 2))
        self.assertTrue(np.isfinite(y).all() and np.abs(y).max() <= 1.0001)
        self.assertTrue(np.array_equal(y, word_map.placer(poids)))       # toujours la même carte
        groupe, noms = word_map.grouper(y, poids, 3)
        self.assertEqual([len(set(groupe[i:i + 30])) for i in (0, 30, 60)], [1, 1, 1])
        self.assertEqual((len(set(groupe)), len(noms)), (3, 3))
        # Un mot isolé rejoint un groupe au lieu d'en former un tout seul
        seul = np.concatenate([y, [[9, 9]]])
        groupe, noms = word_map.grouper(seul, np.concatenate([poids, poids[:1]]), 4)
        self.assertGreater(min(groupe.count(g) for g in set(groupe)), 1)
        self.assertEqual(set(groupe), set(range(len(noms))))

    def test_ia_inconnue(self):
        for nom in ("../x", "", None):
            with self.assertRaises(ValueError):
                word_map.carte({"nom": nom})


class TestChat(unittest.TestCase):
    def test_refuse_pendant_entrainement(self):
        train = mock.Mock()
        train.poll.return_value = None
        with mock.patch.dict(app_api._taches, {"train": train}, clear=True), \
                mock.patch.object(app_api.locks, "entrainement_en_cours", return_value=False), \
                mock.patch.object(app_api, "_lancer") as lancer:
            with self.assertRaises(ValueError) as leve:
                app_api.chat({"nom": "x"})
        self.assertIn("entraînement est en cours", str(leve.exception))
        lancer.assert_not_called()

        with mock.patch.dict(app_api._taches, {}, clear=True), \
                mock.patch.object(app_api.locks, "entrainement_en_cours", return_value=True), \
                mock.patch.object(app_api, "_lancer") as lancer:
            with self.assertRaises(ValueError) as leve:
                app_api.chat()
        self.assertIn("entraînement est en cours", str(leve.exception))
        lancer.assert_not_called()


class TestWizardTetes(unittest.TestCase):
    def test_rope_exige_tete_paire(self):
        from core import config_wizard as w
        self.assertTrue(w.tete_compatible(64, 4))          # head size 16
        self.assertFalse(w.tete_compatible(66, 2))         # head size 33, impair
        self.assertFalse(w.tete_compatible(64, 3))         # 64 n'est pas divisible
        self.assertEqual(w.tetes_valides(64), [1, 2, 4, 8, 16])
        self.assertEqual(w.tetes_valides(96), [1, 2, 4, 8, 12, 16])
        self.assertNotIn(12, w.tetes_valides(128))         # 128 % 12 != 0
        self.assertEqual(w.tetes_valides(66), [1])         # 2 têtes → taille 33


class TestArrierePlan(unittest.TestCase):
    def test_serveur_sans_torch(self):
        """Le serveur reste ouvert pendant tout l'entraînement : torch lui coûterait 450 Mo."""
        code = "import sys, app_api; app_api.modeles(); app_api.statut(); sys.exit('torch' in sys.modules)"
        src = os.path.dirname(os.path.abspath(app_api.__file__))
        self.assertEqual(subprocess.run([sys.executable, "-c", code], cwd=src).returncode, 0)

    def test_ferme_seulement_le_chat(self):
        chat, train = mock.Mock(), mock.Mock()
        chat.poll.return_value = train.poll.return_value = None
        with mock.patch.dict(app_api._taches, {"chat": chat, "train": train}, clear=True), \
                mock.patch.object(app_api, "_tuer") as tuer:
            app_api.arriere_plan()
        tuer.assert_called_once_with(chat)


class TestEstimation(unittest.TestCase):
    def test_durees(self):
        from core import estimation as e
        self.assertEqual(e.etapes("MINI", 0), e.ETAPES_MIN)
        self.assertEqual(e.etapes("MINI", 4096 * 1000), 3000)
        self.assertTrue(25 <= e.minutes("MINI", 49) <= 35)          # le réglage qui durait 30 min
        self.assertLess(e.minutes("MINI", 10), e.minutes("MINI", 100))
        self.assertLess(e.minutes("MINI", 100, facteur=2), e.minutes("MINI", 100))

    def test_sources_sans_copies(self):
        from core import estimation as e
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "data", "en"))
            for chemin, n in (("data/data.txt", 200_000), ("data/en/copie.txt", 200_000),
                              ("data/en/autre.txt", 300_000), ("data/petit.txt", 10)):
                with open(os.path.join(d, chemin), "w") as f:
                    f.write("a" * n)
            self.assertEqual([s["fichier"] for s in e.sources(d)], ["data/data.txt", "data/en/autre.txt"])


class TestAvance(unittest.TestCase):
    def test_reglages(self):
        from core import estimation as e
        bon = {c: e.PRESETS["MINI"][c] for c in e.BORNES}
        self.assertEqual(e.valider(dict(bon, secret=1)), bon)
        for faux in ({"n_layer": 999}, {"n_layer": 2.5}, {"n_head": "6"}, {"n_embd": 512, "n_head": 12}, {"dropout": False}):
            with self.assertRaises(ValueError):
                e.valider(dict(bon, **faux))

    def test_duree_selon_reglages(self):
        from core import estimation as e
        mini = e.PRESETS["MINI"]
        self.assertEqual(e.minutes(dict(mini), 49), e.minutes("MINI", 49))
        self.assertGreater(e.minutes(mini, 49, lectures=10), e.minutes(mini, 49, lectures=1))
        self.assertLess(e.debit(dict(mini, n_layer=16, n_embd=768)), e.debit("MEDIUM"))

    def test_estimer(self):
        from core import estimation as e
        bon = {c: e.PRESETS["SMALL"][c] for c in e.BORNES}
        with mock.patch.object(app_api.vd, "carte_graphique", return_value=(4000, 4000)):
            r = app_api.estimer({"reglages": bon, "lectures": 5})
        self.assertGreater(r["minutes"], 0)
        self.assertEqual(r["params"], e.parametres("SMALL"))
        with self.assertRaises(ValueError):
            app_api.estimer({"reglages": bon, "lectures": 1000})


class TestLicences(unittest.TestCase):
    def test_usage(self):
        from core import licenses as l
        t = {"a": "mit", "b": "cc-by-sa-4.0", "c": "cc-by-nc-4.0"}
        self.assertEqual([l.categorie(x) for x in t.values()], ["libre", "partage", "nc"])
        self.assertTrue(l.autorisee("c", "perso", t))
        self.assertFalse(l.autorisee("c", "commercial", t))
        self.assertFalse(l.autorisee("inconnue", "perso", t))

    def test_sources_retirees(self):
        from core import licenses as l
        for cle in ("en_books3", "fr_cc", "lit_bookcorpus"):
            self.assertNotIn(cle, l.table())


class TestTextes(unittest.TestCase):
    def test_liste_et_suppression(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "data", "en"))
            for chemin in ("data/en/a.txt", "secret.txt"):
                with open(os.path.join(d, chemin), "w") as f:
                    f.write("x")
            with mock.patch.object(app_api, "ROOT", d), mock.patch.object(app_api, "_en_cours", return_value=False):
                self.assertEqual([f["fichier"] for f in app_api.textes()["fichiers"]], ["data/en/a.txt"])
                for faux in ("secret.txt", "data/../secret.txt", ""):
                    with self.assertRaises(ValueError):
                        app_api.supprimer_texte({"fichier": faux})
                app_api.supprimer_texte({"fichier": "data/en/a.txt"})
                self.assertEqual(app_api.textes()["fichiers"], [])
                self.assertTrue(os.path.exists(os.path.join(d, "secret.txt")))


class TestCombinaison(unittest.TestCase):
    def test_sans_questions(self):
        import io, contextlib, downloader
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "en", "sources"))
            for nom, n in (("a", 3000), ("b", 1000)):
                with open(os.path.join(d, "en", "sources", nom + ".txt"), "w") as f:
                    f.write(nom * n)
            with open(os.path.join(d, "data.txt"), "w") as f:
                f.write("mes textes")
            with mock.patch.object(downloader, "DATA_ROOT", d), \
                 mock.patch("builtins.input", side_effect=EOFError), contextlib.redirect_stdout(io.StringIO()):
                downloader.combiner_sources("en", auto=True)
            with open(os.path.join(d, "en", "data.txt")) as f:
                self.assertEqual(f.read(), "a" * 3000 + "b" * 1000)
            with open(os.path.join(d, "data.txt")) as f:
                self.assertEqual(f.read(), "mes textes")


class TestPause(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        train = mock.Mock()
        train.poll.return_value = None
        for p in (mock.patch.object(app_api, "SYS", tmp.name), mock.patch.object(app_api, "_genre", "sft"),
                  mock.patch.object(app_api, "_arret_demande", False),
                  mock.patch.dict(app_api._taches, {"train": train}, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def test_pause_puis_reprise(self):
        app_api.pause()
        self.assertTrue(app_api.statut()["pause_voulue"])
        app_api.reprendre()
        self.assertFalse(app_api.statut()["pause_voulue"])

    def test_arreter_leve_la_pause(self):
        app_api.pause()
        app_api.arreter()
        self.assertFalse(app_api._pause_voulue())

    def test_rien_a_mettre_en_pause(self):
        app_api._taches.clear()
        with self.assertRaises(ValueError):
            app_api.pause()


class TestAttente(unittest.TestCase):
    def test_la_pause_ne_compte_pas(self):
        from core import protection_runtime as prot
        with tempfile.TemporaryDirectory() as d:
            fichier, journal, log = os.path.join(d, "pause"), os.path.join(d, "log.json"), {"status": "en cours"}
            open(fichier, "w").close()
            vus = []
            attendre = prot.time.sleep

            def dormir(_):
                attendre(0.05)                      # l'horloge de Windows avance par pas de 15 ms
                with open(journal, encoding="utf-8") as f:
                    vus.append(json.load(f)["status"])
                os.remove(fichier)
            with mock.patch.object(prot, "FICHIER_PAUSE", fichier), mock.patch.object(prot, "temps_pause", 0.0), \
                    mock.patch.object(prot.time, "sleep", dormir), mock.patch("builtins.print"):
                prot._attendre_reprise(log, journal)
                self.assertGreater(prot.temps_pause, 0)
                open(fichier, "w").close()
                os.utime(fichier, (0, 0))               # reste d'un ancien entraînement
                self.assertFalse(prot._pause_demandee())
            self.assertEqual((vus, log["status"]), (["pause_voulue"], "en cours"))


class TestArret(unittest.TestCase):
    """« Arrêter » pendant une création : l'IA doit être enregistrée quand c'est possible."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sys, self.modeles = os.path.join(tmp.name, "system"), os.path.join(tmp.name, "model")
        os.makedirs(os.path.join(self.sys, "logs"))
        os.makedirs(os.path.join(self.modeles, "ia"))
        self.p = mock.Mock(pid=1)
        self.p.poll.return_value = None
        for cible, nom, valeur in ((app_api, "SYS", self.sys), (app_api.gm, "MODELES", self.modeles),
                                   (app_api, "_taches", {"train": self.p}), (app_api, "_genre", "premier"),
                                   (app_api, "_nom", "ia"), (app_api, "_arret_demande", False),
                                   (app_api, "_dossier_neuf", True)):
            patch = mock.patch.object(cible, nom, valeur)
            patch.start()
            self.addCleanup(patch.stop)

    def ecrire(self, chemin, texte):
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(texte)

    def etat(self, journal, commande="run"):
        self.ecrire(os.path.join(self.sys, "logs", "app_train.log"), journal)
        self.ecrire(os.path.join(self.sys, "control.json"), json.dumps({"commande": commande}))

    def test_en_plein_apprentissage(self):
        self.etat("ENTRAÎNEMENT EN COURS")
        with mock.patch.object(app_api, "_tuer") as tuer, mock.patch.object(app_api.threading, "Thread") as fil:
            app_api.arreter()
        self.assertTrue(os.path.exists(os.path.join(self.sys, "stop")))
        fil.return_value.start.assert_called_once()
        tuer.assert_not_called()
        self.assertTrue(app_api.statut()["arret"])

    def test_rien_a_enregistrer(self):
        expire = app_api.subprocess.TimeoutExpired("x", 0)
        for journal, commande in (("TOKENIZER", "run"), ("ENTRAÎNEMENT EN COURS", "arret_critique"),
                                  ("ENTRAÎNEMENT EN COURS\nARRET CRITIQUE", "run")):
            self.etat(journal, commande)
            self.p.wait.side_effect = [expire, 0]
            with mock.patch.object(app_api, "_tuer") as tuer, mock.patch.object(app_api.gm, "supprimer") as jeter:
                app_api.arreter()
            tuer.assert_called_once()
            jeter.assert_called_once_with("ia")

    def test_garde_ce_qui_a_servi(self):
        dossier = os.path.join(self.modeles, "ia")
        self.ecrire(os.path.join(dossier, "best_model.pt"), "")
        self.ecrire(os.path.join(dossier, "log_active.json"), json.dumps({"status": "en cours"}))
        self.p.wait.side_effect = app_api.subprocess.TimeoutExpired("x", 0)
        with mock.patch.object(app_api, "_tuer"), mock.patch.object(app_api.gm, "supprimer") as jeter:
            app_api._forcer_arret(self.p, "ia")
        jeter.assert_not_called()
        with open(os.path.join(dossier, "log_active.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["status"], "arrete")

    def test_pause(self):
        for commande, attendu in (("run", False), ("pause", True), ("arret_critique", True)):
            self.etat("", commande)
            self.assertEqual(app_api.statut()["pause"], attendu, commande)


if __name__ == "__main__":
    unittest.main()
