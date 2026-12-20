# Serega Craft visual packs and HUD baseline

- Verified: Nexus has exactly two active world resource packs: the borderless ZeroTeam-derived durability HUD 1.1.109 and Serega-Lower-Shield 1.0.0. The resource-association readback after the December 20 rollback excluded Block Tweaks and Enchanted Books, whose unassociated files remain intact. Resource packs remain optional; Bedrock and CraftControl were healthy, and the behavior association list was unchanged.
- Verified: Lower Shield 1.0.0 passed client acceptance alongside Actions & Stuff in the tested Serega Craft stack. The rollback retained that exact shield version. This does not cover other pack versions or load orders.

The Enchanted Books prototype failed chest UI acceptance and is not part of the working stack. Do not re-enable it based on a dedicated-server smoke test. See `docs/changes/2026-12-20-hud-and-shield-only.md` for rollback checks. The retained HUD-only coordinated checkpoint is distinct from the current two-pack stack.
