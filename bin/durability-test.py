#!/usr/bin/env python3
"""Verify durability, navigation 0.2.0 and telemetry in an isolated backup copy."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tarfile
import tempfile
import time
import uuid

LIVE = "minecraft-bedrock"
MANAGER = "craftcontrol-backend"
PACK_ID = "8c916948-76c6-4aa5-91e0-97671dfd3830"


def cmd(*args, timeout=60):
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{' '.join(args)}: exit {p.returncode}: {p.stderr.strip()}")
    return p.stdout


def inspect(name):
    return json.loads(cmd("docker", "inspect", name))[0]


def mount_source(container, destination):
    matches = [Path(m["Source"]) for m in container["Mounts"]
               if m["Destination"] == destination and m["Type"] == "bind"]
    if len(matches) != 1:
        raise ValueError(f"Expected one bind mount at {destination}")
    return matches[0]


def runtime_binary(data, version):
    if not re.fullmatch(r"\d+(?:\.\d+){2,3}", version):
        raise ValueError("Expected a pinned numeric Bedrock VERSION")
    for p in (data / f"bedrock_server-{version}", data / "bedrock_server"):
        if p.is_file() and os.access(p, os.X_OK):
            return p
    raise FileNotFoundError(f"No executable bedrock_server-{version} or bedrock_server in {data}")


def restore_world(archive, extraction, destination):
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(extraction, filter="data")
    worlds = [p.parent for p in extraction.rglob("level.dat")
              if (p.parent / "db").is_dir()]
    if len(worlds) != 1:
        raise ValueError(f"Expected exactly one world, got {len(worlds)}")
    shutil.move(str(worlds[0]), str(destination))


def associate(pack, world):
    manifest = json.loads((pack / "manifest.json").read_text())
    header = manifest["header"]
    if header["uuid"] != PACK_ID or header["version"] != [0, 6, 0]:
        raise ValueError("Unexpected embedded telemetry UUID or version")
    if {"module_name": "@minecraft/server", "version": "2.0.0"} not in manifest["dependencies"]:
        raise ValueError("Unexpected Script API dependency")
    path = world / "world_behavior_packs.json"
    entries = json.loads(path.read_text()) if path.exists() else []
    if not isinstance(entries, list):
        raise ValueError("Invalid world pack association")
    entries = [p for p in entries if p["pack_id"] != PACK_ID]
    entries.append({"pack_id": PACK_ID, "version": header["version"]})
    path.write_text(json.dumps(entries, indent=2) + "\n")


def isolated_properties():
    # Network-none test cannot reach authentication services. Never use these
    # settings for production or attach this test container to a network.
    return (
        "server-name=Telemetry isolated test\nlevel-name=Serega Craft\n"
        "gamemode=survival\ndifficulty=hard\nallow-cheats=false\nonline-mode=false\n"
        "server-port=19132\nserver-portv6=19133\ntransport=raknet\n"
        "content-log-console-output-enabled=true\ncontent-log-level=info\n"
    )


def identity(info):
    return (info["Id"], info["State"]["StartedAt"], info["RestartCount"])


def healthy(info):
    return info["State"]["Running"] and info["State"].get("Health", {}).get("Status") == "healthy"


def read_events(log):
    for line in log.splitlines():
        if "[BEDROCK_TELEMETRY]" in line:
            try:
                event = json.loads(line.split("[BEDROCK_TELEMETRY]", 1)[1].strip())
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event


def wait_event(name, event_type, previous=0, seconds=120):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = subprocess.run(["docker", "logs", name], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
        log = result.stdout
        count = sum(e.get("type") == event_type for e in read_events(log))
        if result.returncode == 0 and count > previous:
            return log, count
        if not inspect(name)["State"]["Running"]:
            raise RuntimeError(f"Test container stopped before {event_type}\n{log[-6000:]}")
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {event_type}\n{log[-6000:]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-id", required=True)
    parser.add_argument("--zeroteam", type=Path, help="Test the pinned ZeroTeam archive instead of the inspector")
    parser.add_argument("--controls", action="store_true", help="Test the HUD controls upgrade with --zeroteam")
    parser.add_argument("--visuals", type=Path, help="Test the resource overlays on the accepted HUD")
    parser.add_argument("--native-panes", action="store_true", help="Test the pane restoration on the visual stack")
    parser.add_argument("--books", action="store_true", help="Test book badges on the installed pane and shield stack")
    parser.add_argument("--run", action="store_true", help="Actually start an isolated test")
    args = parser.parse_args()
    if args.controls and not args.zeroteam:
        parser.error("--controls requires --zeroteam")
    if args.visuals and args.zeroteam:
        parser.error("--visuals uses the installed HUD instead of --zeroteam")
    if args.native_panes and not args.visuals:
        parser.error("--native-panes requires --visuals")
    if args.books and (args.visuals or args.zeroteam):
        parser.error("--books tests the installed visual stack")
    if not re.fullmatch(r"\d{8}T\d{6}\.\d{6}Z", args.backup_id):
        parser.error("Invalid backup ID")
    before = inspect(LIVE)
    if not healthy(before):
        raise RuntimeError("Production Bedrock is not healthy; refusing test")
    manager = inspect(MANAGER)
    live = mount_source(before, "/data")
    manager_data = mount_source(manager, "/data")
    environment = dict(e.split("=", 1) for e in before["Config"]["Env"] if "=" in e)
    version = environment.get("VERSION", "")
    print("=== PREFLIGHT ===", flush=True)
    print(f"Production data: {live}\nPinned version: {version}")
    binary = runtime_binary(live, version)
    print(f"PASS: Bedrock binary: {binary.name}")
    archive = manager_data / "backups/coordinated" / args.backup_id / "world.tar.gz"
    if not archive.is_file():
        raise FileNotFoundError(f"Backup archive not found: {archive}")
    verification = json.loads(cmd("docker", "exec", MANAGER, "craftcontrol",
                                  "backup", "verify", args.backup_id, timeout=180))
    if verification.get("ok") is not True or verification["manifest"]["world"] != "Serega Craft":
        raise RuntimeError("Backup verification or world identity failed")
    print("PASS: Coordinated backup verified")
    cmd("docker", "exec", MANAGER, "test", "-f", "/app/packs/telemetry/behavior_pack/manifest.json")
    print("PASS: Embedded telemetry source present")
    if not args.run:
        print("Read-only preflight complete; use --run for isolated startup")
        return
    if os.geteuid() != 0:
        raise RuntimeError("Run isolated test with sudo for staged file ownership")
    stage = Path(tempfile.mkdtemp(prefix="minecraft-durability-test.", dir=live.parent))
    data = stage / "data"
    worlds = data / "worlds"
    world = worlds / "Serega Craft"
    worlds.mkdir(parents=True)
    extraction = stage / "extracted"
    extraction.mkdir()
    # Container UID must traverse the bind mount; stage parent stays private.
    os.chmod(data, 0o755)
    print(f"=== PREPARE TEST ===\nTest artifacts: {stage}", flush=True)
    shutil.copy2(binary, data / "bedrock_server")
    for source in sorted(live.glob("*.so*")):
        if source.is_file():
            shutil.copy2(source, data / source.name)
    for name in ("behavior_packs", "resource_packs", "definitions", "config"):
        source = live / name
        if source.is_dir():
            shutil.copytree(source, data / name)
    for name in ("valid_known_packs.json",):
        if (live / name).is_file():
            shutil.copy2(live / name, data / name)
    restore_world(archive, extraction, world)
    print("PASS: Isolated backup restored")
    pack = data / "behavior_packs/craftcontrol-telemetry"
    if not pack.exists():
        pack.parent.mkdir(exist_ok=True)
        cmd("docker", "cp", f"{MANAGER}:/app/packs/telemetry/behavior_pack", str(pack))
    associate(pack, world)
    nav = Path(__file__).resolve().parents[1] / "packs/vanilla-plus-navigation"
    manifest = json.loads((nav / "manifest.json").read_text())
    header = manifest["header"]
    if header["uuid"] != "9d725eda-a68c-4db9-8199-350449855ee7" or header["version"] != [0, 2, 0]:
        raise RuntimeError("Unexpected navigation pack identity")
    if {"module_name": "@minecraft/server", "version": "2.0.0"} not in manifest["dependencies"]:
        raise RuntimeError("Unexpected navigation Script API dependency")
    if {"module_name": "@minecraft/server-ui", "version": "2.0.0"} not in manifest["dependencies"]:
        raise RuntimeError("Unexpected UI module dependency")
    target = data / "behavior_packs/vanilla-plus-navigation"
    if target.exists():
        old = json.loads((target / "manifest.json").read_text())["header"]
        if old["uuid"] != header["uuid"] or old["version"] not in ([0, 1, 0], [0, 2, 0]):
            raise RuntimeError("Unexpected existing navigation pack in isolated copy")
        if old["version"] == [0, 2, 0]:
            expected = {str(p.relative_to(nav)): p.read_bytes() for p in nav.rglob("*") if p.is_file()}
            actual = {str(p.relative_to(target)): p.read_bytes() for p in target.rglob("*") if p.is_file()}
            if expected != actual:
                raise RuntimeError("Existing navigation 0.2.0 differs from tested source")
        else:
            shutil.rmtree(target)
    if not target.exists():
        shutil.copytree(nav, target)
    association = world / "world_behavior_packs.json"
    entries = json.loads(association.read_text())
    matches = [item for item in entries if item["pack_id"] == header["uuid"]]
    if matches not in ([], [{"pack_id": header["uuid"], "version": [0, 1, 0]}], [{"pack_id": header["uuid"], "version": [0, 2, 0]}]):
        raise RuntimeError("Unexpected existing navigation association")
    entries = [{**item, "version": header["version"]} if item["pack_id"] == header["uuid"] else item for item in entries]
    if not matches:
        entries.append({"pack_id": header["uuid"], "version": header["version"]})
    resource_assoc = world / "world_resource_packs.json"
    if not (args.controls or args.visuals or args.books) and resource_assoc.is_file() and json.loads(resource_assoc.read_text()):
        raise RuntimeError("Expected no world resource pack associations")
    if args.books:
        import hud_upgrade as hud
        import book_badges
        panes = runpy.run_path(str(Path(__file__).with_name("restore-glass-panes.py")))
        resources = json.loads(resource_assoc.read_text())
        if resources == [hud.RP, panes["BLOCK"], panes["SHIELD"]]:
            resources[1] = panes["UPDATED"]  # pre-pane backup; live packs were copied above
        if resources != [hud.RP, panes["UPDATED"], panes["SHIELD"]] or hud.BP not in entries:
            raise RuntimeError("Expected the HUD, native-pane and shield stack")
        resources.append(book_badges.build(data / "resource_packs" / book_badges.NAME))
        resource_assoc.write_text(json.dumps(resources, indent=2) + "\n")
        marker = hud.MARKER
    elif args.visuals:
        import hud_upgrade as hud
        resources = json.loads(resource_assoc.read_text())
        previous_bp = dict(hud.BP, version=hud.PREVIOUS)
        if resources == [hud.OLD_RP] and previous_bp in entries:
            entries = [hud.BP if entry == previous_bp else entry for entry in entries]
            resources = [hud.RP]
        if resources != [hud.RP] or hud.BP not in entries:
            raise RuntimeError("Expected accepted HUD baseline in isolated world")
        visuals = runpy.run_path(str(Path(__file__).with_name("deploy-visual-tweaks.py")))
        if args.native_panes:
            panes = runpy.run_path(str(Path(__file__).with_name("restore-glass-panes.py")))
            inputs = stage / "reviewed-visuals"
            resources = visuals["stage"](args.visuals, inputs)
            for name, _, _ in visuals["PACKS"]:
                expected = inputs / "resource_packs" / name
                actual = data / "resource_packs" / name
                file_map = panes["d"]["file_map"]
                if file_map(actual) != file_map(expected):
                    raise RuntimeError("Unexpected installed visual assets in the test copy")
            old = data / "resource_packs" / panes["NAME"]
            temp = stage / "prior-block-pack"
            old.rename(temp)
            panes["build"](temp, old)
            resources = [panes["UPDATED"] if entry == panes["BLOCK"] else entry for entry in resources]
        else:
            resources = visuals["stage"](args.visuals, data)
        resource_assoc.write_text(json.dumps(resources, indent=2) + "\n")
        marker = hud.MARKER
    elif args.controls:
        import hud_upgrade
        resources = json.loads(resource_assoc.read_text()) if resource_assoc.exists() else []
        entries, resources = hud_upgrade.stage_test(args.zeroteam, data, entries, resources)
        resource_assoc.write_text(json.dumps(resources, indent=2) + "\n")
        marker = hud_upgrade.MARKER
    elif args.zeroteam:
        import zeroteam
        zeroteam.extract(args.zeroteam, data)
        entries = zeroteam.replace_inspector(entries)
        resource_assoc.write_text(json.dumps([zeroteam.RP], indent=2) + "\n")
        marker = zeroteam.MARKER
    else:
        durability = Path(__file__).resolve().parents[1] / "packs/vanilla-plus-durability"
        dur_manifest = json.loads((durability / "manifest.json").read_text())
        dur_header = dur_manifest["header"]
        if dur_header["uuid"] != "b1bd8e30-3c75-4f9c-aeba-a10c64a77c11" or dur_header["version"] != [0, 2, 1]:
            raise RuntimeError("Unexpected durability pack identity")
        if {entry.get("module_name"): entry["version"] for entry in dur_manifest["dependencies"]} != {
            "@minecraft/server": "2.0.0", "@minecraft/server-ui": "2.0.0"
        }:
            raise RuntimeError("Unexpected durability API dependency")
        dur_target = data / "behavior_packs/vanilla-plus-durability"
        if any(item["pack_id"] == dur_header["uuid"] for item in entries):
            raise RuntimeError("Durability pack already associated in backup")
        if dur_target.exists():
            if dur_target.is_symlink() or json.loads((dur_target / "manifest.json").read_text())["header"] != {
                **dur_header, "description": "Read-only durability for the paired Serega Craft HUD", "version": [0, 2, 0]
            }:
                raise RuntimeError("Unexpected inactive durability pack in isolated copy")
            shutil.rmtree(dur_target)
        shutil.copytree(durability, dur_target)
        entries.append({"pack_id": dur_header["uuid"], "version": dur_header["version"]})
        marker = "[VANILLA_PLUS_DURABILITY] ready 0.2.1"
    association.write_text(json.dumps(entries, indent=2) + "\n")
    # Never copy production settings, credentials, allowlists or operator files.
    (data / "server.properties").write_text(isolated_properties())
    for p in [data, *data.rglob("*")]:
        os.chown(p, 568, 568, follow_symlinks=False)
    print("PASS: Test pack associated; cheats disabled")
    name = "minecraft-durability-test-" + uuid.uuid4().hex[:12]
    created = False
    try:
        cmd("docker", "run", "-di", "--name", name, "--network", "none",
            "--pull", "never", "--cpus", "2", "--memory", "4g", "--user", "568:568",
            "--workdir", "/data", "--env", "LD_LIBRARY_PATH=.",
            "--mount", f"type=bind,src={data},dst=/data", "--entrypoint", "/bin/sh",
            before["Image"], "-c",
            "mkfifo /tmp/test-console && exec 3<>/tmp/test-console && exec ./bedrock_server <&3")
        created = True
        isolated = inspect(name)
        if isolated["HostConfig"]["NetworkMode"] != "none" or isolated["HostConfig"].get("PortBindings"):
            raise RuntimeError("Test container is not network-isolated")
        print("PASS: Test container network disabled; no published ports")
        log, _ = wait_event(name, "telemetry.started")
        print("PASS: Telemetry startup")
        deadline = time.monotonic() + 45
        while "[VANILLA_PLUS_NAV] ready 0.2.0" not in log:
            if time.monotonic() >= deadline or not inspect(name)["State"]["Running"]:
                raise RuntimeError("Navigation startup not confirmed")
            time.sleep(1)
            result = subprocess.run(["docker", "logs", name], text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
            if result.returncode != 0:
                raise RuntimeError("Cannot read isolated Bedrock logs")
            log = result.stdout
        print("PASS: Vanilla+ navigation loaded alongside telemetry")
        deadline = time.monotonic() + 45
        while marker not in log:
            if 'ERROR] [Scripting]' in log:
                raise RuntimeError('Script startup failed; inspect the private runtime log')
            if time.monotonic() >= deadline or not inspect(name)["State"]["Running"]:
                raise RuntimeError("Durability API probe/startup not confirmed")
            time.sleep(1)
            result = subprocess.run(["docker", "logs", name], text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
            if result.returncode != 0:
                raise RuntimeError("Cannot read isolated Bedrock logs")
            log = result.stdout
        print("PASS: Durability startup: " + marker)

        count = sum(e.get("type") == "snapshot.finished" for e in read_events(log))
        cmd("docker", "exec", name, "sh", "-c",
            'echo "scriptevent bedrock_telemetry:sync full" > /tmp/test-console', timeout=10)
        log, _ = wait_event(name, "snapshot.finished", count, 45)
        print("PASS: Requested snapshot received")
        if any(marker in log for marker in ("[VANILLA_PLUS_NAV] navigation event failed", "[VANILLA_PLUS_NAV] waypoint input failed", "[VANILLA_PLUS_DURABILITY] durability monitor failed")) or any(
            re.search(r"(?:ERROR\] \[Scripting\]|\[(?:Scripting|Script)\].*\[error\])", line, re.IGNORECASE)
            for line in log.splitlines()
        ):
            raise RuntimeError("Script error detected in isolated runtime")
        print("PASS: All three packs initialized; no detected script errors")

        for event in list(read_events(log))[-10:]:
            # Do not print player payloads or coordinates.
            print("Telemetry event:", event.get("type"))
    finally:
        if created:
            try:
                cmd("docker", "exec", name, "sh", "-c",
                    "echo stop > /tmp/test-console", timeout=5)
                cmd("docker", "wait", name, timeout=25)
            except (RuntimeError, subprocess.TimeoutExpired):
                cmd("docker", "stop", "-t", "10", name, timeout=20)
            finally:
                logs = subprocess.run(["docker", "logs", name], text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
                (stage / "runtime.log").write_text(logs.stdout)
                cmd("docker", "rm", name)
        after = inspect(LIVE)
        if identity(before) != identity(after) or not healthy(after):
            raise RuntimeError("Production health or identity changed during test")
        print("PASS: Production container remained healthy with unchanged start time")
    print("=== COMPLETE ===")


if __name__ == "__main__":
    main()
