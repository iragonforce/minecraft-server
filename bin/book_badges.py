#!/usr/bin/env python3
"""Generate the optional chest-only Serega Enchanted Books resource pack."""
import argparse
import json
from pathlib import Path

NAME = 'Serega-Enchanted-Books'
ENTRY = {'pack_id': 'a4696664-cf81-412a-b6d7-9fc81ed1473c', 'version': [1, 0, 0]}
TABLE = Path(__file__).resolve().parents[1] / 'packs/serega-book-badges/enchantments.json'
HEADERS = ('Enchanted Book', 'Зачарованная книга')
FORMATTING = '0123456789abcdefghijklmnopqrstuvwxyz'


def contains(prop, text):
    if "'" in text:
        raise ValueError('Invalid UI expression literal')
    return f"(not (({prop} - '{text}') = {prop}))"


def condition(prop, names):
    # Space is for ranked enchantments; newline covers unranked enchantments.
    return '(' + ' or '.join(contains(prop, f'\n{name}{suffix}')
                             for name in names for suffix in (' ', '\n')) + ')'


def badges(rows):
    # Tooltip collection binding is read-only. A literal line boundary avoids
    # "Protection" matching the suffix of "Blast Protection".
    strip = '(#hover_text' + ''.join(f" - '§{code}'" for code in FORMATTING) + " + '\n')"
    control = lambda kind, source, target: {'binding_type': kind, 'source_property_name': source,
                                            'target_property_name': target}
    properties = [
        {'binding_type': 'collection_details', 'binding_collection_name': '$item_collection_name'},
        {'binding_type': 'collection', 'binding_collection_name': '$item_collection_name',
         'binding_name': '#hover_text', 'binding_condition': 'always'},
        control('view', strip, '#serega_plain_tooltip'),
    ]
    images = []
    earlier = []
    for index, (en, ru, icon) in enumerate(rows):
        # One badge on multi-enchantment books; use the table's fixed priority.
        match = f'#serega_enchant_{index}'
        properties.append(control('view', condition('#serega_plain_tooltip', (en, ru)), match))
        image = control('view', '(' + ' and '.join([match, *[f'(not {p})' for p in earlier]]) + ')', '#visible')
        image.update(source_control_name='serega_book_tooltip', resolve_sibling_scope=True)
        images.append({f'badge_{index}': {
            'type': 'image', 'texture': 'textures/items/' + icon, 'size': [8, 8],
            'anchor_from': 'bottom_left', 'anchor_to': 'bottom_left',
            'offset': [0, 0], 'layer': 12, 'bindings': [image],
        }})
        earlier.append(match)
    book = '(' + ' or '.join(contains('#serega_plain_tooltip', name + '\n') for name in HEADERS) + ')'
    overlay = {'type': 'panel', 'size': ['100%', '100%'], 'layer': 8, 'controls': images}
    # Keep the tooltip controller in the same scope as the badge bindings.
    for entry in images:
        binding = next(iter(entry.values()))['bindings'][0]
        binding['source_property_name'] = '(' + book + ' and ' + binding['source_property_name'] + ')'

    images.insert(0, {'serega_book_tooltip': {'type': 'panel', 'size': [0, 0], 'bindings': properties}})
    return {
        'namespace': 'chest',
        'small_chest_grid': {'grid_item_template': 'chest.serega_chest_book_slot'},
        'large_chest_grid': {'grid_item_template': 'chest.serega_chest_book_slot'},
        'serega_chest_book_slot@chest.chest_grid_item': {'$item_renderer': 'chest.serega_book_renderer'},
        'serega_book_renderer': {
            'type': 'panel',
            'controls': [{'base@common.item_renderer': {'size': ['100%', '100%']}},
                         {'serega_book_badge_overlay': overlay}],
        },
    }


def build(directory):
    rows = json.loads(TABLE.read_text(encoding='utf-8'))
    if len(rows) != 42 or len({r[2] for r in rows}) != len(rows):
        raise RuntimeError('Invalid enchantment badge table')
    manifest = {
        'format_version': 2,
        'header': {'name': 'Serega Enchanted Books', 'description': 'Enchantment badges in native chest slots',
                   'uuid': ENTRY['pack_id'], 'version': ENTRY['version'], 'min_engine_version': [1, 26, 70]},
        'modules': [{'type': 'resources', 'uuid': '47bb7197-83e9-4e4e-81fd-aa5ddc1dab4b', 'version': ENTRY['version']}],
    }
    files = {'manifest.json': manifest, 'ui/_ui_defs.json': {'ui_defs': ['ui/serega_book_badges.json']},
             'ui/serega_book_badges.json': badges(rows)}
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        target = directory / name
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return ENTRY


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory', type=Path, help='New output resource pack directory')
    args = cli.parse_args()
    build(args.directory)
