import { test } from "node:test";
import assert from "node:assert/strict";
import { recordLocation, counterpart, deathMessage, portalMessage, installNavigation } from "../packs/vanilla-plus-navigation/scripts/navigation.js";

const overworld = "minecraft:overworld", nether = "minecraft:nether", end = "minecraft:the_end";
test("negative fractional block coordinates are floored", () => {
  assert.deepEqual(recordLocation(overworld, {x:-0.1,y:64.8,z:-8.1}), {dimension:overworld,x:-1,y:64,z:-9});
  assert.equal(recordLocation(overworld, {x:NaN,y:64,z:0}), null);
});
test("coordinate conversion is horizontal and respects negatives", () => {
  assert.deepEqual(counterpart(overworld, {x:800,z:-801}), {dimension:nether,x:100,z:-101});
  assert.deepEqual(counterpart(nether, {x:100,z:-101}), {dimension:overworld,x:800,z:-808});
  assert.equal(counterpart(end, {x:0,z:0}), null);
  assert.equal(portalMessage(overworld, {x:0,z:0}, end), null);
  assert.match(portalMessage(overworld, {x:800,z:-800}, nether), /Nether: X 100, Z -100/);
});
function fixture(properties = new Map()) {
  const handlers = {};
  const reports = [];
  const world = {afterEvents: Object.fromEntries(["entityDie","playerSpawn","playerDimensionChange"].map(name => [name,{subscribe(fn){handlers[name]=fn;}}])),
    getDynamicProperty(key){return properties.get(key);},
    setDynamicProperty(key,value){if(value===undefined)properties.delete(key);else properties.set(key,value);}
  };
  installNavigation(world, report => reports.push(report));
  const player = id => ({id,typeId:"minecraft:player",dimension:{id:overworld},location:{x:800.5,y:70.9,z:-801.2},messages:[],sendMessage(message){this.messages.push(message);}});
  return {handlers,player,properties,reports};
}
test("death notice is private, persistent across script reload and consumed once", () => {
  const first = fixture();
  const a = first.player("A"), b = first.player("B");
  first.handlers.entityDie({deadEntity:a});
  first.handlers.entityDie({deadEntity:{typeId:"minecraft:zombie"}});
  assert.equal(first.properties.size, 1);
  const second = fixture(first.properties);
  second.handlers.playerSpawn({player:b});
  assert.deepEqual(b.messages, []);
  const respawn = second.player("A");
  second.handlers.playerSpawn({player:respawn});
  second.handlers.playerSpawn({player:respawn});
  assert.equal(respawn.messages.length, 1);
  assert.match(respawn.messages[0], /Last death.*X 800, Z -802, Y 70/);
  assert.equal(second.properties.size, 0);
});
test("failed message leaves the pending record available", () => {
  const f = fixture(), a = f.player("A");
  f.handlers.entityDie({deadEntity:a});
  f.handlers.playerSpawn({player:{...a,sendMessage(){throw Error("disconnected");}}});
  assert.equal(f.properties.size,1);
  assert.equal(f.reports.length,1);
});
test("portal message is private and ignores End transitions", () => {
  const f=fixture(), a=f.player("A");
  f.handlers.playerDimensionChange({player:a,fromDimension:{id:overworld},fromLocation:{x:800,z:-800},toDimension:{id:nether}});
  f.handlers.playerDimensionChange({player:a,fromDimension:{id:overworld},fromLocation:{x:0,z:0},toDimension:{id:end}});
  assert.equal(a.messages.length,1);
  assert.match(a.messages[0], /approximate/);
  assert.equal(f.properties.size,0);
  assert.doesNotMatch(deathMessage({dimension:end,x:1,y:2,z:3}), /counterpart/);
});
