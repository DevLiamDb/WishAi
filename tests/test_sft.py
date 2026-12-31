"""Tests unitaires pour le module SFT (Supervised Fine-Tuning) de WishAI."""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import torch

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "src")
for _p in (SRC_DIR,):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from model import WishAI_BPE, ConfigModele
from tokenizer import TokenizerBPE
import sft_pipeline
import sft_train


def _mini_tokenizer():
    tok = TokenizerBPE()
    tok.entrainer(
        "bonjour comment vas tu je vais bien merci beaucoup la france paris "
        "intelligence artificielle reseau neurones apprendre repondre question",
        vocab_size=80,
    )
    tok.ajouter_tokens_speciaux(sft_pipeline.SPECIAL_TOKENS)
    return tok


class TestArretDemande(unittest.TestCase):
    def test_demande_pendant_le_chargement(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "sft_stop")
            with mock.patch.object(sft_train, "FICHIER_STOP", chemin):
                sft_train._oublier_vieil_arret()          # rien à effacer : pas d'erreur
                open(chemin, "w").close()
                sft_train._oublier_vieil_arret()
                self.assertTrue(os.path.exists(chemin))
                os.utime(chemin, (0, 0))                  # reste d'un ancien lancement
                sft_train._oublier_vieil_arret()
                self.assertFalse(os.path.exists(chemin))


class TestSFTPipeline(unittest.TestCase):
    def setUp(self):
        self.tok = _mini_tokenizer()

    def test_next_token_shift_and_prompt_masking(self):
        """input_ids et labels doivent être décalés de 1 token et le prompt masqué."""
        prompt = "bonjour comment"
        response = "je vais bien"
        block_size = 32

        x, y, tronque = sft_pipeline.construire_exemple(self.tok, prompt, response, block_size)
        self.assertFalse(tronque)
        self.assertEqual(len(x), block_size)
        self.assertEqual(len(y), block_size)

        id_prompt   = self.tok.token_vers_id["<|prompt|>"]
        id_response = self.tok.token_vers_id["<|response|>"]
        id_end      = self.tok.token_vers_id["<|end|>"]
        id_pad      = self.tok.token_vers_id["<|pad|>"]

        ids_p = self.tok.encoder(prompt)
        ids_r = self.tok.encoder(response)

        # x commence par <|prompt|> <prompt> <|response|> <response>
        expected_x = [id_prompt] + ids_p + [id_response] + ids_r
        self.assertEqual(x[:len(expected_x)], expected_x)
        # Padding après la séquence
        self.assertTrue(all(t == id_pad for t in x[len(expected_x):]))

        # À la position de <|response|>, le label doit être le 1er token de la réponse
        pos_resp = x.index(id_response)
        self.assertTrue(all(lbl == sft_pipeline.IGNORE_INDEX for lbl in y[:pos_resp]))
        self.assertEqual(y[pos_resp:pos_resp + len(ids_r) + 1], ids_r + [id_end])
        # Padding masqué aussi
        self.assertTrue(all(lbl == sft_pipeline.IGNORE_INDEX for lbl in y[pos_resp + len(ids_r) + 1:]))

    def test_newlines_in_prompt_and_response_match_spaces(self):
        x1, y1, _ = sft_pipeline.construire_exemple(self.tok, "bonjour\ncomment", "je\nvais", 32)
        x2, y2, _ = sft_pipeline.construire_exemple(self.tok, "bonjour comment", "je vais", 32)
        self.assertEqual(x1, x2)
        self.assertEqual(y1, y2)

    def test_overlong_prompt_is_skipped_instead_of_causing_nan(self):
        exemples = [
            ("bonjour " * 40, "merci"),   # prompt bien plus long que block_size=12
            ("bonjour", "merci"),         # exemple valide
        ]
        inputs, labels = sft_pipeline.construire_dataset(self.tok, exemples, block_size=12)
        self.assertEqual(inputs.shape, (1, 12))
        self.assertTrue((labels != sft_pipeline.IGNORE_INDEX).any().item())

    def test_mixed_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "mix.json")
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump([{"prompt": "a", "response": "b"}, {"text": "seul"}], f)
            with self.assertRaisesRegex(ValueError, "mélange"):
                sft_pipeline.lire_dataset(chemin)

    def test_load_example_dataset(self):
        chemin = os.path.join(ROOT, "examples", "example.json")
        exemples = sft_pipeline.charger_dataset_instructions(chemin)
        self.assertGreaterEqual(len(exemples), 5)
        for p, r in exemples:
            self.assertTrue(p and r)

    def test_load_invalid_dataset_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as f:
                json.dump({"not": "a list"}, f)
            with self.assertRaises(ValueError):
                sft_pipeline.charger_dataset_instructions(bad)


class TestSFTTraining(unittest.TestCase):
    def test_resize_embeddings_preserves_pretrained_weights(self):
        tok = TokenizerBPE()
        tok.entrainer("bonjour comment vas tu merci beaucoup", vocab_size=40)
        ancien_vocab = tok.taille_vocab

        cfg = ConfigModele(vocab_size=ancien_vocab, n_embd=32, n_head=2, n_layer=1, block_size=24)
        base = WishAI_BPE(cfg)
        arch = {
            "vocab_size": ancien_vocab, "n_embd": 32, "n_head": 2,
            "n_layer": 1, "block_size": 24, "dropout": 0.0,
        }
        state = {k: v.clone() for k, v in base.state_dict().items()}

        ajoutes = tok.ajouter_tokens_speciaux(sft_pipeline.SPECIAL_TOKENS)
        self.assertEqual(ajoutes, 4)

        modele_sft, cfg_sft = sft_train._redimensionner_si_besoin(arch, state, tok, "cpu")
        self.assertEqual(cfg_sft.vocab_size, ancien_vocab + 4)
        self.assertTrue(torch.equal(
            modele_sft.token_embedding.weight[:ancien_vocab],
            state["token_embedding.weight"],
        ))
        self.assertTrue(torch.equal(
            modele_sft.tete_lm.weight[:ancien_vocab],
            state["tete_lm.weight"],
        ))

    def test_sft_steps_reduce_loss_without_nan(self):
        torch.manual_seed(42)
        tok = _mini_tokenizer()
        exemples = [
            ("bonjour comment", "je vais bien"),
            ("la france", "paris merci"),
        ]
        inputs, labels = sft_pipeline.construire_dataset(tok, exemples, block_size=24)
        cfg = ConfigModele(vocab_size=tok.taille_vocab, n_embd=32, n_head=2, n_layer=1, block_size=24)
        modele = WishAI_BPE(cfg)
        opt = torch.optim.AdamW(modele.parameters(), lr=1e-2)

        modele.train()
        _, loss_init = modele(inputs, labels)
        for _ in range(15):
            _, loss = modele(inputs, labels)
            self.assertTrue(torch.isfinite(loss).item())
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
            opt.step()
        _, loss_fin = modele(inputs, labels)
        self.assertLess(loss_fin.item(), loss_init.item())

    def test_cosine_lr_schedule(self):
        lr_start = sft_train._get_lr(0, 100, 1e-4)
        lr_peak  = sft_train._get_lr(5, 100, 1e-4)
        lr_end   = sft_train._get_lr(100, 100, 1e-4)
        self.assertLess(lr_start, lr_peak)
        self.assertAlmostEqual(lr_peak, 1e-4, places=6)
        self.assertAlmostEqual(lr_end, 1e-5, places=6)

    def test_arret_auto_possible_sur_un_budget_court(self):
        # english_basics : 225 exemples d'entraînement, batch 16 → 120 étapes.
        self.assertEqual(sft_train._etapes_auto(225, 16), 120)
        self.assertEqual(sft_train.PATIENCE_SFT, 5)
        self.assertLess(sft_train._min_etapes_sft(120), 120)
        self.assertFalse(sft_train.arret_sft_auto(5, 20, 120))
        self.assertTrue(sft_train.arret_sft_auto(5, 30, 120))
        self.assertFalse(sft_train.arret_sft_auto(4, 80, 120))
        self.assertFalse(sft_train.arret_sft_auto(5, 100, 2000))
        self.assertTrue(sft_train.arret_sft_auto(5, 200, 2000))


class TestJournalOccupe(unittest.TestCase):
    def test_fichier_ouvert_par_la_page(self):
        import json, tempfile, threading
        import sft_train
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "log.json")
            sft_train._ecrire_json_atomique(chemin, {"n": 1})
            lecteur = open(chemin, encoding="utf-8")
            threading.Timer(0.3, lecteur.close).start()
            sft_train._ecrire_json_atomique(chemin, {"n": 2})
            lecteur.close()
            with open(chemin, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"n": 2})


if __name__ == "__main__":
    unittest.main()
