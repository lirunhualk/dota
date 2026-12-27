import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import type {HeroClass,GameEvent} from "../app/game/types";

function fixture(heroClass:HeroClass,distance:number,mana:number,healthRatio=1,cluster=false){
  const state=createGameState("guardian","ai-cast-fallback-"+heroClass);
  const hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass===heroClass)!;
  const enemies=state.heroes.filter(h=>h.team!==hero.team).slice(0,cluster?2:1);
  for(const h of state.heroes){
    h.alive=h===hero||enemies.includes(h);h.respawnRemaining=999;h.aiDecisionRemaining=999;
    h.order={type:"idle"};h.attackCooldown=999;
  }
  for(const t of state.towers)t.alive=false;
  state.creeps=[];hero.position={x:1500,y:1100};hero.aiDecisionRemaining=0;hero.aiState="fight";
  hero.health=hero.stats.maxHealth*healthRatio;hero.mana=mana;hero.cooldowns={Q:0,W:0,E:0,R:0};
  for(const [i,enemy] of enemies.entries()){
    enemy.position={x:1500+distance+i*30,y:1100+i*20};
    enemy.stats.maxHealth=200;enemy.health=100;enemy.stats.attackDamage=1;enemy.stats.armor=0;
    enemy.level=1;
  }
  drainEvents(state);return {state,hero,enemies};
}
function casts(state:ReturnType<typeof createGameState>,heroId:string){
  stepGame(state,FIXED_STEP_SECONDS);
  return drainEvents(state).filter((e):e is Extract<GameEvent,{type:"cast"}>=>e.type==="cast"&&e.heroId===heroId);
}

test("Guardian skips an out-of-range Q and uses legal self-heal while closing distance",()=>{
  const {state,hero}=fixture("guardian",500,100,.6),before=hero.health;
  const actual=casts(state,hero.id);
  assert.equal(hero.aiState,"fight");assert.deepEqual(actual.map(e=>e.slot),["E"]);
  assert.ok(hero.health>before+100);assert.equal(hero.cooldowns.Q,0);assert.ok(hero.cooldowns.E>0);
  assert.ok(hero.mana<35&&hero.mana>=0);
});

test("Ranger lacking mana for ultimate can still fire the affordable Q",()=>{
  const {state,hero}=fixture("ranger",200,60);
  const actual=casts(state,hero.id);
  assert.equal(hero.aiState,"fight");assert.deepEqual(actual.map(e=>e.slot),["Q"]);
  assert.equal(hero.cooldowns.R,0);assert.ok(hero.cooldowns.Q>0);assert.ok(hero.mana<10&&hero.mana>=0);
});

test("Arcanist blocked at the first two priorities casts affordable single-target Q",()=>{
  const {state,hero,enemies}=fixture("arcanist",200,70,1,true);
  const actual=casts(state,hero.id);
  assert.equal(hero.aiState,"fight");assert.deepEqual(actual.map(e=>e.slot),["Q"]);
  assert.equal(actual[0].targetId,enemies[0].id);
  assert.equal(hero.cooldowns.R,0);assert.equal(hero.cooldowns.W,0);assert.ok(hero.cooldowns.Q>0);assert.ok(hero.mana<10&&hero.mana>=0);
});

test("first successful priority still stops the decision; no second ability or unpaid cast",()=>{
  const {state,hero}=fixture("guardian",180,200,.4);
  const actual=casts(state,hero.id);
  assert.deepEqual(actual.map(e=>e.slot),["W"]);
  assert.ok(hero.cooldowns.W>0);assert.equal(hero.cooldowns.Q,0);assert.equal(hero.cooldowns.E,0);
  assert.ok(hero.mana>=124&&hero.mana<130);
});

test("no affordable skill and low-health retreat retain original behavior",()=>{
  const {state,hero}=fixture("ranger",200,3);
  assert.equal(casts(state,hero.id).length,0);assert.equal(hero.aiState,"fight");
  assert.deepEqual(hero.cooldowns,{Q:0,W:0,E:0,R:0});assert.ok(hero.mana>=3&&hero.mana<4);
  const retreat=fixture("guardian",180,200,.25);
  assert.equal(casts(retreat.state,retreat.hero.id).length,0);assert.equal(retreat.hero.aiState,"retreat");assert.equal(retreat.hero.order.type,"move");
});
