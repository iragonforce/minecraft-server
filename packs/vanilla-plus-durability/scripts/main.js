import { EquipmentSlot, ItemStack, ScreenDisplay, system, world } from "@minecraft/server";
import { installDurability, readDurability } from "./durability.js";

system.run(() => {
  // A detached stack is only an API probe. It is never given to a player.
  const probe = readDurability(new ItemStack("minecraft:diamond_pickaxe"));
  if (!probe || probe.remaining !== probe.max ||
      !["Mainhand","Offhand","Head","Chest","Legs","Feet"].every(slot=>typeof EquipmentSlot[slot] === "string") ||
      typeof ScreenDisplay.prototype.setTitle !== "function") {
    throw Error("Vanilla+ durability API probe failed");
  }
  installDurability(world,system,EquipmentSlot,message=>console.warn("[VANILLA_PLUS_DURABILITY] "+message));
  console.warn("[VANILLA_PLUS_DURABILITY] ready 0.1.3");
});
