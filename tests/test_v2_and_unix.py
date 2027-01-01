"""Tests de l'architecture v2 (GQA, Weight Tying, QK-Norm) et du socle Linux/macOS."""

import contextlib
import hashlib
import io
import os
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "installer"))

from model import CacheKV, ConfigModele, WishAI_BPE, config_depuis_dict
from core import checkpoints as ckpt_mod
from core import hardware as hw
import exporter
import model_manager as gm
import sft_train


def _modele_v2(block_size=16, qk_norm=True):
    torch.manual_seed(7)
    cfg = ConfigModele(
        vocab_size=64, n_embd=32, n_head=4, n_layer=2,
        block_size=block_size, dropout=0.0, arch_version=2, qk_norm=qk_norm,
    )
    return WishAI_BPE(cfg)


class TestArchitectureV2(unittest.TestCase):
    def test_v2_active_gqa_weight_tying_qk_norm_et_sans_masque_causal(self):
        m = _modele_v2()
        self.assertEqual(m.cfg.n_kv_head, 2)
        self.assertTrue(m.cfg.weight_tying)
        self.assertTrue(m.cfg.qk_norm)
        self.assertIs(m.tete_lm.weight, m.token_embedding.weight)
        self.assertIsNotNone(m.blocs[0].attention.q_norm)
        self.assertIsNotNone(m.blocs[0].attention.k_norm)
        self.assertFalse(hasattr(m.blocs[0].attention, "masque_causal"))

        # Forward + backward + AdamW
        opt = hw.creer_adamw(m, lr=1e-3, device="cpu")
        x = torch.randint(0, 64, (2, 12))
        y = torch.randint(0, 64, (2, 12))
        _, perte = m(x, y)
        self.assertTrue(torch.isfinite(perte).item())
        perte.backward()
        opt.step()

    def test_v2_cache_kv_gqa_et_fusion_eval_identiques(self):
        m = _modele_v2().eval()
        idx = torch.randint(0, 64, (2, 12))
        ref, _ = m(idx)

        m.activer_fusion_eval(True)
        with torch.inference_mode():
            fus, _ = m(idx)
            torch.testing.assert_close(fus, ref, atol=1e-5, rtol=1e-5)

            cache = CacheKV(len(m.blocs), 2, m.cfg.n_kv_head, 16, 8)
            debut, _ = m(idx[:, :5], cache=cache)
            suite = [m(idx[:, i:i + 1], cache=cache)[0] for i in range(5, 12)]
            torch.testing.assert_close(torch.cat((debut, *suite), dim=1), ref, atol=1e-5, rtol=1e-5)
            # Le cache KV GQA ne stocke que n_kv_head=2 têtes au lieu de 4 (-50 % VRAM)
            self.assertEqual(cache.k.shape[2], 2)

            # Génération au-delà de block_size
            gen = m.generer(idx[:1, :6], 20, top_p=0.9, penalite=1.1)
            self.assertEqual(gen.shape, (1, 26))

    def test_v2_sauvegarde_safetensors_weight_tying_et_rechargement(self):
        m = _modele_v2()
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                ckpt_mod.sauvegarder_modele_final(
                    tmp, os.path.join(tmp, "checkpoint.pt"), "v2-test", {"preset": "NANO"},
                    m, "cpu", 32, 4, 2, 16, 0.0, 64, sum(p.numel() for p in m.parameters()),
                    {"iteration_courante": 5}, val_loss_finale=1.8,
                )
            lu = ckpt_mod.charger_modele_dossier(tmp, map_location="cpu", en_fp32=True)
            arch = lu["architecture"]
            self.assertEqual(arch["arch_version"], 2)
            self.assertEqual(arch["n_kv_head"], 2)
            self.assertTrue(arch["weight_tying"])
            self.assertTrue(arch["qk_norm"])

            m2 = WishAI_BPE(config_depuis_dict(arch))
            m2.load_state_dict(lu["modele_state"], assign=True)
            self.assertIs(m2.tete_lm.weight, m2.token_embedding.weight)

    def test_v2_redimensionnement_sft_preserve_weight_tying(self):
        m = _modele_v2()
        arch = {
            "vocab_size": 64, "n_embd": 32, "n_head": 4, "n_kv_head": 2,
            "n_layer": 2, "block_size": 16, "dropout": 0.0,
            "arch_version": 2, "weight_tying": True, "qk_norm": True,
        }
        tok = type("T", (), {"taille_vocab": 68})()
        m_sft, cfg_sft = sft_train._redimensionner_si_besoin(arch, m.state_dict(), tok, "cpu")
        self.assertTrue(cfg_sft.weight_tying)
        self.assertIs(m_sft.tete_lm.weight, m_sft.token_embedding.weight)
        self.assertEqual(m_sft.token_embedding.weight.shape, (68, 32))
        self.assertTrue(torch.equal(m_sft.token_embedding.weight[:64], m.token_embedding.weight))

    def test_v2_export_onnx_et_garde_gguf(self):
        import numpy as np
        import onnxruntime

        m = _modele_v2().eval()
        with tempfile.TemporaryDirectory() as tmp:
            onnx_path = os.path.join(tmp, "v2.onnx")
            exporter.exporter_onnx(m, onnx_path, "fp32")
            sess = onnxruntime.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
            x = torch.randint(0, 64, (1, 10), dtype=torch.long)
            with torch.inference_mode():
                attendu = m(x)[0].numpy()
            obtenu = sess.run(None, {"input_ids": x.numpy()})[0]
            self.assertTrue(np.allclose(attendu, obtenu, atol=1e-4))

            # GGUF llama refuse proprement QK-Norm
            with self.assertRaises(ValueError):
                exporter.exporter_gguf(m, tmp, os.path.join(tmp, "v2.gguf"), "f16")

        # GQA sans QK-Norm s'exporte en GGUF proprement
        cfg_gqa = ConfigModele(vocab_size=64, n_embd=32, n_head=4, n_kv_head=2,
                               n_layer=1, block_size=16, weight_tying=True, qk_norm=False)
        m_gqa = WishAI_BPE(cfg_gqa).eval()
        with tempfile.TemporaryDirectory() as tmp:
            gguf_path = os.path.join(tmp, "gqa.gguf")
            exporter.exporter_gguf(m_gqa, tmp, gguf_path, "f16")
            self.assertTrue(os.path.isfile(gguf_path))


class TestSocleUnixEtPackaging(unittest.TestCase):
    def test_corbeille_unix_freedesktop_cree_files_et_trashinfo(self):
        with tempfile.TemporaryDirectory() as tmp:
            xdg = os.path.join(tmp, "xdg")
            cible = os.path.join(tmp, "mon-ia")
            os.makedirs(cible)
            with open(os.path.join(cible, "modele.safetensors"), "wb") as f:
                f.write(b"abc")
            with patch.dict(os.environ, {"XDG_DATA_HOME": xdg}), patch.object(gm.sys, "platform", "linux"):
                gm._corbeille_unix(cible)
            self.assertFalse(os.path.exists(cible))
            self.assertTrue(os.path.isdir(os.path.join(xdg, "Trash", "files", "mon-ia")))
            info = os.path.join(xdg, "Trash", "info", "mon-ia.trashinfo")
            self.assertTrue(os.path.isfile(info))
            with open(info, encoding="utf-8") as f:
                contenu = f.read()
            self.assertIn("[Trash Info]", contenu)
            self.assertIn("DeletionDate=", contenu)

    def test_mps_bf16_verifie_version_macos(self):
        with patch.object(hw.sys, "platform", "darwin"):
            with patch.object(hw.platform, "mac_ver", return_value=("14.6.1", ("", "", ""), "arm64")):
                self.assertTrue(hw._mps_bf16_supporte())
            with patch.object(hw.platform, "mac_ver", return_value=("13.5", ("", "", ""), "arm64")):
                self.assertFalse(hw._mps_bf16_supporte())

    def test_build_unix_archive_droits_lf_et_sha256(self):
        import build_unix
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                archive, sha_path = build_unix.construire("linux", "x86_64", dossier_sortie=tmp)
            self.assertTrue(os.path.isfile(archive))
            self.assertTrue(os.path.isfile(sha_path))

            # Empreinte SHA-256 cohérente
            with open(archive, "rb") as f:
                h = hashlib.sha256(f.read()).hexdigest()
            with open(sha_path, encoding="utf-8") as f:
                self.assertTrue(f.read().startswith(h + "  "))

            # Scripts exécutables 0755 et fins de ligne LF pures (aucun CRLF)
            with tarfile.open(archive, "r:gz") as tf:
                membres = {m.name.split("/", 1)[1]: m for m in tf.getmembers() if "/" in m.name}
                self.assertIn("installer/install.sh", membres)
                self.assertIn("wishai", membres)
                self.assertNotIn("wishai.bat", membres)
                self.assertEqual(membres["installer/install.sh"].mode & 0o777, 0o755)
                self.assertEqual(membres["wishai"].mode & 0o777, 0o755)
                brut = tf.extractfile(membres["installer/install.sh"]).read()
                self.assertNotIn(b"\r\n", brut)


if __name__ == "__main__":
    unittest.main()
