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
function assertSubtitles(steps) {
  let state;
  for (const [tick,slot,equipment,expected] of steps) {
    const next=planDisplay(state,equipment,slot,tick);
    if (expected instanceof RegExp) assert.match(next.subtitle,expected,`tick ${tick}`);
    else assert.equal(next.subtitle,expected,`tick ${tick}`);
    state=next.state;
  }
}
const held=(remaining,type)=>({Mainhand:value(remaining,type)});
test("show the latest held reading once after the selected slot settles",()=>{
  assertSubtitles([
    [20,0,held(80),null],[27,0,held(79),null],[28,0,held(78),"78/100 (78%)"],[40,0,held(78),null]
  ]);
});
test("exact held value refreshes on wear and repair without a slot switch",()=>{
  const damage=n=>({Mainhand:readDurability(item(n,1000))});
  assertSubtitles([
    [0,0,damage(198),null],[20,0,damage(198),"802/1000 (80%)"],[40,0,damage(199),"801/1000 (80%)"],
    [60,0,damage(199),null],[80,0,damage(900),"Low · 100/1000 (10%)"],[100,0,damage(100),"900/1000 (90%)"]
  ]);
});
test("rapid slot switches clear the active subtitle once and coalesce previews",()=>{
  const pick=held(80), axe=held(55,"minecraft:diamond_axe");
  assertSubtitles([
    [0,0,pick,null],[80,0,pick,"80/100 (80%)"],[81,1,null,""],[82,0,null,null],[83,1,null,null],
    [90,1,axe,null],[91,1,axe,"55/100 (55%)"]
  ]);
});
test("same-slot replacement waits and does not keep the previous item preview",()=>{
  const pick=held(80), axe=held(55,"minecraft:diamond_axe");
  assertSubtitles([
    [0,0,pick,null],[80,0,pick,"80/100 (80%)"],[100,0,axe,""],[107,0,axe,null],[108,0,axe,"55/100 (55%)"]
  ]);
});
test("noncritical armor never produces a subtitle",()=>{
  const armor={Head:value(80,"minecraft:diamond_helmet"),Feet:value(20,"minecraft:diamond_boots")};
  assertSubtitles([[20,0,armor,null],[100,0,armor,null]]);
});
test("critical updates show held wear and never pin unchanged text onscreen",()=>{
  const Head=value(1,"minecraft:diamond_helmet");
  assertSubtitles([
    [0,0,held(80),null],[20,0,{...held(3),Head},/CRITICAL.*3\/100/],[40,0,{...held(2),Head},/CRITICAL.*2\/100/],
    [60,0,{...held(2),Head},null],[80,0,held(30),"30/100 (30%)"],[100,0,{},""],[120,0,{},null]
  ]);
});
test("normal selection precedes a single critical armor subtitle",()=>{
  const armor={Head:value(2,"minecraft:diamond_helmet")}, both={...armor,...held(80)};
  assertSubtitles([
    [0,0,armor,null],[80,0,armor,/CRITICAL.*Helmet/],[100,1,both,""],[108,1,both,"80/100 (80%)"],
    [135,1,both,null],[136,1,both,/CRITICAL.*Helmet/],[156,1,both,null]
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
test("six equipment slots read without inventory writes; player state private",()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const calls=[],messages={a:[],b:[]},titles={a:[],b:[]},errors=[];
  function player(id,damage){
    return {id,selectedSlotIndex:0,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment(slot){calls.push(slot);return slot==="Mainhand"?item(damage):undefined;}};
    },sendMessage(m){messages[id].push(m);},onScreenDisplay:{
      setTitle(...args){titles[id].push(args);},setActionBar(){throw Error("durability wrote to the action bar");}
    }};
  }
  const a=player("a",98), b=player("b",20);
  const sys={currentTick:20,runInterval(fn,ticks){assert.equal(ticks,1);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots,m=>errors.push(m));
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(messages.a.length,1);assert.equal(messages.b.length,0);
  assert.deepEqual(titles,{a:[],b:[]});
  sys.currentTick=40;sys.step();
  assert.deepEqual(titles.a[0],["\u00a0",{subtitle:"CRITICAL · 2/100 (2%)",fadeInDuration:0,stayDuration:20,fadeOutDuration:8}]);
  assert.equal(titles.b[0][1].subtitle,"80/100 (80%)");
  assert.equal(calls.length,24);
  b.selectedSlotIndex=1;
  sys.currentTick=41;sys.step();
  assert.equal(calls.length,24);
  assert.equal(titles.a.length,1);assert.deepEqual(titles.b[1],[""]);
  sys.currentTick=60;sys.step();assert.equal(messages.a.length,1);
  assert.equal(titles.a.length,1);assert.equal(titles.b[2][1].subtitle,"80/100 (80%)");
  assert.deepEqual(errors,[]);
});
