#!/usr/bin/env python3
"""Guarded production upgrade of durability 0.1.0 to 0.1.1; dry-run by default."""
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
NAV = {"pack_id": "9d725eda-a68c-4db9-8199-350449855ee7", "version": [0, 2, 0]}
OLD = {"pack_id": "b1bd8e30-3c75-4f9c-aeba-a10c64a77c11", "version": [0, 1, 0]}
DURABILITY = {**OLD, "version": [0, 1, 1]}
OLD_HASHES = {
    "manifest.json": "dbeddc09dc1a453becb9d8d9b346eddac3594a772b0610b06ffc464a4c725aec",
    "scripts/durability.js": "57a0ac28e2a175c92d152c5f4f67c057487f364ae1b1ecf435dbb9abf708edc3",
    "scripts/main.js": "1a900ffbbb57a06e3fe021a8b95d07a347cb89f7dcec5fdfdb8fad02302b1650",
}
TELEMETRY = {"pack_id": "8c916948-76c6-4aa5-91e0-97671dfd3830", "version": [0, 6, 0]}
COMPOSE_SHA = "a6b10d2dd2631e6cfa52949e0b3dde46edd06d1e5a4c558f3bf6a073f0e8c5c1"
REQUIRED = {"level-name": "Serega Craft", "gamemode": "survival",
            "difficulty": "hard", "allow-cheats": "false", "online-mode": "true",
            "content-log-console-output-enabled": "true"}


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
        raise RuntimeError("Expected existing navigation 0.2.0 and telemetry associations")
    if [item for item in entries if item.get("pack_id") == OLD["pack_id"]] != [OLD]:
        raise RuntimeError("Expected exactly one durability 0.1.0 association")
    return entries


def pack_hashes(root):
    if not root.is_dir() or root.is_symlink():
        raise RuntimeError(f"Invalid pack directory: {root}")
    result = {}
    for p in root.rglob("*"):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise RuntimeError(f"Unexpected pack entry: {p}")
        if p.is_file():
            result[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def verify_old():
    if pack_hashes(PACK) != OLD_HASHES:
        raise RuntimeError("Installed durability 0.1.0 differs from approved source")


def verify_source():
    manifest = json.loads((SOURCE / "manifest.json").read_text())
    if manifest["header"]["uuid"] != DURABILITY["pack_id"] or manifest["header"]["version"] != DURABILITY["version"]:
        raise RuntimeError("Wrong durability pack version")
    if {"module_name": "@minecraft/server", "version": "2.0.0"} not in manifest["dependencies"]:
        raise RuntimeError("Wrong Script API dependency")
    if {str(p.relative_to(SOURCE)) for p in SOURCE.rglob("*") if p.is_file()} != {
        "manifest.json", "scripts/main.js", "scripts/durability.js"
    } or any(p.is_symlink() for p in SOURCE.rglob("*")):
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
                   and "[VANILLA_PLUS_DURABILITY] ready 0.1.1" in s
                   and event_count(s, "telemetry.started") > 0, "all three pack startups")
    count = event_count(log, "snapshot.finished")
    cmd("docker", "exec", LIVE, "send-command", "scriptevent", "bedrock_telemetry:sync", "full")
    log = wait_for(since, lambda s: event_count(s, "snapshot.finished") > count, "fresh telemetry snapshot")
    if any(marker in log for marker in ("[VANILLA_PLUS_NAV] navigation event failed", "[VANILLA_PLUS_NAV] waypoint input failed", "[VANILLA_PLUS_NAV] waypoint menu failed", "[VANILLA_PLUS_DURABILITY] durability monitor failed")):
        raise RuntimeError("Behavior pack runtime reported an error")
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
    if not (WORLD / "db").is_dir():
        raise RuntimeError("Missing world database")
    verify_old()
    require_config()
    verify_source()
    associations()
    require_idle()
    h["require_empty"]()
    print("PASS: Verified Compose, world, existing durability 0.1.0 source and upgrade to 0.1.1", flush=True)
    if not apply:
        print("PASS: Read-only preflight; no service changes")
        return

    base = Path("/var/backups/homelab/minecraft-bedrock")
    base.mkdir(parents=True, exist_ok=True)
    recovery = Path(tempfile.mkdtemp(prefix="durability-", dir=base))
    print(f"Recovery directory: {recovery}", flush=True)
    stop_attempted = pack_changed = association_changed = False
    desired = None
    try:
        require_idle()
        h["require_empty"]()
        if h["h"]["identity"](inspect(LIVE)) != h["h"]["identity"](live):
            raise RuntimeError("Bedrock changed during preflight")
        require_config()
        verify_old()
        associations()
        stop_attempted = True
        h["compose"]("stop", "-t", "60", LIVE)
        h["require_clean_stop"](inspect(LIVE), live["Id"])
        backup = h["fresh_backup"](live["Id"])
        (recovery / "backup-id").write_text(backup + "\n")
        original = associations()
        cmd("cp", "-a", "--", str(ASSOC), str(recovery / ASSOC.name))
        verify_old()
        cmd("cp", "-a", "--", str(PACK), str(recovery / "original-pack"))
        if pack_hashes(recovery / "original-pack") != OLD_HASHES:
            raise RuntimeError("Original pack recovery readback mismatch")
        desired = [DURABILITY if item == OLD else item for item in original]
        staged_assoc = recovery / "new-association.json"
        cmd("cp", "-a", "--", str(ASSOC), str(staged_assoc))
        staged_assoc.write_text(json.dumps(desired, indent=2) + "\n")
        with tempfile.TemporaryDirectory(prefix=".durability-stage-", dir=PACK.parent) as tmp:
            staged = Path(tmp) / "pack"
            shutil.copytree(SOURCE, staged)
            for p in [staged, *staged.rglob("*")]:
                os.chown(p, 568, 568)
                p.chmod(0o755 if p.is_dir() else 0o644)
            verify_old()
            pack_changed = True
            os.rename(PACK, Path(tmp) / "previous")
            os.rename(staged, PACK)
        for path in SOURCE.rglob("*"):
            if path.is_file() and (PACK / path.relative_to(SOURCE)).read_bytes() != path.read_bytes():
                raise RuntimeError("Installed durability file readback mismatch")
        association_changed = True
        h["atomic_restore"](staged_assoc, ASSOC)
        if json.loads(ASSOC.read_text()) != desired:
            raise RuntimeError("Association readback mismatch")
        since = datetime.now(timezone.utc).isoformat()
        h["compose"]("start", LIVE)
        verify_start(live, since)
        if json.loads(ASSOC.read_text()) != desired:
            raise RuntimeError("Unexpected world pack association after startup")
        print("PASS: Durability 0.1.1 API probe, navigation and telemetry startup; fresh snapshot received")
        print("PASS: Existing Compose, image, Hard survival, disabled cheats and authentication preserved")
        print("PENDING: In-game tooltip timing, numeric display, warnings and controller acceptance")
    except BaseException:
        if stop_attempted:
            print("FAIL: Restoring only durability changes", flush=True)
            if inspect(LIVE)["State"]["Running"] and (pack_changed or association_changed):
                h["compose"]("stop", "-t", "60", LIVE)
                h["require_clean_stop"](inspect(LIVE), live["Id"])
            if association_changed:
                if json.loads(ASSOC.read_text()) not in (original, desired):
                    raise RuntimeError("Rollback blocked by unexpected association drift")
                h["atomic_restore"](recovery / ASSOC.name, ASSOC)
            if pack_changed:
                if pack_hashes(recovery / "original-pack") != OLD_HASHES:
                    raise RuntimeError("Rollback pack recovery mismatch")
                if PACK.exists():
                    if pack_hashes(PACK) not in (OLD_HASHES, pack_hashes(SOURCE)):
                        raise RuntimeError("Rollback blocked by unexpected pack drift")
                    shutil.move(str(PACK), str(recovery / "failed-pack"))
                with tempfile.TemporaryDirectory(prefix=".durability-rollback-", dir=PACK.parent) as tmp:
                    restored = Path(tmp) / "pack"
                    cmd("cp", "-a", "--", str(recovery / "original-pack"), str(restored))
                    os.rename(restored, PACK)
                verify_old()
            if not inspect(LIVE)["State"]["Running"]:
                h["compose"]("start", LIVE)
            h["wait_healthy"]()
            print("PASS: Original server healthy after rollback; world data not reverted")
        raise
    print("=== COMPLETE ===")


if __name__ == "__main__":
    main()
