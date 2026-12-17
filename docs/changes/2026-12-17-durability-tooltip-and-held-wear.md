# Durability 0.1.2 — tooltip timing and held-tool updates

Xbox play confirmed that the 0.1.1 reading fades but overlaps the vanilla enchantment tooltip. Source revision `2730c22c620bebf79e9e7e655113367d86217c8b` was published on `fix/durability-hud-wear-20261217`. It clears recent durability text on an observed hotbar switch and delays action-bar output for 80 ticks from the latest switch. After the delay, a normal preview appears once; changes to the held item's exact remaining uses trigger a new reading even if its rounded percentage stays the same. The critical private chat path is independent. The stable Script API version and pack UUIDs are unchanged.

## Verification

- `node --test tests/*.test.mjs`: 25 passed, including rapid swaps, wear and repair without switching, coalescing during the quiet window, fading without repeated normal writes, and private critical warnings.
- `python3 -B -m unittest discover -s tests`: 17 passed; `git diff --check` and Gitleaks passed.
- On Nexus, `bin/durability-hud-test.py --run` restored a verified coordinated backup into Bedrock 1.26.70.3 with network mode `none` and no published ports. Durability 0.1.2 passed its runtime API probe; navigation and CraftControl telemetry started, a requested snapshot completed, and no scripting errors were detected. Production remained healthy with the same container start time.
- The read-only `bin/durability-hud-deploy.py` preflight passed with the exact installed 0.1.1 pack, expected Compose and settings, and zero players at the time of the check. Production was not restarted or changed.

## Deployment and acceptance

Re-run preflight from the pinned revision before an approved `--apply`; zero players must be rechecked at deployment time. The installer preserves the old pack and original world association and uses them for targeted rollback, without reverting world data. On Xbox, rapidly switch to an enchanted tool, verify the tooltip is unobscured, then let the preview fade and wear the tool without switching. Verify that the new count appears and fades again while idle. Client rendering and the 80-tick timing remain unverified until this test.
