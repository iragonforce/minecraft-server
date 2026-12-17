// Read-only equipment monitoring. Never change an ItemStack or the inventory.
const LOW = 10, CRITICAL = 3, COOLDOWN = 200;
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
function detail(value) {
  return displayName(value.type)+" · "+numbers(value)+" ("+value.percent+"%)";
}
// A normal reading is sent exactly once on selection. The client owns
// the natural fade; repeatedly writing the same text prevents expiration.
export function planDisplay(previous, equipment, selectedSlot, tick) {
  const held = equipment.Mainhand;
  const signature = held ? selectedSlot+":"+held.type+":"+held.max : null;
  const selected = signature !== null && signature !== previous?.signature;
  const critical = SLOTS.filter(slot=>equipment[slot] && severity(equipment[slot])===2);
  const weakest = critical.reduce((a,b)=>a===null || equipment[b].ratio<equipment[a].ratio?b:a,null);
  const previewUntil = selected && severity(held)!==2 ? tick+40 : previous?.previewUntil??0;
  let bar = null;
  if (selected && severity(held)!==2) {
    bar = (severity(held)===1?"Low durability · ":"")+detail(held);
  } else if (weakest!==null && (severity(equipment[weakest])===2) &&
             (weakest==="Mainhand" || !held || tick>=previewUntil)) {
    bar = "CRITICAL · "+detail(equipment[weakest])+(critical.length>1?" (+"+(critical.length-1)+" more)":"");
  }
  return {state:{signature,previewUntil:signature===null?0:previewUntil},bar};
}

// Only critical equipment produces unsolicited private chat warnings.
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
  return {state:{slots,last:tick},message:"[Vanilla+] CRITICAL: "+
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
  let lastError = -Infinity;
  return system.runInterval(()=>{
    const tick = system.currentTick, present = new Set();
    for (const player of world.getAllPlayers()) {
      const id = player.id;
      present.add(id);
      try {
        const equipment = readEquipment(player,equipmentSlot);
        const previous = states.get(id);
        const warning = planWarnings(previous?.warning,equipment,tick);
        const display = planDisplay(previous?.display,equipment,player.selectedSlotIndex,tick);
        if(warning.message) player.sendMessage(warning.message);
        if(display.bar) player.onScreenDisplay.setActionBar(display.bar);
        states.set(id,{warning:warning.state,display:display.state});
      } catch (_) {
        if(tick-lastError>=600) {
          report("durability monitor failed");
          lastError=tick;
        }
      }
    }
    for(const id of states.keys()) if(!present.has(id)) states.delete(id);
  },20);
}
