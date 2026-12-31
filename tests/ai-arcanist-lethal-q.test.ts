import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,castAbility,FIXED_STEP_SECONDS} from "../app/game/engine";
import type {GameEvent,Team} from "../app/game/types";

function fixture(team:Team){
  const s=createGameState("arcanist","r77-focused-"+team);
  const hero=s.heroes.find(h=>h.team===team&&!h.isPlayer&&h.heroClass==="arcanist")!;
  const [original,alternative,farther]=s.heroes.filter(h=>h.team!==team).slice(0,3);
  s.time=300;s.nextWaveAt=1000;s.creeps=[];
  for(const h of s.heroes){
    h.alive=[hero,original,alternative,farther].includes(h);h.respawnRemaining=999;h.aiDecisionRemaining=999;
    h.order={type:"idle"};h.attackCooldown=999;h.statuses=[];
  }
  for(const t of s.towers)t.alive=false;
  hero.position={x:1500,y:1100};hero.aiDecisionRemaining=0;hero.aiState="fight";hero.health=hero.stats.maxHealth;
  hero.mana=200;hero.stats.manaRegen=0;hero.cooldowns={Q:0,W:999,E:999,R:999};
  for(const [index,h] of [original,alternative,farther].entries()){
    h.position={x:1650+index*120,y:1100};h.stats.maxHealth=240;h.stats.attackDamage=1;h.stats.armor=0;h.stats.healthRegen=0;
    h.health=index===0?220:45;h.level=1;
  }
  drainEvents(s);return {s,hero,original,alternative,farther};
}
function oneTick(s:ReturnType<typeof createGameState>,id:string){
  stepGame(s,FIXED_STEP_SECONDS);
  return drainEvents(s).filter((e):e is Extract<GameEvent,{type:"cast"}>=>e.type==="cast"&&e.heroId===id);
}

test("symmetric normal midgame Arcanist Q finishes nearest legal low-health hero while retaining original attack order",()=>{
  for(const team of ["verdant","ember"] as const){
    const {s,hero,original,alternative,farther}=fixture(team),mana=hero.mana,maxMana=hero.stats.maxMana;
    const es=oneTick(s,hero.id);assert.equal(hero.aiState,"fight");
    assert.deepEqual(es.map(e=>[e.slot,e.targetId]),[["Q",alternative.id]]);
    assert.equal(alternative.alive,false);assert.equal(original.health,220);assert.equal(farther.alive,true);
    assert.equal(hero.cooldowns.Q,4.5);assert.ok(Math.abs(mana-hero.mana+(hero.stats.maxMana-maxMana)-65)<1e-7);
    assert.deepEqual(hero.order,{type:"attack",targetId:original.id});
  }
});
test("early fight, shielded alternatives, out-of-range alternatives and already lethal original retain original Q",()=>{
  for(const reason of ["early","shielded","range","lethal"]){
    const {s,hero,original,alternative,farther}=fixture("verdant");
    if(reason==="early")s.time=120;
    if(reason==="shielded")for(const h of [alternative,farther])h.statuses=[{type:"shield",remaining:5,magnitude:500,sourceId:h.id}];
    if(reason==="range"){alternative.position={x:2100,y:1100};farther.position={x:2150,y:1100};}
    if(reason==="lethal")original.health=40;
    const es=oneTick(s,hero.id);assert.equal(hero.aiState,"fight",reason);assert.deepEqual(es.map(e=>[e.slot,e.targetId]),[["Q",original.id]],reason);
    assert.equal(alternative.alive,true,reason);
  }
});
test("Arcanist W priority and lane defense retain native original target",()=>{
  const w=fixture("ember");w.hero.cooldowns.W=0;const first=oneTick(w.s,w.hero.id);
  assert.deepEqual(first.map(e=>e.slot),["W"]);
  const d=fixture("verdant"),tower=d.s.towers.find(t=>t.team===d.hero.team&&t.lane===d.hero.lane)!;
  tower.alive=true;tower.position={...d.original.position};tower.attackCooldown=999;
  const second=oneTick(d.s,d.hero.id);assert.equal(d.hero.aiState,"defend-lane");assert.deepEqual(second.map(e=>[e.slot,e.targetId]),[["Q",d.original.id]]);
});
test("human Arcanist Q respects explicit single target even when another enemy is lethal",()=>{
  const s=createGameState("arcanist",77),hero=s.heroes.find(h=>h.isPlayer)!;
  const [original,other]=s.heroes.filter(h=>h.team!==hero.team);
  s.time=300;hero.position={x:1500,y:1100};original.position={x:1650,y:1100};other.position={x:1700,y:1100};
  original.health=220;other.health=40;const before=other.health,mana=hero.mana;
  assert.equal(castAbility(s,"Q",original.id).ok,true);
  assert.equal(other.health,before);assert.equal(hero.mana,mana-65);assert.equal(hero.cooldowns.Q,4.5);
  assert.ok(original.health<220);
});
