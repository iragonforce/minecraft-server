import { test } from "node:test";
import assert from "node:assert/strict";
import { install } from "../packs/zeroteam-overlay/scripts/hud.js";

const prefix = "ztp.durability_hud:";
const slots = Object.fromEntries(["Mainhand", "Head", "Chest", "Legs", "Feet", "Offhand"].map(s => [s,s]));
class Player {
  constructor(id) { this.id = id; }
  isValid = true; selectedSlotIndex = 0; messages = []; titles = []; gear = { Mainhand: ["pickaxe", 4] };
  flags = new Map();
  getDynamicProperty(k) { return this.flags.get(k); }
  setDynamicProperty(k,v) { this.flags.set(k,v); }
  sendMessage(s) { this.messages.push(s); }
  onScreenDisplay = { setTitle: s => this.titles.push(s) };
  getComponent() { return { getEquipment: s => {
    const item = this.gear[s];
    return item && { typeId: "minecraft:" + item[0], getComponent: () => ({damage:item[1],maxDurability:100}) };
  } }; }
}
function setup(...players) {
  const commands = {}, queue = [], events = {};
  const event = key => ({subscribe: fn => { events[key]=fn; }});
  const system = { beforeEvents:{startup:event("start")}, currentTick:0,
    run: fn => queue.push(fn), runInterval: fn => {events.update=fn;} };
  const world = { getAllPlayers: () => players, afterEvents: {
    playerLeave:event("leave"), playerSpawn:event("spawn"), playerDimensionChange:event("move") } };
  install({ system, world, EquipmentSlot:slots, CommandPermissionLevel:{Any:0}, CustomCommandStatus:{Failure:1,Success:0}, Player });
  events.start({customCommandRegistry:{ registerCommand(def,fn) {
    assert.equal(def.cheatsRequired,false); assert.equal(def.permissionLevel,0); commands[def.name]=fn;
  } }});
  return {commands,events,flush:()=>queue.splice(0).forEach(f=>f()),tick(t){system.currentTick=t;events.update();}};
}
test("idle clears once; wear, mending and slot changes reset the deadline",()=>{
  const p=new Player("a"), a=setup(p); a.tick(0); a.tick(95); assert.equal(p.titles.length,1);
  p.gear.Mainhand[1]++; a.tick(100); a.tick(195); assert.match(p.titles.at(-1),/95§7\/100/);
  a.tick(200); a.tick(300); assert.equal(p.titles.at(-1),prefix); assert.equal(p.titles.length,3);
  p.gear.Mainhand[1]=0; a.tick(305); assert.match(p.titles.at(-1),/100§7\/100/);
  a.tick(405); p.selectedSlotIndex++; a.tick(410); assert.notEqual(p.titles.at(-1),prefix);
  p.gear={}; a.tick(415); assert.equal(p.titles.at(-1),prefix);
});
test("personal hide survives reload and spawn; show reopens without a gear change",()=>{
  const p=new Player("a"), other=new Player("b"); let a=setup(p,other); a.tick(0);
  assert.equal(a.commands["dh:hide"]({}).status,1);
  a.commands["dh:hide"]({sourceEntity:p}); assert.equal(p.flags.size,0); a.flush();
  assert.equal(p.titles.at(-1),prefix); assert.notEqual(other.titles.at(-1),prefix);
  a.events.leave({playerId:p.id}); a=setup(p); a.events.spawn({player:p}); a.tick(0);
  p.gear.Mainhand[1]++; a.tick(5); assert.equal(p.titles.at(-1),prefix);
  a.commands["dh:show"]({sourceEntity:p}); a.flush(); assert.notEqual(p.titles.at(-1),prefix);
  a.tick(105); assert.equal(p.titles.at(-1),prefix);
});
test("armor mappings and wings remain distinct with missing slots",()=>{
  const p=new Player("a"), a=setup(p);
  p.gear={ Head:["iron_helmet",1], Chest:["diamond_chestplate",2], Legs:["iron_leggings",3], Feet:["golden_boots",4] };
  a.tick(0); assert.deepEqual([...p.titles.at(-1).matchAll(/[\uf410-\uf416] §7\w+/g)].map(m=>m[0]),
    ["\uf411 §7Helm","\uf412 §7Chest","\uf413 §7Legs","\uf414 §7Boots"]);
  delete p.gear.Head; p.gear.Chest=["elytra",2]; a.tick(5);
  assert.match(p.titles.at(-1),/\uf416 §7Wings/); assert.match(p.titles.at(-1),/\uf414 §7Boots/);
});
