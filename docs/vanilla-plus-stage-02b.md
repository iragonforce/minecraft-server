# Vanilla+ stage 02B — private named waypoints

Status: implementation staged; not tested or deployed.

Upgrade navigation from 0.1.0 to 0.2.0 with identical pack/module UUIDs to preserve existing dynamic properties. Existing passive death/portal behavior stays unchanged. Stable @minecraft/server 2.0.0 and @minecraft/server-ui 2.0.0. Microsoft API reference: https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-ui/changelog

Select a normal compass and crouch for about one second (20 ticks plus polling delay). Release to rearm. Menu: save current location, view/delete named waypoints, convert current coordinates, close. Each player has their own persistent list (32 entries, ASCII name length 1–32; case-insensitive duplicate rejection). Save captures the location when the naming form opens. Deletion requires confirmation. Horizontal distance is shown only in the same dimension; no Y conversion, teleportation, item grants or changes to compass behavior. No chat command or resource pack is required.

Acceptance:
- Run both Node test files (five original + seven new tests).
- Run bin/waypoints-test.py on Nexus against verified backup 20261217T220100.162608Z. Only replace the old pack and association in the isolated world copy; verify new startup marker and telemetry snapshot. Production untouched.
- Stage a separate guarded production upgrade after isolated acceptance. Preserve the same pack UUID and all other associations, back up old pack and world, replace version atomically while Bedrock is stopped, and verify fresh startup. Do not reuse the 0.1.0 first-install script.
- Actual Xbox/controller form opening, private save/view/delete, conversion, persistence across real reconnect/restart and 0.1.0 death/portal behavior remain pending. Mock tests and headless startup do not verify client input/forms. No achievement guarantee.

Remaining batches: numerical durability/warnings, hotbar refill, double doors and seed-consuming crop replanting; visual resources and external infrastructure.
