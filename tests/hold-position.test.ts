import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,issueMove,issueAttack,issueAttackMove,stopHero,applyPlayerCommand,castAbility,stepGame,drainEvents,FIXED_STEP_SECONDS} from "../app/game/engine";
function fixture(){
  const state=createGameState("ranger","hold-position-fixture"),hero=state.heroes.find(h=>h.isPlayer)!;
  const enemies=state.heroes.filter(h=>h.team!==hero.team);
  state.creeps=[];state.nextWaveAt=900;
  for(const h of state.heroes)if(!h.isPlayer){h.aiDecisionRemaining=1000;h.order={type:"idle"};h.position={x:3000,y:100};}
  for(const t of state.towers){t.attackCooldown=1000;if(t.team!==hero.team)t.position={x:3000,y:100};}
  hero.position={x:1000,y:1000};hero.attackCooldown=0;drainEvents(state);
  return {state,hero,enemies};
}
const tick=(s:ReturnType<typeof createGameState>)=>stepGame(s,FIXED_STEP_SECONDS);
const hold=(s:ReturnType<typeof createGameState>)=>applyPlayerCommand(s,{type:"hold"});
test("hold cancels travel, attacks actual in-range enemy, and never chases fleeing target",()=>{
  const {state,hero,enemies}=fixture(),[near,far]=enemies;
  issueMove(state,{x:1900,y:1000});tick(state);const start={...hero.position};
  assert.deepEqual(hold(state),{ok:true});assert.deepEqual(hero.order,{type:"hold"});
  near.position={x:start.x+100,y:start.y};far.position={x:start.x+900,y:start.y};near.health=1;
  tick(state);assert.equal(near.alive,false);assert.deepEqual(hero.position,start);
  assert.ok(drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===near.id));
  for(let i=0;i<90;i++)tick(state);assert.deepEqual(hero.position,start);assert.equal(hero.order.type,"hold");assert.equal(hero.order.targetId,undefined);
  far.position={x:start.x+150,y:start.y};hero.attackCooldown=0;tick(state);assert.equal(hero.order.targetId,far.id);assert.deepEqual(hero.position,start);
  far.position={x:start.x-900,y:start.y};for(let i=0;i<90;i++)tick(state);assert.equal(hero.order.targetId,undefined);assert.deepEqual(hero.position,start);
});
test("hold preserves legal target and native cooldown, stun and shield restrictions",()=>{
  const {state,hero,enemies}=fixture(),[a,b]=enemies,core=state.cores.find(c=>c.team!==hero.team)!;
  core.position={x:1020,y:1000};core.shielded=true;hold(state);tick(state);assert.equal(hero.order.targetId,undefined);
  a.position={x:1200,y:1000};b.position={x:1300,y:1000};hero.attackCooldown=0;tick(state);assert.equal(hero.order.targetId,a.id);
  b.position={x:1050,y:1000};const hp=a.health;assert.deepEqual(hold(state),{ok:true});tick(state);assert.equal(hero.order.targetId,a.id);assert.equal(a.health>=hp,true);
  a.position={x:10,y:1000};tick(state);assert.equal(hero.order.targetId,b.id);
  hero.attackCooldown=0;hero.statuses.push({type:"stun",remaining:1,magnitude:1,sourceId:a.id});drainEvents(state);tick(state);
  assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id));
  hero.statuses=[];b.position={x:10,y:1000};core.shielded=false;tick(state);assert.equal(hero.order.targetId,core.id);
});
test("S stops attacking; direct commands and displacement override hold; death/end reject hold",()=>{
  const {state,hero,enemies}=fixture(),enemy=enemies[0];enemy.position={x:1100,y:1000};
  hold(state);stopHero(state);hero.attackCooldown=0;drainEvents(state);tick(state);
  assert.deepEqual(hero.order,{type:"idle"});assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id));
  hold(state);issueAttack(state,enemy.id);assert.equal(hero.order.type,"attack");
  hold(state);issueAttackMove(state,{x:1500,y:1000});assert.equal(hero.order.type,"attackMove");
  hold(state);issueMove(state,{x:1500,y:1000});assert.equal(hero.order.type,"move");
  hold(state);hero.mana=hero.stats.maxMana;assert.equal(castAbility(state,"E",{x:1100,y:1000}).ok,true);assert.deepEqual(hero.order,{type:"idle"});
  hero.alive=false;assert.equal(hold(state).ok,false);assert.deepEqual(hero.order,{type:"idle"});hero.alive=true;state.status="victory";assert.equal(hold(state).ok,false);
});
