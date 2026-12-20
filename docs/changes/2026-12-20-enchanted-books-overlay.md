# Optional Serega enchanted-book overlay

Installed a resource-only prototype for single and double chest slots. It uses the native renderer and reads the chest slot tooltip to select one small icon. The stock English and Russian descriptions and 42 icon paths were compared with Bedrock samples for the pinned version. It does not relabel or mutate books and does not alter the HUD or common inventory definitions.

`bin/book_badges.py` generated the three JSON files, and local checks verified the 42 unique texture references and chest-only scope. `bin/durability-test.py --books --run` verified isolated Bedrock startup, navigation and a fresh CraftControl snapshot without changing production. `bin/deploy-visual-tweaks.py --books --apply` checked for zero players and retained a hash-verified coordinated recovery copy before appending the optional pack on Nexus. Live files matched the isolated build and the original resource order and behavior associations were unchanged. Both services were healthy at readback.

Client acceptance remains open: actual badge rendering, controller chest actions and coexistence with Actions & Stuff. Remove only the book association if this fails; no world restore is needed. See `man/book_badges.8` and `docs/current/serega-visual-packs.md`.
