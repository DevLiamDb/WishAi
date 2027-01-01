"""Tests de la couche matérielle (src/core/hardware.py) et des optimisations PyTorch."""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from model import CacheKV, ConfigModele, RMSNorm, WishAI_BPE, appliquer_rope, precomputer_rope
from core import checkpoints as ckpt_mod
from core import hardware as hw
from core import data_pipeline as dp
import downloader
import exporter
import protection
import sft_pipeline as sp
import word_map


def _petit_modele(grad_checkpoint=False):
    cfg = ConfigModele(vocab_size=64, n_embd=32, n_head=4, n_layer=2, block_size=16, dropout=0.0)
    torch.manual_seed(42)
    return WishAI_BPE(cfg, grad_checkpoint=grad_checkpoint)


class TestOptimisationsModele(unittest.TestCase):
    def test_rmsnorm_identique_a_la_formule_manuelle(self):
        norm = RMSNorm(32, eps=1e-6)
        with torch.no_grad():
            norm.weight.copy_(torch.linspace(0.5, 1.5, 32))
        x = torch.randn(2, 8, 32)
        y_natif = norm(x)
        y_manuel = norm.weight * x * x.pow(2).mean(-1, keepdim=True).add(norm.eps).rsqrt()
        self.assertTrue(torch.allclose(y_natif, y_manuel, atol=1e-5))
        self.assertEqual(list(norm.state_dict().keys()), ["weight"])

    def test_eco_vram_gradient_checkpointing_equivaut_au_normal(self):
        m_ref = _petit_modele(grad_checkpoint=False)
        m_eco = _petit_modele(grad_checkpoint=True)
        m_eco.load_state_dict(m_ref.state_dict())

        x = torch.randint(0, 64, (2, 12))
        y = torch.randint(0, 64, (2, 12))

        _, perte_ref = m_ref(x, y)
        perte_ref.backward()

        _, perte_eco = m_eco(x, y)
        perte_eco.backward()

        self.assertTrue(torch.allclose(perte_ref, perte_eco, atol=1e-5))
        for (n1, p1), (n2, p2) in zip(m_ref.named_parameters(), m_eco.named_parameters()):
            self.assertEqual(n1, n2)
            self.assertIsNotNone(p2.grad)
            self.assertTrue(torch.allclose(p1.grad, p2.grad, atol=1e-4), f"grad différent sur {n1}")

        # En inférence avec cache KV, grad_checkpoint ne doit pas interférer
        m_eco.eval()
        with torch.inference_mode():
            out = m_eco.generer(x[:1, :4], max_nouveaux_tokens=5)
        self.assertEqual(out.shape, (1, 9))

    def test_rope_conserve_bfloat16_sans_upcast_fp32(self):
        cos, sin = precomputer_rope(16, 32)
        q = torch.randn(2, 4, 12, 16, dtype=torch.bfloat16)
        out = appliquer_rope(q, cos, sin)
        self.assertEqual(out.dtype, torch.bfloat16)

    def test_cache_kv_statique_et_fusion_eval_identiques(self):
        m = _petit_modele()
        idx = torch.randint(0, 64, (2, 12))

        # Sortie de référence sans fusion (grad activé -> chemin non fusionné)
        m.eval()
        ref, _ = m(idx)

        # Sans activer_fusion_eval(), eval() (ex. estimer_perte) ne duplique pas les poids en VRAM
        with torch.inference_mode():
            _ = m(idx)
            self.assertIsNone(m.blocs[0].attention._w_qkv)
            self.assertIsNone(m.blocs[0].ffn._w12)

        # Avec fusion eval() (inférence) + inference_mode() + CacheKV statique
        m.activer_fusion_eval(True)
        with torch.inference_mode():
            complet_fus, _ = m(idx)
            torch.testing.assert_close(complet_fus, ref, atol=1e-5, rtol=1e-5)

            # Vérifie que _w_qkv et _w12 sont cachés mais absents de state_dict()
            self.assertIsNotNone(m.blocs[0].attention._w_qkv)
            self.assertIsNotNone(m.blocs[0].ffn._w12)
            self.assertFalse(any("_w_qkv" in k or "_w12" in k for k in m.state_dict()))

            # CacheKV pré-alloué == calcul complet
            cache = CacheKV(len(m.blocs), 2, 4, 16, 8)
            debut, _ = m(idx[:, :5], cache=cache)
            suite = [m(idx[:, i:i + 1], cache=cache)[0] for i in range(5, 12)]
            torch.testing.assert_close(torch.cat((debut, *suite), dim=1), ref, atol=1e-5, rtol=1e-5)

            # dernier_seulement=True == dernier token du calcul complet
            dernier, _ = m(idx, dernier_seulement=True)
            torch.testing.assert_close(dernier, ref[:, -1:, :], atol=1e-5, rtol=1e-5)

        # Passage en train() invalide les caches fusionnés (0 VRAM extra en training)
        m.train()
        self.assertIsNone(m.blocs[0].attention._w_qkv)
        self.assertIsNone(m.blocs[0].ffn._w12)

    def test_cas_limites_flux_et_apply_et_long_batch(self):
        m = _petit_modele().eval()
        # _apply(fn, recurse=False) doit respecter la signature PyTorch 2.x
        m.blocs[0].attention._apply(lambda t: t, recurse=False)
        m.blocs[0].ffn._apply(lambda t: t, recurse=False)
        # flux avec max_nouveaux_tokens <= 0 et idx int16 + penalite != 1.0 + top_p=0.0
        with torch.inference_mode():
            self.assertEqual(list(m.flux(torch.tensor([[1, 2]]), 0)), [])
            self.assertEqual(list(m.flux(torch.tensor([[1, 2]]), -5)), [])
            gen = m.generer(torch.tensor([[1, 2, 3]], dtype=torch.int16), 4, penalite=1.2, top_p=0.0)
            self.assertEqual(gen.shape, (1, 7))
        # get_batch sur tenseur déjà torch.long (comme bench.py) doit rester contigu pour forward()
        data_long = torch.arange(200, dtype=torch.long) % 64
        x, y = dp.get_batch(data_long, data_long, block_size=16, batch_size=4, device="cpu", split="train")
        _, perte = m(x, y)
        self.assertTrue(torch.isfinite(perte).item())


class TestHardware(unittest.TestCase):
    def test_adamw_separe_weight_decay_et_rmsnorm(self):
        m = _petit_modele()
        opt = hw.creer_adamw(m, lr=1e-3, device="cpu", weight_decay=0.05)
        self.assertEqual(len(opt.param_groups), 2)
        decays = {g["weight_decay"]: len(g["params"]) for g in opt.param_groups}
        self.assertIn(0.05, decays)
        self.assertIn(0.0, decays)
        # Chaque RMSNorm a un poids 1D → tous les poids 1D doivent être dans le groupe 0.0
        for g in opt.param_groups:
            if g["weight_decay"] == 0.0:
                self.assertTrue(all(p.ndim < 2 for p in g["params"]))
            else:
                self.assertTrue(all(p.ndim >= 2 for p in g["params"]))

    def test_reprise_optimiseur_compatible_ancien_checkpoint_1_groupe(self):
        m = _petit_modele()
        ancien_opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
        x = torch.randint(0, 64, (2, 8))
        _, perte = m(x, x)
        perte.backward()
        ancien_opt.step()
        ancien_state = ancien_opt.state_dict()
        self.assertEqual(len(ancien_state["param_groups"]), 1)

        nouvel_opt = hw.creer_adamw(m, lr=1e-3, device="cpu")
        self.assertEqual(len(nouvel_opt.param_groups), 2)
        # Ne doit PAS planter en reprenant un checkpoint 1.6.3 (1 groupe → 2 groupes)
        ok = hw.charger_optimiseur(nouvel_opt, ancien_state)
        self.assertFalse(ok)

        # Un checkpoint au nouveau format (2 groupes) se recharge intégralement
        ok2 = hw.charger_optimiseur(nouvel_opt, nouvel_opt.state_dict())
        self.assertTrue(ok2)

    def test_detecter_device_respecte_wishai_device_cpu(self):
        with patch.dict(os.environ, {"WISHAI_DEVICE": "cpu"}):
            self.assertEqual(hw.detecter_device(), "cpu")
            info = hw.infos_materiel()
            self.assertEqual(info["device"], "cpu")
            self.assertEqual(info["backend"], "cpu")

    def test_configurer_amp_cpu_et_backends_simules(self):
        amp_on, dtype, ctx, scaler, label = hw.configurer_amp("cpu")
        self.assertFalse(amp_on)
        self.assertEqual(dtype, torch.float32)
        self.assertFalse(scaler.is_enabled())
        self.assertEqual(label, "float32")
        with ctx:
            t = torch.ones(2, 2)
            self.assertEqual(scaler.scale(t).shape, (2, 2))

        with patch.object(hw, "_mps_disponible", return_value=True):
            amp_on, dtype, _, scaler, label = hw.configurer_amp("mps")
            self.assertTrue(amp_on)
            self.assertEqual(dtype, torch.bfloat16)
            self.assertFalse(scaler.is_enabled())
            self.assertEqual(label, "bfloat16")

        with patch.object(hw, "_xpu_disponible", return_value=True):
            amp_on, dtype, _, scaler, label = hw.configurer_amp("xpu")
            self.assertTrue(amp_on)
            self.assertEqual(dtype, torch.bfloat16)
            self.assertFalse(scaler.is_enabled())
            self.assertEqual(label, "bfloat16")

    def test_peut_compiler_verifie_compilateur_et_variable_env(self):
        with patch.object(hw.sys, "platform", "linux"):
            with patch.object(hw.shutil, "which", return_value=None):
                self.assertFalse(hw.peut_compiler("cuda"))
            with patch.object(hw.shutil, "which", side_effect=lambda c: "/usr/bin/g++" if c == "g++" else None):
                self.assertTrue(hw.peut_compiler("cuda"))
                self.assertFalse(hw.peut_compiler("cpu"))
                with patch.dict(os.environ, {"WISHAI_COMPILE": "0"}):
                    self.assertFalse(hw.peut_compiler("cuda"))

    def test_securiser_dynamo_wsl_capture_permission_error(self):
        import torch._dynamo.debug_utils as _du
        orig = _du._cuda_system_info_comment
        try:
            def _boom():
                raise PermissionError(13, "Permission denied", "nvcc")
            _du._cuda_system_info_comment = _boom
            hw._securiser_dynamo_wsl()
            res = _du._cuda_system_info_comment()
            self.assertIn("unavailable", res)
        finally:
            _du._cuda_system_info_comment = orig


class TestDataPipelineOptim(unittest.TestCase):
    def test_get_batch_vectorise_int16_et_int32(self):
        for dt in (torch.int16, torch.int32):
            train_d = torch.arange(200, dtype=dt)
            val_d = torch.arange(200, 300, dtype=dt)
            x, y = dp.get_batch(train_d, val_d, block_size=16, batch_size=4, device="cpu", split="train")
            self.assertEqual(x.shape, (4, 16))
            self.assertEqual(y.shape, (4, 16))
            self.assertEqual(x.dtype, torch.long)
            self.assertTrue(torch.equal(y[:, :-1], x[:, 1:]))
            self.assertTrue(torch.equal(y, x + 1))

    def test_encodage_choisit_int16_pour_petit_vocab(self):
        class _FakeTok:
            taille_vocab = 4000
            token_vers_id = {"a": 1, "b": 2}
            def encoder_dataset(self, texte):
                return [1, 2] * 5

        with patch.object(dp, "lire_source_donnees", return_value="ab ab ab"):
            data = dp._encoder(_FakeTok(), {"type": "custom", "fichiers": []})
        self.assertEqual(data.dtype, torch.int16)

        class _GrandTok(_FakeTok):
            taille_vocab = 50000

        with patch.object(dp, "lire_source_donnees", return_value="ab ab ab"):
            data_grand = dp._encoder(_GrandTok(), {"type": "custom", "fichiers": []})
        self.assertEqual(data_grand.dtype, torch.int32)

    def test_sft_pipeline_stocke_int16_et_retourne_long(self):
        class _FakeTokSFT:
            taille_vocab = 100
            token_vers_id = {"<|prompt|>": 1, "<|response|>": 2, "<|end|>": 3, "<|pad|>": 4}
            def encoder(self, texte):
                return [5, 6]

        inputs, labels = sp.construire_dataset(_FakeTokSFT(), [("q", "r"), ("q2", "r2")], block_size=12)
        self.assertEqual(inputs.dtype, torch.int16)
        self.assertEqual(labels.dtype, torch.int16)
        self.assertIn(sp.IGNORE_INDEX, labels.tolist()[0])
        x, y = sp.get_batch_sft(inputs, labels, batch_size=2, device="cpu")
        self.assertEqual(x.dtype, torch.long)
        self.assertEqual(y.dtype, torch.long)

    def test_nvidia_sante_regroupe_et_met_en_cache(self):
        self.addCleanup(protection._cache_sante.clear)
        protection._cache_sante.clear()
        fake_res = type("R", (), {"returncode": 0, "stdout": "1234, 62\n"})()
        with patch.object(protection.subprocess, "run", return_value=fake_res) as m_run:
            r1 = protection.lire_nvidia_sante(gpu=0, ttl=10.0)
            r2 = protection.lire_nvidia_sante(gpu=0, ttl=10.0)
        self.assertEqual(r1, (1234.0, 62.0))
        self.assertEqual(r2, (1234.0, 62.0))
        self.assertEqual(m_run.call_count, 1)

        # Un champ [N/A] ne doit pas casser l'autre colonne
        protection._cache_sante.clear()
        fake_na = type("R", (), {"returncode": 0, "stdout": "[N/A], 68\n"})()
        with patch.object(protection.subprocess, "run", return_value=fake_na):
            self.assertEqual(protection.lire_nvidia_sante(gpu=0, ttl=10.0), (None, 68.0))

    def test_chat_server_importe_sans_torch(self):
        import subprocess
        r = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, 'src'); import chat_server; "
             "assert 'torch' not in sys.modules, 'torch charge trop tot'"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_sauvegarde_modele_unique_safetensors_bf16_et_retrocompat_pt(self):
        m = _petit_modele()
        with tempfile.TemporaryDirectory() as tmp:
            ckpt_file = os.path.join(tmp, "checkpoint.pt")
            with contextlib.redirect_stdout(io.StringIO()):
                ckpt_mod.sauvegarder_modele_final(
                    tmp, ckpt_file, "test-st", {"preset": "NANO"}, m, "cpu",
                    32, 4, 2, 16, 0.0, 64, sum(p.numel() for p in m.parameters()),
                    {"iteration_courante": 12}, val_loss_finale=1.5,
                )
            self.assertTrue(os.path.isfile(os.path.join(tmp, "modele.safetensors")))
            self.assertFalse(os.path.isfile(os.path.join(tmp, "modele.pt")))

            # Lecture native bf16 + reconversion fp32 pour SFT/export
            lu_bf16 = ckpt_mod.charger_modele_dossier(tmp, map_location="cpu", en_fp32=False)
            self.assertEqual(lu_bf16["modele_state"]["token_embedding.weight"].dtype, torch.bfloat16)
            self.assertEqual(lu_bf16["architecture"]["n_embd"], 32)
            self.assertEqual(lu_bf16["entrainement"]["val_loss"], 1.5)

            lu_fp32 = ckpt_mod.charger_modele_dossier(tmp, map_location="cpu", en_fp32=True)
            self.assertEqual(lu_fp32["modele_state"]["token_embedding.weight"].dtype, torch.float32)

            # word_map lit le bf16 safetensors en pur NumPy (exactement comme PyTorch)
            emb_np = word_map._lire_tenseur_safetensors_fp32(
                os.path.join(tmp, "modele.safetensors"), "token_embedding.weight")
            self.assertEqual(emb_np.shape, (64, 32))
            self.assertTrue(torch.allclose(
                torch.from_numpy(emb_np), lu_fp32["modele_state"]["token_embedding.weight"], atol=1e-6))

            # exporter.charger() charge le safetensors bf16 en fp32 proprement
            m_exp = exporter.charger(tmp)
            self.assertEqual(m_exp.token_embedding.weight.dtype, torch.float32)

            # Rétrocompatibilité : dossier contenant uniquement un ancien modele.pt
            ancien = os.path.join(tmp, "ancien")
            os.makedirs(ancien)
            torch.save({"modele_state": m.state_dict(), "architecture": {"n_embd": 32}},
                       os.path.join(ancien, "modele.pt"))
            lu_ancien = ckpt_mod.charger_modele_dossier(ancien, map_location="cpu")
            self.assertEqual(lu_ancien["architecture"]["n_embd"], 32)

    def test_vue_blocs_zero_copie_sans_fuite_train_val(self):
        data = torch.arange(100_000, dtype=torch.int32)
        train, val = dp.decouper_train_val(data, 64, sans_copie=True)
        self.assertIsInstance(train, dp.VueBlocs)
        self.assertIsInstance(val, dp.VueBlocs)
        # Même tenseur sous-jacent : 0 octet copié
        self.assertIs(train.data, data)
        self.assertIs(val.data, data)
        self.assertEqual(len(train) + len(val), len(data))
        self.assertEqual(len(set(train.tolist()) & set(val.tolist())), 0)

        # Ajout de données : aucune fuite de val dans train
        plus = torch.cat([data, torch.arange(100_000, 160_000, dtype=torch.int32)])
        train2, val2 = dp.decouper_train_val(plus, 64, sans_copie=True)
        self.assertTrue(set(val.tolist()) <= set(val2.tolist()))
        self.assertEqual(len(set(val.tolist()) & set(train2.tolist())), 0)

        # get_batch sur VueBlocs : décalage exact de 1 token dans les deux splits
        for split in ("train", "val"):
            x, y = dp.get_batch(train, val, block_size=32, batch_size=4, device="cpu", split=split)
            self.assertEqual(x.shape, (4, 32))
            self.assertTrue(torch.equal(y, x + 1))

    def test_downloader_lier_ou_copier_preserve_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src.txt")
            dst = os.path.join(tmp, "dst.txt")
            with open(src, "w", encoding="utf-8") as f:
                f.write("bonjour wishai")
            downloader._lier_ou_copier(src, dst)
            with open(dst, encoding="utf-8") as f:
                self.assertEqual(f.read(), "bonjour wishai")
            # Remplacer dst par un autre fichier ne doit jamais altérer src
            autre = os.path.join(tmp, "autre.txt")
            with open(autre, "w", encoding="utf-8") as f:
                f.write("nouveau texte")
            downloader._lier_ou_copier(autre, dst)
            with open(src, encoding="utf-8") as f:
                self.assertEqual(f.read(), "bonjour wishai")

    def test_verdict_eco_vram_et_arch_v2_reduisent_estimation(self):
        from core import verdict as vd
        v1 = vd.memoire_mo(512, 12, 256, 4, 8000, eco_vram=False, arch_version=1)
        v1_eco = vd.memoire_mo(512, 12, 256, 4, 8000, eco_vram=True, arch_version=1)
        v2 = vd.memoire_mo(512, 12, 256, 4, 8000, eco_vram=False, arch_version=2)
        self.assertLess(v1_eco, v1)
        self.assertLess(v2, v1)

    def test_vue_blocs_echantillonne_aussi_le_reste_final(self):
        # 20 blocs de 128 + 100 tokens de reste > block_size=16
        data = torch.arange(20 * 128 + 100, dtype=torch.int32)
        train, val = dp.decouper_train_val(data, 16, taille_morceau=128, sans_copie=True)
        self.assertEqual(train.reste, 100)
        torch.manual_seed(0)
        vus_dans_reste = False
        for _ in range(30):
            x, y = dp.get_batch(train, val, block_size=16, batch_size=32, device="cpu", split="train")
            self.assertTrue(torch.equal(y, x + 1))
            if (x >= train.debut_reste).any():
                vus_dans_reste = True
        self.assertTrue(vus_dans_reste)


if __name__ == "__main__":
    unittest.main()
