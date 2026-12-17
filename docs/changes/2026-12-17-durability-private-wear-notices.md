# Durability 0.1.4 — private wear notices without overlays

Xbox gameplay rejected both earlier presentation approaches: action-bar text overlapped the item tooltip and the subtitle was too intrusive. Published revision `7e2a2f42c589bca6b4fd8f57990e8df4fe28deca` removes both overlays. A held-tool wear or repair change produces a compact private chat line, at most once every 80 ticks per player. The latest changed count is retained during the cooldown; simply switching slots resets the observed baseline without posting. A mainhand critical warning already includes the numeric reading and does not generate a duplicate ordinary notice.

## Verification

- `node --test tests/*.test.mjs`: 25 passed, including exact wear, repair, per-player rate limiting, stale-value cancellation, private delivery and no overlay access. `python3 -B -m unittest discover -s tests`: 17 passed. Git whitespace and Gitleaks checks passed.
- Verified: The Nexus isolated test restored a verified coordinated backup into Bedrock 1.26.70.3 with no networking or published ports. Item durability, equipment enum, and private message API probes passed. All three packs started, a requested CraftControl snapshot completed, and production health and start time were unchanged during the test.
- Verified: The guarded Nexus deployment confirmed zero connected players, verified a fresh offline coordinated backup, and restarted the same healthy Bedrock container at `2026-12-17T22:57:45Z`. Exact file hashes matched the published source, only the durability association changed, and the installed monitor had no title or action-bar calls. Navigation initialized, a new CraftControl snapshot completed, and the Xbox LAN relay service stayed active.
- Verified: The recovery set holds the old association and the 0.1.3 files matching `91bc6256ad47f707a4f98b2bfafacfd32a44e521`. Rollback would restore only those files during a guarded zero-player stop, not revert world data. No rollback was needed.

## Xbox acceptance pending

Hold a damageable tool for a second, then mine without changing slots. Confirm the private numeric chat line appears and no durability overlay is drawn. With sustained wear, confirm the line is rate-limited; simply switching slots stays quiet. Standard client chat visibility settings apply.
