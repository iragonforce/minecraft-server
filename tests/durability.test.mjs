import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { readDurability, trackRepairs, bodyFor, stepGesture, installDurability } from "../packs/vanilla-plus-durability/scripts/durability.js";

const item=(damage,max=100,type="minecraft:diamond_pickaxe")=>({typeId:type,
  getComponent(id){assert.equal(id,"minecraft:durability");return Object.freeze({damage,maxDurability:max});}
});
const value=(remaining,max=100,type)=>readDurability(item(max-remaining,max,type));
const body=(equipment)=>bodyFor(trackRepairs(undefined,equipment,0,0));

test("reports exact remaining uses and rejects invalid readings",()=>{
  assert.deepEqual(readDurability(item(313,1561)),{type:"minecraft:diamond_pickaxe",max:1561,remaining:1248,ratio:100*1248/1561,percent:79});
  for(const bad of [undefined,item(-1),item(101),item(NaN),item(0,0),{getComponent:()=>null}]) assert.equal(readDurability(bad),null);
});
test("last use wins over worse percentages; includes healthy equipment",()=>{
  const lines=body({Mainhand:value(80),Offhand:value(1,20,"minecraft:shield"),Head:value(2,1000),Feet:value(8)}).split("\n");
  assert.match(lines[0],/LAST USE.*Offhand: shield 1\/20 \(5%\)/);
  assert.match(lines[1],/CRITICAL.*Helmet:.*2\/1000/);
  assert.match(lines[2],/LOW.*Boots:/);
  assert.match(lines[3],/Held:.*80\/100 \(80%\)/);
  assert.equal(body({}),"No equipped items with durability.");
});
test("shows latest exact wear and observed Mending repair without flooring away a change",()=>{
  const start=trackRepairs(undefined,{Mainhand:value(801,1000),Head:value(2)},0,0);
  const repaired=trackRepairs(start,{Mainhand:value(802,1000),Head:value(5)},0,4);
  assert.match(bodyFor(repaired),/Held:.*802\/1000 \(80%\).*\+1 repaired/);
  assert.match(bodyFor(repaired),/Helmet:.*5\/100.*\+3 repaired/);
  const worn=trackRepairs(repaired,{Mainhand:value(799,1000),Head:value(5)},0,8);
  assert.match(bodyFor(worn),/Held:.*799\/1000/);
  const expired=trackRepairs(worn,worn.equipment,0,604);
  assert.doesNotMatch(bodyFor(expired),/repaired/);
  const switched=trackRepairs(repaired,{Mainhand:value(850,1000)},1,8);
  assert.doesNotMatch(bodyFor(switched),/repaired/);
});
test("opens once on double-crouch and never on an ordinary held crouch",()=>{
  function results(steps) {
    let state;
    return steps.map(([t,crouch,key="pick"])=>{
      const r=stepGesture(state,key,crouch,t);
      state=r.state;
      return r.open;
    });
  }
  assert.deepEqual(results([[0,false],[4,true],[20,true],[40,true],[60,false]]),Array(5).fill(false));
  assert.deepEqual(results([[0,false],[4,true],[8,false],[12,true],[20,true],[24,true]]),[false,false,false,false,true,false]);
  assert.ok(!results([[0,false],[4,true],[8,false],[12,true,"axe"],[20,true,"axe"]]).includes(true));
  assert.ok(!results([[0,false],[4,true],[8,false],[28,true],[36,true]]).includes(true));
});
test("private form refreshes for only the requesting player, with no chat or overlay calls",async()=>{
  const slots=Object.fromEntries(["Mainhand","Offhand","Head","Chest","Legs","Feet"].map(s=>[s,s]));
  const calls=[], errors=[];
  let complete;
  class Form {
    title(t){assert.equal(t,"Durability");return this;}
    body(b){this.text=b;return this;}
    button(){return this;}
    show(player){calls.push([player.id,this.text]);return new Promise(r=>{complete=r;});}
  }
  const player=id=>({id,damage:30,isSneaking:false,selectedSlotIndex:0,
    getComponent(){return {getEquipment:slot=>slot==="Mainhand"?item(this.damage):undefined};},
    sendMessage(){throw Error("unexpected chat");},get onScreenDisplay(){throw Error("unexpected overlay");}
  });
  const a=player("a"),b=player("b");
  const sys={currentTick:0,runInterval(fn,n){assert.equal(n,4);this.step=fn;}};
  installDurability({getAllPlayers:()=>[a,b]},sys,slots,Form,m=>errors.push(m));
  for(const [t,sneak] of [[0,false],[4,true],[8,false],[12,true],[20,true],[24,true]]) {
    a.isSneaking=sneak;sys.currentTick=t;sys.step();
  }
  assert.equal(calls.length,1);assert.equal(calls[0][0],"a");assert.match(calls[0][1],/70\/100/);
  a.damage=31;complete({canceled:false,selection:0});await Promise.resolve();
  assert.equal(calls.length,2);assert.match(calls[1][1],/69\/100/);
  complete({canceled:true});await Promise.resolve();
  assert.deepEqual(errors,[]);
});
test("inspector manifest depends only on stable script modules",()=>{
  const m=JSON.parse(readFileSync(new URL("../packs/vanilla-plus-durability/manifest.json",import.meta.url),"utf8"));
  assert.deepEqual(m.header.version,[0,2,1]);
  assert.deepEqual(Object.fromEntries(m.dependencies.map(dep=>[dep.module_name,dep.version])),{"@minecraft/server":"2.0.0","@minecraft/server-ui":"2.0.0"});
});
