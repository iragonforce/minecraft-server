import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { readDurability, severity, rankWarnings, planHud, installDurability, HUD_TITLE, HUD_SUBTITLE } from "../packs/vanilla-plus-durability/scripts/durability.js";

const item=(damage,max=100,type="minecraft:diamond_pickaxe")=>({
  typeId:type,getComponent(id){assert.equal(id,"minecraft:durability");return Object.freeze({damage,maxDurability:max});}
});
const value=(remaining,max=100,type)=>readDurability(item(max-remaining,max,type));
const readJson=path=>JSON.parse(readFileSync(new URL(path,import.meta.url),"utf8"));

test("real component fields produce remaining uses, not damage used",()=>{
  assert.deepEqual(readDurability(item(313,1561)),{
    type:"minecraft:diamond_pickaxe",max:1561,remaining:1248,ratio:100*1248/1561,percent:79
  });
  assert.equal(readDurability(item(0)).remaining,100);
  assert.equal(readDurability(item(100)).remaining,0);
});
test("ignore nondurable items and invalid component values",()=>{
  for(const x of [undefined,{getComponent:()=>undefined},item(-1),item(101),item(0,0),item(NaN),item(0,Infinity)])
    assert.equal(readDurability(x),null);
});
test("warning thresholds use the exact ratio",()=>{
  assert.equal(severity(value(11)),0);
  assert.equal(severity(value(10)),1);
  assert.equal(severity(value(4)),1);
  assert.equal(severity(value(3)),2);
  assert.equal(severity(value(101,1000)),0);
});
test("one remaining use outranks worse percentage; others sort by ratio, not slot order",()=>{
  const equipped={Mainhand:value(2),Offhand:value(1,20,"minecraft:shield"),
    Head:value(10),Chest:value(11),Legs:value(3,1000),Feet:value(8)};
  assert.deepEqual(rankWarnings(equipped),["Offhand","Legs","Mainhand","Feet","Head"]);
  const hud=planHud(undefined,equipped,0,0);
  assert.deepEqual(hud.side.split("\n").map(line=>line.slice(2).split(" ·")[0]),["Offhand","Legs","Held","Feet","Head"]);
});
test("a normal tool shows its exact count; wearing it temporarily replaces and then restores warnings",()=>{
  const Head=value(3,100,"minecraft:diamond_helmet");
  let hud=planHud(undefined,{Mainhand:value(802,1000),Head},0,0);
  const warning=hud.side;
  assert.match(warning,/Head.*Helmet 3\/100/);
  assert.equal(hud.held,"802/1000 (80%)");
  const worn={Mainhand:value(801,1000),Head};
  hud=planHud(hud,worn,0,10);
  assert.equal(hud.held,"801/1000 (80%)");
  assert.match(hud.side,/Held · 801\/1000/);
  hud=planHud(hud,worn,0,49);
  assert.match(hud.side,/801\/1000/);
  hud=planHud(hud,worn,0,50);
  assert.equal(hud.side,warning);
  assert.equal(planHud(hud,worn,0,300).side,warning);
});
test("an item at one use keeps priority during normal tool wear",()=>{
  const Offhand=value(1,336,"minecraft:shield");
  let hud=planHud(undefined,{Mainhand:value(80),Offhand},0,0);
  hud=planHud(hud,{Mainhand:value(79),Offhand},0,10);
  assert.match(hud.side,/^§cOffhand.*1\/336/);
  assert.equal(hud.held,"79/100 (79%)");
});
test("observed Mending-style repairs show held and worn updates and remove rearmed warnings",()=>{
  const Chest=value(9,100,"minecraft:diamond_chestplate");
  let hud=planHud(undefined,{Mainhand:value(60),Head:value(2),Chest},0,0);
  const repaired={Mainhand:value(62),Head:value(14),Chest};
  hud=planHud(hud,repaired,0,10);
  assert.equal(hud.held,"62/100 (62%)");
  assert.match(hud.side,/Repaired Held · 62\/100/);
  assert.match(hud.side,/Repaired Head · 14\/100/);
  hud=planHud(hud,repaired,0,50);
  assert.match(hud.side,/Chest.*9\/100/);
  assert.doesNotMatch(hud.side,/Head/);
});
test("armor wear updates warnings but does not create a mining preview",()=>{
  let hud=planHud(undefined,{Head:value(5)},0,0);
  hud=planHud(hud,{Head:value(3)},0,10);
  assert.equal(hud.preview,null);
  assert.match(hud.side,/^§cHead.*3\/100/);
});
test("a broken tool and a slot change clear stale held previews",()=>{
  let hud=planHud(undefined,{Mainhand:value(80)},0,0);
  hud=planHud(hud,{Mainhand:value(79)},0,10);
  assert.match(hud.side,/79\/100/);
  const replacement=planHud(hud,{Mainhand:value(50)},1,11);
  assert.equal(replacement.held,"50/100 (50%)");
  assert.equal(replacement.side,"");
  const broken=planHud(hud,{},0,20);
  assert.equal(broken.held,"");
  assert.equal(broken.side,"");
});
test("the behavior and small client HUD are paired and agree on wire tags",()=>{
  const behavior=readJson("../packs/vanilla-plus-durability/manifest.json");
  const resource=readJson("../packs/vanilla-plus-durability-hud/manifest.json");
  const ui=readJson("../packs/vanilla-plus-durability-hud/ui/hud_screen.json");
  assert.deepEqual(resource.header.version,behavior.header.version);
  assert.ok(behavior.dependencies.some(dep=>dep.uuid===resource.header.uuid &&
    dep.version.join()===resource.header.version.join()));
  assert.equal(ui["item_name_text_root/item_text_aligner"].modifications[0].operation,"insert_front");
  assert.equal(ui.scdur_side.anchor_to,"bottom_right");
  assert.ok(JSON.stringify(ui.scdur_tool_info).includes(HUD_TITLE));
  assert.ok(JSON.stringify(ui.scdur_side).includes(HUD_SUBTITLE));
  for (const frame of ["title_frame","subtitle_frame"]) {
    assert.equal(ui[`hud_title_text/${frame}`].bindings.at(-1).source_property_name,
      `(#hud_title_text_string = (#hud_title_text_string - '${HUD_TITLE}'))`);
  }
});
test("player-private HUD refresh keeps warnings visible; no chat or inventory writes",()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(slot=>[slot,slot]));
  const calls=[], sent={a:[],b:[]}, errors=[];
  function player(id,damage){
    return {id,damage,selectedSlotIndex:0,getComponent(name){
      assert.equal(name,"minecraft:equippable");
      return {getEquipment:slot=>{calls.push(slot);return slot==="Mainhand"?item(this.damage):undefined;}};
    },sendMessage(){throw Error("chat not allowed");},onScreenDisplay:{
      setTitle(...args){sent[id].push(args);},setActionBar(){throw Error("action bar not allowed");}
    }};
  }
  const a=player("a",99), b=player("b",20);
  const sys={currentTick:10,runInterval(fn,ticks){assert.equal(ticks,1);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots,m=>errors.push(m));
  sys.step();
  assert.deepEqual(calls.slice(0,6),Object.keys(slots));
  assert.equal(sent.a[0][0],HUD_TITLE+"1/100 (1%)");
  assert.match(sent.a[0][1].subtitle,/1\/100/);
  assert.equal(sent.b[0][1].subtitle,HUD_SUBTITLE);
  sys.currentTick=20;sys.step();
  assert.equal(sent.a.length,1);
  sys.currentTick=50;sys.step();
  assert.deepEqual(sent.a[0],sent.a[1]);
  assert.ok(sent.a[1][1].stayDuration>40);
  b.selectedSlotIndex=1;
  sys.currentTick=51;sys.step();
  assert.deepEqual(sent.b.at(-1),[""]);
  assert.deepEqual(errors,[]);
});
