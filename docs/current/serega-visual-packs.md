# Serega Craft visual packs and HUD baseline

- Verified: Nexus uses the borderless ZeroTeam-derived HUD 1.1.109 as the working rollback baseline. The live visual rollout preserved the HUD and the complete behavior association list; `bin/deploy-visual-tweaks.py` verified and retained a coordinated HUD-only backup outside scheduled pruning before editing resource associations.
- Verified: The current Nexus world resource stack contains HUD 1.1.109, Serega-Block-Tweaks 1.0.0, and Serega-Lower-Shield 1.0.0. Deployment readback matched the isolated test assets and the resource policy remains optional (`texturepack-required=false`). Bedrock and CraftControl were healthy, with the HUD controls registered and a fresh telemetry snapshot completed.

Distinct enchanted books are not installed. Server checks do not establish Xbox rendering or Actions & Stuff compatibility for the new visual packs. See `man/deploy-visual-tweaks.8` for the guarded deployment, isolated check and targeted rollback.
