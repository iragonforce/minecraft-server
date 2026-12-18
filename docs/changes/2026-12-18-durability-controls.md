# Serega Craft — personal HUD controls and armor labels

Implementation `e218eb5df000c0b6ab99057aaab34db802de56fe` on `feat/zeroteam-durability-20261218`. Local build 1.1.106 uses the optional ZeroTeam 1.1.6 panel with a local behavior entry point and original F4 glyph sheet. This is not a vendor release. See `man/hud_upgrade.8` for inspection and targeted rollback to the previous pair.

- Verified: `node --test tests/zeroteam.test.mjs` passed three tests covering the 100-tick idle clear and refresh, simulated preference persistence and isolation, and armor/elytra slot mapping. `packs/zeroteam-overlay/scripts/hud.js` clears the retained panel with a prefix-only signal and does not reopen it on unchanged samples.
- Verified: On Nexus the restored `bin/durability-test.py --zeroteam ARCHIVE --controls --backup-id ID --run` probe registered `dh:hide` and `dh:show` on Bedrock 1.26.70.3, networking disabled and no published ports. Production health and start time were unchanged during that test.
- Verified: `bin/hud_upgrade.py --apply` enforced zero players, verified a fresh coordinated backup and saved the previous pair and associations in private recovery before swapping. Live inspection confirmed 1.1.106 on both lists, seven nonempty distinct cells, command registration, navigation 0.2.0 and a fresh snapshot with both containers healthy. No scripting errors were detected during startup. Survival, Hard, cheats off, authentication, allowlist and optional resources remained unchanged.

Pending on Xbox: accept updated resources, inspect armor and wings with Actions & Stuff enabled, observe idle clearance and wear, use `/dh:hide`, reconnect and use `/dh:show`. No physical client verification or achievement test is implied.
