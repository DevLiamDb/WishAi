import contextlib
import io
import json
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import cli
import console


class TestConsole(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, console, "lang", console.lang)
        console.lang = "en"

    def test_translations_keep_their_placeholders(self):
        with open(os.path.join(ROOT, "src", "languages", "console.en.json"), encoding="utf-8") as f:
            for key, text in json.load(f).items():
                self.assertEqual(sorted(re.findall(r"\{\d\}", key)), sorted(re.findall(r"\{\d\}", text)), key)

    def test_lines(self):
        self.assertEqual(console.translate("  🏆 Nouveau meilleur modele sauvegarde (val_loss: 4.3)"),
                         "  🏆 New best model saved (val_loss: 4.3)")
        self.assertEqual(console.translate("    Total : 1.1 Mo"), "    Total: 1.1 MB")
        self.assertEqual(console.translate("Ligne inconnue"), "Ligne inconnue")
        console.lang = "fr"
        self.assertEqual(console.translate("Aucun entraînement en cours."), "Aucun entraînement en cours.")

    def test_stream_waits_for_the_end_of_the_line(self):
        out = io.StringIO()
        stream = console.Stream(out)
        stream.write("Aucun entraînement ")
        self.assertEqual(out.getvalue(), "")
        stream.write("en cours.\n")
        self.assertEqual(out.getvalue(), "No training in progress.\n")

    def test_names_chosen_by_the_user_are_kept(self):
        self.assertEqual(console.translate("« aucun » s'appelle maintenant « pc »."), "“aucun” is now called “pc”.")
        self.assertEqual(console.translate("« jaune » est dans la Corbeille."), "“jaune” is in the Recycle Bin.")
        self.assertEqual(console.translate(r"C:\Mo 5 Go\a.txt"), r"C:\Mo 5 Go\a.txt")

    def test_progress_line_is_shown_at_once(self):
        out = io.StringIO()
        stream = console.Stream(out)
        stream.write("\r10 %")
        stream.flush()
        self.assertEqual(out.getvalue(), "\r10 %")

    def test_relay_keeps_reading_when_nobody_listens(self):
        pipe = io.BufferedReader(io.BytesIO(b"line\n" * 5000))
        closed = io.StringIO()
        closed.close()
        console.relay(pipe, console.Stream(closed))
        self.assertTrue(pipe.closed)

    def test_command_in_both_languages(self):
        for lang, expected in (("en", "No training in progress."), ("fr", "Aucun entraînement en cours.")):
            out = io.StringIO()
            with mock.patch.dict(os.environ, {"WISHAI_LANG": lang}), contextlib.redirect_stdout(out), \
                    mock.patch.object(cli, "cmd_status", return_value=(0, {"en_cours": False})):
                self.assertEqual(cli.main(["stop"]), 0)
            self.assertEqual(out.getvalue().strip(), expected)


if __name__ == "__main__":
    unittest.main()
