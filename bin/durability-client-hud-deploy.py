#!/usr/bin/env python3
"""Guarded paired durability 0.2.0 installation on Nexus; dry-run by default."""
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

legacy = runpy.run_path(str(Path(__file__).with_name('durability-hud-deploy.py')))
h = legacy['h']
cmd, inspect = h['cmd'], h['inspect']
LIVE, MANAGER, DATA, WORLD, ASSOC, PROPS, TARGET = (h[k] for k in
    ('LIVE', 'MANAGER', 'DATA', 'WORLD', 'ASSOC', 'PROPS', 'TARGET'))
PACK, SOURCE = legacy['PACK'], legacy['SOURCE']
HUD_SOURCE = SOURCE.with_name('vanilla-plus-durability-hud')
HUD_PACK = DATA / 'resource_packs' / HUD_SOURCE.name
HUD_ASSOC = WORLD / 'world_resource_packs.json'
OLD = {**legacy['DURABILITY'], 'version': [0, 1, 4]}
NEW = {**OLD, 'version': [0, 2, 0]}
HUD = {'pack_id': '2aa38625-b5a7-4394-879d-f2a0873d9d8c', 'version': [0, 2, 0]}
OLD_FILES = {'manifest.json': '0b7ee0688b006eba173730b5544de7414b111d20',
             'scripts/main.js': 'a256b775e01b36508187cd047b3d4e9f320479b5',
             'scripts/durability.js': '5938c28d7d880ee11074a301c5ec15be1cefd4d6'}
NEW_FILES = {'manifest.json': '5246c407d8f57e6cb2e0860ebb84d03fb944e2e6',
             'scripts/main.js': '5ae7b5fe0d3a6fc64de8866b832762b7c9bf124e',
             'scripts/durability.js': '043d64d037203e0a6fc5641dd1a9701453809827'}
HUD_FILES = {'manifest.json': 'd66feaa4a4dcd035784dc8c000e0f25e8b42641e',
             'ui/hud_screen.json': 'f7e028caac29ea32cf6ec205b40115624843f537'}
OLD_COMPOSE = legacy['COMPOSE_SHA']
NEW_COMPOSE = 'dcef194080caac7b004fdb800a2b272c8e52e0f1e7a87948a48277aab6276275'
file_map = legacy['file_map']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def config(required):
    expected = {**legacy['REQUIRED'], 'texturepack-required': str(required).lower()}
    properties = h['properties'](PROPS)
    if sha(TARGET) != (NEW_COMPOSE if required else OLD_COMPOSE):
        raise RuntimeError('Unexpected Compose digest')
    for key, value in expected.items():
        if properties.get(key) != value:
            raise RuntimeError(f'Unexpected Bedrock property: {key}')


def render(path):
    result = subprocess.run(['docker', 'compose', '--project-directory', str(TARGET.parent),
                             '-f', str(path), '-p', LIVE, 'config', '--format', 'json'],
                            capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError('Compose configuration did not validate; sensitive output suppressed')
    return json.loads(result.stdout)


def check_compose(source):
    if source.is_symlink() or sha(source) != NEW_COMPOSE:
        raise RuntimeError('Compose source does not match canonical Ops candidate')
    old, new = render(TARGET), render(source)
    environment = old['services'][LIVE]['environment']
    if environment.get('TEXTUREPACK_REQUIRED') != 'false':
        raise RuntimeError('Unexpected original resource pack policy')
    environment['TEXTUREPACK_REQUIRED'] = 'true'
    if old != new:
        raise RuntimeError('Compose changes more than TEXTUREPACK_REQUIRED')


def original_packs():
    entries = read(ASSOC)
    if (not isinstance(entries, list) or legacy['NAV'] not in entries or
        legacy['TELEMETRY'] not in entries or
        [entry for entry in entries if entry['pack_id'] == OLD['pack_id']] != [OLD]):
        raise RuntimeError('Unexpected starting world behavior packs')
    if HUD_PACK.exists() or HUD_ASSOC.exists() or file_map(PACK) != OLD_FILES:
        raise RuntimeError('Expected exact 0.1.4 pack and no world HUD association')
    return entries


def stage_tree(source, destination):
    shutil.copytree(source, destination)
    for path in [destination, *destination.rglob('*')]:
        os.chown(path, 568, 568)
        path.chmod(0o755 if path.is_dir() else 0o644)


def active_container():
    names = cmd('docker', 'ps', '-a', '--filter', f'name=^/{LIVE}$', '--format', '{{.Names}}')
    return inspect(LIVE) if LIVE in names.splitlines() else None


def recreate():
    h['compose']('up', '-d', '--no-deps', '--force-recreate', '--pull', 'never', LIVE)


def verify_start(original, since, desired):
    live = h['wait_healthy']()
    if (live['Id'] == original['Id'] or live['Image'] != original['Image'] or
        h['h']['mount_source'](live, '/data') != DATA or
        [v for v in live['Config']['Env'] if v.startswith('TEXTUREPACK_REQUIRED=')] != ['TEXTUREPACK_REQUIRED=true']):
        raise RuntimeError('Unexpected container identity, image, mount or HUD policy after recreation')
    config(True)
    if file_map(PACK) != NEW_FILES or file_map(HUD_PACK) != HUD_FILES or read(ASSOC) != desired or read(HUD_ASSOC) != [HUD]:
        raise RuntimeError('Live paired pack readback mismatch')
    count, wait_for = legacy['event_count'], legacy['wait_for']
    logs = wait_for(since, lambda s: all(marker in s for marker in (
        'Version: 1.26.70.3', '[VANILLA_PLUS_DURABILITY] ready 0.2.0',
        '[VANILLA_PLUS_NAV] ready 0.2.0')) and count(s, 'telemetry.started'), 'pack startup')
    before = count(logs, 'snapshot.finished')
    cmd('docker', 'exec', LIVE, 'send-command', 'scriptevent', 'bedrock_telemetry:sync', 'full')
    logs = wait_for(since, lambda s: count(s, 'snapshot.finished') > before, 'fresh telemetry snapshot')
    if 'durability monitor failed' in logs or ('[Scripting]' in logs and any(
        '[Scripting]' in line and ('ERROR]' in line or '] [error]' in line.lower())
        for line in logs.splitlines()
    )):
        raise RuntimeError('Vanilla+ scripting error')
    status = json.loads(cmd('docker', 'exec', MANAGER, 'craftcontrol', 'telemetry', 'status'))['status']
    if not status['installed'] or not status['enabled'] or not h['h']['healthy'](inspect(MANAGER)):
        raise RuntimeError('CraftControl unhealthy or telemetry not recognized')
    if subprocess.run(['systemctl', 'is-active', '--quiet', 'nethernet-proxy.service']).returncode:
        raise RuntimeError('Existing Xbox LAN relay is not active')
    print('PASS: Recreated Bedrock healthy with pinned image, required HUD, unchanged world and fresh telemetry snapshot')
    print('PENDING: Xbox resource download, display layout and gameplay')


def deploy(source, apply):
    live = inspect(LIVE)
    if (not h['h']['healthy'](live) or not h['h']['healthy'](inspect(MANAGER)) or
        h['h']['mount_source'](live, '/data') != DATA or
        live['Config']['Labels'].get('com.docker.compose.project') != LIVE):
        raise RuntimeError('Unexpected or unhealthy production container')
    for path in (DATA, WORLD, ASSOC, PROPS, TARGET, PACK.parent, PACK, HUD_PACK.parent, HUD_PACK, HUD_ASSOC):
        if path.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {path}')
    config(False)
    check_compose(source)
    original = original_packs()
    if file_map(SOURCE) != NEW_FILES or file_map(HUD_SOURCE) != HUD_FILES:
        raise RuntimeError('Candidate pack bytes differ from tested source')
    legacy['require_idle']()
    h['require_empty']()
    print('PASS: Exact 0.1.4 preimage, both candidate packs and single-property Compose diff verified')
    if not apply:
        print('PASS: Read-only preflight; no service changes')
        return

    desired = [NEW if item == OLD else item for item in original]
    recovery = Path(tempfile.mkdtemp(prefix='durability-client-hud-', dir='/var/backups/homelab/minecraft-bedrock'))
    print(f'Recovery directory: {recovery}', flush=True)
    stops = set()
    try:
        legacy['require_idle']()
        h['require_empty']()
        if h['h']['identity'](inspect(LIVE)) != h['h']['identity'](live):
            raise RuntimeError('Bedrock changed during preflight')
        config(False)
        stops.add('stop')
        h['compose']('stop', '-t', '60', LIVE)
        h['require_clean_stop'](inspect(LIVE), live['Id'])
        (recovery / 'backup-id').write_text(h['fresh_backup'](live['Id']) + '\n')
        if original_packs() != original:
            raise RuntimeError('World association changed before writes')
        for path in (ASSOC, TARGET, PROPS):
            cmd('cp', '-a', '--', str(path), str(recovery / path.name))
        previous_pack = recovery / 'pack-0.1.4'
        cmd('cp', '-a', '--', str(PACK), str(previous_pack))
        if file_map(previous_pack) != OLD_FILES or sha(recovery / TARGET.name) != OLD_COMPOSE:
            raise RuntimeError('Recovery verification failed')

        with tempfile.TemporaryDirectory(prefix='.durability-client-stage-', dir=PACK.parent) as tmp:
            tmp = Path(tmp)
            stage_tree(SOURCE, tmp / 'new')
            os.rename(PACK, tmp / 'old')
            stops.add('behavior')
            os.rename(tmp / 'new', PACK)
        with tempfile.TemporaryDirectory(prefix='.durability-client-stage-', dir=HUD_PACK.parent) as tmp:
            stage_tree(HUD_SOURCE, Path(tmp) / 'resource')
            os.rename(Path(tmp) / 'resource', HUD_PACK)
            stops.add('resource')
        new_behavior = recovery / 'new-behavior.json'
        cmd('cp', '-a', '--', str(ASSOC), str(new_behavior))
        new_behavior.write_text(json.dumps(desired, indent=2) + '\n')
        h['atomic_restore'](new_behavior, ASSOC)
        stops.add('association')
        new_resource = recovery / 'new-resource.json'
        new_resource.write_text(json.dumps([HUD], indent=2) + '\n')
        os.chown(new_resource, 568, 568)
        new_resource.chmod(0o644)
        h['atomic_restore'](new_resource, HUD_ASSOC)
        stops.add('hud-association')
        staged = recovery / 'new-compose.yaml'
        cmd('cp', '-a', '--', str(TARGET), str(staged))
        staged.write_bytes(source.read_bytes())
        h['atomic_restore'](staged, TARGET)
        stops.add('compose')
        if file_map(PACK) != NEW_FILES or file_map(HUD_PACK) != HUD_FILES or read(ASSOC) != desired or read(HUD_ASSOC) != [HUD] or sha(TARGET) != NEW_COMPOSE:
            raise RuntimeError('Staged paired pack readback mismatch')
        since = datetime.now(timezone.utc).isoformat()
        recreate()
        verify_start(live, since, desired)
    except BaseException:
        if 'stop' not in stops:
            raise
        print('FAIL: Attempting targeted rollback; no world data restore', flush=True)
        current = active_container()
        if current and current['State']['Running'] and stops != {'stop'}:
            h['require_empty']()
            h['compose']('stop', '-t', '60', LIVE)
            h['require_clean_stop'](inspect(LIVE), current['Id'])
        if 'compose' in stops:
            if sha(TARGET) != NEW_COMPOSE:
                raise RuntimeError('Rollback blocked by Compose drift')
            h['atomic_restore'](recovery / TARGET.name, TARGET)
            h['atomic_restore'](recovery / PROPS.name, PROPS)
        if 'hud-association' in stops:
            if read(HUD_ASSOC) != [HUD]:
                raise RuntimeError('Rollback blocked by HUD association drift')
            HUD_ASSOC.unlink()
        if 'association' in stops:
            if read(ASSOC) != desired:
                raise RuntimeError('Rollback blocked by behavior association drift')
            h['atomic_restore'](recovery / ASSOC.name, ASSOC)
        for flag, target, files in (('behavior', PACK, NEW_FILES), ('resource', HUD_PACK, HUD_FILES)):
            if flag in stops and target.exists():
                if file_map(target) != files:
                    raise RuntimeError('Rollback blocked by pack drift')
                shutil.move(str(target), str(recovery / f'failed-{flag}'))
        if 'behavior' in stops:
            if file_map(previous_pack) != OLD_FILES:
                raise RuntimeError('Rollback blocked by invalid recovery pack')
            with tempfile.TemporaryDirectory(prefix='.durability-client-recovery-', dir=PACK.parent) as tmp:
                restored = Path(tmp) / 'pack'
                cmd('cp', '-a', '--', str(previous_pack), str(restored))
                os.rename(restored, PACK)
        if 'compose' in stops:
            recreate()
        elif not current or not inspect(LIVE)['State']['Running']:
            h['compose']('start', LIVE)
        h['wait_healthy']()
        config(False)
        original_packs()
        print('PASS: 0.1.4 and original Compose restored; world data not reverted', flush=True)
        raise
    print('=== COMPLETE ===')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compose-source', required=True, type=Path, help='Pinned Ops Compose file')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0 or socket.gethostname().split('.')[0].lower() != 'nexus':
        raise RuntimeError('Run as root on Nexus only')
    with open('/run/lock/minecraft-telemetry-deploy.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(args.compose_source.absolute(), args.apply)


if __name__ == '__main__':
    main()
