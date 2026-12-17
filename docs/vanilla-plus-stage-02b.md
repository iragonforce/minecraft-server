# Vanilla+ stage 02B — private named waypoints

Status: isolated acceptance passed; production upgrade verified on 2026-12-17. Actual player acceptance pending.

Upgrade navigation from 0.1.0 to 0.2.0 with identical pack/module UUIDs to preserve existing dynamic properties. Existing passive death/portal behavior stays unchanged. Stable @minecraft/server 2.0.0 and @minecraft/server-ui 2.0.0. Microsoft API reference: https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-ui/changelog

Select a normal compass and crouch for about one second (20 ticks plus polling delay). Release to rearm. Menu: save current location, view/delete named waypoints, convert current coordinates, close. Each player has their own persistent list (32 entries, ASCII name length 1–32; case-insensitive duplicate rejection). Save captures the location when the naming form opens. Deletion requires confirmation. Horizontal distance is shown only in the same dimension; no Y conversion, teleportation, item grants or changes to compass behavior. No chat command or resource pack is required.

Acceptance:
- Run both Node test files (five original + seven new tests).
- Run bin/waypoints-test.py on Nexus against verified backup 20261217T220100.162608Z. Only replace the old pack and association in the isolated world copy; verify new startup marker and telemetry snapshot. Production untouched.
- Stage a separate guarded production upgrade after isolated acceptance. Preserve the same pack UUID and all other associations, back up old pack and world, replace version atomically while Bedrock is stopped, and verify fresh startup. Do not reuse the 0.1.0 first-install script.
- Actual Xbox/controller form opening, private save/view/delete, conversion, persistence across real reconnect/restart and 0.1.0 death/portal behavior remain pending. Mock tests and headless startup do not verify client input/forms. No achievement guarantee.

Remaining batches: numerical durability/warnings, hotbar refill, double doors and seed-consuming crop replanting; visual resources and external infrastructure.

## Isolated acceptance — 2026-12-17

Owner-provided Nexus output for 82486339a0c7179fc1709e535248357ec797003b confirms 12/12 passing tests, successful upgrade of the isolated backup copy using Bedrock 1.26.70.3, both packs initialized without detected script errors, telemetry snapshot including player record, and unchanged healthy production container. Test artifacts: /srv/containers/data/minecraft-waypoints-test.2oibo8l9. Actual controller/menu interaction remains unverified.

Production upgrade: bin/waypoints-deploy.py, dry-run by default, --apply for the guarded install. Requires exact original 0.1.0 file hashes and association, verified Compose, no active operations and zero players. Creates verified offline coordinated backup and independent pack/association recovery copies. Preserves pack and module UUIDs, replaces only the navigation directory and its association version while stopped, verifies 0.2.0 startup and fresh telemetry snapshot, and attempts rollback to 0.1.0 on failure without reverting the world. Production acceptance pending.

## Production deployment — 2026-12-17

Owner-provided Nexus output for revision 34d1a630cb0b03443f83a60ad47486b63cd96a91 confirms zero connected players, verified offline coordinated backup 20261217T220711.128278Z, recovery directory /var/backups/homelab/minecraft-bedrock/waypoints-neeorqs7, navigation 0.2.0 and telemetry startup, and fresh telemetry snapshot. Existing Compose, image, Hard survival, disabled cheats and authentication preserved. No rollback required. Controller menu interaction, waypoint persistence, actual death/portal events and Xbox acceptance remain pending.
