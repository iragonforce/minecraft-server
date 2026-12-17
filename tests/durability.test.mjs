import { test } from "node:test";
import assert from "node:assert/strict";
import { readDurability, severity, planDisplay, planWarnings, readEquipment, installDurability } from "../packs/vanilla-plus-durability/scripts/durability.js";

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
test("normal tool preview fires once, not during wear or crouching",()=>{
  let d=planDisplay(undefined,{Mainhand:value(80)},0,20);
  assert.equal(d.bar,"Diamond Pickaxe · 80/100 (80%)");
  d=planDisplay(d.state,{Mainhand:value(79)},0,40);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(10)},0,60);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(10)},1,80);
  assert.match(d.bar,/Low durability.*10\/100/);
  d=planDisplay(d.state,{},1,100);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(9)},1,120);
  assert.match(d.bar,/Low durability.*9\/100/);
});
test("healthy armor never produces a continuous action bar",()=>{
  const equipment={Head:value(80,"minecraft:diamond_helmet"),Feet:value(20,"minecraft:diamond_boots")};
  let d=planDisplay(undefined,equipment,0,20);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,equipment,0,100);
  assert.equal(d.bar,null);
});
test("critical tool stays visible until repaired, put away or broken",()=>{
  let d=planDisplay(undefined,{Mainhand:value(80)},0,20);
  d=planDisplay(d.state,{Mainhand:value(3)},0,40);
  assert.match(d.bar,/CRITICAL.*3\/100/);
  d=planDisplay(d.state,{Mainhand:value(2)},0,60);
  assert.match(d.bar,/CRITICAL.*2\/100/);
  d=planDisplay(d.state,{Mainhand:value(30)},0,80);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{},0,100);
  assert.equal(d.bar,null);
});
test("normal selection previews briefly before critical armor resumes",()=>{
  const armor={Head:value(2,"minecraft:diamond_helmet")};
  let d=planDisplay(undefined,armor,0,20);
  assert.match(d.bar,/CRITICAL.*Helmet/);
  const both={...armor,Mainhand:value(80)};
  d=planDisplay(d.state,both,1,40);
  assert.match(d.bar,/Pickaxe/);
  d=planDisplay(d.state,both,1,60);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,both,1,80);
  assert.match(d.bar,/CRITICAL.*Helmet/);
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
test("six equipment slots read without inventory writes; player state private",()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const calls=[],messages={a:[],b:[]},bars={a:[],b:[]};
  function player(id,damage){
    return {id,isSneaking:false,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment(slot){calls.push(slot);return slot==="Mainhand"?item(damage):undefined;}};
    },sendMessage(m){messages[id].push(m);},onScreenDisplay:{setActionBar(m){bars[id].push(m);}}};
  }
  const a=player("a",98), b=player("b",20);
  const sys={currentTick:20,runInterval(fn,ticks){assert.equal(ticks,20);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots);
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,0);
  assert.match(bars.a[0],/2\/100/);assert.match(bars.b[0],/80\/100/);
  sys.currentTick=40;sys.step();assert.equal(messages.a.length,1);
  assert.equal(bars.a.length,2);assert.equal(bars.b.length,1);
});
