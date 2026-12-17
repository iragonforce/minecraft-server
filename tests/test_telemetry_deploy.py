"""Pure guard regressions; these tests never touch Docker or production."""
import pathlib
import runpy
import tempfile
import unittest

d = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1] / "bin/telemetry-deploy.py"))


class TelemetryDeploymentTests(unittest.TestCase):
    def test_single_logging_change(self):
        old = b'      VERSION: "1.26.70.3"\n'
        d["verify_delta"](old, old + d["LOG_LINE"])

    def test_unrelated_changes_rejected(self):
        old = b'      VERSION: "1.26.70.3"\n'
        with self.assertRaises(ValueError):
            d["verify_delta"](old, old.replace(b"70.3", b"71.0") + d["LOG_LINE"])

    def test_repeated_logging_override_rejected(self):
        old = b'      VERSION: "1.26.70.3"\n'
        with self.assertRaises(ValueError):
            d["verify_delta"](old, old + d["LOG_LINE"] * 2)

    def test_player_count(self):
        self.assertEqual(d["parse_player_count"]("[INFO] There are 0/10 players online:"), 0)
        self.assertEqual(d["parse_player_count"]("There are 0/10 players online\nThere are 2/10 players online:"), 2)
        with self.assertRaises(ValueError):
            d["parse_player_count"]("Server started.")

    def test_properties(self):
        with tempfile.TemporaryDirectory() as temp:
            p = pathlib.Path(temp) / "server.properties"
            p.write_text("#ignore=true\nlevel-name=Serega Craft\nallow-cheats=false\n")
            self.assertEqual(d["properties"](p), {"level-name": "Serega Craft", "allow-cheats": "false"})


if __name__ == "__main__":
    unittest.main()
