// Read-only equipment monitoring. Never change an ItemStack or the inventory.
const LOW = 10, CRITICAL = 3, COOLDOWN = 200;
const HUD_DELAY = 60; // Three seconds at 20 TPS, reset on every slot change.
const SLOTS = ["Mainhand", "Offhand", "Head", "Chest", "Legs", "Feet"];
const SHORT = {Offhand:"Offhand",Head:"Head",Chest:"Chest",Legs:"Legs",Feet:"Feet"};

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
export function actionBar(equipment, sneaking) {
  const held = equipment.Mainhand;
  const others = SLOTS.slice(1).filter(slot => equipment[slot]);
  if (sneaking && !held && others.length)
    return others.map(slot=>SHORT[slot]+" "+numbers(equipment[slot])).join(" · ");
  if (held) return numbers(held)+" ("+held.percent+"%)";
  if (!others.length) return null;
  const weakest = others.reduce((a,b)=>equipment[a].ratio<=equipment[b].ratio?a:b);
  return detail(equipment[weakest]);
}

// Track warnings per equipment slot; aggregate by level and limit to one
// notification per player per severity every ten seconds. A critical
// warning can escalate immediately after a low warning.
export function planWarnings(previous, equipment, tick) {
  const slots = {}, pending = [[],[],[]];
  const last = {...(previous?.last || {})};
  for (const slot of SLOTS) {
    const value = equipment[slot];
    if (!value) continue;
    const level = severity(value), signature = value.type+":"+value.max;
    const old = previous?.slots?.[slot];
    const alerted = old?.signature === signature ? Math.min(level,old.alerted) : 0;
    slots[slot] = {signature,alerted};
    if (level > alerted) pending[level].push(slot);
  }
  const level = pending[2].length && tick-(last[2]??-Infinity)>=COOLDOWN ? 2 :
    pending[1].length && tick-(last[1]??-Infinity)>=COOLDOWN ? 1 : 0;
  let message = null;
  if (level) {
    const selected = pending[level];
    message = "[Vanilla+] "+(level===2?"CRITICAL":"Low durability")+": "+
      selected.map(slot=>slot+" — "+detail(equipment[slot])).join("; ");
    for(const slot of selected) slots[slot].alerted=level;
    last[level]=tick;
  }
  return {state:{slots,last},message};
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
  const states = new Map(), hud = new Map();
  let lastError = -Infinity;
  function reportError(tick) {
    if(tick-lastError>=600) {
      report("durability monitor failed");
      lastError=tick;
    }
  }
  function suppress(player, slot, tick) {
    const old = hud.get(player.id);
    hud.set(player.id,{slot,until:tick+HUD_DELAY,lastWrite:-Infinity});
    // Clear our recent text once; simply stopping refreshes leaves stale
    // action-bar text overlapping the new vanilla tooltip.
    if(old && tick-old.lastWrite<=HUD_DELAY)
      player.onScreenDisplay.setActionBar("");
  }
  world.afterEvents.playerHotbarSelectedSlotChange.subscribe(({player,newSlotSelected})=>{
    const tick=system.currentTick;
    try { suppress(player,newSlotSelected,tick); }
    catch (_) { reportError(tick); }
  });
  return system.runInterval(()=>{
    const tick = system.currentTick, present = new Set();
    for (const player of world.getAllPlayers()) {
      const id = player.id;
      present.add(id);
      try {
        const equipment = readEquipment(player,equipmentSlot);
        const next = planWarnings(states.get(id),equipment,tick);
        if(next.message) player.sendMessage(next.message);
        states.set(id,next.state);
        // Slot polling also covers first join/respawn or a missed event.
        const slot=player.selectedSlotIndex;
        if(!hud.has(id) || hud.get(id).slot!==slot) suppress(player,slot,tick);
        const display=hud.get(id);
        if(tick>=display.until) {
          const bar=actionBar(equipment,player.isSneaking);
          if(bar) {
            player.onScreenDisplay.setActionBar(bar);
            display.lastWrite=tick;
          }
        }
      } catch (_) { reportError(tick); }
    }
    for(const id of states.keys()) if(!present.has(id)) states.delete(id);
    for(const id of hud.keys()) if(!present.has(id)) hud.delete(id);
  },20);
}
