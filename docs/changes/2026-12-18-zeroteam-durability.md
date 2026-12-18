# ZeroTeam numeric durability on dedicated Bedrock

Production source: `75c47c7bc8e08ccd1956cd65e23f611d812ffc43` on `feat/zeroteam-durability-20261218`, based on the 0.2.1 inspection panel. Source archive: CurseForge project 1685769, file 10346665, SHA-256 pinned in `bin/zeroteam.py`; third-party assets are not redistributed here.

- Verified: In the network-disabled restored world on Nexus, Bedrock 1.26.70.3 reported a missing `CustomForm` export from `@minecraft/server-ui` at initial startup. The corrected installer removes the operator settings UI and commands, selects numeric durability by default and redacts item/player diagnostics. The resource files are unchanged.
- Verified: `bin/durability-test.py --zeroteam` with the corrected installer loaded the HUD script, navigation and telemetry, completed a requested snapshot and checked production health and unchanged start time. No ports were published.
- Verified: `bin/zeroteam.py --apply` checked zero players, verified a fresh offline coordinated backup, replaced the 0.2.1 association and added the optional resource. Live reads matched both 1.1.6 associations and pack contents. The old inspector files remain inactive for rollback.
- Verified: Live Bedrock startup logged the HUD marker and Navigation 0.2.0 with no scripting errors detected, and a requested CraftControl snapshot finished. Both containers were healthy. The original Compose digest and Hard survival, cheats off, online authentication, allowlist and optional resource policy were unchanged.

Recovery: follow `man/zeroteam.8` with the private original behavior list. The separate protected rollback checkpoint was hash-checked outside automatic pruning. Do not rewind world data for HUD issues.

Pending: accept the optional download on Xbox and check numeric wear, repairs, tooltip interaction and Actions & Stuff coexistence. Server startup cannot verify client rendering or achievement eligibility.
