# Vanilla+ stage 02C — durability

Status: isolated acceptance passed; production installation staged, not deployed.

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

## HUD refinement — durability 0.1.1

Owner screenshot confirmed 0.1.0 displays real held-item durability but its action bar overlaps the vanilla item/enchantment tooltip. The held item now displays only remaining/max and percentage. On a hotbar selection change, clear our recent action bar once, suppress further action-bar writes for 60 ticks, and restart the delay on another selection. Slot polling covers first observation and missed events. Armor fallback and crouched equipment overview keep their labels. Private low/critical warnings retain independent 20-tick monitoring and cooldowns; no inventory writes or resource pack.

Local regression suite: 24 tests passed, including rapid swaps, player isolation, warning delivery during suppression, missed events and reconnect. Isolated 1.26.70.3 startup and production upgrade still require Nexus execution. Actual client tooltip duration and overlap must be accepted in game.

The deployment script verifies the exact original 0.1.0 pack bytes and association, preserves UUID and all other packs, backs up the stopped world and original pack, upgrades to 0.1.1, and attempts targeted rollback on startup failure.
