"""Tests complets du CLI Linux-first (scripts/cli.py + scripts/cli_extra.py)."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import cli
import cli_extra
import model_manager as gm
from core import checkpoints as ckpt_mod
from core import locks
from model import ConfigModele, WishAI_BPE
from tokenizer import TokenizerBPE


def _run_cli_json(argv):
    buf_out, buf_err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        code = cli.main(argv + ["--json"])
    return code, json.loads(buf_out.getvalue()), buf_err.getvalue()


def _creer_modele(dossier_modeles, nom="demo-v2", arch_version=2):
    dossier = os.path.join(dossier_modeles, nom)
    os.makedirs(dossier, exist_ok=True)
    tok = TokenizerBPE()
    with contextlib.redirect_stdout(io.StringIO()):
        tok.entrainer(("le chat noir dort sur le canape " * 40), vocab_size=64)
        tok.sauvegarder(os.path.join(dossier, "tokenizer.json"))
    cfg = ConfigModele(
        vocab_size=tok.taille_vocab, n_embd=32, n_head=4, n_layer=2,
        block_size=16, dropout=0.0, arch_version=arch_version,
    )
    torch.manual_seed(0)
    modele = WishAI_BPE(cfg)
    nb_params = sum(p.numel() for p in modele.parameters())
    log_data = {
        "nom_modele": nom,
        "genre": "texte",
        "status": "terminé",
        "iteration_courante": 25,
        "hyperparams": {
            "n_embd": cfg.n_embd, "n_head": cfg.n_head, "n_kv_head": cfg.n_kv_head,
            "n_layer": cfg.n_layer, "block_size": cfg.block_size, "dropout": 0.0,
            "nb_params": nb_params, "taille_vocab": tok.taille_vocab,
            "arch_version": cfg.arch_version, "weight_tying": cfg.weight_tying,
            "qk_norm": cfg.qk_norm, "max_iters": 25,
        },
        "steps": [
            {"step": 10, "train_loss": 3.1, "val_loss": 3.2, "temps": 2.0},
            {"step": 25, "train_loss": 1.8, "val_loss": 1.9, "temps": 5.0},
        ],
    }
    with open(os.path.join(dossier, "log_active.json"), "w", encoding="utf-8") as f:
        json.dump(log_data, f)
    with contextlib.redirect_stdout(io.StringIO()):
        ckpt_mod.sauvegarder_modele_final(
            dossier, os.path.join(dossier, "checkpoint.pt"), nom, {"preset": "NANO"},
            modele, "cpu", cfg.n_embd, cfg.n_head, cfg.n_layer, cfg.block_size, 0.0,
            tok.taille_vocab, nb_params, log_data, val_loss_finale=1.9,
        )
    return dossier


class TestCliComplet(unittest.TestCase):
    def test_doctor_json_retourne_diagnostic_complet(self):
        code, data, _ = _run_cli_json(["doctor"])
        self.assertEqual(code, 0)
        for cle in ("wishai_version", "os", "python", "torch", "device", "backend",
                    "gpu", "amp", "torch_compile", "disque_libre_go"):
            self.assertIn(cle, data)

    def test_info_export_ollama_chat_pipe_et_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            dossier_modeles = os.path.join(tmp, "model")
            os.makedirs(dossier_modeles)
            _creer_modele(dossier_modeles, "demo-v2", arch_version=2)
            _creer_modele(dossier_modeles, "demo-v1", arch_version=1)

            with patch.object(gm, "MODELES", dossier_modeles):
                # 1. wishai info sur v2
                code, info, _ = _run_cli_json(["info", "demo-v2"])
                self.assertEqual(code, 0)
                self.assertEqual(info["architecture_version"], "v2")
                self.assertEqual(info["n_kv_head"], 2)
                self.assertTrue(info["weight_tying"])
                self.assertTrue(info["qk_norm"])
                self.assertIn("safetensors", info["format"])
                self.assertEqual(info["val_loss"], 1.9)

                # 2. wishai export GGUF + Modelfile Ollama sur v1, et ONNX sur v2
                import exporter as exp_mod
                orig_exporter = exp_mod.exporter
                def _exporter_tmp(nom, fmt):
                    return orig_exporter(nom, fmt, modeles=dossier_modeles)
                with patch.object(exp_mod, "exporter", side_effect=_exporter_tmp):
                    code, exp_data, _ = _run_cli_json(["export", "demo-v1", "--format", "gguf-f32", "--ollama"])
                    self.assertEqual(code, 0)
                    self.assertEqual(len(exp_data["exports"]), 1)
                    self.assertTrue(os.path.isfile(exp_data["modelfile"]))
                    with open(exp_data["modelfile"], encoding="utf-8") as f:
                        self.assertIn("FROM ./demo-v1-f32.gguf", f.read())

                    code_onnx, exp_v2, _ = _run_cli_json(["export", "demo-v2", "--format", "onnx-fp32"])
                    self.assertEqual(code_onnx, 0)
                    self.assertTrue(exp_v2["exports"][0]["fichier"].endswith(".onnx"))

                # 3. wishai chat via pipe stdin (--json et streaming)
                with patch.object(locks, "entrainement_en_cours", return_value=False):
                    fake_stdin = io.StringIO("le chat noir")
                    fake_stdin.isatty = lambda: False
                    with patch.object(sys, "stdin", fake_stdin):
                        code, chat_data, _ = _run_cli_json(["chat", "demo-v2", "--tokens", "5"])
                    self.assertEqual(code, 0)
                    self.assertEqual(chat_data["modele"], "demo-v2")
                    self.assertIsInstance(chat_data["reponse"], str)

                    # Streaming direct en mode humain (pas de double affichage)
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        code_stream = cli.main(["chat", "demo-v2", "le chat", "--tokens", "4"])
                    self.assertEqual(code_stream, 0)
                    self.assertTrue(buf.getvalue().endswith("\n"))

                # 4. wishai logs <modele>
                code, logs_data, _ = _run_cli_json(["logs", "demo-v2", "-n", "1"])
                self.assertEqual(code, 0)
                self.assertEqual(len(logs_data["steps"]), 1)
                self.assertEqual(logs_data["steps"][0]["step"], 25)

    def test_train_transmet_options_avancees_1_7(self):
        capture = {}
        def _fake_suivre(nom, script, args, en_json, **env):
            capture["nom"] = nom
            capture["env"] = env
            return 0, {"modele": nom, "statut": "terminé"}

        with patch.object(cli, "libre", return_value=None), \
                patch.object(cli, "nouveau", side_effect=lambda n: n), \
                patch.object(cli, "suivre", side_effect=_fake_suivre):
            code, _, _ = _run_cli_json([
                "train", "ia-cli-v2", "--size", "LARGE", "--steps", "150",
                "--arch", "v2", "--eco-vram", "--no-compile", "--device", "cpu",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(capture["env"]["WISHAI_TAILLE"], "LARGE")
        self.assertEqual(capture["env"]["WISHAI_STEPS"], "150")
        self.assertEqual(capture["env"]["WISHAI_ARCH"], "v2")
        self.assertEqual(capture["env"]["WISHAI_ECO_VRAM"], "1")
        self.assertEqual(capture["env"]["WISHAI_COMPILE"], "0")
        self.assertEqual(capture["env"]["WISHAI_DEVICE"], "cpu")

    def test_pause_cree_et_supprime_fichier_system_pause(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "system"))
            with patch.object(cli, "ROOT", tmp), \
                    patch.object(locks, "entrainement_en_cours", return_value=True):
                code, d, _ = _run_cli_json(["pause"])
                self.assertEqual(code, 0)
                self.assertTrue(d["pause"])
                self.assertTrue(os.path.isfile(os.path.join(tmp, "system", "pause")))

                code2, d2, _ = _run_cli_json(["pause", "--off"])
                self.assertEqual(code2, 0)
                self.assertFalse(d2["pause"])
                self.assertFalse(os.path.exists(os.path.join(tmp, "system", "pause")))

    def test_completion_bash_et_zsh_et_no_color(self):
        out_bash = io.StringIO()
        with contextlib.redirect_stdout(out_bash):
            self.assertEqual(cli.main(["completion", "bash"]), 0)
        self.assertIn("complete -F _wishai_completions wishai", out_bash.getvalue())
        self.assertIn("doctor", out_bash.getvalue())

        out_zsh = io.StringIO()
        with contextlib.redirect_stdout(out_zsh):
            self.assertEqual(cli.main(["completion", "zsh"]), 0)
        self.assertIn("#compdef wishai", out_zsh.getvalue())

        with patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(cli_extra.couleur_active())


if __name__ == "__main__":
    unittest.main()
