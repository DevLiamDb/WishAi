"""Génération : cache KV, top-p, pénalité de répétition, arrêt de fin."""
import os
import sys
import unittest

import torch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from model import ConfigModele, WishAI_BPE, filtrer_logits  # noqa: E402


def petit_modele(block_size=16):
    torch.manual_seed(0)
    return WishAI_BPE(ConfigModele(vocab_size=50, n_embd=32, n_head=4, n_layer=2,
                                   block_size=block_size)).eval()


class TestCache(unittest.TestCase):
    def test_cache_egal_au_calcul_complet(self):
        modele, idx = petit_modele(), torch.randint(0, 50, (2, 12))
        with torch.no_grad():
            complet, _ = modele(idx)
            cache = [None] * len(modele.blocs)
            debut, _ = modele(idx[:, :5], cache=cache)
            suite = [modele(idx[:, i:i + 1], cache=cache)[0] for i in range(5, 12)]
        torch.testing.assert_close(torch.cat((debut, *suite), dim=1), complet)

    def test_depasse_block_size(self):
        modele = petit_modele(block_size=8)
        with torch.no_grad():
            sortie = modele.generer(torch.randint(0, 50, (1, 20)), 40, top_p=0.9, penalite=1.1)
        self.assertEqual(sortie.shape, (1, 60))

    def test_arret_sur_fin(self):
        modele, idx = petit_modele(), torch.tensor([[1, 2, 3]])
        with torch.no_grad():
            fin = next(modele.flux(idx, 1, top_p=1e-6)).item()
            self.assertEqual(list(modele.flux(idx, 5, top_p=1e-6, fin=fin)), [])


class TestFiltre(unittest.TestCase):
    logits = torch.tensor([[2.0, 1.0, -1.0, 0.5]])
    rien = torch.empty((1, 0), dtype=torch.long)

    def test_neutre(self):
        torch.testing.assert_close(filtrer_logits(self.logits, torch.tensor([[0]])), self.logits)

    def test_top_p_minuscule_garde_le_meilleur(self):
        garde = torch.isfinite(filtrer_logits(self.logits, self.rien, top_p=1e-6))
        self.assertEqual(garde.tolist(), [[True, False, False, False]])

    def test_penalite(self):
        r = filtrer_logits(self.logits, torch.tensor([[0, 2, 0]]), penalite=2.0)
        self.assertEqual(r.tolist(), [[1.0, 1.0, -2.0, 0.5]])
        r = filtrer_logits(self.logits, torch.tensor([[0]]), penalite=2.0, fin=0)
        self.assertEqual(r.tolist(), self.logits.tolist())


if __name__ == "__main__":
    unittest.main()
