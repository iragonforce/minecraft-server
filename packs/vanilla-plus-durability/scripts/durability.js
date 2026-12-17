// Read-only equipment monitoring. Never change an ItemStack or the inventory.
const LOW = 10, CRITICAL = 3;
const EQUIPMENT_POLL = 10, PREVIEW_TICKS = 40, HUD_REFRESH = 40, HUD_TTL = 80;
const SLOTS = ["Mainhand", "Offhand", "Head", "Chest", "Legs", "Feet"];
const LABEL = {Mainhand:"Held",Offhand:"Offhand",Head:"Head",Chest:"Chest",Legs:"Legs",Feet:"Feet"};
export const HUD_TITLE = "[scdur-held]", HUD_SUBTITLE = "[scdur-side]";

export function readDurability(item) {
  if (!item) return null;
  const component = item.getComponent("minecraft:durability");
  if (!component) return null;
  const max = component.maxDurability, damage = component.damage;
  if (!Number.isSafeInteger(max) || max <= 0 || !Number.isSafeInteger(damage) || damage < 0 || damage > max) return null;
  const remaining = max-damage;
  return {type: item.typeId, max, remaining, ratio: 100*remaining/max, percent: Math.floor(100*remaining/max)};
}

export function severity(value) {
  return value.ratio <= CRITICAL ? 2 : value.ratio <= LOW ? 1 : 0;
}

function displayName(type) {
  return String(type).split(":").pop().replace(/_/g," ").replace(/\b[a-z]/g,c=>c.toUpperCase());
}
function numbers(value) {
  return value.remaining+"/"+value.max;
}
function reading(value) {
  return numbers(value)+" ("+value.percent+"%)";
}
function sameItem(a,b) {
  return !!(a && b && a.type===b.type && a.max===b.max);
}

export function rankWarnings(equipment) {
  return SLOTS.filter(slot=>equipment[slot] && (equipment[slot].remaining<=1 || severity(equipment[slot])>0))
    .sort((a,b)=>{
      const av=equipment[a], bv=equipment[b];
      return Number(bv.remaining<=1)-Number(av.remaining<=1) || av.ratio-bv.ratio || av.remaining-bv.remaining;
    });
}

function warningLine(slot,value) {
  const color = value.remaining<=1 || severity(value)===2 ? "§c" : "§e";
  return color+LABEL[slot]+" · "+displayName(value.type)+" "+reading(value)+"§r";
}

// Compare actual remaining uses rather than rounded percentages or causes:
// Mending is observable as an increase without needing an XP or repair hook.
export function planHud(previous, equipment, selectedSlot, tick) {
  const changes=[];
  for (const slot of SLOTS) {
    if (slot==="Mainhand" && previous?.slot!==selectedSlot) continue;
    const before=previous?.equipment?.[slot], value=equipment[slot];
    if (!sameItem(before,value) || before.remaining===value.remaining) continue;
    const repaired=value.remaining>before.remaining;
    if (slot==="Mainhand" || repaired) changes.push({slot,value,repaired});
  }
  const preview = changes.length ? {until:tick+PREVIEW_TICKS,changes} :
    tick<(previous?.preview?.until??0) ? {...previous.preview,changes:previous.preview.changes.filter(change=>{
      const current=equipment[change.slot];
      return (change.slot!=="Mainhand" || previous.slot===selectedSlot) &&
        sameItem(change.value,current) && current.remaining===change.value.remaining;
    })} : null;
  const warnings=rankWarnings(equipment);
  const urgent=warnings.length && equipment[warnings[0]].remaining<=1;
  const side=(!urgent && preview?.changes.length ? preview.changes.map(({slot,value,repaired})=>
    (repaired?"§aRepaired ":"§f")+LABEL[slot]+" · "+reading(value)+"§r") :
    warnings.map(slot=>warningLine(slot,equipment[slot]))).join("\n");
  return {slot:selectedSlot,equipment,preview,held:equipment.Mainhand?reading(equipment.Mainhand):"",side};
}

export function readEquipment(player, equipmentSlot) {
  const equipment = {};
  const component = player.getComponent("minecraft:equippable");
  if (!component) return equipment;
  for (const slot of SLOTS) {
    const value = readDurability(component.getEquipment(equipmentSlot[slot]));
    if (value) equipment[slot]=value;
  }
  return equipment;
}

export function installDurability(world, system, equipmentSlot, report=()=>{}) {
  const states = new Map();
  let lastError = -Infinity, nextSample = 0;
  return system.runInterval(()=>{
    const tick = system.currentTick, present = new Set();
    const sample = tick>=nextSample;
    if (sample) nextSample = tick+EQUIPMENT_POLL;
    for (const player of world.getAllPlayers()) {
      const id = player.id;
      present.add(id);
      try {
        const previous = states.get(id);
        const slot = player.selectedSlotIndex;
        if (!sample && (!previous || previous.slot===slot)) continue;
        let equipment;
        if (sample) equipment=readEquipment(player,equipmentSlot);
        else {
          equipment={...previous.equipment};
          delete equipment.Mainhand;
        }
        const hud=planHud(previous,equipment,slot,tick);
        hud.sentAt=previous?.sentAt??-Infinity;
        if (hud.held || hud.side) {
          if (hud.held!==previous?.held || hud.side!==previous?.side || tick-hud.sentAt>=HUD_REFRESH) {
            player.onScreenDisplay.setTitle(HUD_TITLE+hud.held,{
              subtitle:HUD_SUBTITLE+hud.side,fadeInDuration:0,stayDuration:HUD_TTL,fadeOutDuration:0
            });
            hud.sentAt=tick;
          }
        } else if (previous?.held || previous?.side) {
          player.onScreenDisplay.setTitle("");
        }
        states.set(id,hud);
      } catch (_) {
        if(tick-lastError>=600) {
          report("durability monitor failed");
          lastError=tick;
        }
      }
    }
    for(const id of states.keys()) if(!present.has(id)) states.delete(id);
  },1);
}
