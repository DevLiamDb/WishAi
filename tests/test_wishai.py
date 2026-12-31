"""
Tests de base pour WishAI -- pas de mock, vrais fichiers temporaires,
vrai modele (minuscule) sur CPU. Aucun telechargement, aucun GPU requis.

Lancer depuis la racine du projet :
    python -m unittest discover -s tests

Couvre : aller-retour du tokenizer BPE, detection de changement de dataset,
validite du cache d'encodage, mini-batches, forward / sauvegarde-chargement /
generation du modele, et une verification de compilation des scripts.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import torch

from tokenizer import TokenizerBPE, signature_dataset, tokenizer_a_jour
from model import ConfigModele, WishAI_BPE
from core import data_pipeline

TEXTE = (
    "le chat noir dort sur le canape et le chat gris regarde la fenetre "
    "the black cat sleeps on the couch and the grey cat watches the window "
) * 60


def _silencieux(fonction, *args, **kwargs):
    """Les scripts du projet sont bavards (barres de progression, emojis) :
    on masque leur sortie pour garder celle des tests lisible."""
    with contextlib.redirect_stdout(io.StringIO()):
        return fonction(*args, **kwargs)


def _tokenizer_entraine(vocab_size=80):
    tok = TokenizerBPE()
    _silencieux(tok.entrainer, TEXTE, vocab_size=vocab_size)
    return tok


class TestTokenizer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tok = _tokenizer_entraine()

    def test_encode_decode_round_trip(self):
        phrase = "le chat noir dort sur le canape"
        ids = self.tok.encoder(phrase)
        self.assertTrue(ids)
        self.assertEqual(self.tok.decoder(ids), phrase)

    def test_bpe_compresses_text(self):
        """Apres entrainement, il y a moins de tokens que de caracteres."""
        phrase = "the black cat sleeps on the couch"
        self.assertLess(len(self.tok.encoder(phrase)), len(phrase))

    def test_vocab_never_exceeds_target(self):
        self.assertLessEqual(self.tok.taille_vocab, 80)

    def test_all_ids_are_known(self):
        for i in self.tok.encoder("le chat gris regarde la fenetre"):
            self.assertIn(i, self.tok.id_vers_token)

    def test_save_and_load_give_same_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "tokenizer.json")
            _silencieux(self.tok.sauvegarder, chemin)
            autre = TokenizerBPE()
            _silencieux(autre.charger, chemin)

        phrase = "le chat noir et the grey cat"
        self.assertEqual(autre.encoder(phrase), self.tok.encoder(phrase))
        self.assertEqual(autre.taille_vocab, self.tok.taille_vocab)

    def test_encoder_dataset_matches_encoder(self):
        """Le chemin rapide (dataset entier) doit donner les memes ids que
        l'encodage mot par mot."""
        texte = "le chat noir dort sur le canape"
        self.assertEqual(_silencieux(self.tok.encoder_dataset, texte), self.tok.encoder(texte))


class TestDatasetChangeDetection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.fichier = os.path.join(self.tmp, "donnees.txt")
        with open(self.fichier, "w", encoding="utf-8") as f:
            f.write(TEXTE)
        self.source = {"type": "dossier", "chemin": self.tmp, "fichiers": [self.fichier]}
        self.chemin_tok = os.path.join(self.tmp, "tokenizer.json")

    def test_signature_is_stable(self):
        self.assertEqual(signature_dataset(self.source), signature_dataset(self.source))

    def test_signature_changes_when_file_size_changes(self):
        avant = signature_dataset(self.source)
        with open(self.fichier, "a", encoding="utf-8") as f:
            f.write("du texte en plus")
        self.assertNotEqual(avant, signature_dataset(self.source))

    def test_signature_changes_when_vocab_size_changes(self):
        self.assertNotEqual(signature_dataset(self.source, 4000), signature_dataset(self.source, 8000))

    def test_missing_tokenizer_is_not_up_to_date(self):
        a_jour, _ = tokenizer_a_jour(self.chemin_tok, self.source)
        self.assertFalse(a_jour)

    def test_tokenizer_up_to_date_then_stale_after_dataset_change(self):
        tok = _tokenizer_entraine()
        _silencieux(tok.sauvegarder, self.chemin_tok, dataset_sig=signature_dataset(self.source))
        self.assertTrue(tokenizer_a_jour(self.chemin_tok, self.source)[0])

        with open(self.fichier, "a", encoding="utf-8") as f:
            f.write(" nouvelles donnees ajoutees par l'utilisateur")
        self.assertFalse(tokenizer_a_jour(self.chemin_tok, self.source)[0])

    def test_unreadable_tokenizer_triggers_retraining(self):
        with open(self.chemin_tok, "w", encoding="utf-8") as f:
            f.write("{ pas du json")
        self.assertFalse(tokenizer_a_jour(self.chemin_tok, self.source)[0])


class TestDataPipeline(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "system"))
        self.fichier = os.path.join(self.root, "a.txt")
        with open(self.fichier, "w", encoding="utf-8") as f:
            f.write("bonjour")
        self.cache = os.path.join(self.root, "cache.pt")
        self.source = {"type": "dossier", "chemin": self.root, "fichiers": [self.fichier]}

    def _touch(self, chemin, decalage_s):
        t = time.time() + decalage_s
        os.utime(chemin, (t, t))

    def test_missing_cache_is_invalid(self):
        self.assertFalse(data_pipeline.cache_valide(self.cache, self.root, self.source))

    def test_cache_newer_than_data_is_valid(self):
        torch.save(torch.arange(10), self.cache)
        self._touch(self.cache, +10)
        self.assertTrue(data_pipeline.cache_valide(self.cache, self.root, self.source))

    def test_cache_older_than_data_is_invalid(self):
        """Un utilisateur qui ajoute ou modifie ses .txt doit declencher un reencodage."""
        torch.save(torch.arange(10), self.cache)
        self._touch(self.cache, -10)
        self.assertFalse(data_pipeline.cache_valide(self.cache, self.root, self.source))

    def test_cache_older_than_tokenizer_is_invalid(self):
        torch.save(torch.arange(10), self.cache)
        self._touch(self.cache, -10)
        self._touch(self.fichier, -100)
        tok_file = os.path.join(self.root, "system", "tokenizer.json")
        with open(tok_file, "w", encoding="utf-8") as f:
            json.dump({}, f)
        self.assertFalse(data_pipeline.cache_valide(self.cache, self.root, self.source))

    def test_get_batch_shapes_and_one_step_shift(self):
        donnees = torch.arange(1000, dtype=torch.int32)
        x, y = data_pipeline.get_batch(donnees, donnees, block_size=16, batch_size=4, device="cpu", split="train")
        self.assertEqual(tuple(x.shape), (4, 16))
        self.assertEqual(tuple(y.shape), (4, 16))
        # la cible est l'entree decalee d'un cran : y[t] == x[t] + 1 sur cette suite
        self.assertTrue(torch.equal(y, x + 1))
        self.assertEqual(x.dtype, torch.long)


def _petit_modele(**surcharges):
    params = dict(vocab_size=50, n_embd=32, n_head=4, n_layer=2, block_size=16, dropout=0.0)
    params.update(surcharges)
    torch.manual_seed(0)
    return WishAI_BPE(ConfigModele(**params)).eval()


class TestModel(unittest.TestCase):
    def test_forward_shape(self):
        modele = _petit_modele()
        idx = torch.randint(0, 50, (3, 10))
        logits, perte = modele(idx)
        self.assertEqual(tuple(logits.shape), (3, 10, 50))
        self.assertIsNone(perte)

    def test_initial_loss_is_near_uniform(self):
        """Poids initialises petits -> perte proche de ln(vocab), sinon
        l'initialisation est cassee."""
        modele = _petit_modele()
        idx = torch.randint(0, 50, (8, 16))
        _, perte = modele(idx, idx)
        self.assertAlmostEqual(perte.item(), torch.log(torch.tensor(50.0)).item(), delta=0.5)

    def test_model_is_causal(self):
        """Changer un token du futur ne doit pas changer les logits du passe."""
        modele = _petit_modele()
        a = torch.randint(0, 50, (1, 12))
        b = a.clone()
        b[0, 8:] = (b[0, 8:] + 7) % 50
        with torch.no_grad():
            la, _ = modele(a)
            lb, _ = modele(b)
        self.assertTrue(torch.allclose(la[:, :8], lb[:, :8], atol=1e-5))
        self.assertFalse(torch.allclose(la[:, 8:], lb[:, 8:], atol=1e-5))

    def test_a_few_steps_reduce_loss_on_a_tiny_batch(self):
        modele = _petit_modele().train()
        optim = torch.optim.AdamW(modele.parameters(), lr=3e-3)
        idx = torch.randint(0, 50, (4, 16))
        _, avant = modele(idx, idx)
        for _ in range(40):
            _, perte = modele(idx, idx)
            optim.zero_grad()
            perte.backward()
            optim.step()
        self.assertLess(perte.item(), avant.item())

    def test_generation_length_and_range(self):
        modele = _petit_modele()
        debut = torch.zeros((1, 3), dtype=torch.long)
        with torch.no_grad():
            sortie = modele.generer(debut, max_nouveaux_tokens=20, temperature=1.0)
        self.assertEqual(tuple(sortie.shape), (1, 23))
        self.assertTrue(((sortie >= 0) & (sortie < 50)).all())

    def test_generation_beyond_block_size(self):
        """Le contexte est tronque a block_size : generer plus long ne doit pas planter."""
        modele = _petit_modele(block_size=8)
        debut = torch.zeros((1, 4), dtype=torch.long)
        with torch.no_grad():
            sortie = modele.generer(debut, max_nouveaux_tokens=30)
        self.assertEqual(sortie.shape[1], 34)

    def test_save_and_load_state_dict_gives_identical_logits(self):
        modele = _petit_modele()
        idx = torch.randint(0, 50, (2, 10))
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "modele.pt")
            torch.save(modele.state_dict(), chemin)
            autre = WishAI_BPE(modele.cfg).eval()
            autre.load_state_dict(torch.load(chemin, weights_only=True))
        with torch.no_grad():
            self.assertTrue(torch.allclose(modele(idx)[0], autre(idx)[0], atol=1e-6))

    def test_safetensors_round_trip(self):
        from safetensors.torch import load_file, save_file

        modele = _petit_modele()
        # tete_lm et token_embedding ne partagent pas leurs poids ici : pas de conflit de partage
        etat = {k: v.contiguous() for k, v in modele.state_dict().items()}
        with tempfile.TemporaryDirectory() as tmp:
            chemin = os.path.join(tmp, "modele.safetensors")
            save_file(etat, chemin)
            recharge = load_file(chemin)
        for nom, tenseur in etat.items():
            self.assertTrue(torch.equal(tenseur, recharge[nom]), nom)


class TestSourceCompiles(unittest.TestCase):
    def test_all_python_files_compile(self):
        """Filet de securite apres une modification : une faute de syntaxe
        dans un script ne doit pas attendre le prochain lancement pour se voir."""
        fichiers = [
            os.path.join(ROOT, n) for n in os.listdir(ROOT) if n.endswith(".py")
        ]
        for dossier in ("scripts", "src"):
            for racine, dirs, noms in os.walk(os.path.join(ROOT, dossier)):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                fichiers += [os.path.join(racine, n) for n in noms if n.endswith(".py")]

        self.assertTrue(fichiers)
        for chemin in fichiers:
            with open(chemin, "r", encoding="utf-8") as f:
                source = f.read()
            try:
                compile(source, chemin, "exec")
            except SyntaxError as exc:
                self.fail(f"{os.path.relpath(chemin, ROOT)} : {exc}")


class TestCliDonnees(unittest.TestCase):
    def test_licences_respectees(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import cli
        perso = {s["id"]: s for s in cli.toutes_les_sources("perso")}
        self.assertFalse(perso["en_books3"]["telechargeable"])
        self.assertFalse(any(s["telechargeable"] and s["classe"] == "nc" for s in cli.toutes_les_sources("commercial")))
        self.assertNotIn("\n", cli.propre("a\nb | c"))


class TestCliDownload(unittest.TestCase):
    def test_refus_puis_commande_lancee(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import cli
        from core import licenses
        appels = []
        lancer, noter = cli.lancer, licenses.noter_credit
        cli.lancer = lambda script, args, en_json, **env: appels.append(args) or 0
        licenses.noter_credit = lambda *a: None          # ne pas écrire dans data/
        try:
            sortie = io.StringIO()
            with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
                self.assertEqual(cli.main(["download", "en_books3"]), 1)
                self.assertEqual(cli.main(["download", "fr_wiki", "--mo", "5"]), 0)
        finally:
            cli.lancer, licenses.noter_credit = lancer, noter
        self.assertEqual(len(appels), 1)
        self.assertEqual(appels[0][:4], ["--download", "fr_wiki", "--mo", "5"])


class TestConsoleEtWish(unittest.TestCase):
    def test_console_stream_flush_et_prompts(self):
        import console
        avant = console.lang
        try:
            console.lang = "en"
            buf = io.StringIO()
            flux = console.Stream(buf)
            flux.write("  Choix [N] > ")
            flux.flush()
            self.assertEqual(buf.getvalue(), "  Choice [N] > ")
            self.assertEqual(console.translate("  Appuie sur Entree quand tu as fini... "), "  Press Enter when you are done... ")
        finally:
            console.lang = avant

    def test_chat_terminal_refuse_pendant_entrainement(self):
        from unittest import mock
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import chat
        from core import locks
        with mock.patch.object(locks, "entrainement_en_cours", return_value=True), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                chat.mode_terminal()
            self.assertEqual(cm.exception.code, 1)

    @unittest.skipUnless(os.name == "nt", "Windows")
    def test_wish_bat_code_retour(self):
        import subprocess
        r = subprocess.run(["cmd", "/c", os.path.join(ROOT, "wish.bat"), "export", "__inexistant__", "gguf-f16"],
                           cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
