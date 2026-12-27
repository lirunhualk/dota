import assert from "node:assert/strict";
import test from "node:test";
import {CORE_POSITIONS,createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import type {HeroClass,GameEvent} from "../app/game/types";

function fixture(klass:HeroClass,mana:number,w:number,e:number,ratio=.15){
  const state=createGameState("guardian","r17-retreat-"+klass),hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass===klass)!;
  for(const h of state.heroes){h.alive=h===hero;h.respawnRemaining=999;h.aiDecisionRemaining=999;h.order={type:"idle"};}
  for(const t of state.towers)t.alive=false;
  state.nextWaveAt=999;state.creeps=[];hero.position={x:1500,y:1100};hero.aiDecisionRemaining=0;
  hero.aiState="fight";hero.health=hero.stats.maxHealth*ratio;hero.mana=mana;hero.cooldowns={Q:999,W:w,E:e,R:999};
  const before=hero.health;drainEvents(state);stepGame(state,FIXED_STEP_SECONDS);
  const casts=drainEvents(state).filter((e):e is Extract<GameEvent,{type:"cast"}>=>e.type==="cast"&&e.heroId===hero.id).map(e=>e.slot);
  return {hero,before,casts};
}
test("critical Guardian retreats with native E healing and speed when shield is unavailable",()=>{
  for(const [mana,w] of [[150,6],[72,0]]){
    const {hero,before,casts}=fixture("guardian",mana,w,0);
    assert.deepEqual(casts,["E"]);assert.ok(hero.health>before+100);assert.ok(hero.cooldowns.E>0);
    assert.ok(hero.statuses.some(s=>s.type==="move-speed"));assert.ok(hero.mana>=0&&hero.mana<mana-69);
    assert.equal(hero.aiState,"retreat");assert.deepEqual(hero.order,{type:"move",destination:CORE_POSITIONS[hero.team]});
  }
});
test("retreat shield remains first, no extra cast, no illegal resource use, no broader retreat threshold change",()=>{
  const ready=fixture("guardian",200,0,0);assert.deepEqual(ready.casts,["W"]);assert.equal(ready.hero.cooldowns.E,0);
  for(const [mana,w,e,ratio] of [[65,3,0,.15],[200,3,2,.15],[200,3,0,.25]]){
    const {hero,before,casts}=fixture("guardian",mana,w,e,ratio);
    assert.deepEqual(casts,[]);assert.ok(hero.health<before+1);assert.equal(hero.order.type,"move");
  }
  for(const klass of ["ranger","arcanist"] as const){
    const {hero,casts}=fixture(klass,200,0,0);assert.deepEqual(casts,["E"]);assert.equal(hero.order.type,"move");
  }
});
