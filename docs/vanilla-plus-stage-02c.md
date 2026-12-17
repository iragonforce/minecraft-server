# Vanilla+ stage 02C — durability

Status: implementation staged; no production deployment.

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
