#!/usr/bin/env python3
"""Guarded durability HUD 0.1.1 to 0.1.2 upgrade; dry-run by default."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import tempfile
import time

h = runpy.run_path(str(Path(__file__).with_name("telemetry-deploy.py")))
cmd, inspect = h["cmd"], h["inspect"]
LIVE, MANAGER = h["LIVE"], h["MANAGER"]
DATA, WORLD, ASSOC, PROPS, TARGET = (h[k] for k in ("DATA", "WORLD", "ASSOC", "PROPS", "TARGET"))
PACK = DATA / "behavior_packs/vanilla-plus-durability"
SOURCE = Path(__file__).resolve().parents[1] / "packs/vanilla-plus-durability"
OLD_DURABILITY = {"pack_id": "b1bd8e30-3c75-4f9c-aeba-a10c64a77c11", "version": [0, 1, 1]}
DURABILITY = {**OLD_DURABILITY, "version": [0, 1, 2]}
NAV = {"pack_id": "9d725eda-a68c-4db9-8199-350449855ee7", "version": [0, 2, 0]}
OLD_FILES = {
    "manifest.json": "4b315aa0f84fb45f5d004164d9214b56895c7693",
    "scripts/main.js": "7572b27af2e6596df2cc6c3de53c3ba4f56358fe",
    "scripts/durability.js": "11b5299284c1778d6fdcbc3e3f6f251fb85fc222",
}
TELEMETRY = {"pack_id": "8c916948-76c6-4aa5-91e0-97671dfd3830", "version": [0, 6, 0]}
COMPOSE_SHA = "a6b10d2dd2631e6cfa52949e0b3dde46edd06d1e5a4c558f3bf6a073f0e8c5c1"
REQUIRED = {"level-name": "Serega Craft", "gamemode": "survival",
            "difficulty": "hard", "allow-cheats": "false", "online-mode": "true",
            "allow-list": "true", "content-log-console-output-enabled": "true"}


def require_idle():
    if subprocess.run(["systemctl", "is-active", "--quiet", "craftcontrol-backup.service"]).returncode == 0:
        raise RuntimeError("Scheduled backup is active")
    check = "import sqlite3; db=sqlite3.connect('file:/data/manager.db?mode=ro',uri=True); assert db.execute(\"SELECT count(*) FROM server_operations WHERE state NOT IN ('confirmed','failed','divergent')\").fetchone()[0]==0, 'Active server operation'"
    cmd("docker", "exec", MANAGER, "python", "-c", check)


def require_config():
    if hashlib.sha256(TARGET.read_bytes()).hexdigest() != COMPOSE_SHA:
        raise RuntimeError("Live Compose differs from verified Ops digest")
    for key, value in REQUIRED.items():
        if h["properties"](PROPS).get(key) != value:
            raise RuntimeError(f"Unexpected Bedrock property: {key}")


def associations():
    entries = json.loads(ASSOC.read_text())
    if not isinstance(entries, list) or TELEMETRY not in entries or NAV not in entries:
        raise RuntimeError("Expected existing telemetry association")
    if [item for item in entries if item.get("pack_id") == DURABILITY["pack_id"]] != [OLD_DURABILITY]:
        raise RuntimeError("Expected exactly one durability 0.1.1 association")
    return entries


def file_map(root):
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError("Expected real pack directory")
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise RuntimeError("Unexpected pack file type")
        if path.is_file():
            data = path.read_bytes()
            result[str(path.relative_to(root))] = hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest()
    return result


def verify_old():
    if file_map(PACK) != OLD_FILES:
        raise RuntimeError("Installed 0.1.1 pack differs from tested source")


def verify_source():
    manifest = json.loads((SOURCE / "manifest.json").read_text())
    if manifest["header"]["uuid"] != DURABILITY["pack_id"] or manifest["header"]["version"] != DURABILITY["version"]:
        raise RuntimeError("Wrong durability pack version")
    if {"module_name": "@minecraft/server", "version": "2.0.0"} not in manifest["dependencies"]:
        raise RuntimeError("Wrong Script API dependency")
    old = json.loads((PACK / "manifest.json").read_text())
    if [(m["type"], m["uuid"]) for m in manifest["modules"]] != [(m["type"], m["uuid"]) for m in old["modules"]]:
        raise RuntimeError("Module identity changed")
    if any(m["version"] != DURABILITY["version"] for m in manifest["modules"]):
        raise RuntimeError("Wrong durability module version")
    if set(file_map(SOURCE)) != {
        "manifest.json", "scripts/main.js", "scripts/durability.js"
    }:
        raise RuntimeError("Unexpected pack contents")


def recent_logs(since):
    return subprocess.run(["docker", "logs", "--since", since, LIVE], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=15, check=True).stdout


def wait_for(since, predicate, label, seconds=90):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        logs = recent_logs(since)
        if predicate(logs):
            return logs
        if not inspect(LIVE)["State"]["Running"]:
            raise RuntimeError(f"Bedrock stopped before {label}")
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {label}")


def event_count(logs, kind):
    return sum(e.get("type") == kind for e in h["h"]["read_events"](logs))


def verify_start(live, since):
    after = h["wait_healthy"]()
    if after["Id"] != live["Id"] or after["Image"] != live["Image"]:
        raise RuntimeError("Unexpected container or image replacement")
    require_config()
    log = wait_for(since, lambda s: "[VANILLA_PLUS_NAV] ready 0.2.0" in s
                   and "[VANILLA_PLUS_DURABILITY] ready 0.1.2" in s
                   and event_count(s, "telemetry.started") > 0, "both pack startups")
    count = event_count(log, "snapshot.finished")
    cmd("docker", "exec", LIVE, "send-command", "scriptevent", "bedrock_telemetry:sync", "full")
    log = wait_for(since, lambda s: event_count(s, "snapshot.finished") > count, "fresh telemetry snapshot")
    if any(marker in log for marker in (
        "[VANILLA_PLUS_NAV] navigation event failed",
        "[VANILLA_PLUS_NAV] waypoint input failed",
        "[VANILLA_PLUS_NAV] waypoint menu failed",
        "[VANILLA_PLUS_DURABILITY] durability monitor failed",
    )):
        raise RuntimeError("Vanilla+ runtime reported an error")
    status = json.loads(cmd("docker", "exec", MANAGER, "craftcontrol", "telemetry", "status"))["status"]
    if not status["installed"] or not status["enabled"]:
        raise RuntimeError("Telemetry not recognized")
    if not h["h"]["healthy"](inspect(MANAGER)):
        raise RuntimeError("CraftControl unhealthy")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if os.geteuid() != 0 or socket.gethostname().split(".")[0].lower() != "nexus":
        raise RuntimeError("Run as root on Nexus only")
    with open("/run/lock/minecraft-telemetry-deploy.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(args.apply)


def deploy(apply):
    live = inspect(LIVE)
    if not h["h"]["healthy"](live) or not h["h"]["healthy"](inspect(MANAGER)):
        raise RuntimeError("Bedrock or CraftControl unhealthy")
    if h["h"]["mount_source"](live, "/data") != DATA:
        raise RuntimeError("Unexpected production data mount")
    if live["Config"]["Labels"].get("com.docker.compose.project") != LIVE:
        raise RuntimeError("Unexpected Compose ownership")
    for p in (DATA, WORLD, ASSOC, PROPS, TARGET, PACK.parent, PACK):
        if p.is_symlink():
            raise RuntimeError(f"Unexpected symlink: {p}")
    if not PACK.is_dir() or not (WORLD / "db").is_dir():
        raise RuntimeError("Missing installed durability pack or world")
    require_config()
    verify_old()
    verify_source()
    associations()
    require_idle()
    h["require_empty"]()
    print("PASS: Verified existing Compose, world, telemetry and durability source", flush=True)
    if not apply:
        print("PASS: Read-only preflight; no service changes")
        return

    base = Path("/var/backups/homelab/minecraft-bedrock")
    base.mkdir(parents=True, exist_ok=True)
    recovery = Path(tempfile.mkdtemp(prefix="durability-hud-", dir=base))
    print(f"Recovery directory: {recovery}", flush=True)
    stop_attempted = pack_replaced = association_changed = False
    desired = None
    try:
        require_idle()
        h["require_empty"]()
        if h["h"]["identity"](inspect(LIVE)) != h["h"]["identity"](live):
            raise RuntimeError("Bedrock changed during preflight")
        require_config()
        stop_attempted = True
        h["compose"]("stop", "-t", "60", LIVE)
        h["require_clean_stop"](inspect(LIVE), live["Id"])
        backup = h["fresh_backup"](live["Id"])
        (recovery / "backup-id").write_text(backup + "\n")
        verify_old()
        original = associations()
        cmd("cp", "-a", "--", str(ASSOC), str(recovery / ASSOC.name))
        old_copy = recovery / "pack-0.1.1"
        cmd("cp", "-a", "--", str(PACK), str(old_copy))
        if file_map(old_copy) != OLD_FILES:
            raise RuntimeError("Original pack backup verification failed")
        desired = [DURABILITY if item == OLD_DURABILITY else item for item in original]
        staged_assoc = recovery / "new-association.json"
        cmd("cp", "-a", "--", str(ASSOC), str(staged_assoc))
        staged_assoc.write_text(json.dumps(desired, indent=2) + "\n")
        with tempfile.TemporaryDirectory(prefix=".durability-hud-stage-", dir=PACK.parent) as tmp:
            staged = Path(tmp) / "pack"
            shutil.copytree(SOURCE, staged)
            for p in [staged, *staged.rglob("*")]:
                os.chown(p, 568, 568)
                p.chmod(0o755 if p.is_dir() else 0o644)
            verify_old()
            os.rename(PACK, Path(tmp) / "old")
            pack_replaced = True
            os.rename(staged, PACK)
        if file_map(PACK) != file_map(SOURCE):
            raise RuntimeError("Installed pack readback mismatch")
        h["atomic_restore"](staged_assoc, ASSOC)
        association_changed = True
        if json.loads(ASSOC.read_text()) != desired:
            raise RuntimeError("Association readback mismatch")
        since = datetime.now(timezone.utc).isoformat()
        h["compose"]("start", LIVE)
        verify_start(live, since)
        if json.loads(ASSOC.read_text()) != desired:
            raise RuntimeError("Unexpected world pack association after startup")
        print("PASS: Durability 0.1.2, navigation and telemetry startup; fresh snapshot received")
        print("PASS: Existing Compose, image, Hard survival, disabled cheats and authentication preserved")
        print("PENDING: Xbox tooltip, held-tool wear and critical warning acceptance")
    except BaseException:
        if stop_attempted:
            print("FAIL: Restoring durability 0.1.1 only", flush=True)
            if inspect(LIVE)["State"]["Running"] and (pack_replaced or association_changed):
                h["compose"]("stop", "-t", "60", LIVE)
                h["require_clean_stop"](inspect(LIVE), live["Id"])
            if association_changed:
                if json.loads(ASSOC.read_text()) != desired:
                    raise RuntimeError("Rollback blocked by unexpected association drift")
                h["atomic_restore"](recovery / ASSOC.name, ASSOC)
            if pack_replaced:
                if file_map(old_copy) != OLD_FILES:
                    raise RuntimeError("Rollback blocked: old pack backup mismatch")
                if PACK.exists():
                    if file_map(PACK) != file_map(SOURCE):
                        raise RuntimeError("Rollback blocked: unexpected pack drift")
                    shutil.move(str(PACK), str(recovery / "failed-pack"))
                with tempfile.TemporaryDirectory(prefix=".durability-hud-rollback-", dir=PACK.parent) as tmp:
                    restored = Path(tmp) / "pack"
                    cmd("cp", "-a", "--", str(old_copy), str(restored))
                    os.rename(restored, PACK)
                verify_old()
            if not inspect(LIVE)["State"]["Running"]:
                h["compose"]("start", LIVE)
            h["wait_healthy"]()
            verify_old()
            associations()
            print("PASS: Original server healthy after rollback; world data not reverted")
        raise
    print("=== COMPLETE ===")


if __name__ == "__main__":
    main()
