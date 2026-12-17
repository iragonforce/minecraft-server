import { test } from "node:test";
import assert from "node:assert/strict";
import { readDurability, severity, planHeldNotice, planWarnings, readEquipment, installDurability } from "../packs/vanilla-plus-durability/scripts/durability.js";

const item = (damage,max=100,type="minecraft:diamond_pickaxe")=>({
  typeId:type,getComponent(id){assert.equal(id,"minecraft:durability");return Object.freeze({damage,maxDurability:max});}
});
const value=(remaining,type)=>readDurability(item(100-remaining,100,type));
test("real component fields produce remaining uses, not damage used",()=>{
  assert.deepEqual(readDurability(item(313,1561)),{
    type:"minecraft:diamond_pickaxe",max:1561,remaining:1248,ratio:100*1248/1561,percent:79
  });
  assert.equal(readDurability(item(0)).remaining,100);
  assert.equal(readDurability(item(100)).remaining,0);
});
test("ignore nondurable items and invalid values",()=>{
  for(const x of [undefined,{getComponent:()=>undefined},item(-1),item(101),item(0,0),item(NaN),item(0,Infinity)])
    assert.equal(readDurability(x),null);
});
test("warning bands use exact ratio, not rounded display",()=>{
  assert.equal(severity(value(11)),0);
  assert.equal(severity(value(10)),1);
  assert.equal(severity(value(4)),1);
  assert.equal(severity(value(3)),2);
  assert.equal(severity(readDurability(item(899,1000))),0);
});
function assertNotices(steps) {
  let state;
  for (const [tick,slot,held,expected,reported] of steps) {
    const next=planHeldNotice(state,held,slot,tick,reported);
    assert.equal(next.message,expected,`tick ${tick}`);
    state=next.state;
  }
}
test("selecting or holding an unchanged tool does not post a message",()=>{
  const pick=value(80), axe=value(55,"minecraft:diamond_axe");
  assertNotices([
    [20,0,pick,null],[40,1,axe,null],[60,0,pick,null],[140,0,pick,null]
  ]);
});
test("notice exact wear even at the same percentage; coalesce and retain the latest repair",()=>{
  const damage=n=>readDurability(item(n,1000));
  assertNotices([
    [0,0,damage(198),null],[20,0,damage(199),"Durability: 801/1000 (80%)"],
    [40,0,damage(200),null],[60,0,damage(201),null],[80,0,damage(191),null],
    [99,0,damage(191),null],[100,0,damage(191),"Durability: 809/1000 (80%)"],[180,0,damage(191),null]
  ]);
});
test("slot switches discard stale queued readings but keep the per-player rate limit",()=>{
  const axe=n=>value(n,"minecraft:diamond_axe");
  assertNotices([
    [0,0,value(80),null],[20,0,value(79),"Durability: 79/100 (79%)"],[40,0,value(78),null],
    [41,1,null,null],[42,0,null,null],[43,1,null,null],[60,1,axe(55),null],[80,1,axe(54),null],
    [100,1,axe(54),"Durability: 54/100 (54%)"],[180,0,value(78),null]
  ]);
});
test("same-slot replacement with a different item type resets the baseline",()=>{
  const axe=n=>value(n,"minecraft:diamond_axe");
  assertNotices([
    [0,0,value(80),null],[20,0,axe(55),null],[40,0,axe(54),"Durability: 54/100 (54%)"]
  ]);
});
test("no queued notice after a tool breaks or is put away",()=>{
  assertNotices([
    [0,0,value(7),null],[20,0,value(6),"Durability: 6/100 (6%)"],[40,0,value(5),null],
    [60,0,null,null],[100,0,null,null],[120,0,value(70),null]
  ]);
});
test("a mainhand critical warning reports the value only once",()=>{
  assertNotices([
    [0,0,value(5),null],[20,0,value(3),null,true],[40,0,value(2),null],[99,0,value(2),null],
    [100,0,value(2),"Durability: 2/100 (2%)"],[180,0,value(2),null]
  ]);
});
test("wear followed by repair back to the last reported value stays quiet",()=>{
  assertNotices([
    [0,0,value(80),null],[20,0,value(79),"Durability: 79/100 (79%)"],[40,0,value(78),null],
    [60,0,value(79),null],[100,0,value(79),null]
  ]);
});
test("only critical crossing emits unsolicited chat and repair rearms",()=>{
  let next=planWarnings(undefined,{Mainhand:value(10)},0);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(3)},20);
  assert.match(next.message,/CRITICAL.*3\/100/);
  next=planWarnings(next.state,{Mainhand:value(2)},40);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(50)},60);
  next=planWarnings(next.state,{Mainhand:value(2)},80);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(2)},220);
  assert.match(next.message,/CRITICAL/);
});
test("aggregate critical armor and shield, ignore low armor",()=>{
  const equipment={Head:value(2,"minecraft:diamond_helmet"),Offhand:value(3,"minecraft:shield"),Feet:value(10,"minecraft:diamond_boots")};
  let next=planWarnings(undefined,equipment,0);
  assert.match(next.message,/CRITICAL.*Offhand.*Shield.*Head.*Helmet/);
  assert.doesNotMatch(next.message,/Feet/);
  next=planWarnings(next.state,equipment,400);
  assert.equal(next.message,null);
});
test("six slots are read; updates are private and never touch any overlay",()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const calls=[],messages={a:[],b:[]},errors=[];
  function player(id,damage){
    return {id,damage,selectedSlotIndex:0,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment:slot=>{calls.push(slot);return slot==="Mainhand"?item(this.damage):undefined;}};
    },sendMessage(m){messages[id].push(m);},get onScreenDisplay(){throw Error("unexpected overlay access");}};
  }
  const a=player("a",98), b=player("b",20);
  const sys={currentTick:20,runInterval(fn,ticks){assert.equal(ticks,1);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots,m=>errors.push(m));
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,0);
  b.damage=21;
  sys.currentTick=40;sys.step();
  assert.deepEqual(messages.b,["Durability: 79/100 (79%)"]);
  assert.equal(calls.length,24);
  b.selectedSlotIndex=1;
  sys.currentTick=41;sys.step();
  b.selectedSlotIndex=0;
  sys.currentTick=42;sys.step();
  assert.equal(calls.length,24);
  b.damage=22;
  sys.currentTick=120;sys.step();
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,1);
  assert.deepEqual(errors,[]);
});
