#!/usr/bin/env python3
"""Guarded one-service telemetry deployment on Nexus. Dry-run by default."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import subprocess
import tempfile
import time

h = runpy.run_path(str(Path(__file__).with_name("telemetry-test.py")))
cmd, inspect = h["cmd"], h["inspect"]
LIVE, MANAGER = h["LIVE"], h["MANAGER"]
TARGET = Path("/srv/containers/compose/minecraft-bedrock/compose.yaml")
SOURCE = Path("hosts/nexus/files/srv/containers/compose/minecraft-bedrock/compose.yaml")
DATA = Path("/srv/containers/data/minecraft-server")
WORLD = DATA / "worlds/Serega Craft"
PACK = DATA / "behavior_packs/craftcontrol-telemetry"
ASSOC = WORLD / "world_behavior_packs.json"
PROPS = DATA / "server.properties"
LOG_LINE = b'      CONTENT_LOG_CONSOLE_OUTPUT_ENABLED: "true"\n'


def properties(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines()
                if "=" in line and not line.startswith("#"))


def verify_delta(original, desired):
    if LOG_LINE in original or desired.count(LOG_LINE) != 1:
        raise ValueError("Expected exactly one new logging environment override")
    if desired.replace(LOG_LINE, b"", 1) != original:
        raise ValueError("Live Compose differs beyond the approved one-line change")


def parse_player_count(log):
    matches = re.findall(r"There are\s+(\d+)\s*/\s*\d+\s+players? online", log, re.I)
    if not matches:
        raise ValueError("No explicit console player-count response")
    return int(matches[-1])


def require_empty():
    since = datetime.now(timezone.utc).isoformat()
    cmd("docker", "exec", LIVE, "send-command", "list")
    for _ in range(10):
        result = subprocess.run(["docker", "logs", "--since", since, LIVE],
                                text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=15, check=True)
        try:
            count = parse_player_count(result.stdout)
        except ValueError:
            time.sleep(1)
            continue
        if count:
            raise RuntimeError(f"{count} players online; refusing interruption")
        print("PASS: Bedrock reports zero online players")
        return
    raise RuntimeError("Cannot verify zero players; refusing interruption")


def compose(*args, timeout=180):
    return cmd("docker", "compose", "--project-directory", str(TARGET.parent),
               "-f", str(TARGET), "-p", LIVE, *args, timeout=timeout)


def install(ops, apply=False):
    args = ["python3", str(ops / "shared/unified/bin/install.py"),
            "--repo", str(ops), "--target", str(TARGET)]
    if apply:
        args.append("--apply")
    # The Ops guard reports structured conflicts on stdout, not stderr.
    # Expose both streams for this non-secret, target-specific operation.
    result = subprocess.run(args, text=True, capture_output=True, timeout=60)
    if result.stdout:
        print(result.stdout.strip(), flush=True)
    if result.stderr:
        print(result.stderr.strip(), flush=True)
    if result.returncode:
        raise RuntimeError(f"Ops deployment guard returned {result.returncode}")


def require_clean_stop(info, expected_id):
    state = info["State"]
    if (info["Id"] != expected_id or state["Running"] or
            state.get("Status") != "exited" or state.get("ExitCode") != 0 or
            state.get("OOMKilled")):
        raise RuntimeError("Bedrock did not stop cleanly; refusing offline backup")


def fresh_backup(expected_id):
    # CraftControl skips save hold/query when Bedrock is stopped.
    require_clean_stop(inspect(LIVE), expected_id)
    created = json.loads(cmd("docker", "exec", MANAGER, "craftcontrol",
                             "backup", "create", "--world", "Serega Craft", timeout=600))
    backup = created.get("id", "")
    if created.get("ok") is not True or not re.fullmatch(r"\d{8}T\d{6}\.\d{6}Z", backup):
        raise RuntimeError("Invalid coordinated backup creation receipt")
    result = json.loads(cmd("docker", "exec", MANAGER, "craftcontrol",
                            "backup", "verify", backup, timeout=300))
    if (result.get("ok") is not True or result.get("id") != backup or
            result["manifest"]["world"] != "Serega Craft" or
            not {"manager.db", "world.tar.gz", "configuration.tar.gz"} <=
            result["manifest"]["files"].keys()):
        raise RuntimeError("New backup verification failed")
    require_clean_stop(inspect(LIVE), expected_id)
    print(f"PASS: Fresh offline coordinated backup verified: {backup}")
    return backup


def atomic_restore(source, target):
    if target.is_symlink():
        raise RuntimeError(f"Refusing to replace symlink: {target}")
    with tempfile.TemporaryDirectory(prefix=".telemetry-restore-", dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        cmd("cp", "-a", "--", str(source), str(staged))
        os.replace(staged, target)


def wait_healthy():
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        info = inspect(LIVE)
        if h["healthy"](info):
            return info
        if not info["State"]["Running"]:
            raise RuntimeError("Bedrock stopped during startup")
        time.sleep(3)
    raise RuntimeError("Bedrock health deadline exceeded")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ops", type=Path, required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if os.geteuid() != 0 or socket.gethostname().split(".")[0].lower() != "nexus":
        raise RuntimeError("Run as root on Nexus only")
    # This lock protects against duplicate invocations of this installer.
    lock = open("/run/lock/minecraft-telemetry-deploy.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    ops = args.ops.resolve()
    live = inspect(LIVE)
    manager = inspect(MANAGER)
    if not h["healthy"](live) or not h["healthy"](manager):
        raise RuntimeError("Bedrock or CraftControl unhealthy")
    if h["mount_source"](live, "/data") != DATA:
        raise RuntimeError("Unexpected Bedrock data mount")
    if not any(m["Destination"] == "/minecraft-project/data" and not m["RW"]
               for m in manager["Mounts"]):
        raise RuntimeError("Unexpected CraftControl mount permission")
    labels = live["Config"]["Labels"]
    if labels.get("com.docker.compose.project") != LIVE:
        raise RuntimeError("Unexpected Compose ownership")
    for path in (TARGET, WORLD, PROPS, PACK.parent, ASSOC):
        if path.is_symlink():
            raise RuntimeError(f"Unexpected symlink: {path}")
    initial = properties(PROPS)
    required = {"level-name": "Serega Craft", "gamemode": "survival",
                "difficulty": "hard", "allow-cheats": "false",
                "online-mode": "true", "content-log-console-output-enabled": "false"}
    for k, v in required.items():
        if initial.get(k) != v:
            raise RuntimeError(f"Unexpected effective setting: {k}")
    if not (WORLD / "db").is_dir():
        raise RuntimeError("Active world database missing")
    if PACK.exists() or (PACK.parent / "minecraft-bedrock-telemetry").exists():
        raise RuntimeError("Existing telemetry directory; refusing overwrite")
    original = TARGET.read_bytes()
    desired = (ops / SOURCE).read_bytes()
    verify_delta(original, desired)
    install(ops)
    compose("config", "--quiet")
    status = json.loads(cmd("docker", "exec", MANAGER,
                             "craftcontrol", "telemetry", "status"))["status"]
    if status["world"] != "Serega Craft" or status["installed"] or status["enabled"] or status["source_version"] != "0.6.0":
        raise RuntimeError("Unexpected telemetry state")
    require_empty()
    if not args.apply:
        print("PASS: Read-only deployment preflight; no service changes")
        return

    recovery_base = Path("/var/backups/homelab/minecraft-bedrock")
    recovery_base.mkdir(parents=True, exist_ok=True)
    recovery = Path(tempfile.mkdtemp(prefix="telemetry-", dir=recovery_base))
    staged_pack = recovery / "pack"
    print(f"Recovery directory: {recovery}", flush=True)
    cmd("docker", "cp", f"{MANAGER}:/app/packs/telemetry/behavior_pack", str(staged_pack))
    # Validate the exact pack and the proposed association in a separate directory.
    staged_world = recovery / "association"
    staged_world.mkdir()
    if ASSOC.exists():
        cmd("cp", "-a", "--", str(ASSOC), str(staged_world / ASSOC.name))
    h["associate"](staged_pack, staged_world)
    for p in [staged_pack, *staged_pack.rglob("*")]:
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise RuntimeError("Unexpected pack file type")
        os.chown(p, 568, 568)
        p.chmod(0o755 if p.is_dir() else 0o644)
    os.chown(staged_world / ASSOC.name, 568, 568)
    (staged_world / ASSOC.name).chmod(0o644)
    require_empty()
    if TARGET.read_bytes() != original:
        raise RuntimeError("Compose changed during preflight")
    if inspect(LIVE)["Id"] != live["Id"]:
        raise RuntimeError("Bedrock changed during preflight")

    stop_attempted = False
    originals_ready = False
    pack_added = False
    association_changed = False
    compose_changed = False
    try:
        stop_attempted = True
        compose("stop", "-t", "60", LIVE)
        require_clean_stop(inspect(LIVE), live["Id"])
        print("PASS: Bedrock stopped cleanly; creating offline recovery set", flush=True)
        backup = fresh_backup(live["Id"])
        (recovery / "backup-id").write_text(backup + "\n")
        for p in (TARGET, PROPS, ASSOC):
            if p.exists():
                cmd("cp", "-a", "--", str(p), str(recovery / p.name))
        originals_ready = True
        # Re-read the association from the stopped world before installing.
        expected_assoc = (recovery / ASSOC.name)
        # associate on the stopped world's exact preimage, preserving all entries.
        if expected_assoc.exists():
            cmd("cp", "-a", "--", str(expected_assoc), str(staged_world / ASSOC.name))
        else:
            (staged_world / ASSOC.name).unlink(missing_ok=True)
        h["associate"](staged_pack, staged_world)
        os.chown(staged_world / ASSOC.name, 568, 568)
        (staged_world / ASSOC.name).chmod(0o644)
        if PACK.exists():
            raise RuntimeError("Pack appeared unexpectedly")
        with tempfile.TemporaryDirectory(prefix=".telemetry-stage-", dir=PACK.parent) as tmp:
            staged = Path(tmp) / "pack"
            cmd("cp", "-a", "--", str(staged_pack), str(staged))
            os.rename(staged, PACK)
        pack_added = True
        atomic_restore(staged_world / ASSOC.name, ASSOC)
        association_changed = True
        # Mark before apply in case the installer writes and then reports failure.
        compose_changed = True
        install(ops, apply=True)
        if TARGET.read_bytes() != desired:
            raise RuntimeError("Compose readback mismatch")
        compose("config", "--quiet")
        compose("up", "-d", "--no-deps", "--force-recreate", "--pull", "never", LIVE)
        after = wait_healthy()
        if after["Image"] != live["Image"]:
            raise RuntimeError("Bedrock image changed unexpectedly")
        actual = properties(PROPS)
        for k, v in required.items():
            expected = "true" if k == "content-log-console-output-enabled" else v
            if actual.get(k) != expected:
                raise RuntimeError(f"Effective property verification failed: {k}")
        log, _ = h["wait_event"](LIVE, "telemetry.started", seconds=90)
        count = sum(e.get("type") == "snapshot.finished" for e in h["read_events"](log))
        cmd("docker", "exec", LIVE, "send-command", "scriptevent bedrock_telemetry:sync full")
        h["wait_event"](LIVE, "snapshot.finished", count, 60)
        status = json.loads(cmd("docker", "exec", MANAGER, "craftcontrol",
                                 "telemetry", "status"))["status"]
        if not status["installed"] or not status["enabled"]:
            raise RuntimeError("CraftControl did not recognize active pack")
        if not h["healthy"](inspect(MANAGER)):
            raise RuntimeError("CraftControl health failed")
        print("PASS: Production telemetry startup and requested snapshot")
        print("PASS: CraftControl recognizes installed and enabled pack")
        print("PASS: Hard survival, cheats disabled, online authentication retained")
        print("PENDING: Real player-event ingestion and Xbox join")
    except BaseException:
        if stop_attempted:
            print("FAIL: Deployment verification; restoring preimages", flush=True)
            if originals_ready:
                compose("stop", "-t", "60", LIVE)
                if inspect(LIVE)["State"]["Running"]:
                    raise RuntimeError("Rollback refused: Bedrock still running")
                # Only remove the newly installed pack; never restore an old world.
                if pack_added and PACK.exists():
                    shutil.move(str(PACK), str(recovery / "failed-pack"))
                if association_changed:
                    if (recovery / ASSOC.name).exists():
                        atomic_restore(recovery / ASSOC.name, ASSOC)
                    elif ASSOC.exists():
                        shutil.move(str(ASSOC), str(recovery / "failed-association.json"))
                if compose_changed:
                    if TARGET.read_bytes() not in (original, desired):
                        raise RuntimeError("Rollback refused: unexpected concurrent Compose change")
                    atomic_restore(recovery / TARGET.name, TARGET)
                    atomic_restore(recovery / PROPS.name, PROPS)
                    compose("up", "-d", "--no-deps", "--force-recreate", "--pull", "never", LIVE)
                else:
                    compose("start", LIVE)
            else:
                compose("start", LIVE)
            wait_healthy()
            print("PASS: Original server healthy after targeted rollback")
        raise
    print("=== COMPLETE ===")


if __name__ == "__main__":
    main()
