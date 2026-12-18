# Vanilla+ stage 02C — durability

Status: isolated acceptance passed; production installation verified on 2026-12-17. Actual player acceptance pending.

Independent behavior pack 0.1.0, stable @minecraft/server 2.0.0. Reads actual ItemDurabilityComponent.damage and maxDurability from equipped stacks, using EquipmentSlot via EntityEquippableComponent. References: https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server/itemdurabilitycomponent and https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server/entityequippablecomponent

- Every 20 ticks, show exact remaining/max and floored percentage for held durable item. If none, show weakest equipped durable item. Crouch with non-durable item or empty hand to inspect all equipped armor/offhand durability in a compact action bar. No clearing another pack's action bar; this pack can compete with other action-bar producers.
- Private low (remaining ratio <=10%) and critical (<=3%) messages include item and slot, combine same-level warnings, and are rate limited per player and severity to 200 ticks. New critical warnings take priority; low warnings can follow on the next poll. Same slot/type within a band is not repeatedly warned; repair above a threshold rearms it. Same-type item swaps cannot be reliably distinguished without modifying items; reconnect resets in-memory warning state. Short-lived wear between polls can be missed. Warnings are advisory, not break protection.
- No commands, inventory mutations, repair, grants, player telemetry storage, new resource pack or game rule changes. A detached diamond pickaxe is constructed at startup solely to verify that the real API exposes durability and equipment enum values; it is never given to anyone.
- Existing navigation 0.2.0 and CraftControl telemetry unchanged. Stable API does not guarantee achievement compatibility.

Acceptance:
1. Run all three Node test files (21 tests total).
2. Run bin/durability-test.py on Nexus against verified coordinated backup 20261217T220711.128278Z, isolated network-none container. The backup predates 0.2.0, so the harness uses its existing world copy and current verified 0.2.0 navigation pack/association, adds durability only to the copy, verifies all three startup markers, real detached-item API probe and fresh telemetry snapshot. Production health and identity must remain unchanged.
3. After acceptance, stage independent guarded production install with fresh offline coordinated backup, zero players, unchanged pack associations except append durability UUID, and rollback of only this pack.
4. Actual player acceptance: equip damaged tools, shield and armor, verify action bar numbers and crouched equipment overview; observe low/critical warnings during normal play or a disposable test item. No need to risk valuable equipment. Verify other UI remains usable. Existing navigation controller/death/portal checks are still pending.

Remaining: automatic hotbar refill, double doors, seed-consuming crop replanting, resource pack improvements and external infrastructure.

## Isolated acceptance — 2026-12-17

Owner-provided Nexus output for 5133b7a426bb6e083f4f73478ec987913359dfae confirms 21/21 tests passed, verified backup restored into a network-none Bedrock 1.26.70.3 container, navigation 0.2.0 and telemetry startup, actual detached-item durability and equipment enum API probe, fresh telemetry snapshot with player record, and unchanged healthy production identity. Test artifacts: /srv/containers/data/minecraft-durability-test.9m7meujz. Real player equipment readings and HUD remain unverified.

Production installer: bin/durability-deploy.py. Read-only preflight by default; --apply requires the verified Compose digest, exact existing navigation/telemetry associations, no active operations and zero players. Creates fresh verified offline recovery set, appends the independent durability pack association without replacing prior packs, restarts the same Bedrock container, verifies three fresh startup markers and a telemetry snapshot, and attempts targeted rollback on failure. No Compose changes or world rollback.

## Production deployment — 2026-12-17

Owner-provided Nexus output for revision bb4da04e148be743af2359a213f9df39e275fe0c confirms zero connected players, verified offline coordinated backup 20261217T221516.826684Z, recovery directory /var/backups/homelab/minecraft-bedrock/durability-zdsr9394, durability API probe and all three pack startup checks, and fresh telemetry snapshot. Existing Compose, image, Hard survival, disabled cheats and authentication preserved. No rollback required. In-game durability display, warnings and controller acceptance remain pending, along with earlier navigation real-player acceptance.

## HUD correction 0.1.1 — deployed; real-player acceptance pending

Owner reported that the action bar remains visible during normal gameplay. Version 0.1.0 sent action-bar text every 20 ticks, resetting the client's fade timer. Version 0.1.1 sends one normal reading when the selected slot/durable item type changes or a durable item becomes selected, then leaves the client to fade naturally. Normal wear, low armor, empty-hand crouching and low durability alone no longer trigger persistent text. Only critical equipment (<=3% remaining) refreshes the action bar or emits unsolicited private chat, with a 200-tick chat cooldown. A newly selected normal tool gets a short preview before an existing critical armor warning resumes. Low durability remains visible on selection. Repairing, removing or breaking critical equipment stops refreshes; no explicit clearing of other packs' action bars. Identical same-slot swaps and pickups elsewhere in inventory are not detected as new selections. Sampling remains 20 ticks.

Historical acceptance at `1f8a849c59d6f8633cd54fd215ecaf5e67233d78`: 22 cumulative Node regression tests; `bin/durability-hud-test.py` with backup `20261217T221516.826684Z`; and `bin/durability-hud-deploy.py` with exact prior pack hashes, unchanged UUIDs, zero players, a fresh offline backup and rollback copies.

### HUD correction production verification — 2026-12-17

Owner-provided Nexus output for revision 1f8a849c59d6f8633cd54fd215ecaf5e67233d78 confirms all 22 regression tests passed. Isolated Bedrock 1.26.70.3 runtime restored verified backup 20261217T221516.826684Z, passed the actual durability API probe and all three pack startup checks, obtained a fresh telemetry snapshot, and preserved the healthy production container start time. Test artifacts: /srv/containers/data/minecraft-durability-hud-test.wwesun02.

Production preflight and upgrade passed with zero players, verified new offline coordinated backup 20261217T222007.413065Z, recovery directory /var/backups/homelab/minecraft-bedrock/durability-hud-w5paje7y, durability 0.1.1/navigation/telemetry startup and fresh telemetry snapshot. Existing Compose, image, Hard survival, disabled cheats and authentication preserved. Actual client fade, critical warning, and prior controller/navigation acceptance are still pending. No further production changes made during documentation.

## HUD correction 0.1.2 — tooltip quiet window and held-tool updates

Deployed and verified on Nexus on December 17, 2026. [Production verification and rollback](changes/2026-12-17-durability-tooltip-and-held-wear.md). Xbox testing still found tooltip overlap; the timed action-bar approach did not pass client acceptance.

Xbox play confirmed that 0.1.1 fades but its selection preview still overlaps the vanilla enchantment tooltip. The pack now checks the selected slot each tick and clears recent durability text once on a switch. It waits 80 ticks (about four seconds at 20 TPS) from the latest switch before showing durability on the next equipment sample. An observed item-type or maximum-durability change in the same slot also starts the quiet window. The window applies to all action-bar text from this pack, not private critical chat.

Equipment is still sampled every 20 ticks. For a held tool, a change in remaining uses triggers an updated reading after the quiet window, even if the displayed percentage is unchanged. Changes during the window coalesce into the latest value. An unchanged noncritical reading is not rewritten; the client lets it fade. Critical equipment still refreshes after the quiet window. Continuous wear can keep the reading visible while using the tool. No resource pack, inventory changes, API version change or world settings change.

Historical acceptance at `2730c22c620bebf79e9e7e655113367d86217c8b`: Node regressions, isolated Bedrock startup, and the approved guarded upgrade from the exact 0.1.1 preimage. Rollback preserves world data.

Xbox acceptance: rapidly select enchanted tools and confirm the tooltip is unobscured; after the preview fades, wear down a held tool without changing slots and confirm the updated count appears and fades again when idle. The client tooltip duration and empty action-bar behavior cannot be verified by a network-isolated server run.

## HUD correction 0.1.3 — use a subtitle instead of the action bar

Deployed and verified on Nexus on December 17, 2026. [Production verification and rollback](changes/2026-12-17-durability-subtitle.md). Xbox gameplay acceptance failed: the subtitle obscured too much of the screen.

After the Xbox retest still showed overlap, durability stopped writing to the action bar. The stable `ScreenDisplay.setTitle` API sends a brief numeric subtitle (20 ticks shown, then an 8-tick fade). The selected slot still settles for eight ticks to coalesce rapid switches, not to time the vanilla tooltip. The count updates on observed held-tool wear or repair without switching slots. Unchanged critical readings no longer keep the subtitle visible; private critical chat thresholds and cooldown are unchanged. Titles share the client title UI with other title producers. No resource pack, inventory writes or Script API version change.

Historical verification used revision `91bc6256ad47f707a4f98b2bfafacfd32a44e521`. The guarded installer verified and backed up the exact 0.1.2 source and backed up the original association before promotion.

## Durability 0.1.4 — private wear notices without overlays

Deployed and verified on Nexus on December 17, 2026. [Production verification and rollback](changes/2026-12-17-durability-private-wear-notices.md). Xbox message visibility is pending player acceptance.

Durability no longer writes to either the title UI or the action bar. A changed remaining-use count on a held tool posts one compact, private chat line, limited to one ordinary reading every 80 ticks per player. The latest net change is reported when that window ends, even if wear stops. Switching slots sets a new baseline instead of posting or reporting stale values. A mainhand critical warning includes the current reading without sending a duplicate; private critical warnings still work separately. Same-slot replacements of indistinguishable item types and maximum durability cannot be identified separately. Vanilla chat visibility settings apply.

Run Node regressions and the existing network-isolated `bin/durability-hud-test.py --run` on Nexus against a verified coordinated backup. The guarded installer requires the exact 0.1.3 source, zero players, a fresh offline backup, and verified rollback copies. To accept on Xbox, hold a damageable tool, use it without switching, and verify a private numeric line appears with no title or action bar from the pack. Confirm that simply switching tools sends nothing.

## Durability HUD 0.2.0 — paired client resource pack

The paired `packs/vanilla-plus-durability-hud` resource pack inserts the held count before the original item text in the vanilla tooltip stack and anchors the other readout at bottom right. It uses the item and title bindings from Mojang's pinned `bedrock-samples` `v1.26.70.3` HUD. The behavior sends only per-player display data, never chat or action-bar text. The resource pack strips the two wire tags and hides the vanilla title frames for those tagged messages only. Do not activate the behavior without the matching resource pack on the client: both otherwise render through ordinary titles. The title stream is shared with other title producers.

The lower-right stack lists low and critical gear in ascending durability percentage, with zero/one use ahead of percentage ordering. Held wear and observed repairs on any equipped item temporarily replace that stack for 40 ticks; a zero/one-use warning is never displaced. The warning list is recomputed and returns when the preview expires. Remaining-use increases are detected by sampling (this covers observable Mending), not by changing the item or checking an enchantment event.

Rolled back on Nexus after Xbox acceptance failed: the HUD did not appear and the owner reported that Actions & Stuff 1.13 stopped working. Durability is disabled, including chat notices; the original optional resource-pack policy is restored. See the [deployment and rollback record](changes/2026-12-17-durability-client-hud-candidate.md). The Nexus `bin/durability-hud-test.py --run` verifies pack associations and server startup, not client rendering. Do not reapply the 0.2.0 installer to production without a compatible Xbox test.

## Durability 0.2.1 — on-demand equipment panel

The owner confirmed Actions & Stuff 1.13 worked again after restoring the original resource policy. The behavior-only panel does not change that policy, require a resource pack, or use chat, titles or the action bar. Hold a tool, crouch briefly, stand, then crouch again quickly and stay crouched for about half a second. The private native form lists held and equipped durability (remaining/max and percentage), highest risk first, with one use left ahead of percent-based warnings. Observed increases, including Mending, are marked briefly. Refresh resamples equipment; the panel does not provide continuous warning or wear overlays. Use `bin/durability-test.py` and `bin/durability-deploy.py` for this version. The old paired HUD installer does not apply.
