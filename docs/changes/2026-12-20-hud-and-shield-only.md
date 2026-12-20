# Restore the HUD and Lower Shield only

The enchanted-book overlay failed client chest UI acceptance; do not treat its dedicated-server smoke test as a pass for rendering. The Nexus rollback removed the Enchanted Books and Block Tweaks resource associations and retained the HUD 1.1.109 and Lower Shield 1.0.0 associations. No pack files were deleted and no world data was restored.

With the existing deployment and backup locks held, the rollback checked zero players, stopped Bedrock cleanly, verified a fresh coordinated backup and saved the previous association list. Live readback confirmed only the two requested world resource packs, unchanged behavior associations, and unchanged optional resource policy. Bedrock and CraftControl were healthy after startup; the HUD commands and navigation registered and a fresh telemetry snapshot completed. Chest rendering after rollback still requires client confirmation.
