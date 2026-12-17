import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeName, loadWaypoints, saveWaypoint, deleteWaypoint, describe, gesture, installWaypoints } from "../packs/vanilla-plus-navigation/scripts/waypoints.js";

const point = {dimension:"minecraft:overworld",x:800,y:64,z:-801};
function fixture() {
  const properties = new Map();
  return { getDynamicProperty:k=>properties.get(k),setDynamicProperty(k,v){if(v===undefined)properties.delete(k);else properties.set(k,v);},properties };
}
test("private persisted waypoints and case-insensitive duplicate protection",()=>{
  const w=fixture();
  assert.equal(saveWaypoint(w,"a"," Home ",point),null);
  assert.match(saveWaypoint(w,"a","HOME",point),/already exists/);
  assert.deepEqual(loadWaypoints(w,"b"),[]);
  assert.deepEqual(loadWaypoints(w,"a"),[{name:"Home",...point}]);
  assert.equal(deleteWaypoint(w,"b","Home"),false);
  assert.equal(deleteWaypoint(w,"a","Home"),true);
  assert.deepEqual(loadWaypoints(w,"a"),[]);
});
test("invalid names and nonfinite coordinates rejected",()=>{
  const w=fixture();
  for(const name of ["", "§cHome","x".repeat(33),"a\nb"]) assert.equal(normalizeName(name),null);
  assert.match(saveWaypoint(w,"a","Home",{...point,x:Infinity}),/Invalid location/);
  assert.deepEqual(loadWaypoints(w,"a"),[]);
});
test("32 waypoint cap preserves all existing entries",()=>{
  const w=fixture();
  for(let i=0;i<32;i++)assert.equal(saveWaypoint(w,"a","Point "+i,point),null);
  assert.match(saveWaypoint(w,"a","Extra",point),/Maximum/);
  assert.equal(loadWaypoints(w,"a").length,32);
});
test("corrupt persistence fails closed",()=>{
  const w=fixture();w.properties.set("vanilla_plus:waypoints_a","broken");
  assert.throws(()=>saveWaypoint(w,"a","Home",point));
  assert.equal(w.properties.get("vanilla_plus:waypoints_a"),"broken");
});
test("distance only within same dimension; correct negative conversion",()=>{
  assert.match(describe(point,{...point,x:803,z:-797}),/Horizontal distance: 5 blocks/);
  assert.match(describe(point),/Nether: X 100, Z -101/);
  assert.doesNotMatch(describe(point,{...point,dimension:"minecraft:nether"}),/distance/);
  assert.doesNotMatch(describe({...point,dimension:"minecraft:the_end"}),/Approximate/);
});
test("hold gesture opens once per crouch, rearmed by release",()=>{
  let s=gesture(undefined,true,4);
  s=gesture(s,true,20);assert.equal(s.open,false);
  s=gesture(s,true,24);assert.equal(s.open,true);
  s=gesture(s,true,100);assert.equal(s.open,false);
  s=gesture(s,false,104);s=gesture(s,true,108);
  assert.equal(gesture(s,true,128).open,true);
});
test("native menu save, cancellation and no repeated opening while held",async()=>{
  const w=fixture(), responses=[{selection:0},{formValues:["Home"]},{canceled:true}];
  const shown=[];const reports=[];
  const player={id:"a",dimension:{id:point.dimension},location:point,isSneaking:true,selectedSlotIndex:0,
    getComponent:()=>({container:{getItem:()=>({typeId:"minecraft:compass"})}}),sendMessage:()=>{}};
  w.getAllPlayers=()=>[player];
  const system={currentTick:0,runInterval(fn){this.step=fn;}};
  class Form {
    title(v){this.label=v;return this;} body(){return this;} button(){return this;} textField(){return this;}
    async show(){shown.push(this.label);return responses.shift();}
  }
  installWaypoints(w,system,Form,Form,msg=>reports.push(msg));
  system.step();system.currentTick=20;system.step();
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(loadWaypoints(w,"a"),[{name:"Home",...point}]);
  system.currentTick=60;system.step();
  assert.equal(shown.length,2);
  player.isSneaking=false;system.step();player.isSneaking=true;system.step();
  system.currentTick=80;system.step();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(shown.length,3);
  assert.equal(reports.length,0);
});
