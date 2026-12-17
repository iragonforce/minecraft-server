// Read-only equipment monitoring. Never change an ItemStack or the inventory.
const LOW = 10, CRITICAL = 3, COOLDOWN = 200;
const HELD_COOLDOWN = 80, EQUIPMENT_POLL = 20;
const SLOTS = ["Mainhand", "Offhand", "Head", "Chest", "Legs", "Feet"];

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
function detail(value) {
  return displayName(value.type)+" · "+reading(value);
}
// Baseline is the first observed or last reported value, so changes during
// the cooldown collapse to the latest reading, including after wear stops.
// A selection change discards the previous item's reading, not the cooldown.
export function planHeldNotice(previous, held, slot, tick, alreadyReported=false) {
  const state = {slot,last:alreadyReported?tick:(previous?.last??-Infinity)};
  if (!held) return {state,message:null};
  state.signature = held.type+":"+held.max;
  const same = previous?.slot===slot && previous?.signature===state.signature;
  state.baseline = same && !alreadyReported ? previous.baseline : held.remaining;
  if (state.baseline===held.remaining || tick-state.last<HELD_COOLDOWN) return {state,message:null};
  state.baseline = held.remaining;
  state.last = tick;
  return {state,message:"Durability: "+reading(held)};
}

// Only critical equipment produces unsolicited warning messages.
// A repair or removal rearms the alert; switching slots cannot spam chat.
export function planWarnings(previous, equipment, tick) {
  const slots = {}, pending = [];
  const last = previous?.last??-Infinity;
  for (const slot of SLOTS) {
    const value = equipment[slot];
    if (!value) continue;
    const signature = value.type+":"+value.max;
    const critical = severity(value)===2;
    const alerted = critical && previous?.slots?.[slot]?.signature===signature &&
      previous.slots[slot].alerted;
    slots[slot]={signature,alerted:!!alerted};
    if (critical && !alerted) pending.push(slot);
  }
  if (!pending.length || tick-last<COOLDOWN) return {state:{slots,last},message:null};
  for (const slot of pending) slots[slot].alerted=true;
  return {state:{slots,last:tick},mainhand:pending.includes("Mainhand"),message:"[Vanilla+] CRITICAL: "+
    pending.map(slot=>slot+" — "+detail(equipment[slot])).join("; ")};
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
        if (!sample) {
          if (previous?.held?.slot !== slot) {
            const reset = planHeldNotice(previous?.held,null,slot,tick);
            states.set(id,{warning:previous?.warning,held:reset.state});
          }
          continue;
        }
        const equipment = readEquipment(player,equipmentSlot);
        const warning = planWarnings(previous?.warning,equipment,tick);
        const held = planHeldNotice(previous?.held,equipment.Mainhand,slot,tick,warning.mainhand);
        if (warning.message) player.sendMessage(warning.message);
        if (held.message) player.sendMessage(held.message);
        states.set(id,{warning:warning.state,held:held.state});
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
