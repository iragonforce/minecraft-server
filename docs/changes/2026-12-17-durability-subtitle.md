# Durability 0.1.3 — separate subtitle from the item tooltip

The owner confirmed in Xbox gameplay that 0.1.2 still overlapped the enchantment tooltip after the timing change. Instead of adding another tooltip delay, source revision `91bc6256ad47f707a4f98b2bfafacfd32a44e521` removes all durability action-bar writes. It sends a brief subtitle with the exact remaining uses and percentage when selection settles or a held item wears or repairs. It does not repeat unchanged critical subtitles; private critical chat remains unchanged. The pack UUIDs and stable Script API version are unchanged.

## Verification

- `node --test tests/*.test.mjs`: 25 passed. The display integration test asserts subtitle payload and timing, no action-bar calls, and private critical warnings. `python3 -B -m unittest discover -s tests`: 17 passed. Git whitespace and Gitleaks checks passed.
- On Nexus, `bin/durability-hud-test.py --run` used a verified coordinated backup with Bedrock 1.26.70.3, network mode `none`, and no published ports. The actual durability, equipment enum and title API presence probes passed. The navigation and telemetry packs started, a fresh requested snapshot completed, and the harness detected no scripting errors. Production was healthy with an unchanged start time.
- `bin/durability-hud-deploy.py` dry-run passed against the installed 0.1.2 files and world association before deployment.

## Production deployment — 2026-12-17

- Verified: The guarded installer confirmed zero connected players, created and verified a fresh offline coordinated backup, and restarted the same Bedrock container at `2026-12-17T22:52:02Z`. Direct readback showed healthy Bedrock and CraftControl containers.
- Verified: All deployed durability 0.1.3 files matched published source revision `91bc6256ad47f707a4f98b2bfafacfd32a44e521`. The durability association was the only world pack association changed. The rollback copy matched the exact previous 0.1.2 files and preserved the original association; rollback does not require reverting the world.
- Verified: Bedrock 1.26.70.3 initialized durability, navigation and telemetry and completed a fresh telemetry snapshot. The LAN relay service was active; Hard survival, disabled cheats, online authentication and the allowlist were unchanged.

## Xbox acceptance failed

The owner reported that the subtitle was too large and obscured too much of the Xbox screen. The isolated run verified API availability and server startup, not client layout. Do not tune or reuse this center-screen display as the durability default.
