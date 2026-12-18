// Read equipment only; display it in a private, opt-in Bedrock form.
const SLOTS=["Mainhand","Offhand","Head","Chest","Legs","Feet"];
const LABEL={Mainhand:"Held",Offhand:"Offhand",Head:"Helmet",Chest:"Chest",Legs:"Legs",Feet:"Boots"};
const POLL=4, TAP_WINDOW=16, HOLD=8, REPAIR_VISIBLE=600;

export function readDurability(item) {
  const component=item?.getComponent("minecraft:durability");
  if (!component) return null;
  const max=component.maxDurability, damage=component.damage;
  if (!Number.isSafeInteger(max) || max<=0 || !Number.isSafeInteger(damage) || damage<0 || damage>max) return null;
  const remaining=max-damage;
  return {type:item.typeId,max,remaining,ratio:100*remaining/max,percent:Math.floor(100*remaining/max)};
}

function same(a,b) {
  return !!(a && b && a.type===b.type && a.max===b.max);
}

function severity(value) {
  return value.remaining<=1 ? 3 : value.ratio<=3 ? 2 : value.ratio<=10 ? 1 : 0;
}

export function trackRepairs(previous,equipment,slot,tick) {
  const repairs={};
  for (const key of SLOTS) {
    const current=equipment[key], before=previous?.equipment[key], prior=previous?.repairs[key];
    if ((key==="Mainhand" && previous?.slot!==slot) || !same(current,before)) continue;
    if (current.remaining>before.remaining) repairs[key]={delta:current.remaining-before.remaining,until:tick+REPAIR_VISIBLE};
    else if (prior && tick<prior.until) repairs[key]=prior;
  }
  return {equipment,slot,repairs};
}

export function bodyFor({equipment,repairs}) {
  const ranked=SLOTS.filter(slot=>equipment[slot]).sort((a,b)=>{
    const x=equipment[a], y=equipment[b];
    return severity(y)-severity(x) || x.ratio-y.ratio || x.remaining-y.remaining;
  });
  if (!ranked.length) return "No equipped items with durability.";
  return ranked.map(slot=>{
    const v=equipment[slot], level=severity(v), name=v.type.split(":").pop().replace(/_/g," ");
    const alert=["", "§eLOW · ", "§cCRITICAL · ", "§cLAST USE · "][level];
    const repaired=repairs[slot]?` §a(+${repairs[slot].delta} repaired)§r`:"";
    return `${alert}${LABEL[slot]}: ${name} ${v.remaining}/${v.max} (${v.percent}%)§r${repaired}`;
  }).join("\n");
}

// A normal crouch never opens a form. Double-tap, holding the second press.
export function stepGesture(previous,key,sneaking,tick) {
  if (!key) return {state:null,open:false};
  const p=previous?.key===key?previous:{phase:"idle",down:sneaking};
  let phase=p.phase, at=p.at, open=false;
  if (!sneaking && p.down) {
    phase=phase==="first" && tick-at<=TAP_WINDOW?"armed":"idle";
    at=tick;
  } else if (sneaking && !p.down) {
    phase=phase==="armed" && tick-at<=TAP_WINDOW?"second":"first";
    at=tick;
  } else if (sneaking && phase==="second" && tick-at>=HOLD) {
    phase="opened";
    open=true;
  }
  return {state:{key,phase,at,down:sneaking},open};
}

function readEquipment(player,equipmentSlot) {
  const result={}, component=player.getComponent("minecraft:equippable");
  if (component) for (const slot of SLOTS) {
    const value=readDurability(component.getEquipment(equipmentSlot[slot]));
    if (value) result[slot]=value;
  }
  return result;
}

export function installDurability(world,system,equipmentSlot,ActionFormData,report=()=>{}) {
  const states=new Map(), showing=new Set();
  let lastError=-Infinity;
  function sample(player) {
    const previous=states.get(player.id);
    const next=trackRepairs(previous,readEquipment(player,equipmentSlot),player.selectedSlotIndex,system.currentTick);
    const held=next.equipment.Mainhand;
    const key=held?`${next.slot}:${held.type}:${held.max}`:null;
    const gesture=stepGesture(previous?.gesture,key,player.isSneaking,system.currentTick);
    states.set(player.id,{...next,gesture:gesture.state});
    return gesture.open;
  }
  function failed() {
    if (system.currentTick-lastError>=600) {
      lastError=system.currentTick;
      report("durability panel failed");
    }
  }
  async function open(player) {
    const id=player.id;
    showing.add(id);
    try {
      while (states.has(id)) {
        const response=await new ActionFormData().title("Durability").body(bodyFor(states.get(id)))
          .button("Refresh").button("Close").show(player);
        if (response.canceled || response.selection!==0 || !states.has(id)) break;
        sample(player);
      }
    } catch (_) { failed(); }
    finally { showing.delete(id); }
  }
  return system.runInterval(()=>{
    const seen=new Set();
    for (const player of world.getAllPlayers()) {
      seen.add(player.id);
      try {
        if (sample(player) && !showing.has(player.id)) void open(player);
      } catch (_) { failed(); }
    }
    for (const id of states.keys()) if (!seen.has(id)) states.delete(id);
  },POLL);
}
