import { system, world } from "@minecraft/server";
import { ActionFormData, ModalFormData } from "@minecraft/server-ui";
import { installWaypoints } from "./waypoints.js";
import { installNavigation } from "./navigation.js";

installNavigation(world, message => console.warn("[VANILLA_PLUS_NAV] " + message));
installWaypoints(world, system, ActionFormData, ModalFormData, message => console.warn("[VANILLA_PLUS_NAV] " + message));
system.run(() => {
  // Exercise world dynamic property access without storing player data.
  world.getDynamicProperty("vanilla_plus:startup_probe");
  console.warn("[VANILLA_PLUS_NAV] ready 0.2.0");
});
