# Durability 0.2.0 — paired HUD candidate

Published source `18195db80e4cfedabacae4f6a39834757e2186c7` replaces chat with a dedicated resource HUD. The held reading is inserted before the vanilla item text in its existing stack. The lower-right label shows persistent warnings sorted by exact remaining percentage, with zero or one use first. Held wear and observed repairs on any equipped item temporarily replace the warning list, except when a zero/one-use warning has priority. Returning to the warning list does not require a new damage event. No item, XP, inventory or world setting is modified.

## Verified

- `node --test tests/*.test.mjs`: 23 passed. Covers priority, latest numeric updates, detection of observed durability increases, restoration of warnings, private output, absence of chat/action-bar writes, and the behavior/resource contract. `python3 -B -m unittest discover -s tests`: 17 passed. Git whitespace and Gitleaks checks passed.
- The four partial UI patch targets and the bindings, font-scale setting, and item tooltip animation they use were checked against Mojang `bedrock-samples` `v1.26.70.3`, `resource_pack/ui/hud_screen.json`. This is a structural check, not a client rendering test.
- Nexus ran the tested source on Bedrock 1.26.70.3 with a verified restored world, both behavior and HUD resource pack associations, network mode `none`, no published ports, and cheats disabled. The stable API probe, three behavior pack startup markers, and fresh CraftControl snapshot passed. Production stayed healthy with an unchanged start time.
- The importable `.mcaddon` was verified to contain only two `.mcpack` archives with the exact five committed pack files; it contains no production world or player data.

## Production deployment and remaining client gate

The owner explicitly requested deploying to Serega Craft. The guarded installer at `38e1dfb461df9f145249a66ee9f7aeb2f88d81d1` confirmed zero players, verified a fresh offline backup, installed the two tested packs and recreated only Bedrock with the existing image. Recreated at `2026-12-18T00:10:36Z` (December 17 in Toronto). Only the durability behavior association was replaced and one matching resource association was added. Compose changed only `TEXTUREPACK_REQUIRED` to `true` (Ops Compose source `dc3a7a9dd13ca8c10e153749910c91835d52b35e`). Docker inspect and generated `server.properties` agreed. Bedrock and CraftControl were healthy; a fresh telemetry snapshot completed and the LAN relay remained active. The protected recovery set contains the old behavior pack, association, Compose, and server settings; targeted rollback does not restore world data.

## Xbox result and rollback

Xbox acceptance failed: the owner reported that neither the durability HUD nor their Actions & Stuff 1.13 pack worked after deployment. This does not isolate whether the required resource policy, resource stack, bindings, or another client issue caused the conflict. Bedrock had reported durability startup without a scripting error.

- Verified: After the owner disconnected, Nexus confirmed zero players, verified a fresh coordinated offline backup, and restored the original Compose digest. Bedrock restarted at `2026-12-18T00:19:07Z` (December 17 in Toronto) with `texturepack-required=false` and no world resource associations. No world data was reverted.
- Verified: Only navigation and CraftControl telemetry remain in the world behavior associations. Both durability packs were left unassociated; the older chat-based durability version was not re-enabled. Bedrock and CraftControl were healthy, the LAN relay was active, and a fresh telemetry snapshot completed.

Actions & Stuff recovery still requires an Xbox rejoin. Test any future HUD with the owner's existing client pack on a separate world before making it mandatory in production.
