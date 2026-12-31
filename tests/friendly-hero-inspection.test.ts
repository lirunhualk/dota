import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,issueAttack,stepGame,stopHero,FIXED_STEP_SECONDS} from "../app/game/engine";
import {playerInspectionSelection,visibleFriendlyHeroInspection,visibleFriendlyTowerInspection} from "../app/game/render";
import type {AimMode,GameEvent} from "../app/game/types";

const allyId="hero-verdant-4-4",enemyId="hero-ember-4-9";
const all=()=>true;
function fixture(){
  const state=createGameState("ranger",20260728);
  let damage:Extract<GameEvent,{type:"damage"}>|undefined;
  for(let i=0;i<486;i++){
    stepGame(state,FIXED_STEP_SECONDS);
    const events=drainEvents(state);
    if(i===485)damage=events.find((event):event is Extract<GameEvent,{type:"damage"}>=>event.type==="damage"&&event.sourceId===enemyId&&event.targetId===allyId);
  }
  assert.ok(damage);
  assert.equal(damage.amount,36.25);
  return {state,ally:state.heroes.find(h=>h.id===allyId)!,enemy:state.heroes.find(h=>h.id===enemyId)!};
}

test("actual visible damaged friendly hero supplies only identity, level and health without mutating native state",()=>{
  const {state,ally}=fixture(),before=structuredClone(state);
  assert.equal(playerInspectionSelection(state,ally.position,null),null);
  assert.equal(visibleFriendlyTowerInspection(state,ally.position,null,all),null);
  const selected=visibleFriendlyHeroInspection(state,ally.position,null,all);
  assert.deepEqual(selected,{id:allyId,name:"灵杉",heroClass:"guardian",level:1,health:792.1416666666709,maxHealth:1020});
  assert.deepEqual(state,before);
  assert.equal(visibleFriendlyHeroInspection(state,ally.position,null,()=>false),null);
  assert.equal(visibleFriendlyHeroInspection(state,null,null,all),null);
  assert.equal(visibleFriendlyHeroInspection(state,{x:50,y:50},null,all),null);
  const own=state.heroes.find(h=>h.id===state.playerHeroId)!;
  assert.equal(visibleFriendlyHeroInspection(state,own.position,null,all),null);
});

test("native enemy and friendly tower priority, aim, and natural ally death clear the read-only panel",()=>{
  const {state,ally,enemy}=fixture();
  for(const aim of ["Q","attackMove","moveTarget"] as AimMode[]){
    assert.equal(visibleFriendlyHeroInspection(state,ally.position,aim,all),null);
  }
  assert.equal(visibleFriendlyHeroInspection(state,enemy.position,null,all),null);
  const tower=state.towers.find(t=>t.id==="tower-verdant-mid-t1-13")!;
  assert.ok(visibleFriendlyTowerInspection(state,tower.position,null,all));
  assert.equal(visibleFriendlyHeroInspection(state,tower.position,null,all),null);
  assert.ok(issueAttack(state,enemyId).ok);
  assert.equal(visibleFriendlyHeroInspection(state,ally.position,null,all),null);
  assert.ok(stopHero(state).ok);
  assert.ok(visibleFriendlyHeroInspection(state,ally.position,null,all));
  for(let i=486;i<722;i++){stepGame(state,FIXED_STEP_SECONDS);drainEvents(state);}
  assert.equal(state.tick,722);
  assert.deepEqual(visibleFriendlyHeroInspection(state,ally.position,null,all),{
    id:allyId,name:"灵杉",heroClass:"guardian",level:2,health:38.56940183773594,maxHealth:1102});
  stepGame(state,FIXED_STEP_SECONDS);
  assert.ok(drainEvents(state).some(e=>e.type==="death"&&e.entityId===allyId&&e.tick===723));
  assert.equal(visibleFriendlyHeroInspection(state,ally.position,null,all),null);
  assert.equal(ally.alive,false);
});
