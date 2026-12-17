// Read-only equipment monitoring. Never change an ItemStack or the inventory.
const LOW = 10, CRITICAL = 3, COOLDOWN = 200;
const SLOT_SETTLE = 8, TITLE_STAY = 20, TITLE_FADE = 8, EQUIPMENT_POLL = 20;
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
// Track selection between equipment polls to avoid showing stale values.
// The short settle window coalesces rapid swaps, not the vanilla tooltip.
export function planDisplay(previous, equipment, selectedSlot, tick) {
  let state = previous, subtitle = null;
  function settle() {
    if (tick-(state?.lastWrite??-Infinity) < TITLE_STAY+TITLE_FADE) subtitle = "";
    state = {slot:selectedSlot,settledAt:tick+SLOT_SETTLE,pending:true,previewUntil:0};
  }
  if (!state || state.slot !== selectedSlot) settle();
  if (equipment === null) return {state,subtitle};

  const held = equipment.Mainhand;
  const signature = held ? held.type+":"+held.max : null;
  if (state.signature !== undefined && signature !== state.signature) settle();
  const remaining = held?.remaining;
  const pending = !!held && (state.pending || remaining !== state.remaining);
  state = {...state,signature,remaining,pending};
  if (tick < state.settledAt) return {state,subtitle};

  const critical = SLOTS.filter(slot=>equipment[slot] && severity(equipment[slot])===2);
  const weakest = held && severity(held)===2 ? "Mainhand" :
    critical.reduce((a,b)=>a===null || equipment[b].ratio<equipment[a].ratio?b:a,null);
  if (weakest===null) state.lastCritical = null;
  if (pending && severity(held)!==2) {
    subtitle = (severity(held)===1?"Low · ":"")+reading(held);
    state.previewUntil = tick+TITLE_STAY+TITLE_FADE;
  } else if (weakest!==null && (weakest==="Mainhand" || !held || tick>=state.previewUntil)) {
    const line = "CRITICAL · "+(weakest==="Mainhand"?reading(held):detail(equipment[weakest]))+
      (critical.length>1?" (+"+(critical.length-1)+" more)":"");
    if (pending || line !== state.lastCritical) subtitle = line;
    state.lastCritical = line;
  }
  state.pending = false;
  if (subtitle !== null) state.lastWrite = tick;
  return {state,subtitle};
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
        if (!sample && previous?.display && previous.display.slot === slot) continue;
        const equipment = sample ? readEquipment(player,equipmentSlot) : null;
        const display = planDisplay(previous?.display,equipment,slot,tick);
        let warning = previous?.warning;
        if (sample) {
          const next = planWarnings(warning,equipment,tick);
          if (next.message) player.sendMessage(next.message);
          warning = next.state;
        }
        if (display.subtitle === "") player.onScreenDisplay.setTitle("");
        else if (display.subtitle !== null) {
          // A nonempty blank title displays only the short subtitle.
          player.onScreenDisplay.setTitle("\u00a0",{
            subtitle:display.subtitle,fadeInDuration:0,stayDuration:TITLE_STAY,fadeOutDuration:TITLE_FADE
          });
        }
        states.set(id,{warning,display:display.state});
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
