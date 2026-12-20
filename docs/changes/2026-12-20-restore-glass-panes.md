# Restore the normal pane appearance

Block Tweaks 1.0.1 removes the shared glass and pane-top texture overrides. Full glass uses a dedicated transparent tile instead. This preserves normal client pane assets and leaves the tested Lower Shield release, HUD and behavior associations alone.

The `durability-test.py --visuals ... --native-panes --run` backup clone started with networking disabled, the durability commands, navigation and telemetry. `restore-glass-panes.py --apply` verified zero players, created a verified offline backup and retained the prior Block Tweaks files and resource association list. The live 1.0.1 asset contents matched the isolated build, both services were healthy and telemetry completed. See `man/restore-glass-panes.8` for rollback and `docs/current/serega-visual-packs.md` for the current stack. The pane rendering change remains to be checked on the client. Distinct enchanted books remain a separate, pending inventory change.
