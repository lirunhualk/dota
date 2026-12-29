import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";

function scenario(){
  const state=createGameState("guardian","tower-handoff");
  state.time=560;state.nextWaveAt=9999;
  const hero=state.heroes.find(h=>!h.isPlayer&&h.team==="verdant"&&h.lane==="top")!;
  const tower=state.towers.find(t=>t.team==="ember"&&t.lane==="top"&&t.tier===1)!;
  const creep=state.creeps.find(c=>c.team===hero.team&&c.lane===hero.lane)!;
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};h.position={x:3000,y:2100};}
  for(const t of state.towers){t.alive=t.id===tower.id;t.attackCooldown=999;}
  for(const c of state.creeps){c.alive=c.id===creep.id;c.moveSpeed=0;c.attackCooldown=999;}
  hero.health=hero.stats.maxHealth*.44;hero.aiDecisionRemaining=0;hero.aiState="push";
  hero.position={x:tower.position.x-370,y:tower.position.y};
  hero.order={type:"attack",targetId:tower.id};
  creep.position={x:tower.position.x-80,y:tower.position.y};tower.targetId=hero.id;tower.attackCooldown=0;
  drainEvents(state);return {state,hero,tower,creep};
}
test("midgame tower lock hands off to actual in-range allied creep and resumes natural tower attack",()=>{
  const {state,hero,tower,creep}=scenario();const start={...hero.position};
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(hero.order.type,"move");assert.equal(hero.aiState,"push");
  assert.ok(hero.position.x<start.x);
  let handoff=false,resumed=false;
  for(let i=0;i<150;i++){
    stepGame(state,FIXED_STEP_SECONDS);
    if(tower.targetId===creep.id)handoff=true;
    const currentOrder:typeof hero.order=structuredClone(hero.order);
    if(handoff&&(currentOrder.type as string)==="attack"&&currentOrder.targetId===tower.id){resumed=true;break;}
  }
  assert.ok(handoff,"native tower selected real creep after lock left range");assert.ok(resumed,"resumes forced siege after handoff");
  assert.equal(hero.alive,true);
});
test("no speculative handoff for distant creep, tower targeting another unit, high health, late game or unsafe direction",()=>{
  for(const variant of ["distant","not-locked","healthy","late","away-home"]){
    const {state,hero,tower,creep}=scenario();
    if(variant==="distant")creep.position={x:tower.position.x-610,y:tower.position.y};
    if(variant==="not-locked")tower.targetId=creep.id;
    if(variant==="healthy")hero.health=hero.stats.maxHealth*.8;
    if(variant==="late")state.time=730;
    if(variant==="away-home")hero.position={x:tower.position.x+370,y:tower.position.y};
    // Preserve shielded core in fixture even with removed irrelevant towers;
    // actual forced tower decision stays legal beyond 720 when shielded.
    stepGame(state,FIXED_STEP_SECONDS);
    assert.equal(hero.order.type,"attack",variant);
    assert.equal(hero.order.targetId,tower.id,variant);
  }
});
