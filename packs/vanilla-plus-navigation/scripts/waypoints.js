import { recordLocation, counterpart } from "./navigation.js";

const LIMIT = 32;
const DIMENSIONS = {"minecraft:overworld":"Overworld","minecraft:nether":"Nether","minecraft:the_end":"End"};
const key = id => "vanilla_plus:waypoints_" + id;
const nameKey = name => name.toLowerCase();

export function normalizeName(input) {
  const name = typeof input === "string" ? input.trim() : "";
  return /^[A-Za-z0-9][A-Za-z0-9 _-]{0,31}$/.test(name) ? name : null;
}
export function loadWaypoints(world, id) {
  const raw = world.getDynamicProperty(key(id));
  if (raw === undefined) return [];
  if (typeof raw !== "string") throw Error("Invalid waypoint data");
  const list = JSON.parse(raw);
  if (!Array.isArray(list) || list.length > LIMIT ||
      list.some(p => !p || normalizeName(p.name) !== p.name || !Object.hasOwn(DIMENSIONS,p.dimension) ||
        ![p.x,p.y,p.z].every(Number.isSafeInteger)) ||
      new Set(list.map(p => nameKey(p.name))).size !== list.length) throw Error("Invalid waypoint data");
  return list;
}
export function saveWaypoint(world, id, input, point) {
  const name = normalizeName(input);
  if (!name) return "Use 1–32 letters, numbers, spaces, underscores or hyphens; start with a letter or number.";
  if (!point || !Object.hasOwn(DIMENSIONS,point.dimension) || ![point.x,point.y,point.z].every(Number.isSafeInteger)) return "Invalid location.";
  const list = loadWaypoints(world,id);
  if (list.some(p => nameKey(p.name) === nameKey(name))) return "A waypoint with that name already exists.";
  if (list.length >= LIMIT) return "Maximum 32 waypoints. Delete one first.";
  list.push({name,dimension:point.dimension,x:point.x,y:point.y,z:point.z});
  world.setDynamicProperty(key(id),JSON.stringify(list));
  return null;
}
export function deleteWaypoint(world,id,name) {
  const list = loadWaypoints(world,id);
  const remaining = list.filter(p => p.name !== name);
  if (remaining.length === list.length) return false;
  world.setDynamicProperty(key(id),remaining.length ? JSON.stringify(remaining) : undefined);
  return true;
}
export function describe(point, current) {
  const lines = [DIMENSIONS[point.dimension] + ": X " + point.x + ", Y " + point.y + ", Z " + point.z];
  if (current && current.dimension === point.dimension)
    lines.push("Horizontal distance: " + Math.round(Math.hypot(point.x-current.x,point.z-current.z)) + " blocks");
  const other = counterpart(point.dimension,point);
  if (other) lines.push("Approximate " + DIMENSIONS[other.dimension] + ": X " + other.x + ", Z " + other.z);
  return lines.join("\n");
}
export function gesture(state, active, ticks, threshold=20) {
  if (!active) return {since:null,fired:false,open:false};
  const since = state?.since ?? ticks;
  const fired = state?.fired ?? false;
  const open = !fired && ticks-since >= threshold;
  return {since,fired:fired||open,open};
}
export function installWaypoints(world, system, ActionFormData, ModalFormData, report=()=>{}) {
  const states = new Map(), busy = new Set();
  const location = player => recordLocation(player.dimension.id,player.location);
  const form = (title,body,buttons) => {
    const f = new ActionFormData().title(title).body(body);
    buttons.forEach(label => f.button(label));
    return f;
  };
  const choose = async (player,title,body,buttons) => {
    const response = await form(title,body,buttons).show(player);
    return response.canceled ? undefined : response.selection;
  };
  async function menu(player) {
    const id = player.id;
    const selection = await choose(player,"Vanilla+ Navigation","Private waypoints. No teleportation.",
      ["Save current location","My waypoints","Convert current coordinates","Close"]);
    if (selection === 0) {
      const point = location(player);
      const response = await new ModalFormData().title("Save waypoint")
        .textField("Name","Home").show(player);
      if (response.canceled) return;
      const error = saveWaypoint(world,id,response.formValues?.[0],point);
      player.sendMessage("[Vanilla+] " + (error || "Waypoint saved."));
    } else if (selection === 1) {
      const points = loadWaypoints(world,id);
      if (!points.length) {
        player.sendMessage("[Vanilla+] No saved waypoints.");
        return;
      }
      const index = await choose(player,"My waypoints","Select a location.",points.map(p=>p.name).concat("Close"));
      if (!Number.isInteger(index) || index < 0 || index >= points.length) return;
      const point = points[index];
      const action = await choose(player,point.name,describe(point,location(player)),["Close","Delete waypoint"]);
      if (action === 1 && await choose(player,"Delete waypoint","Delete "+point.name+"?",["Cancel","Delete"]) === 1) {
        if (deleteWaypoint(world,id,point.name)) player.sendMessage("[Vanilla+] Waypoint deleted.");
      }
    } else if (selection === 2) {
      const point = location(player);
      if (point) await choose(player,"Coordinate conversion",describe(point)+"\nY is not converted.",["Close"]);
    }
  }
  system.runInterval(()=>{
    const present = new Set();
    for (const player of world.getAllPlayers()) {
      const id = player.id;
      present.add(id);
      try {
        const held = player.isSneaking ? player.getComponent("minecraft:inventory")?.container?.getItem(player.selectedSlotIndex) : undefined;
        const active = player.isSneaking && held?.typeId === "minecraft:compass";
        const next = gesture(states.get(id),active,system.currentTick);
        states.set(id,next);
        if (next.open && !busy.has(id)) {
          busy.add(id);
          menu(player).catch(()=>report("waypoint menu failed")).finally(()=>busy.delete(id));
        }
      } catch (_) {
        states.delete(id);
        report("waypoint input failed");
      }
    }
    for (const id of states.keys()) if (!present.has(id)) states.delete(id);
  },4);
}
