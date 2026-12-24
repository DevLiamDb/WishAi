import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outils"))
from chercher_sources import classer


class TestClasser(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(classer(["mit"]), "credit")
        self.assertEqual(classer(["CC-BY-SA-4.0"]), "partage")
        self.assertEqual(classer(["mit", "cc-by-nc-4.0"]), "nc")

    def test_rejets(self):
        for licences in ([], ["other"], ["unknown"], ["cc-by-nd-4.0"], ["mit", "other"]):
            self.assertIsNone(classer(licences), licences)


if __name__ == "__main__":
    unittest.main()
