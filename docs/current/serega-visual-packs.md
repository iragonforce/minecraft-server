# Serega Craft visual packs and HUD baseline

- Verified: Nexus uses the borderless ZeroTeam-derived HUD 1.1.109 as the working rollback baseline. The live visual rollout preserved the HUD and the complete behavior association list; `bin/deploy-visual-tweaks.py` verified and retained a coordinated HUD-only backup outside scheduled pruning before editing resource associations.
- Verified: The Nexus world resource stack contains HUD 1.1.109, Serega-Block-Tweaks 1.0.1, Serega-Lower-Shield 1.0.0, and Serega-Enchanted-Books 1.0.0 in that order. The two shared plain glass texture overrides were removed; only full glass blocks use a custom clear tile. Pane appearance follows the active client resources. Resource packs remain optional and Bedrock and CraftControl were healthy.
- Verified: Lower Shield 1.0.0 passed client acceptance alongside Actions & Stuff in the deployed Serega Craft stack; Nexus association readback confirmed that this exact shield version was retained during the Block Tweaks 1.0.1 update. This result does not cover other pack versions, load orders, or shield modes not exercised.

- Verified: `bin/deploy-visual-tweaks.py --books --apply` on Nexus appended only the optional book pack after retaining a verified pre-change checkpoint. Live JSON matched the isolated copy. The pack defines 42 tooltip-based chest badges for English and Russian; it keeps the native chest item renderer and does not ship shared inventory or HUD definitions. Xbox rendering and chest interaction have not been accepted yet.

See `man/book_badges.8`, `man/deploy-visual-tweaks.8` and `man/restore-glass-panes.8` for isolated checks and targeted rollback.
