"""Serega Craft: upgrade the pinned ZeroTeam pair in place, defaulting to preflight."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import tempfile

from PIL import Image, ImageDraw
import zeroteam as z

VERSION = [1, 1, 106]  # Local build of 1.1.6, distinct from the vendor release.
BP = dict(z.BP, version=VERSION)
RP = dict(z.RP, version=VERSION)
MARKER = '[DurabilityHudViewer] Controls registered: dh:hide dh:show'
SCRIPTS = Path(__file__).resolve().parents[1] / 'packs/zeroteam-overlay/scripts'
PATHS = [p for p, _ in z.PACKS.values()]
FILES = [z.ASSOC, z.RESOURCE]


def icons(path):
    # Original 16px slot silhouettes. A separate page avoids E5 font conflicts.
    sheet = Image.new('RGBA', (256, 256))
    for index in range(7):
        cell = Image.new('RGBA', (16, 16))
        pen = ImageDraw.Draw(cell)
        color = '#a7eaff'
        light = '#ffffff'
        shade = '#438cbb'
        if index == 0:  # pick
            pen.line((2, 13, 11, 4), '#edb670', 3)
            pen.polygon([(1, 3), (6, 1), (11, 2), (14, 6), (14, 11), (10, 6), (6, 4)], color)
            pen.line((4, 2, 9, 2), light)
        elif index == 1:  # open face helmet
            pen.polygon([(1, 12), (1, 5), (4, 2), (11, 2), (14, 5), (14, 12),
                         (11, 13), (11, 8), (4, 8), (4, 13)], color)
            pen.line((4, 3, 10, 3), light)
            pen.line((3, 7, 12, 7), shade)
        elif index == 2:  # chestplate with neck and sleeves
            pen.polygon([(0, 3), (4, 1), (6, 5), (9, 5), (11, 1), (15, 3), (15, 8),
                         (12, 8), (12, 14), (3, 14), (3, 8), (0, 8)], color)
            pen.line((3, 13, 12, 13), shade, 2)
            pen.line((1, 4, 4, 3), light, 2)
        elif index == 3:  # split leggings
            pen.rectangle((2, 1, 13, 6), color)
            for x in (2, 10):
                pen.rectangle((x, 6, x + 3, 14), color)
                pen.line((x, 13, x + 3, 13), shade)
            pen.line((2, 3, 13, 3), shade, 2)
            pen.rectangle((7, 2, 8, 4), '#ffde77')
        elif index == 4:  # two boots, toes pointing outwards
            for x, toe in [(3, 0), (9, 9)]:
                pen.rectangle((x, 3, x + 3, 12), color)
                pen.rectangle((toe, 9, toe + 6, 12), color)
                pen.rectangle((toe, 12, toe + 6, 13), shade)
                pen.line((x, 4, x + 3, 4), light)
        elif index == 5:  # shield
            pen.polygon([(2, 2), (13, 2), (13, 10), (8, 15), (2, 10)], '#e5a76d', light)
            pen.line((7, 3, 7, 12), '#97653b', 2)
        else:  # wings
            for side in (0, 1):
                pen.polygon([(15-x if side else x, y) for x, y in
                             [(7, 2), (3, 4), (0, 14), (5, 11), (7, 6)]], '#be9eff', light)
        sheet.paste(cell, (16 * index, 16))
    sheet.save(path)


def build(old, candidate):
    for rel in PATHS:
        dst = candidate / rel
        shutil.copytree(old / rel, dst)
        manifest = dst / 'manifest.json'
        data = z.read(manifest)
        for part in [data['header'], *data['modules'], *data['dependencies']]:
            if 'uuid' in part:
                part['version'] = VERSION
        manifest.write_text(json.dumps(data, indent=2) + '\n')
    for name in ('main.js', 'hud.js'):
        shutil.copyfile(SCRIPTS / name, candidate / PATHS[0] / 'scripts' / name)
    font = candidate / PATHS[1] / 'font'
    (font / 'glyph_E5.png').unlink()  # generated private candidate only
    icons(font / 'glyph_F4.png')


def match(root, expected):
    for rel in PATHS:
        if z.d['file_map'](root / rel) != z.d['file_map'](expected / rel):
            raise RuntimeError(f'Unexpected pack files: {rel}')


def lists(entries, resources):
    if resources != [z.RP] or len(entries) != 3 or not all(
            item in entries for item in (z.BP, z.d['NAV'], z.d['TELEMETRY'])):
        raise RuntimeError('Expected only ZeroTeam 1.1.6, navigation and telemetry')
    return [[BP if e == z.BP else e for e in entries], [RP]]


def stage_test(archive, data, entries, resources):
    with tempfile.TemporaryDirectory(dir=data.parent) as scratch:
        old = Path(scratch)
        z.extract(archive, old)
        match(data, old)
        # The verified pre-ZeroTeam world has the inspector; the live files are 1.1.6.
        if not resources and z.d['DURABILITY'] in entries:
            entries, resources = z.replace_inspector(entries), [z.RP]
        desired = lists(entries, resources)
        for rel in PATHS:
            (data / rel).rename(old / rel.parent.name.replace('_packs', '_test_copy'))
        build(old, data)
        return desired


def policy():
    d = z.d
    props = z.h['properties'](d['PROPS'])
    if (hashlib.sha256(d['TARGET'].read_bytes()).hexdigest() != d['COMPOSE_SHA'] or
            any(props.get(k) != v for k, v in d['REQUIRED'].items())):
        raise RuntimeError('Server policy or Compose drift')


def deploy(old, candidate, apply):
    d, h = z.d, z.h
    live = d['inspect'](z.LIVE)
    if (not all(h['h']['healthy'](info) for info in (live, d['inspect'](d['MANAGER']))) or
            h['h']['mount_source'](live, '/data') != z.DATA or
            live['Config']['Labels'].get('com.docker.compose.project') != z.LIVE):
        raise RuntimeError('Unexpected Bedrock or manager state')
    for path in [*FILES, z.DATA, d['WORLD'], *(z.DATA / rel.parent for rel in PATHS)]:
        if path.is_symlink():
            raise RuntimeError('Unexpected symlink')
    policy()
    match(z.DATA, old)
    desired = lists(*map(z.read, FILES))
    d['require_idle']()
    print('PASS: existing ZeroTeam source, associations, service and policy')
    if not apply:
        h['require_empty']()
        return
    recovery = Path(tempfile.mkdtemp(prefix='hud-controls-', dir='/var/backups/homelab/minecraft-bedrock'))
    print('Recovery:', recovery, flush=True)
    with tempfile.TemporaryDirectory(dir=z.DATA.parent, prefix='.hud-swap-') as tmp:
        swap = Path(tmp)
        for rel in PATHS:
            dst = swap / 'new' / rel
            shutil.copytree(candidate / rel, dst)
            for path in [dst, *dst.rglob('*')]:
                os.chown(path, 568, 568)
                path.chmod(0o755 if path.is_dir() else 0o644)
            (swap / 'old' / rel.parent).mkdir(parents=True)
            if dst.stat().st_dev != (z.DATA / rel).stat().st_dev:
                raise RuntimeError('Atomic pack swap requires a single filesystem')
        match(swap / 'new', candidate)
        for file, entries in zip(FILES, desired):
            prepared = recovery / ('new-' + file.name)
            prepared.write_text(json.dumps(entries, indent=2) + '\n')
            os.chown(prepared, 568, 568)
            prepared.chmod(0o644)
        if h['h']['identity'](live) != h['h']['identity'](d['inspect'](z.LIVE)):
            raise RuntimeError('Server changed during staging')
        d['require_idle']()
        h['require_empty']()
        swapped, written = [], []
        try:
            h['compose']('stop', '-t', '60', z.LIVE)
            h['require_clean_stop'](d['inspect'](z.LIVE), live['Id'])
            (recovery / 'backup-id').write_text(h['fresh_backup'](live['Id']) + '\n')
            policy()
            match(z.DATA, old)
            if lists(*map(z.read, FILES)) != desired:
                raise RuntimeError('World association drift')
            for file in FILES:
                d['cmd']('cp', '-a', '--', str(file), str(recovery / file.name))
                if (recovery / file.name).read_bytes() != file.read_bytes():
                    raise RuntimeError('Invalid recovery list')
            for rel in PATHS:
                d['cmd']('cp', '-a', '--', str(z.DATA / rel), str(recovery / rel.parent))
                if d['file_map'](recovery / rel.parent) != d['file_map'](old / rel):
                    raise RuntimeError('Invalid recovery files')
            for rel in PATHS:
                (z.DATA / rel).rename(swap / 'old' / rel)
                swapped.append(rel)
                (swap / 'new' / rel).rename(z.DATA / rel)
            for file in FILES:
                h['atomic_restore'](recovery / ('new-' + file.name), file)
                written.append(file)
            since = datetime.now(timezone.utc).isoformat()
            h['compose']('start', z.LIVE)
            z.check_runtime(live, since, MARKER)
            match(z.DATA, candidate)
            policy()
            if list(map(z.read, FILES)) != desired:
                raise RuntimeError('Association readback mismatch')
            print('PASS: both commands registered, pack files verified, navigation and fresh telemetry')
        except BaseException:
            if swapped and d['inspect'](z.LIVE)['State']['Running']:
                h['require_empty']()
                h['compose']('stop', '-t', '60', z.LIVE)
                h['require_clean_stop'](d['inspect'](z.LIVE), live['Id'])
            for file in written:
                if z.read(file) != z.read(recovery / ('new-' + file.name)):
                    raise RuntimeError('Rollback blocked by external association changes')
                h['atomic_restore'](recovery / file.name, file)
            for rel in swapped:
                if (z.DATA / rel).exists():
                    if d['file_map'](z.DATA / rel) != d['file_map'](candidate / rel):
                        raise RuntimeError('Rollback blocked by external pack changes')
                    (z.DATA / rel).rename(swap / 'new' / rel)
                (swap / 'old' / rel).rename(z.DATA / rel)
            if not d['inspect'](z.LIVE)['State']['Running']:
                since = datetime.now(timezone.utc).isoformat()
                h['compose']('start', z.LIVE)
                z.check_runtime(live, since, z.MARKER)
            match(z.DATA, old)
            lists(*map(z.read, FILES))
            print('PASS: original pair verified; no world restore')
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if socket.gethostname().split('.')[0] != 'nexus' or os.geteuid() != 0:
        parser.error('Run as root on Nexus only')
    with (open('/run/lock/minecraft-telemetry-deploy.lock', 'a') as lock,
          open('/run/lock/craftcontrol-backup.lock', 'a') as backup,
          tempfile.TemporaryDirectory(dir=args.archive.absolute().parent) as temp):
        for handle in (lock, backup):
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old, candidate = Path(temp) / 'vendor', Path(temp) / 'controls'
        z.extract(args.archive, old)
        build(old, candidate)
        deploy(old, candidate, args.apply)
