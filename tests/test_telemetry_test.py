"""Unit tests for isolated telemetry staging. No Docker or live data needed."""
import json
from pathlib import Path
import runpy
import tarfile
import tempfile
import unittest

h = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/telemetry-test.py"))
PACK_ID = h["PACK_ID"]


class TelemetryHarnessTests(unittest.TestCase):
    def test_isolated_properties_keep_survival_and_disable_online_auth(self):
        settings = dict(line.split("=", 1) for line in h["isolated_properties"]().splitlines())
        self.assertEqual(settings["online-mode"], "false")
        self.assertEqual(settings["allow-cheats"], "false")
        self.assertEqual(settings["gamemode"], "survival")
        self.assertEqual(settings["difficulty"], "hard")
        self.assertEqual(settings["content-log-console-output-enabled"], "true")

    def test_versioned_binary_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            for name in ("bedrock_server", "bedrock_server-1.26.70.3"):
                path = data / name
                path.touch()
                path.chmod(0o755)
            self.assertEqual(h["runtime_binary"](data, "1.26.70.3").name,
                             "bedrock_server-1.26.70.3")

    def test_missing_binary_has_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(FileNotFoundError, "bedrock_server-1.26.70.3"):
                h["runtime_binary"](Path(tmp), "1.26.70.3")

    def test_unpinned_version_rejected(self):
        with self.assertRaises(ValueError):
            h["runtime_binary"](Path("/"), "LATEST")

    def test_mount_discovery(self):
        info = {"Mounts": [{"Type": "bind", "Source": "/example", "Destination": "/data"}]}
        self.assertEqual(h["mount_source"](info, "/data"), Path("/example"))
        with self.assertRaises(ValueError):
            h["mount_source"](info, "/missing")

    def test_restore_single_world(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source"
            (source / "db").mkdir(parents=True)
            (source / "level.dat").write_bytes(b"fixture")
            archive = base / "backup.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(source, arcname="worlds/Serega Craft")
            extraction = base / "extraction"
            extraction.mkdir()
            dest = base / "restored"
            h["restore_world"](archive, extraction, dest)
            self.assertEqual((dest / "level.dat").read_bytes(), b"fixture")

    def test_association_preserves_other_packs_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pack, world = base / "pack", base / "world"
            pack.mkdir()
            world.mkdir()
            (pack / "manifest.json").write_text(json.dumps({
                "header": {"uuid": PACK_ID, "version": [0, 6, 0]},
                "dependencies": [{"module_name": "@minecraft/server", "version": "2.0.0"}],
            }))
            association = world / "world_behavior_packs.json"
            other = {"pack_id": "other-pack", "version": [1, 0, 0]}
            association.write_text(json.dumps([other]))
            for _ in range(2):
                h["associate"](pack, world)
            self.assertEqual(json.loads(association.read_text()),
                             [other, {"pack_id": PACK_ID, "version": [0, 6, 0]}])

    def test_log_parser_ignores_unrelated_or_malformed_records(self):
        log = ('unrelated telemetry.started\n'
               '[BEDROCK_TELEMETRY] not-json\n'
               'INFO [BEDROCK_TELEMETRY] {"type":"telemetry.started"}\n')
        self.assertEqual(list(h["read_events"](log)), [{"type": "telemetry.started"}])


if __name__ == "__main__":
    unittest.main()
