import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS,CORE_POSITIONS} from "../app/game/engine";

function fixture(){
  const state=createGameState("guardian","ai-local-core-defense");
  const defender=state.heroes.find(h=>!h.isPlayer&&h.heroClass==="ranger")!;
  const attacker=state.heroes.find(h=>h.team!==defender.team&&h.heroClass==="ranger")!;
  const home=state.cores.find(c=>c.team===defender.team)!;
  const enemyCore=state.cores.find(c=>c.team!==defender.team)!;
  state.time=720;state.nextWaveAt=99999;state.creeps=[];
  home.shielded=false;enemyCore.shielded=false;
  for(const h of state.heroes){h.alive=h===attacker||h===defender;h.respawnRemaining=999;h.aiDecisionRemaining=999;h.order={type:"idle"};}
  for(const tower of state.towers)tower.attackCooldown=999;
  defender.position={...home.position};defender.health=defender.stats.maxHealth;defender.mana=0;
  defender.attackCooldown=0;defender.aiState="fight";defender.aiDecisionRemaining=0;
  attacker.position={x:home.position.x+(home.position.x<1600?120:-120),y:home.position.y};
  attacker.health=attacker.stats.maxHealth;attacker.attackCooldown=0;
  attacker.order={type:"attack",targetId:home.id};
  drainEvents(state);
  return {state,defender,attacker,home,enemyCore};
}

test("late forced core assault intercepts a real nearby core attacker using native hold without chasing",()=>{
  const {state,defender,attacker,home,enemyCore}=fixture();
  const start={...defender.position},hp=attacker.health;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(defender.aiState,"defend-core");assert.deepEqual(defender.order,{type:"hold",targetId:attacker.id});
  assert.deepEqual(defender.position,start);assert.ok(attacker.health<hp);
  assert.ok(drainEvents(state).some(e=>e.type==="damage"&&e.sourceId===defender.id&&e.targetId===attacker.id&&e.amount>0));
  attacker.position={x:1600,y:1100};defender.aiDecisionRemaining=999;
  stepGame(state,FIXED_STEP_SECONDS);assert.deepEqual(defender.position,start,"hold must not chase");
  defender.aiDecisionRemaining=0;stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(defender.aiState,"push");assert.deepEqual(defender.order,{type:"attack",targetId:enemyCore.id});
  assert.ok(home.alive);
});

test("local defense does not change distant, nonattacking, protected, or low-health decisions",()=>{
  for(const mode of ["distant-defender","not-attacking","attacker-out-of-core-range","protected","low-health"]){
    const {state,defender,attacker,home,enemyCore}=fixture();
    if(mode==="distant-defender")defender.position={x:1600,y:1100};
    if(mode==="not-attacking")attacker.order={type:"idle"};
    if(mode==="attacker-out-of-core-range"){
      attacker.position={x:1600,y:1100};defender.position={x:1700,y:1100};
    }
    if(mode==="protected")home.shielded=true;
    if(mode==="low-health"){defender.health=defender.stats.maxHealth*.18;defender.position={x:home.position.x+(home.position.x<1600?80:-80),y:home.position.y};}
    stepGame(state,FIXED_STEP_SECONDS);
    if(mode==="low-health"){
      assert.equal(defender.aiState,"retreat");assert.deepEqual(defender.order,{type:"move",destination:CORE_POSITIONS[defender.team]});
    }else{
      assert.equal(defender.aiState,"push",mode);assert.deepEqual(defender.order,{type:"attack",targetId:enemyCore.id},mode);
    }
  }
});

test("the earlier 540-second supported tower assault is untouched and the core defense can intercept a real creep order",()=>{
  {
    const {state,defender}=fixture();state.time=600;
    const tower=state.towers.find(t=>t.team!==defender.team&&t.lane===defender.lane&&t.tier===1)!;
    const fresh=createGameState("guardian","r29-supported-tower");
    const support=fresh.creeps.find(c=>c.team===defender.team&&c.lane===defender.lane)!;
    support.position={...tower.position};support.attackCooldown=999;support.moveSpeed=0;state.creeps=[support];
    stepGame(state,FIXED_STEP_SECONDS);
    assert.equal(defender.aiState,"push");assert.equal(defender.order.type,"attack");
    assert.ok(state.towers.some(t=>t.id===defender.order.targetId&&t.team!==defender.team&&t.lane===defender.lane));
  }
  {
    const {state,defender,attacker,home}=fixture();attacker.alive=false;
    const fresh=createGameState("guardian","r29-creep-core");
    const creep=fresh.creeps.find(c=>c.team!==defender.team&&c.creepType==="ranged")!;
    creep.position={x:home.position.x+(home.position.x<1600?80:-80),y:home.position.y};
    creep.targetId=home.id;creep.attackCooldown=0;state.creeps=[creep];
    stepGame(state,FIXED_STEP_SECONDS);
    assert.equal(defender.aiState,"defend-core");assert.equal(defender.order.type,"hold");
    assert.ok(drainEvents(state).some(e=>e.type==="damage"&&e.sourceId===defender.id&&e.targetId===creep.id&&e.amount>0));
  }
});
