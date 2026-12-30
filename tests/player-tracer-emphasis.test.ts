import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,holdPosition,issueMove,stepGame} from "../app/game/engine";
import {collectCombatVisuals,impactFlashRadius,impactIntersectsPlayerTrace,settledTracerGeometry,visualFromEvent} from "../app/game/combat-visuals";
import type {GameEvent} from "../app/game/types";

test("natural fixed fight identifies only the actual human attack source or direct target without changing any trace geometry",()=>{
  const state=createGameState("ranger",20260728),player=state.heroes.find(h=>h.isPlayer)!;
  let events:GameEvent[]=[];
  while(state.tick<331){
    if(state.tick===30)assert.ok(issueMove(state,{x:1458.8235294117646,y:1161.9718309859154}).ok);
    if(state.tick===255)assert.ok(holdPosition(state).ok);
    stepGame(state,1/30);events=events.concat(drainEvents(state));
  }
  const attacks=events.filter(e=>e.type==="attack");
  const own=attacks.find(e=>e.tick===327&&e.sourceId===player.id&&e.targetId==="hero-ember-3-8")!;
  const incoming=attacks.find(e=>e.tick===294&&e.targetId===player.id&&e.sourceId==="hero-ember-3-8")!;
  const ally=attacks.find(e=>e.tick===331&&e.sourceId==="creep-verdant-mid-ranged-32"&&e.targetId==="creep-ember-mid-melee-41")!;
  assert.ok(own&&incoming&&ally);
  for(const attack of [own,incoming,ally]){
    assert.ok(events.some(e=>e.type==="damage"&&e.tick===attack.tick&&e.sourceId===attack.sourceId&&e.targetId===attack.targetId&&e.amount>0));
    const normal=visualFromEvent(attack)!,emphasized=visualFromEvent(attack,player.id)!;
    const {playerRelation,...geometry}=emphasized;
    assert.deepEqual(geometry,normal);
    assert.deepEqual(settledTracerGeometry(emphasized,attack.at),settledTracerGeometry(normal,attack.at));
    assert.equal(playerRelation,attack===own?"outgoing":attack===incoming?"incoming":undefined);
  }
  const normal=collectCombatVisuals([],events,state.time),highlighted=collectCombatVisuals([],events,state.time,player.id);
  assert.equal(highlighted.length,normal.length);
  assert.deepEqual(highlighted.map(({playerRelation,...v})=>{void playerRelation;return v;}),normal);
  const unrelated=highlighted.find(v=>v.from.x===ally.sourcePosition.x&&v.from.y===ally.sourcePosition.y&&v.kind==="arrow");
  assert.ok(unrelated);assert.equal(unrelated.playerRelation,undefined);
  assert.equal(visualFromEvent(own,player.id)?.color,visualFromEvent(ally,player.id)?.color);
  const ownTrace=visualFromEvent(own,player.id)!;
  const allyHit=events.find(e=>e.type==="damage"&&e.tick===ally.tick&&e.sourceId===ally.sourceId&&e.targetId===ally.targetId)!;
  const actualImpact=visualFromEvent(allyHit,player.id)!;
  assert.equal(actualImpact.kind,"impact");
  assert.ok(Math.abs(impactFlashRadius(actualImpact,state.time)-14.3)<1e-8);
  assert.equal(impactIntersectsPlayerTrace(actualImpact,ownTrace,state.time),true);
  assert.equal(impactIntersectsPlayerTrace(actualImpact,visualFromEvent(ally,player.id)!,state.time),false);
  const distant={...actualImpact,from:{x:200,y:300},to:{x:200,y:300}};
  assert.equal(impactIntersectsPlayerTrace(distant,ownTrace,state.time),false);
  assert.equal(impactIntersectsPlayerTrace(actualImpact,ownTrace,state.time+1),false);
  assert.equal(collectCombatVisuals(highlighted,[],state.time+1,player.id).some(v=>v.playerRelation),false);
});

test("native direct spell recipient and player beam classify exact identity, never a guessed area or bystander",()=>{
  const a=createGameState("arcanist",20260728),caster=a.heroes.find(h=>h.isPlayer)!,target=a.creeps.find(c=>c.team!==caster.team)!;
  target.position={x:caster.position.x+100,y:caster.position.y};drainEvents(a);
  assert.ok(castAbility(a,"Q",target.id).ok);
  const cast=drainEvents(a).find(e=>e.type==="cast"&&e.heroId===caster.id&&e.slot==="Q")!;
  const own=visualFromEvent(cast,caster.id)!,incoming=visualFromEvent(cast,target.id)!;
  assert.equal(own.playerRelation,"outgoing");assert.equal(incoming.playerRelation,"incoming");
  assert.equal(visualFromEvent(cast,"unrelated")?.playerRelation,undefined);
  assert.equal(own.kind,"orb");assert.deepEqual(own.to,target.position);
  const r=createGameState("ranger",20260728),hero=r.heroes.find(h=>h.isPlayer)!,enemy=r.heroes.find(h=>h.team!==hero.team)!;
  const point={x:hero.position.x+100,y:hero.position.y};
  drainEvents(r);assert.ok(castAbility(r,"Q",point).ok);
  const ray=drainEvents(r).find(e=>e.type==="cast"&&e.heroId===hero.id&&e.slot==="Q")!;
  assert.equal(visualFromEvent(ray,hero.id)?.playerRelation,"outgoing");
  assert.equal(visualFromEvent(ray,enemy.id)?.playerRelation,undefined);
  assert.ok(castAbility(r,"W",point).ok);
  const area=drainEvents(r).find(e=>e.type==="cast"&&e.heroId===hero.id&&e.slot==="W")!;
  assert.equal(visualFromEvent(area,hero.id)?.playerRelation,undefined);
});
