# Durability 0.2.0 — paired HUD candidate

Published source `18195db80e4cfedabacae4f6a39834757e2186c7` replaces chat with a dedicated resource HUD. The held reading is inserted before the vanilla item text in its existing stack. The lower-right label shows persistent warnings sorted by exact remaining percentage, with zero or one use first. Held wear and observed repairs on any equipped item temporarily replace the warning list, except when a zero/one-use warning has priority. Returning to the warning list does not require a new damage event. No item, XP, inventory or world setting is modified.

## Verified

- `node --test tests/*.test.mjs`: 23 passed. Covers priority, latest numeric updates, detection of observed durability increases, restoration of warnings, private output, absence of chat/action-bar writes, and the behavior/resource contract. `python3 -B -m unittest discover -s tests`: 17 passed. Git whitespace and Gitleaks checks passed.
- The four partial UI patch targets and the bindings, font-scale setting, and item tooltip animation they use were checked against Mojang `bedrock-samples` `v1.26.70.3`, `resource_pack/ui/hud_screen.json`. This is a structural check, not a client rendering test.
- Nexus ran the tested source on Bedrock 1.26.70.3 with a verified restored world, both behavior and HUD resource pack associations, network mode `none`, no published ports, and cheats disabled. The stable API probe, three behavior pack startup markers, and fresh CraftControl snapshot passed. Production stayed healthy with an unchanged start time.
- The importable `.mcaddon` was verified to contain only two `.mcpack` archives with the exact five committed pack files; it contains no production world or player data.

## Not deployed — client gate

Test the two packs together in a disposable Bedrock world. Exercise an enchanted tool with a multiline tooltip, a normal mining preview over a persistent non-urgent warning, a one-use item, and a Mending repair. Inspect the positions, size and readability on the target Xbox. Confirm the client gets the resource pack before enabling anything on Serega Craft: without it, tagged display data uses the ordinary title renderer. The previous production installer does not promote this paired version. No production behavior, resource pack setting, Compose, or world association was changed for this candidate.
