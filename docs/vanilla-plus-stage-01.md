# Vanilla+ stage 01 — telemetry acceptance and deployment plan

## Isolated acceptance — 2026-12-17

Owner-provided Nexus runtime output for harness revision
[3f6b9f8](https://github.com/iragonforce/minecraft-server/commit/3f6b9f88611ca0106892f281bc694dced672f0ee)
confirmed:

- Bedrock 1.26.70.3 binary located and coordinated backup verified.
- Backup restored to an isolated copy of Serega Craft.
- Embedded CraftControl Telemetry 0.6.0 associated with the copy.
- Survival, Hard difficulty, cheats disabled.
- Test container network mode none, no published ports. Offline authentication
  was exclusively a test setting.
- Telemetry startup and explicitly requested snapshot completed:
  telemetry.started, snapshot.started, snapshot.finished,
  snapshot.started, snapshot.finished.
- Production container remained healthy with unchanged identity/start time.
- Harness completed successfully.

GitHub regression workflow: https://github.com/iragonforce/minecraft-server/actions/runs/50118136148

The test did not establish production ingestion, real player-event collection,
Xbox joining with the pack, or achievement compatibility. No production deployment
has been authorized or performed by this test.

## Constraints

Owner accepts possible loss of achievements, but not cheats such as X-ray or
Keep Inventory. Keep production authentication, Hard survival, disabled cheats,
world contents, LAN relay, and existing network/storage boundaries unchanged.

## Proposed deployment (requires explicit owner approval)

1. Read the current Ops deployment manifest and live Compose provenance. Compare
   the embedded pack UUID/version with the tested one; check active world path and
   existing associations. Confirm no players are online and coordinate with the
   existing backup schedule. Create and verify a fresh coordinated recovery set.
2. Stage the single Ops Compose change
   `CONTENT_LOG_CONSOLE_OUTPUT_ENABLED: "true"` under environment, keeping the
   pinned image, VERSION, all networks and resource limits unchanged. This is
   the itzg mapping for content-log-console-output-enabled. Verify against the
   installed image property definitions, and check the effective setting after
   deployment. Do not print or commit environment secrets.
3. Stage the exact embedded pack and validate manifest UUID
   8c916948-76c6-4aa5-91e0-97671dfd3830, version 0.6.0, stable Script API 2.0.0.
   Use a narrowly scoped host operation; preserve CraftControl's read-only
   Minecraft mount. Stop only the Bedrock service during an agreed window.
   Back up existing pack files and the association file (including whether
   either was absent); atomically install the pack and update only the active
   world's association, preserving every other entry. Do not touch other worlds.
4. Recreate only Bedrock using the existing guarded Ops deployment workflow
   so the environment change takes effect. Verify container health, pack stack,
   telemetry.started, complete snapshot response, unchanged effective gameplay
   settings, and CraftControl ingestion. Confirm a real Xbox join and at least
   one real player activity event in the analytics view.
5. Record observed results in Ops and this repository, distinguishing passing
   tests from unverified checks. Leave optional collection metrics disabled
   until explicitly selected.

## Targeted rollback

On a critical failure, stop Bedrock, restore just the original association and
pack files (or remove the newly introduced files if absent before), revert only
the logging environment change, and recreate the original service using the
guarded Ops workflow. Verify health and LAN joining. Preserve the recovery
archive and logs. Do not restore an older world over newer gameplay unless
separately approved; telemetry dynamic properties may remain after disabling.

## Remaining roadmap

- Backups: existing twice-daily backups verified for integrity and isolated
  world restore. Full manager database restore and independent disaster recovery
  not yet tested.
- Behavior pack: hotbar refill, durability warnings and numerical durability,
  double doors, seed-consuming harvest/replant, death coordinates, named
  waypoints without teleportation, Nether coordinate conversion.
- Resource pack: clear glass, directional hoppers/observers, lower shield,
  visual block indicators, distinct enchanted books.
- External infrastructure: map from consistent backups, authorized inventory
  viewer separate from telemetry, Grafana, player/server notifications.
- Excluded: quick deposit, inventory sorting, X-ray, Keep Inventory,
  teleportation, duplication, and changes to vanilla progression.

Each later feature requires separate compatibility tests and a deployment
decision. Inventory details are deliberately excluded from CraftControl's
telemetry contract; any inventory viewer needs its own access controls.

## Production deployment — 2026-12-17

Authorized by owner. Deployment revision [be2fec2](https://github.com/iragonforce/minecraft-server/commit/be2fec27964a10455d1adf2a5699e3cb21487b42) completed successfully on Nexus. The live save-hold handshake failed on an earlier attempt; the revised installer cleanly stopped Bedrock and created a fresh verified coordinated backup (20261217T195717.848551Z) before modifying production. The Ops configuration guard applied only the console content logging change. Telemetry startup and requested snapshot passed. CraftControl recognizes the pack as installed and enabled, with Hard survival, disabled cheats and online authentication preserved. No rollback was needed.

Remaining acceptance: actual player statistics ingestion, Xbox connection, and next scheduled online backup. The failed live-backup handshake requires separate investigation if it recurs. See the Ops change record on feat/minecraft-telemetry-20261217.
