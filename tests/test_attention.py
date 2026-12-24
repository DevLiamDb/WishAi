"""L'attention SDPA doit donner le même résultat que le calcul écrit à la main."""

import os
import sys
import unittest

import torch
from torch.nn import functional as F

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from model import AttentionMultiTetes, ConfigModele, appliquer_rope, precomputer_rope  # noqa: E402


class TestAttentionSDPA(unittest.TestCase):
    def test_meme_resultat_que_le_calcul_manuel(self):
        torch.manual_seed(0)
        cfg = ConfigModele(vocab_size=10, n_embd=64, n_head=4, n_layer=1, block_size=32)
        att = AttentionMultiTetes(cfg).eval()
        x = torch.randn(2, 20, 64)
        cos, sin = precomputer_rope(16, 32)
        cos, sin = cos[:20], sin[:20]

        q, k, v = (w(x).view(2, 20, 4, 16).transpose(1, 2) for w in (att.wq, att.wk, att.wv))
        q, k = appliquer_rope(q, cos, sin), appliquer_rope(k, cos, sin)
        scores = (q @ k.transpose(-2, -1) * 16 ** -0.5).masked_fill(att.masque_causal[:20, :20] == 0, float("-inf"))
        attendu = att.proj_sortie((F.softmax(scores, dim=-1) @ v).transpose(1, 2).reshape(2, 20, 64))

        with torch.no_grad():
            self.assertTrue(torch.allclose(att(x, cos, sin), attendu, atol=1e-5))


class TestVerdict(unittest.TestCase):
    MINI = dict(n_embd=384, n_layer=10, block_size=256, batch_size=4)

    def test_niveaux(self):
        from core.verdict import verdict
        self.assertEqual(verdict(**self.MINI, gpu=(4096, 4000), ram_pct=40)["niveau"], "vert")
        self.assertEqual(verdict(**self.MINI, gpu=(4096, 700), ram_pct=40)["niveau"], "jaune")
        self.assertEqual(verdict(**self.MINI, gpu=(4096, 4000), ram_pct=90)["niveau"], "jaune")
        self.assertEqual(verdict(**self.MINI, gpu=(1024, 1000), ram_pct=40)["niveau"], "rouge")
        self.assertEqual(verdict(**self.MINI, gpu=(), ram_pct=40)["niveau"], "jaune")

    def test_compte_des_parametres(self):
        from core.verdict import compter_params
        from model import WishAI_BPE
        modele = WishAI_BPE(ConfigModele(vocab_size=100, n_embd=64, n_head=4, n_layer=2, block_size=16))
        self.assertEqual(compter_params(64, 2, 100), sum(p.numel() for p in modele.parameters()))


class TestLotSFT(unittest.TestCase):
    def test_lot_reduit_quand_la_carte_est_petite(self):
        from core.verdict import batch_sft
        gpu = (4096, 3900)
        self.assertEqual(batch_sft(384, 10, 256, gpu=gpu, ram_pct=40), 16)
        self.assertLess(batch_sft(512, 12, 512, gpu=gpu, ram_pct=40), 16)


if __name__ == "__main__":
    unittest.main()
