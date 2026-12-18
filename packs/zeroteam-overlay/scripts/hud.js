// The ZeroTeam resource panel retains the last prefixed title, even after it fades.
import { textures } from "./icons.js";

const HIDDEN = "serega:durability_hidden";
const IDLE = 100;
const prefix = "ztp.durability_hud:";
const rows = ["Mainhand", "Head", "Chest", "Legs", "Feet", "Offhand"];
const iconIds = new Map(Object.keys(textures).map((item, id) => [`minecraft:${item}`, id]));
const fallback = ["iron_pickaxe", "iron_helmet", "iron_chestplate", "iron_leggings", "iron_boots", "shield"];

// Only formatting codes go over the title channel. Each visible row selects
// one image; the numeric label never contains a name, texture path or glyph.
function iconMarker(item, slot, row) {
  const id = iconIds.get(item) ?? iconIds.get(`minecraft:${fallback[slot]}`);
  const hex = id.toString(16).padStart(2, "0");
  return `§r§${row}§${hex[0]}§${hex[1]}§r`;
}

function display(player, text) {
  player.onScreenDisplay.setTitle(prefix + text, {
    fadeInDuration: 0, stayDuration: 0, fadeOutDuration: 0,
  });
}

export function equipment(player, slots) {
  const equipped = player.getComponent("minecraft:equippable");
  if (!equipped) return undefined;
  const lines = [], key = [player.selectedSlotIndex];
  for (const [index, slot] of rows.entries()) {
    const item = equipped.getEquipment(slots[slot]);
    const d = item?.getComponent("minecraft:durability");
    if (!d || !(d.maxDurability > 0)) continue;
    const left = Math.max(0, d.maxDurability - d.damage);
    const ratio = left / d.maxDurability;
    const color = ratio <= 0.2 ? "§c" : ratio <= 0.5 ? "§e" : "§a";
    const marker = iconMarker(item.typeId, index, lines.length);
    lines.push(`${marker}${color}${left}§7/${d.maxDurability}`);
    key.push(index, item.typeId, left, d.maxDurability);
  }
  return { key: key.join("|"), text: lines.join("\n") };
}

export function install({ system, world, EquipmentSlot, CommandPermissionLevel, CustomCommandStatus, Player }) {
  const states = new Map();
  function refresh(player, force = false) {
    const old = states.get(player.id);
    if (player.getDynamicProperty(HIDDEN) === true) {
      if (!old?.hidden || force) display(player, "");
      states.set(player.id, { hidden: true });
      return;
    }
    const current = equipment(player, EquipmentSlot);
    if (!current) return;
    const now = system.currentTick;
    if (force || old?.key !== current.key) {
      if (current.text || old?.visible || !old || force) display(player, current.text);
      states.set(player.id, { key: current.key, until: now + IDLE, visible: !!current.text });
    } else if (old.visible && now >= old.until) {
      display(player, "");
      old.visible = false; // Keep the key: polling must not re-open the panel.
    }
  }
  system.beforeEvents.startup.subscribe(({ customCommandRegistry }) => {
    for (const hidden of [true, false]) {
      customCommandRegistry.registerCommand({
        name: hidden ? "dh:hide" : "dh:show",
        description: hidden ? "Hide your durability HUD until /dh:show" : "Restore your automatic durability HUD",
        permissionLevel: CommandPermissionLevel.Any, cheatsRequired: false,
      }, ({ sourceEntity: player }) => {
        if (!(player instanceof Player)) return { status: CustomCommandStatus.Failure, message: "Players only." };
        system.run(() => {
          if (!player.isValid) return;
          try {
            player.setDynamicProperty(HIDDEN, hidden);
            refresh(player, true);
            player.sendMessage(hidden ? "Durability hidden. Restore with /dh:show." : "Durability restored. Auto-hide: 5 seconds.");
          } catch {
            player.sendMessage("Could not update durability HUD. Try again.");
          }
        });
        return { status: CustomCommandStatus.Success };
      });
    }
    console.warn("[DurabilityHudViewer] Controls registered: dh:hide dh:show");
  });
  system.runInterval(() => {
    for (const player of world.getAllPlayers()) {
      try { refresh(player); } catch { console.warn("[DurabilityHudViewer] Could not update"); }
    }
  }, 5);
  for (const event of [world.afterEvents.playerSpawn, world.afterEvents.playerDimensionChange]) {
    event.subscribe(({ player }) => states.delete(player.id));
  }
  world.afterEvents.playerLeave.subscribe(({ playerId }) => states.delete(playerId));
}
