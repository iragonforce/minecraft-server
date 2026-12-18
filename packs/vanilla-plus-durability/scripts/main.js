import { EquipmentSlot, ItemStack, system, world } from "@minecraft/server";
import { ActionFormData } from "@minecraft/server-ui";
import { installDurability, readDurability } from "./durability.js";

system.run(() => {
  // A detached stack is only an API probe. It is never given to a player.
  const probe = readDurability(new ItemStack("minecraft:diamond_pickaxe"));
  if (!probe || probe.remaining !== probe.max ||
      !["Mainhand","Offhand","Head","Chest","Legs","Feet"].every(slot=>typeof EquipmentSlot[slot] === "string") ||
      typeof new ActionFormData().show !== "function") {
    throw Error("Vanilla+ durability API probe failed");
  }
  installDurability(world,system,EquipmentSlot,ActionFormData,message=>console.warn("[VANILLA_PLUS_DURABILITY] "+message));
  console.warn("[VANILLA_PLUS_DURABILITY] ready 0.2.1");
});
