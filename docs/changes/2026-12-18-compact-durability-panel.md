# Serega Craft — compact native durability panel

Local build 1.1.108 at `79d21b14d74249ddfa189334adf045e583e4782e` on `feat/zeroteam-durability-20261218`. Retain the icon set and commands; reduce panel footprint and bring the image spacing closer to the numeric rows.

- Verified: `bin/hud_upgrade.py` generated 9-unit icons instead of 12, 0.75 font scale, tighter padding and 11-unit icon spacing, with the same bottom-left anchor. The output check retained all 84 texture paths and unique visibility markers.
- Verified: `bin/durability-test.py --controls --zeroteam ARCHIVE --backup-id ID --run` restored a verified world with no network or published ports on Nexus. Controls, navigation and telemetry started; the requested snapshot completed. The production start time and health did not change during that test.
- Verified: `bin/hud_upgrade.py ARCHIVE --apply` checked zero players, verified a fresh offline backup and preserved the old 1.1.107 lists and packs. Live reads confirmed both 1.1.108 associations, the same UI bytes as the isolated build and byte-identical behavior scripts to 1.1.107. Bedrock and CraftControl were healthy; no startup scripting errors were found and a fresh telemetry snapshot completed.

Rollback: use the protected original pair and lists as described in `man/hud_upgrade.8`, not a world restore. Pending Xbox check: accept the refreshed optional resource, display several rows and check compact alignment and readability. Actual client dimensions are not inferred from server settings.
