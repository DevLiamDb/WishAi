"""Export d'une petite IA dans chaque format, puis relecture."""

import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import exporter

try:
    import torch

    import gguf
    import onnxruntime
    from model import ConfigModele, WishAI_BPE
    PRET = True
except ImportError:
    PRET = False


@unittest.skipUnless(PRET, "torch, gguf ou onnxruntime absent")
class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.manual_seed(1)
        cls.tmp = tempfile.TemporaryDirectory()
        cfg = ConfigModele(vocab_size=200, n_embd=64, n_head=4, n_layer=2, block_size=32)
        cls.modele = WishAI_BPE(cfg).eval()
        os.makedirs(os.path.join(cls.tmp.name, "petite"))
        torch.save({"architecture": vars(cfg), "modele_state": cls.modele.state_dict()},
                   os.path.join(cls.tmp.name, "petite", "modele.pt"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _exporter(self, format_):
        r = exporter.exporter("petite", format_, self.tmp.name)
        return os.path.join(r["dossier"], r["fichier"])

    def test_gguf_relu_proche_de_l_original(self):
        attendu = self.modele.state_dict()["blocs.0.attention.wq.weight"].numpy()
        for precision, ecart in (("f32", 0), ("f16", 1e-3), ("q8_0", 2e-2), ("q4_0", 2e-1)):
            with self.subTest(precision):
                lu = gguf.GGUFReader(self._exporter("gguf-" + precision))
                t = next(t for t in lu.tensors if t.name == "blk.0.attn_q.weight")
                poids = gguf.quants.dequantize(t.data, t.tensor_type) if precision != "f32" else t.data
                erreur = np.abs(np.asarray(poids, np.float32).reshape(attendu.shape) - attendu).max()
                self.assertLessEqual(erreur / np.abs(attendu).max(), ecart)

    def test_gguf_ecrit_des_espaces_pas_des_marqueurs(self):
        table = exporter._table_gpt2()
        octets = {c: o for o, c in enumerate(table)}
        self.assertEqual(len(octets), 256)
        jetons = ["été</w>", "cha", "</w>", "\n"]
        ecrit = "".join(exporter._jeton_gguf(t, table) for t in jetons)
        self.assertNotIn("</w>", ecrit)
        self.assertEqual(bytes(octets[c] for c in ecrit).decode("utf-8"), "été cha \n")

    def test_onnx_repond_comme_l_original(self):
        entree = torch.randint(0, 200, (1, 23))          # autre longueur qu'à l'export
        with torch.no_grad():
            sortie = self.modele(entree)
        attendu = (sortie[0] if isinstance(sortie, tuple) else sortie).numpy()
        for precision, mini in (("fp32", .9999), ("fp16", .999), ("int8", .99), ("int4", .9)):
            with self.subTest(precision):
                s = onnxruntime.InferenceSession(self._exporter("onnx-" + precision),
                                                 providers=["CPUExecutionProvider"])
                obtenu = s.run(None, {"input_ids": entree.numpy()})[0]
                self.assertEqual(obtenu.shape, attendu.shape)
                self.assertGreaterEqual(np.corrcoef(obtenu.ravel(), attendu.ravel())[0, 1], mini)

    def test_refus(self):
        for nom, format_ in (("petite", "zip"), ("..", "gguf-f16"), ("absente", "gguf-f16")):
            with self.assertRaises(ValueError):
                exporter.exporter(nom, format_, self.tmp.name)

    def test_gguf_base_eos_dans_vocab(self):
        import json
        tok_path = os.path.join(self.tmp.name, "petite", "tokenizer.json")
        id_vers = {str(i): ("," if i == 11 else f"t{i}</w>") for i in range(200)}
        with open(tok_path, "w", encoding="utf-8") as f:
            json.dump({"id_vers_token": id_vers, "token_vers_id": {v: int(k) for k, v in id_vers.items()}, "merges": []}, f)
        try:
            lu = gguf.GGUFReader(self._exporter("gguf-f16"))
            jetons = lu.get_field("tokenizer.ggml.tokens")
            eos = int(lu.get_field("tokenizer.ggml.eos_token_id").contents())
            n_vocab = len(jetons.parts) - jetons.data[0] if not jetons.data else len(jetons.data)
            self.assertEqual(n_vocab, 201)
            self.assertEqual(eos, 200)
            self.assertLess(eos, n_vocab)
            self.assertNotEqual(eos, 11)
            for nom_t in ("token_embd.weight", "output.weight"):
                t = next(x for x in lu.tensors if x.name == nom_t)
                self.assertEqual(tuple(t.shape), (64, 201))
        finally:
            if os.path.exists(tok_path):
                os.remove(tok_path)


if __name__ == "__main__":
    unittest.main()
