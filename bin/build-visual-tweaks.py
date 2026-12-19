#!/usr/bin/env python3
"""Build separate block and shield test packs from a reviewed Bedrock Tweaks export."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile
import zlib

# Pack maker changes its manifest UUID on each export; pin asset names and bytes.
SOURCE = 'fbfc65937944fb2966ee4ea5b9ce288c0f804a93b2066d782f9ebc77fedd2c60'
OMIT = {'manifest.json', 'pack_icon.png'}
SHIELD = 'animations/shield.animation.json'
GLASS = ('textures/blocks/glass.png', 'textures/blocks/glass_pane_top.png')
PACKS = (
    ('Serega-Block-Tweaks', 'Clear glass, directional redstone blocks and growth indicators',
     'de23dd14-a26f-4725-80a0-59dc5025e344', '7edc880e-aa08-4b6e-b981-06494c56cc01'),
    ('Serega-Lower-Shield', 'Lower first-person shield; apply separately to test animation compatibility',
     'fc9c1825-7ff4-4010-a56d-1d6e60fd3b5e', '155e9b30-f13d-4297-8372-f1be401e406f'),
)


def transparent_tile():
    def chunk(kind, payload):
        return (struct.pack('>I', len(payload)) + kind + payload +
                struct.pack('>I', zlib.crc32(kind + payload)))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 16, 16, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(bytes(16 * (16 * 4 + 1)), 9)) + chunk(b'IEND', b''))


def manifest(name, desc, pack_id, module_id):
    return json.dumps({'format_version': 2, 'header': {
        'name': name, 'description': desc, 'uuid': pack_id, 'version': [1, 0, 0],
        'min_engine_version': [1, 26, 20]}, 'modules': [
        {'type': 'resources', 'uuid': module_id, 'version': [1, 0, 0]}]}, indent=2) + '\n'


def build(source, dest):
    with zipfile.ZipFile(source) as vendor:
        names = sorted(set(vendor.namelist()) - OMIT)
        digest = hashlib.sha256(b''.join(n.encode() + b'\0' + hashlib.sha256(vendor.read(n)).digest()
                                         for n in names)).hexdigest()
        if digest != SOURCE or len(names) != 42 or len(vendor.namelist()) != 44:
            raise ValueError('Unexpected upstream archive; use the reviewed selection')
        files = {n: vendor.read(n) for n in names}
    shield = {SHIELD: files.pop(SHIELD), 'credits.txt': files['credits.txt']}
    for name in GLASS:
        files[name] = transparent_tile()
    outputs = [dest / (pack[0] + '.mcpack') for pack in PACKS]
    if any(p.exists() for p in outputs):
        raise FileExistsError('Output already exists; select a new output directory')
    for path, pack, assets in zip(outputs, PACKS, (files, shield), strict=True):
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in sorted({'manifest.json': manifest(*pack), **assets}.items()):
                entry = zipfile.ZipInfo(name)
                archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
        print(f'{path}  sha256={hashlib.sha256(path.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='Reviewed Bedrock Tweaks export')
    cli.add_argument('output', type=Path, help='Existing directory for the two .mcpack files')
    args = cli.parse_args()
    build(args.source, args.output)
