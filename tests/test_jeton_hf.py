import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import custom_data  # noqa: E402


class TestJetonHF(unittest.TestCase):
    def test_ordre_de_recherche(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"HF_HOME": d}, clear=True):
            self.assertEqual(custom_data.jeton_hf(d), (None, None))
            with open(os.path.join(d, "token"), "w") as f:
                f.write("hf_connexion\n")
            self.assertEqual(custom_data.jeton_hf(d), ("hf_connexion", "connexion"))
            custom_data.regler({"hf_token": "hf_saisi"}, d)
            self.assertEqual(custom_data.jeton_hf(d), ("hf_saisi", "wishai"))
            os.environ["HF_TOKEN"] = "hf_variable"
            self.assertEqual(custom_data.jeton_hf(d), ("hf_variable", "HF_TOKEN"))
            self.assertNotIn("hf_variable", str(custom_data.reglages(d)))


if __name__ == "__main__":
    unittest.main()
