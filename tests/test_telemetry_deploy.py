"""Pure guard regressions; these tests never touch Docker or production."""
import pathlib
import json
import runpy
import tempfile
import unittest
from unittest.mock import patch, Mock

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

    def test_clean_stop_requires_same_container_and_normal_exit(self):
        valid = {"Id": "original", "State": {"Running": False, "Status": "exited", "ExitCode": 0, "OOMKilled": False}}
        d["require_clean_stop"](valid, "original")
        with self.assertRaises(RuntimeError):
            d["require_clean_stop"](valid, "different")
        for key, bad in (("Running", True), ("Status", "running"), ("ExitCode", 137), ("OOMKilled", True)):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                d["require_clean_stop"]({"Id": "original", "State": dict(valid["State"], **{key: bad})}, "original")

    def test_offline_backup_uses_exact_creation_receipt(self):
        valid = {"Id": "original", "State": {"Running": False, "Status": "exited", "ExitCode": 0}}
        backup_id = "20261217T180000.123456Z"
        receipt = {"ok": True, "id": backup_id, "manifest": {"world": "Serega Craft", "files": dict.fromkeys(("manager.db", "world.tar.gz", "configuration.tar.gz"))}}
        command = Mock(side_effect=[json.dumps(receipt), json.dumps(receipt)])
        inspect = Mock(return_value=valid)
        with patch.dict(d["fresh_backup"].__globals__, {"cmd": command, "inspect": inspect}):
            self.assertEqual(d["fresh_backup"]("original"), backup_id)
        self.assertEqual(inspect.call_count, 2)
        self.assertEqual(command.call_args_list[0].args[-3:], ("create", "--world", "Serega Craft"))
        self.assertEqual(command.call_args_list[1].args[-2:], ("verify", backup_id))

    def test_running_server_refuses_backup_without_invoking_cli(self):
        command = Mock()
        inspect = Mock(return_value={"Id": "original", "State": {"Running": True}})
        with patch.dict(d["fresh_backup"].__globals__, {"cmd": command, "inspect": inspect}):
            with self.assertRaises(RuntimeError):
                d["fresh_backup"]("original")
        command.assert_not_called()

    def test_properties(self):
        with tempfile.TemporaryDirectory() as temp:
            p = pathlib.Path(temp) / "server.properties"
            p.write_text("#ignore=true\nlevel-name=Serega Craft\nallow-cheats=false\n")
            self.assertEqual(d["properties"](p), {"level-name": "Serega Craft", "allow-cheats": "false"})


if __name__ == "__main__":
    unittest.main()
