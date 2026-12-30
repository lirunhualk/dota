import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,currentInstantAbilityTargets,drainEvents,previewPlayerAbility} from "../app/game/engine";
import {HERO_CLASSES} from "../app/game/config";
import type {AbilitySlot,HeroClass} from "../app/game/types";

function fixture(heroClass:HeroClass){
  const state=createGameState(heroClass,"instant-coverage");
  const player=state.heroes.find(h=>h.isPlayer)!;player.position={x:1300,y:1100};
  for(const h of state.heroes)if(h!==player)h.alive=false;
  for(const c of state.creeps)c.alive=false;
  for(const t of state.towers)t.alive=false;
  const foe=state.heroes.find(h=>h.team!==player.team)!;
  const [creep,outside]=state.creeps.filter(c=>c.team!==player.team);
  const ally=state.heroes.find(h=>!h.isPlayer&&h.team===player.team)!;
  const tower=state.towers.find(t=>t.team!==player.team)!;
  foe.alive=creep.alive=outside.alive=ally.alive=tower.alive=true;
  drainEvents(state);
  return {state,player,foe,creep,outside,ally,tower};
}
test("instant coverage uses the real native ray or circle and eligible body boundaries, without changing state",()=>{
  for(const [heroClass,slot] of [["guardian","Q"],["guardian","R"],["ranger","Q"],["ranger","W"],["arcanist","W"]] as [HeroClass,AbilitySlot][]){
    const {state,player,foe,creep,outside,ally,tower}=fixture(heroClass);
    const ability=HERO_CLASSES[heroClass].abilities[slot],point={x:1480,y:1100};
    if(heroClass==="ranger"&&slot==="Q"){
      // Beyond the click but inside the actual length; exact collision edge.
      foe.position={x:1850,y:1100};creep.position={x:1920,y:1100+ability.radius+creep.radius};
      outside.position={x:1920,y:1100+ability.radius+outside.radius+.01};
    }else{
      foe.position={...point};creep.position={x:point.x+ability.radius+creep.radius,y:point.y};
      outside.position={x:point.x+ability.radius+outside.radius+.01,y:point.y};
    }
    ally.position={...point};tower.position={...point};
    const preview=previewPlayerAbility(state,slot,point);assert.ok(preview?.valid);
    const before=JSON.stringify(state),targets=currentInstantAbilityTargets(state,slot,preview);
    assert.equal(JSON.stringify(state),before);
    assert.deepEqual(targets?.map(t=>t.id).sort(),[foe.id,creep.id].sort());
    assert.deepEqual(targets?.map(t=>t.kind).sort(),["creep","hero"]);
    assert.ok(castAbility(state,slot,point).ok);
    const hitIds=drainEvents(state).filter(e=>e.type==="damage"&&e.sourceId===player.id).map(e=>e.type==="damage"?e.targetId:"").sort();
    assert.deepEqual(hitIds,targets?.map(t=>t.id).sort(),`${heroClass} ${slot}`);
  }
});
test("invalid, delayed, unit-only, self or movement abilities never advertise immediate area coverage",()=>{
  const {state,player,foe}=fixture("arcanist");foe.position={x:1390,y:1100};
  for(const slot of ["Q","E","R"] as const){
    const v=previewPlayerAbility(state,slot,slot==="Q"?foe.id:foe.position);
    assert.ok(v?.valid);assert.equal(currentInstantAbilityTargets(state,slot,v),null);
  }
  const invalid=previewPlayerAbility(state,"W",{x:3000,y:1100});
  assert.equal(invalid?.valid,false);assert.equal(currentInstantAbilityTargets(state,"W",invalid),null);
  player.mana=0;const dry=previewPlayerAbility(state,"W",foe.position);
  assert.equal(dry?.valid,false);assert.equal(currentInstantAbilityTargets(state,"W",dry),null);
  const self=fixture("ranger"),v=previewPlayerAbility(self.state,"R");
  assert.ok(v?.valid);assert.equal(currentInstantAbilityTargets(self.state,"R",v),null);
});
