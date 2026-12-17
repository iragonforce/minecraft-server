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
test("show the latest held reading once after the tooltip quiet window",()=>{
  let d=planDisplay(undefined,{Mainhand:value(80)},0,20);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(79)},0,99);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(78)},0,100);
  assert.equal(d.bar,"Diamond Pickaxe · 78/100 (78%)");
  d=planDisplay(d.state,{Mainhand:value(78)},0,120);
  assert.equal(d.bar,null);
});
test("exact held value refreshes on wear and repair without a slot switch",()=>{
  const withDamage=damage=>({Mainhand:readDurability(item(damage,1000))});
  let d=planDisplay(undefined,withDamage(198),0,0);
  d=planDisplay(d.state,withDamage(198),0,80);
  assert.match(d.bar,/802\/1000 \(80%\)/);
  d=planDisplay(d.state,withDamage(199),0,100);
  assert.match(d.bar,/801\/1000 \(80%\)/);
  d=planDisplay(d.state,withDamage(199),0,120);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,withDamage(900),0,140);
  assert.match(d.bar,/Low durability.*100\/1000/);
  d=planDisplay(d.state,withDamage(100),0,160);
  assert.match(d.bar,/900\/1000 \(90%\)/);
});
test("rapid slot switches clear recent text once and restart the quiet window",()=>{
  const pick={Mainhand:value(80)}, axe={Mainhand:value(55,"minecraft:diamond_axe")};
  let d=planDisplay(undefined,pick,0,0);
  d=planDisplay(d.state,pick,0,80);
  assert.match(d.bar,/Pickaxe/);
  d=planDisplay(d.state,null,1,81);
  assert.equal(d.bar,"");
  d=planDisplay(d.state,null,0,82);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,null,1,83);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,axe,1,162);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,axe,1,163);
  assert.match(d.bar,/Axe.*55\/100/);
});
test("same-slot replacement waits and does not keep the previous item preview",()=>{
  const pick={Mainhand:value(80)}, axe={Mainhand:value(55,"minecraft:diamond_axe")};
  let d=planDisplay(undefined,pick,0,0);
  d=planDisplay(d.state,pick,0,80);
  d=planDisplay(d.state,axe,0,100);
  assert.equal(d.bar,"");
  d=planDisplay(d.state,axe,0,179);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,axe,0,180);
  assert.match(d.bar,/Axe.*55\/100/);
});
test("healthy armor never produces a continuous action bar",()=>{
  const equipment={Head:value(80,"minecraft:diamond_helmet"),Feet:value(20,"minecraft:diamond_boots")};
  let d=planDisplay(undefined,equipment,0,20);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,equipment,0,100);
  assert.equal(d.bar,null);
});
test("critical tool stays visible until repaired, put away or broken",()=>{
  let d=planDisplay(undefined,{Mainhand:value(80)},0,0);
  d=planDisplay(d.state,{Mainhand:value(3)},0,60);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,{Mainhand:value(3)},0,80);
  assert.match(d.bar,/CRITICAL.*3\/100/);
  d=planDisplay(d.state,{Mainhand:value(2)},0,100);
  assert.match(d.bar,/CRITICAL.*2\/100/);
  d=planDisplay(d.state,{Mainhand:value(30)},0,120);
  assert.match(d.bar,/30\/100/);
  assert.doesNotMatch(d.bar,/CRITICAL/);
  d=planDisplay(d.state,{},0,140);
  assert.equal(d.bar,"");
  d=planDisplay(d.state,{},0,220);
  assert.equal(d.bar,null);
});
test("normal selection previews briefly before critical armor resumes",()=>{
  const armor={Head:value(2,"minecraft:diamond_helmet")};
  let d=planDisplay(undefined,armor,0,0);
  d=planDisplay(d.state,armor,0,80);
  assert.match(d.bar,/CRITICAL.*Helmet/);
  const both={...armor,Mainhand:value(80)};
  d=planDisplay(d.state,both,1,100);
  assert.equal(d.bar,"");
  d=planDisplay(d.state,both,1,179);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,both,1,180);
  assert.match(d.bar,/Pickaxe/);
  d=planDisplay(d.state,both,1,200);
  assert.equal(d.bar,null);
  d=planDisplay(d.state,both,1,220);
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
    return {id,selectedSlotIndex:0,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment(slot){calls.push(slot);return slot==="Mainhand"?item(damage):undefined;}};
    },sendMessage(m){messages[id].push(m);},onScreenDisplay:{setActionBar(m){bars[id].push(m);}}};
  }
  const a=player("a",98), b=player("b",20);
  const sys={currentTick:20,runInterval(fn,ticks){assert.equal(ticks,1);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots);
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,0);
  assert.deepEqual(bars,{a:[],b:[]});
  sys.currentTick=100;sys.step();
  assert.match(bars.a[0],/2\/100/);assert.match(bars.b[0],/80\/100/);
  assert.equal(calls.length,24);
  b.selectedSlotIndex=1;
  sys.currentTick=101;sys.step();
  assert.equal(calls.length,24);
  assert.equal(bars.a.length,1);assert.equal(bars.b[1],"");
  sys.currentTick=120;sys.step();assert.equal(messages.a.length,1);
  assert.equal(bars.a.length,2);assert.equal(bars.b.length,2);
});
