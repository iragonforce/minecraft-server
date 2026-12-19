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

import zeroteam as z

VERSION = [1, 1, 109]  # Local build; force a client resource refresh.
PREVIOUS = [1, 1, 108]
OLD_BP, OLD_RP = (dict(pack, version=PREVIOUS) for pack in (z.BP, z.RP))
# Canonical relative path -> SHA-256 table digests for the native icon build.
BASELINE = {
    'behavior_packs': '23f7a3ace42dcb916ea3e46c82f57f7d6a73008fe12a978b42959dd963422d33',
    'resource_packs': 'c8cc745450ceee63db9e6327278cd1346247fb88d2330d7e78750ed71d379345',
}
BP = dict(z.BP, version=VERSION)
RP = dict(z.RP, version=VERSION)
MARKER = '[DurabilityHudViewer] Controls registered: dh:hide dh:show'
SCRIPTS = Path(__file__).resolve().parents[1] / 'packs/zeroteam-overlay/scripts'
PATHS = [p for p, _ in z.PACKS.values()]
FILES = [z.ASSOC, z.RESOURCE]


def baseline(data, old):
    for rel in PATHS:
        path = data / rel
        hashes = {key: hashlib.sha256((path / key).read_bytes()).hexdigest()
                  for key in z.d['file_map'](path)}
        if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != BASELINE[rel.parent.name]:
            raise RuntimeError('Expected exact installed 1.1.108 pair')
        shutil.copytree(path, old / rel)


def native_icons(path):
    # Keep the working title capture and panel. Images resolve against the
    # client's active item textures. Do not package any Minecraft art.
    ui = z.read(path)
    panel = ui['durability_hud_viewer_panel']
    label = panel['controls'][0]['durability_text']
    # Do not size a painted background from the entire set of conditional
    # images. Keep the accepted screen position, but draw only the active rows.
    panel.pop('texture')
    panel.pop('alpha')
    panel.update(type='panel', size=[68, 68], offset=[8, -95])
    label.update(offset=[14, 4], font_scale_factor=0.75, line_padding=4, shadow=True)
    row_pitch = 10.5
    source = (SCRIPTS / 'icons.js').read_text()
    textures = json.loads(source.split('export const textures = ', 1)[1].strip().removesuffix(';'))
    if not 0 < len(textures) <= 256:
        raise RuntimeError('Invalid icon table size')
    # Row zero can hold anything. Later rows can only hold worn armor or a
    # shield, with the row index reduced for every missing preceding item.
    limits = {'helmet': 1, 'chestplate': 2, 'elytra': 2, 'leggings': 3, 'boots': 4, 'shield': 5}
    for index, (item, texture) in enumerate(textures.items()):
        hi, lo = f'{index:02x}'
        for row in range(limits.get(item.split('_')[-1], 0) + 1):
            tag = f'§r§{row}§{hi}§{lo}§r'
            image = {
                'type': 'image', 'texture': 'textures/items/' + texture,
                'layer': 21, 'size': [9, 9], 'keep_ratio': True,
                'anchor_from': 'top_left', 'anchor_to': 'top_left',
                'offset': [3, 4 + row * row_pitch],
                'bindings': [{'binding_type': 'view',
                              'source_control_name': 'durability_hud_data_control',
                              'source_property_name': f"(not ((#preserved_text - '{tag}') = #preserved_text))",
                              'target_property_name': '#visible'}],
            }
            panel['controls'].append({f'item_{row}_{index}': image})
    path.write_text(json.dumps(ui, ensure_ascii=False, separators=(',', ':')) + '\n')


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
    for name in ('main.js', 'hud.js', 'icons.js'):
        shutil.copyfile(SCRIPTS / name, candidate / PATHS[0] / 'scripts' / name)
    font = candidate / PATHS[1] / 'font'
    (font / 'glyph_E5.png').unlink()  # generated private candidate only
    native_icons(candidate / PATHS[1] / 'ui/hud_screen.json')


def match(root, expected):
    for rel in PATHS:
        if z.d['file_map'](root / rel) != z.d['file_map'](expected / rel):
            raise RuntimeError(f'Unexpected pack files: {rel}')


def lists(entries, resources):
    if resources != [OLD_RP] or len(entries) != 3 or not all(
            item in entries for item in (OLD_BP, z.d['NAV'], z.d['TELEMETRY'])):
        raise RuntimeError('Expected only ZeroTeam 1.1.108, navigation and telemetry')
    return [[BP if e == OLD_BP else e for e in entries], [RP]]


def stage_test(archive, data, entries, resources):
    with tempfile.TemporaryDirectory(dir=data.parent) as scratch:
        old = Path(scratch) / 'old'
        vendor = Path(scratch) / 'vendor'
        z.extract(archive, vendor)
        baseline(data, old)
        # The pre-compact snapshot still names the preceding native icon build.
        controls = dict(z.BP, version=[1, 1, 107])
        if resources == [dict(z.RP, version=[1, 1, 107])] and controls in entries:
            entries = [OLD_BP if e == controls else e for e in entries]
            resources = [OLD_RP]
        desired = lists(entries, resources)
        for rel in PATHS:
            (data / rel).rename(old / rel.parent.name.replace('_packs', '_test_copy'))
        build(vendor, data)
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
                z.check_runtime(live, since, MARKER)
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
        old, candidate = Path(temp) / 'old', Path(temp) / 'controls'
        vendor = Path(temp) / 'vendor'
        z.extract(args.archive, vendor)
        baseline(z.DATA, old)
        build(vendor, candidate)
        deploy(old, candidate, args.apply)