import { test } from "node:test";
import assert from "node:assert/strict";
import { readDurability, severity, actionBar, planWarnings, readEquipment, installDurability } from "../packs/vanilla-plus-durability/scripts/durability.js";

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
test("numeric held, weakest equipped and crouched equipment overview",()=>{
  const head=value(80,"minecraft:diamond_helmet"), feet=value(20,"minecraft:diamond_boots");
  assert.equal(actionBar({Mainhand:value(80),Head:head,Feet:feet},false),"80/100 (80%)");
  assert.equal(actionBar({Head:head,Feet:feet},false),"Diamond Boots · 20/100 (20%)");
  assert.equal(actionBar({Head:head,Feet:feet},true),"Head 80/100 · Feet 20/100");
  assert.equal(actionBar({},true),null);
});
test("low and critical crossing alerts, no repeated alert while remaining low",()=>{
  let next=planWarnings(undefined,{Mainhand:value(11)},0);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(10)},20);
  assert.match(next.message,/Low durability.*10\/100/);
  next=planWarnings(next.state,{Mainhand:value(9)},40);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(3)},60);
  assert.match(next.message,/CRITICAL.*3\/100/);
  next=planWarnings(next.state,{Mainhand:value(2)},400);
  assert.equal(next.message,null);
});
test("repair rearms warnings, cooldown defers until eligible",()=>{
  let next=planWarnings(undefined,{Mainhand:value(10)},0);
  next=planWarnings(next.state,{Mainhand:value(50)},20);
  next=planWarnings(next.state,{Mainhand:value(9)},40);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(8)},200);
  assert.match(next.message,/Low durability.*8\/100/);
});
test("aggregate armor and shield warnings; critical priority and pending low",()=>{
  const equipment={Head:value(2,"minecraft:diamond_helmet"),Offhand:value(3,"minecraft:shield"),Feet:value(10,"minecraft:diamond_boots")};
  let next=planWarnings(undefined,equipment,0);
  assert.match(next.message,/CRITICAL.*Offhand.*Shield.*Head.*Helmet/);
  assert.doesNotMatch(next.message,/Feet/);
  next=planWarnings(next.state,equipment,20);
  assert.match(next.message,/Low durability.*Feet.*Boots/);
  next=planWarnings(next.state,equipment,400);
  assert.equal(next.message,null);
});
test("swap cooldown prevents spam and alerts new low equipment later",()=>{
  let next=planWarnings(undefined,{Mainhand:value(10)},0);
  next=planWarnings(next.state,{Mainhand:value(10,"minecraft:iron_sword")},20);
  assert.equal(next.message,null);
  next=planWarnings(next.state,{Mainhand:value(9,"minecraft:iron_sword")},200);
  assert.match(next.message,/Iron Sword/);
});
test("six equipment slots read without inventory writes; player state private",()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const calls=[],messages={a:[],b:[]},bars={a:[],b:[]};
  function player(id,damage){
    return {id,selectedSlotIndex:0,isSneaking:false,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment(slot){calls.push(slot);return slot==="Mainhand"?item(damage):undefined;}};
    },sendMessage(m){messages[id].push(m);},onScreenDisplay:{setActionBar(m){bars[id].push(m);}}};
  }
  const a=player("a",90), b=player("b",20);
  const sys={currentTick:20,runInterval(fn,ticks){assert.equal(ticks,20);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b],afterEvents:{playerHotbarSelectedSlotChange:{subscribe(fn){sys.switchSlot=fn;}}}},sys,slots);
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,0);
  assert.deepEqual(bars,{a:[],b:[]});
  sys.currentTick=80;sys.step();
  assert.match(bars.a[0],/10\/100/);assert.match(bars.b[0],/80\/100/);
  assert.equal(messages.a.length,1);
});

function hudFixture(){
  const bars={},messages={},players=[];
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const sys={currentTick:0,runInterval(fn,ticks){assert.equal(ticks,20);this.step=fn;}};
  function add(id,damage=20){
    bars[id]=[];messages[id]=[];
    const p={id,selectedSlotIndex:0,damage,isSneaking:false,
      getComponent:()=>({getEquipment:slot=>slot==="Mainhand"?item(p.damage):undefined}),
      sendMessage:m=>messages[id].push(m),onScreenDisplay:{setActionBar:m=>bars[id].push(m)}};
    players.push(p);return p;
  }
  installDurability({getAllPlayers:()=>players,afterEvents:{playerHotbarSelectedSlotChange:{subscribe:fn=>sys.change=fn}}},sys,slots);
  return {add,bars,messages,players,run(t){sys.currentTick=t;sys.step();},
    change(p,slot,t){sys.currentTick=t;p.selectedSlotIndex=slot;sys.change({player:p,newSlotSelected:slot});}};
}
test("slot switch clears old text once and waits three seconds from last switch",()=>{
  const f=hudFixture(),a=f.add("a"),b=f.add("b");
  f.run(0);f.run(60);
  assert.deepEqual(f.bars.a,["80/100 (80%)"]);
  f.change(a,1,61);assert.deepEqual(f.bars.a,["80/100 (80%)",""]);
  f.change(a,2,80);f.change(a,0,100);
  f.run(120);f.run(159);
  assert.deepEqual(f.bars.a,["80/100 (80%)",""]);
  assert.ok(f.bars.b.every(s=>s==="80/100 (80%)"));
  f.run(160);assert.equal(f.bars.a.at(-1),"80/100 (80%)");
});
test("critical warning is not postponed by HUD suppression",()=>{
  const f=hudFixture(),a=f.add("a");
  f.run(0);f.run(60);
  a.damage=97;f.change(a,1,61);f.run(80);
  assert.match(f.messages.a[0],/CRITICAL.*3\/100/);
  assert.equal(f.bars.a.at(-1),"");
  f.run(140);assert.equal(f.bars.a.at(-1),"3/100 (3%)");
});
test("missed event and reconnect restart HUD suppression",()=>{
  const f=hudFixture(),a=f.add("a");
  f.run(0);f.run(60);
  a.selectedSlotIndex=1;f.run(80);
  assert.equal(f.bars.a.at(-1),"");
  f.run(120);assert.equal(f.bars.a.at(-1),"");
  f.run(140);assert.equal(f.bars.a.at(-1),"80/100 (80%)");
  f.players.length=0;f.run(160);f.players.push(a);
  const n=f.bars.a.length;f.run(180);assert.equal(f.bars.a.length,n);
  f.run(240);assert.equal(f.bars.a.length,n+1);
});
