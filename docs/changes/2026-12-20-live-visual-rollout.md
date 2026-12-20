# Live Serega Craft visual rollout

Deployed the reviewed resource-only Block Tweaks and Lower Shield archives alongside the unchanged borderless HUD. Block Tweaks includes transparent plain glass and pane-top textures, directional hoppers and observers, sticky piston identifiers, and mature crop and amethyst markers. The separate Lower Shield pack can be removed without touching the block pack.

Checks: `bin/durability-test.py --visuals PACK_DIRECTORY --backup-id ID --run` verified isolated startup with networking disabled and no ports published; live Bedrock remained unchanged during the test. `bin/deploy-visual-tweaks.py PACK_DIRECTORY --apply` checked zero players, stopped cleanly, created a verified coordinated backup, independently hash-checked the retained copy, and changed only the resource associations and added pack files. Live files matched isolated copies. Both services came back healthy, both durability commands registered and a fresh telemetry snapshot completed. No scripting errors were detected at startup.

Use `docs/current/serega-visual-packs.md` for current state and `man/deploy-visual-tweaks.8` for rollback. Removing either resource association does not require restoring world data. No older backups were manually deleted. Xbox and Actions & Stuff rendering are pending; distinct enchanted books remain uninstalled.
