# Durability 0.1.3 — separate subtitle from the item tooltip

The owner confirmed in Xbox gameplay that 0.1.2 still overlapped the enchantment tooltip after the timing change. Instead of adding another tooltip delay, source revision `91bc6256ad47f707a4f98b2bfafacfd32a44e521` removes all durability action-bar writes. It sends a brief subtitle with the exact remaining uses and percentage when selection settles or a held item wears or repairs. It does not repeat unchanged critical subtitles; private critical chat remains unchanged. The pack UUIDs and stable Script API version are unchanged.

## Verification

- `node --test tests/*.test.mjs`: 25 passed. The display integration test asserts subtitle payload and timing, no action-bar calls, and private critical warnings. `python3 -B -m unittest discover -s tests`: 17 passed. Git whitespace and Gitleaks checks passed.
- On Nexus, `bin/durability-hud-test.py --run` used a verified coordinated backup with Bedrock 1.26.70.3, network mode `none`, and no published ports. The actual durability, equipment enum and title API presence probes passed. The navigation and telemetry packs started, a fresh requested snapshot completed, and the harness detected no scripting errors. Production was healthy with an unchanged start time.
- `bin/durability-hud-deploy.py` dry-run passed against the installed 0.1.2 files and world association. Production was not changed. The next approved apply requires a fresh zero-player check and a verified offline backup; rollback restores only the original pack and association.

## Xbox acceptance pending

After approval and deployment, select an enchanted tool and confirm its enchantment text is readable while the subtitle is shown. After the subtitle fades, use the tool without switching and confirm the changed count reappears briefly. The isolated run verifies API availability and server startup, not the Xbox title layout or blank main title rendering.
