import { system, world } from "@minecraft/server";
import { installNavigation } from "./navigation.js";

installNavigation(world, message => console.warn("[VANILLA_PLUS_NAV] " + message));
system.run(() => {
  // Exercise world dynamic property access without storing player data.
  world.getDynamicProperty("vanilla_plus:startup_probe");
  console.warn("[VANILLA_PLUS_NAV] ready 0.1.0");
});
