#!/usr/bin/env python3
"""Restore the client's plain pane textures while keeping full glass blocks clear."""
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

import hud_upgrade as hud

z, d, h = hud.z, hud.z.d, hud.z.h
NAME = 'Serega-Block-Tweaks'
BLOCK = {'pack_id': 'de23dd14-a26f-4725-80a0-59dc5025e344', 'version': [1, 0, 0]}
UPDATED = dict(BLOCK, version=[1, 0, 1])
SHIELD = {'pack_id': 'fc9c1825-7ff4-4010-a56d-1d6e60fd3b5e', 'version': [1, 0, 0]}
BASELINE = '5f67a8023c3273fb547d6305f4fe3d6885800cee0b0cf9ea025ab3615871a456'
TILE = 'serega_clear_full_glass'


def digest(root):
    files = d['file_map'](root)
    return hashlib.sha256(json.dumps({key: hashlib.sha256((root / key).read_bytes()).hexdigest()
                                      for key in files}, sort_keys=True).encode()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def build(source, target):
    if digest(source) != BASELINE:
        raise RuntimeError('Unexpected source Block Tweaks 1.0.0')
    shutil.copytree(source, target, copy_function=shutil.copy2)
    textures = target / 'textures'
    tiles = textures / 'blocks'
    (tiles / 'glass.png').rename(tiles / (TILE + '.png'))
    (tiles / 'glass_pane_top.png').unlink()  # candidate copy, not the live pack
    atlas = textures / 'terrain_texture.json'
    texture_map = z.read(atlas)
    texture_map['texture_data'][TILE] = {'textures': 'textures/blocks/' + TILE}
    save(atlas, texture_map)
    blocks = target / 'blocks.json'
    block_map = z.read(blocks)
    block_map['glass'] = {'sound': 'glass', 'textures': TILE}
    save(blocks, block_map)
    manifest = target / 'manifest.json'
    meta = z.read(manifest)
    meta['header']['version'] = UPDATED['version']
    meta['header']['description'] = 'Clear full glass blocks, native panes, redstone and growth indicators'
    for module in meta['modules']:
        module['version'] = UPDATED['version']
    save(manifest, meta)


def deploy(apply):
    before = d['inspect'](z.LIVE)
    if (not h['h']['healthy'](before) or h['h']['mount_source'](before, '/data') != z.DATA or
            before['Config']['Labels'].get('com.docker.compose.project') != z.LIVE):
        raise RuntimeError('Unexpected production server')
    hud.policy()
    root = z.DATA / 'resource_packs'
    pack = root / NAME
    if any(p.is_symlink() for p in (z.DATA, d['WORLD'], root, pack, z.RESOURCE, z.ASSOC)):
        raise RuntimeError('Unexpected symlink')
    original = z.RESOURCE.read_bytes()
    behavior = z.ASSOC.read_bytes()
    if json.loads(original) != [hud.RP, BLOCK, SHIELD]:
        raise RuntimeError('Unexpected world resource stack')
    desired = [hud.RP, UPDATED, SHIELD]
    with tempfile.TemporaryDirectory(dir=root, prefix='.pane-stage-') as temp:
        staged = Path(temp) / NAME
        prior_pack = Path(temp) / 'prior'
        build(pack, staged)
        for path in (staged, *staged.rglob('*')):
            os.chown(path, 568, 568)
        expected = digest(staged)
        d['require_idle']()
        h['require_empty']()
        if not apply:
            print('PASS: candidate and empty-server preflight')
            return
        rec = Path(tempfile.mkdtemp(prefix='before-pane-change-', dir='/var/backups/homelab/minecraft-bedrock'))
        print('Recovery:', rec, flush=True)
        shutil.copytree(pack, rec / NAME)
        if digest(rec / NAME) != BASELINE:
            raise RuntimeError('Recovery asset mismatch')
        shutil.copy2(z.RESOURCE, rec / z.RESOURCE.name)
        prepared = rec / 'new-resource-associations.json'
        save(prepared, desired)
        os.chown(prepared, 568, 568)
        prepared.chmod(0o644)
        d['require_idle']()
        h['require_empty']()
        swapped = written = False
        try:
            h['compose']('stop', '-t', '60', z.LIVE)
            h['require_clean_stop'](d['inspect'](z.LIVE), before['Id'])
            (rec / 'backup-id').write_text(h['fresh_backup'](before['Id']) + '\n')
            if z.RESOURCE.read_bytes() != original or z.ASSOC.read_bytes() != behavior or digest(pack) != BASELINE:
                raise RuntimeError('Baseline drift')
            pack.rename(prior_pack)
            swapped = True
            staged.rename(pack)
            h['atomic_restore'](prepared, z.RESOURCE)
            written = True
            since = datetime.now(timezone.utc).isoformat()
            h['compose']('start', z.LIVE)
            z.check_runtime(before, since, hud.MARKER)
            hud.policy()
            if z.read(z.RESOURCE) != desired or z.ASSOC.read_bytes() != behavior or digest(pack) != expected:
                raise RuntimeError('Deployment readback mismatch')
            print('PASS: 1.0.1 pane change only; HUD, shield, behavior list and telemetry preserved')
        except BaseException:
            if swapped and d['inspect'](z.LIVE)['State']['Running']:
                h['require_empty']()
                h['compose']('stop', '-t', '60', z.LIVE)
                h['require_clean_stop'](d['inspect'](z.LIVE), before['Id'])
            if written:
                if z.read(z.RESOURCE) != desired:
                    raise RuntimeError('Rollback blocked by resource association drift')
                h['atomic_restore'](rec / z.RESOURCE.name, z.RESOURCE)
            if swapped:
                if pack.exists():
                    if digest(pack) != expected:
                        raise RuntimeError('Rollback blocked by pack drift')
                    shutil.move(str(pack), rec / 'failed-pack')
                prior_pack.rename(pack)
            if not d['inspect'](z.LIVE)['State']['Running']:
                since = datetime.now(timezone.utc).isoformat()
                h['compose']('start', z.LIVE)
                z.check_runtime(before, since, hud.MARKER)
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Apply on the empty Nexus server')
    args = parser.parse_args()
    if os.geteuid() != 0 or socket.gethostname().split('.')[0] != 'nexus':
        parser.error('Run as root on Nexus')
    with open('/run/lock/minecraft-telemetry-deploy.lock', 'a') as lock, open('/run/lock/craftcontrol-backup.lock', 'a') as backup:
        for handle in (lock, backup):
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(args.apply)
