#!/usr/bin/env python3
"""Stage or install the two reviewed resource-only packs on the accepted HUD baseline."""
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
import tempfile
import zipfile

import hud_upgrade as hud

z, d, h = hud.z, hud.z.d, hud.z.h
PACKS = (
    ('Serega-Block-Tweaks', '56f46df29a3789c8257dd26a8395f47c2eb0b6cd7593b6501bccf90c40ad01e2',
     'de23dd14-a26f-4725-80a0-59dc5025e344'),
    ('Serega-Lower-Shield', 'fb007be0e73fa56896f214184187ba04ad30060c901df6ece5a161067f202492',
     'fc9c1825-7ff4-4010-a56d-1d6e60fd3b5e'),
)


def stage(source, data):
    associations = [hud.RP]
    for name, digest, uid in PACKS:
        archive = source / f'{name}.mcpack'
        payload = archive.read_bytes()
        if hashlib.sha256(payload).hexdigest() != digest:
            raise RuntimeError(f'Unexpected archive: {name}')
        import io
        with zipfile.ZipFile(io.BytesIO(payload)) as pack:
            entry = {'pack_id': uid, 'version': [1, 0, 0]}
            meta = json.loads(pack.read('manifest.json'))
            if (meta['header']['uuid'], meta['header']['version']) != (uid, entry['version']) or any(
                    m['type'] != 'resources' for m in meta['modules']):
                raise RuntimeError('Invalid visual pack manifest')
            dest = data / 'resource_packs' / name
            dest.mkdir(parents=True, exist_ok=False)
            for item in pack.namelist():
                rel = Path(item)
                if rel.is_absolute() or '..' in rel.parts or '\\' in item or item.endswith('/'):
                    raise RuntimeError('Unsafe archive entry')
                path = dest / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as f:
                    f.write(pack.read(item))
            associations.append(entry)
    return associations


def retain(backup, recovery):
    manager = d['inspect'](d['MANAGER'])
    root = h['h']['mount_source'](manager, '/data') / 'backups/coordinated' / backup
    copy = recovery / 'coordinated'
    shutil.copytree(root, copy)
    result = z.read(copy / 'manifest.json')
    for name in ('world.tar.gz', 'configuration.tar.gz', 'manager.db'):
        with (copy / name).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != result['files'][name]['sha256']:
                raise RuntimeError('Retained backup hash mismatch')
    print('PASS: copied and hash-verified pre-change checkpoint outside scheduled pruning', flush=True)


def deploy(source, apply, books=False):
    names = [name for name, _, _ in PACKS]
    baseline = [hud.RP]
    if books:
        import book_badges
        panes = runpy.run_path(str(Path(__file__).with_name('restore-glass-panes.py')))
        baseline += [panes['UPDATED'], panes['SHIELD']]
        names = [book_badges.NAME]
    live = d['inspect'](z.LIVE)
    if (not h['h']['healthy'](live) or h['h']['mount_source'](live, '/data') != z.DATA or
            live['Config']['Labels'].get('com.docker.compose.project') != z.LIVE):
        raise RuntimeError('Unexpected Bedrock identity or health')
    hud.policy()
    if any(p.is_symlink() for p in (z.DATA, d['WORLD'], z.ASSOC, z.RESOURCE, z.DATA / 'resource_packs')):
        raise RuntimeError('Unexpected production symlink')
    prior = z.RESOURCE.read_bytes()
    behavior = z.ASSOC.read_bytes()
    if json.loads(prior) != baseline or sorted(json.loads(behavior), key=lambda v: v['pack_id']) != sorted(
            [hud.BP, d['NAV'], d['TELEMETRY']], key=lambda v: v['pack_id']):
        raise RuntimeError('Unexpected behavior or resource stack for the selected upgrade')
    dest = z.DATA / 'resource_packs'
    if any((dest / name).exists() or (dest / name).is_symlink() for name in names):
        raise RuntimeError('Visual pack already present')
    with tempfile.TemporaryDirectory(dir=dest, prefix='.visual-stage-') as tmp:
        staged = Path(tmp)
        desired = baseline + [book_badges.build(staged / 'resource_packs' / book_badges.NAME)] if books else stage(source, staged)
        for path in staged.rglob('*'):
            os.chown(path, 568, 568)
            path.chmod(0o755 if path.is_dir() else 0o644)
        expected = {name: d['file_map'](staged / 'resource_packs' / name) for name in names}
        d['require_idle']()
        h['require_empty']()
        if not apply:
            print('PASS: candidate pack and deployment baseline verified')
            return
        prefix = 'before-book-badges-' if books else 'hud-only-before-visuals-'
        recovery = Path(tempfile.mkdtemp(prefix=prefix, dir='/var/backups/homelab/minecraft-bedrock'))
        shutil.copy2(z.RESOURCE, recovery / z.RESOURCE.name)
        shutil.copy2(z.ASSOC, recovery / z.ASSOC.name)
        shutil.copy2(d['TARGET'], recovery / 'compose.yaml')
        new = recovery / 'visual-associations.json'
        new.write_text(json.dumps(desired, indent=2) + '\n')
        os.chown(new, 568, 568)
        new.chmod(0o644)
        print('Recovery:', recovery, flush=True)
        h['require_empty']()
        installed, changed = [], False
        try:
            h['compose']('stop', '-t', '60', z.LIVE)
            h['require_clean_stop'](d['inspect'](z.LIVE), live['Id'])
            backup = h['fresh_backup'](live['Id'])
            (recovery / 'backup-id').write_text(backup + '\n')
            retain(backup, recovery)
            if z.RESOURCE.read_bytes() != prior or z.ASSOC.read_bytes() != behavior:
                raise RuntimeError('World association drift')
            for name in names:
                (staged / 'resource_packs' / name).rename(dest / name)
                installed.append(name)
            h['atomic_restore'](new, z.RESOURCE)
            changed = True
            since = datetime.now(timezone.utc).isoformat()
            h['compose']('start', z.LIVE)
            z.check_runtime(live, since, hud.MARKER)
            hud.policy()
            if (z.read(z.RESOURCE) != desired or z.ASSOC.read_bytes() != behavior or
                    any(d['file_map'](dest / name) != expected[name] for name in installed)):
                raise RuntimeError('Production visual readback mismatch')
            print('PASS: visual assets and associations, unchanged behavior list and optional resource policy')
        except BaseException:
            if installed and d['inspect'](z.LIVE)['State']['Running']:
                h['require_empty']()
                h['compose']('stop', '-t', '60', z.LIVE)
                h['require_clean_stop'](d['inspect'](z.LIVE), live['Id'])
            if changed:
                if z.read(z.RESOURCE) != desired:
                    raise RuntimeError('Rollback blocked by world resource association drift')
                h['atomic_restore'](recovery / z.RESOURCE.name, z.RESOURCE)
            for name in installed:
                if d['file_map'](dest / name) != expected[name]:
                    raise RuntimeError('Rollback blocked by visual file drift')
                shutil.move(str(dest / name), recovery / name)
            if not d['inspect'](z.LIVE)['State']['Running']:
                since = datetime.now(timezone.utc).isoformat()
                h['compose']('start', z.LIVE)
                z.check_runtime(live, since, hud.MARKER)
            if z.RESOURCE.read_bytes() != prior:
                raise RuntimeError('Rollback readback mismatch')
            print('PASS: previous resource stack restored without restoring world data')
            raise


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, nargs='?', help='Directory containing the two reviewed .mcpack files')
    cli.add_argument('--books', action='store_true', help='Build and install the first-party chest overlay instead')
    cli.add_argument('--apply', action='store_true', help='Apply after a zero-player check and verified backup')
    args = cli.parse_args()
    if args.books == (args.source is not None):
        cli.error('Choose either a source directory or --books')
    if socket.gethostname().split('.')[0] != 'nexus' or os.geteuid() != 0:
        cli.error('Run as root on Nexus')
    with open('/run/lock/minecraft-telemetry-deploy.lock', 'a') as lock, open('/run/lock/craftcontrol-backup.lock', 'a') as backup:
        for handle in (lock, backup):
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(args.source, args.apply, args.books)
