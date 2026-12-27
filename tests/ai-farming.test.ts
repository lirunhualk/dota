import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";

function fixture(){
  const state=createGameState("guardian","ai-last-hit");
  const hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass==="ranger")!;
  const [near,far]=state.creeps.filter(c=>c.team!==hero.team&&c.lane===hero.lane);
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};if(h!==hero)h.alive=false;}
  for(const t of state.towers)t.alive=false;
  state.creeps=[near,far];hero.position={x:3000,y:1900};hero.aiDecisionRemaining=0;hero.attackCooldown=0;hero.stats.attackDamage=50;
  for(const c of state.creeps){c.attackCooldown=999;c.moveSpeed=0;c.armor=0;}
  near.position={x:3100,y:1900};near.health=120;far.position={x:3200,y:1900};far.health=30;
  drainEvents(state);return {state,hero,near,far};
}

test("AI farms a reachable lethal creep over a closer healthy creep using real hit and gold settlement",()=>{
  const {state,hero,near,far}=fixture(),gold=hero.gold,lastHits=hero.lastHitCount;
  stepGame(state,FIXED_STEP_SECONDS);
  const hit=drainEvents(state).find(e=>e.type==="damage"&&e.sourceId===hero.id);
  assert.ok(hit?.type==="damage");assert.equal(hit.targetId,far.id);
  assert.equal(near.health,120);assert.equal(far.alive,false);assert.equal(hero.lastHitCount,lastHits+1);assert.ok(hero.gold>=gold+far.goldReward);
});
test("AI does not chase an out-of-range lethal creep over a reachable farm target",()=>{
  const {state,hero,near,far}=fixture();
  far.position.x=hero.position.x+hero.stats.attackRange+hero.radius+far.radius+1;
  stepGame(state,FIXED_STEP_SECONDS);
  const hit=drainEvents(state).find(e=>e.type==="damage"&&e.sourceId===hero.id);
  assert.ok(hit?.type==="damage");assert.equal(hit.targetId,near.id);assert.equal(far.health,30);
});
test("AI accounts for armor rather than falsely treating raw attack damage as lethal",()=>{
  const {state,hero,near,far}=fixture();
  far.health=45;far.armor=20;
  stepGame(state,FIXED_STEP_SECONDS);
  const hit=drainEvents(state).find(e=>e.type==="damage"&&e.sourceId===hero.id);
  assert.ok(hit?.type==="damage");assert.equal(hit.targetId,near.id);assert.equal(far.health,45);
});
test("low health retreat still overrides a reachable last hit",()=>{
  const {state,hero,far}=fixture();
  hero.health=hero.stats.maxHealth*.25;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.aiState,"retreat");
  assert.equal(hero.order.type,"move");
  assert.equal(far.health,30);
  assert.equal(hero.lastHitCount,0);
});

test("AI recovering from low health does not abandon retreat after crossing the entry threshold",()=>{
  const {state,hero,far}=fixture();
  hero.health=hero.stats.maxHealth*.25;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.aiState,"retreat");
  hero.health=hero.stats.maxHealth*.31;hero.aiDecisionRemaining=0;hero.attackCooldown=0;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.aiState,"retreat");
  assert.equal(hero.order.type,"move");
  assert.equal(far.health,30);
  hero.health=hero.stats.maxHealth*.66;hero.aiDecisionRemaining=0;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.aiState,"farm");
  assert.equal(far.alive,false);
});
test("fresh healthy AI remains active above the retreat threshold",()=>{
  const {state,hero,far}=fixture();
  hero.aiState="farm";hero.health=hero.stats.maxHealth*.45;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.aiState,"farm");assert.equal(far.alive,false);
});
