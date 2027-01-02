"""wishai install : contenu de l'archive envoyée au Raspberry Pi ou au Mac."""

import io
import os
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import deploy


def _ecrire(racine, nom, contenu=b"x\r\n"):
    chemin = os.path.join(racine, nom)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(contenu)


class TestArchive(unittest.TestCase):
    def test_contenu_droits_et_fins_de_ligne(self):
        with tempfile.TemporaryDirectory() as d:
            for nom in ("wishai", "installer/install.sh", "src/a.py", "scripts/cli.py", "wishai.bat",
                        "system/hf_token.txt", "data/t.txt", "model/ia/modele.pt", "model/ia/modele.safetensors",
                        "model/ia/tokenizer.json", "src/__pycache__/a.pyc", ".venv/x"):
                _ecrire(d, nom)
            modeles = deploy.fichiers_modele(os.path.join(d, "model"), "ia")
            with tarfile.open(fileobj=io.BytesIO(deploy.archive(d, modeles))) as tf:
                membres = {m.name: (m.mode, tf.extractfile(m).read()) for m in tf.getmembers()}
        self.assertEqual(set(membres), {"wishai", "installer/install.sh", "src/a.py", "scripts/cli.py",
                                        "model/ia/modele.safetensors", "model/ia/tokenizer.json"})
        self.assertEqual(membres["installer/install.sh"], (0o755, b"x\n"))
        self.assertEqual(membres["src/a.py"], (0o644, b"x\r\n"))

    def test_memes_fichiers_que_l_installeur(self):
        sys.path.insert(0, os.path.join(ROOT, "installer"))
        import build_installer
        attendus = {n for n in build_installer.fichiers() if not n.endswith(".bat") and not n.startswith("installer/")}
        self.assertLessEqual(attendus, set(deploy.fichiers(ROOT)))
        self.assertLessEqual({"wishai", "installer/install.sh"}, set(build_installer.fichiers()))

    def test_refus(self):
        with self.assertRaises(ValueError):
            deploy.installer(ROOT, "-oProxyCommand=x")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            deploy.fichiers_modele(d, "../ailleurs")

    def test_un_seul_appel_ssh(self):
        with mock.patch.object(deploy, "archive", return_value=b"tar"), \
                mock.patch.object(deploy.shutil, "which", return_value="ssh"), \
                mock.patch.object(deploy.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(deploy.installer(ROOT, "moi@pi", cle="k"), 0)
        commande = run.call_args.args[0]
        self.assertEqual(commande[:5], ["ssh", "-o", "ConnectTimeout=15", "-i", "k"])
        self.assertEqual(run.call_args.kwargs["input"], b"tar")


if __name__ == "__main__":
    unittest.main()
