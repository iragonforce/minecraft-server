# Vanilla+ stage 02A — navigation

Status: staged, not deployed. The separate behavior pack uses stable @minecraft/server 2.0.0, already exercised by the telemetry deployment on Bedrock 1.26.70.3.

- Private death notice on respawn or next join, with dimension and block coordinates. A world dynamic property keyed by player ID holds only the pending death record, removed after successful delivery. The pack does not keep a death history.
- Approximate Nether/Overworld X/Z conversion on dimension transitions between those dimensions and in death notices. Y is not converted; portal placement is not guaranteed by the ratio. End transitions have no conversion.
- No commands, inventory changes, game-rule changes, teleportation, or changes to the world beyond the pending message property. No additional client resource pack. Keep achievements compatibility unverified.

## Acceptance

1. Run `node --experimental-default-type=module --test tests/navigation.test.mjs` and Python syntax checks.
2. On nexus, use `sudo python3 bin/navigation-test.py --backup-id 20261217T195717.848551Z --run`. The backup is a verified recovery set, not the live world. The test uses network-none and no published ports, copies only needed runtime files, keeps telemetry enabled in the copy and checks both pack startup and telemetry snapshot. Test artifacts stay outside the live data directory.
3. Only after the isolated checks pass, stage a guarded production install with fresh coordinated backup, zero connected players, preserved world pack associations and rollback. Verify unchanged production server settings and pack coexistence.
4. A real player must verify private death notice (choose a safe death only if desired), negative coordinates, actual portal transitions, reconnect and normal Xbox joining. Startup and mocked event tests cannot establish real player behavior. Pending death records may survive pack removal in world data, but have no gameplay effect.

## Remaining features

Named waypoints without teleportation and on-demand conversion UI, then durability display/warnings, hotbar refill, double doors and seed-consuming harvesting/replanting. Keep existing telemetry pack independent. Resource pack visuals and external infrastructure follow after behavior acceptance.

CraftControl: native console and roster fixes deployed; the missing lifecycle Compose access remains deferred. Use the verified host-side operations instead of the panel for production restarts. Existing scheduled online backup handshake still requires acceptance.
