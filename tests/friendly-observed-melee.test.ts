import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {collectObservedFriendlyMelee,pruneObservedFriendlyMelee,visibleObservedFriendlyMelee,type ObservedFriendlyMelee} from "../app/friendly-observed-melee";
import type {GameEvent,Vec2} from "../app/game/types";
const all=()=>true;
const source="hero-verdant-2-2",target="hero-ember-1-6";
function natural(){
  const state=createGameState("ranger",20260728);let events:GameEvent[]=[];
  for(let i=0;i<525;i++){stepGame(state,FIXED_STEP_SECONDS);events=drainEvents(state);}
  const index=events.findIndex(e=>e.type==="attack"&&e.sourceId===source&&e.targetId===target);
  const shot=events[index],damage=events[index+1];
  assert.ok(shot?.type==="attack"&&shot.attackStyle==="melee"&&damage?.type==="damage"&&damage.amount===36.25);
  return {state,shot,damage,cache:new Map<string,ObservedFriendlyMelee>()};
}
test("actual positive allied hero melee reads current visible name only, no native mutation",()=>{
  const {state,shot,damage,cache}=natural(),before=structuredClone(state);
  collectObservedFriendlyMelee(cache,state,[shot,damage],all);
  assert.deepEqual(visibleObservedFriendlyMelee(cache,source,state,all),{sourceId:source,targetId:target,targetName:"赤烬",at:shot.at});
  assert.deepEqual(state,before);assert.ok(cache.size<=4);
  cache.clear();collectObservedFriendlyMelee(cache,state,[shot],all);assert.equal(cache.size,0);
});
test("nonpositive, nonadjacent, non-melee, hidden receipts and newer action never create or retain observation",()=>{
  const {state,shot,damage,cache}=natural();
  const onlySource=(p:Vec2)=>Math.hypot(p.x-shot.sourcePosition.x,p.y-shot.sourcePosition.y)<10;
  for(const ev of [[shot,{...damage,amount:0}],[shot,{...damage,tick:damage.tick+1}],[{...shot,attackStyle:"arrow" as const},damage],[{...shot,sourceId:state.playerHeroId},damage]]){
    collectObservedFriendlyMelee(cache,state,ev,all);assert.equal(cache.size,0);
  }
  collectObservedFriendlyMelee(cache,state,[shot,damage],onlySource);assert.equal(cache.size,0);
  collectObservedFriendlyMelee(cache,state,[shot,damage],all);assert.equal(cache.size,1);
  collectObservedFriendlyMelee(cache,state,[{...shot,attackStyle:"arrow"}],all);assert.equal(cache.size,0);
});
test("pruning away, expiry and native source/target/player death invalidate without resurrection",()=>{
  const {state,shot,damage,cache}=natural(),now=state.time;
  const onlySource=(p:Vec2)=>Math.hypot(p.x-shot.sourcePosition.x,p.y-shot.sourcePosition.y)<10;
  collectObservedFriendlyMelee(cache,state,[shot,damage],all);pruneObservedFriendlyMelee(cache,state,onlySource);
  assert.equal(visibleObservedFriendlyMelee(cache,source,state,all),null);
  collectObservedFriendlyMelee(cache,state,[shot,damage],all);state.time=now+1.2;assert.ok(visibleObservedFriendlyMelee(cache,source,state,all));
  state.time=now+1.201;assert.equal(visibleObservedFriendlyMelee(cache,source,state,all),null);
  for(const id of [source,target,state.playerHeroId]){
    state.time=now;collectObservedFriendlyMelee(cache,state,[shot,damage],all);
    const hero=state.heroes.find(h=>h.id===id)!;hero.alive=false;
    pruneObservedFriendlyMelee(cache,state,all);assert.equal(cache.size,0);hero.alive=true;
  }
  collectObservedFriendlyMelee(cache,state,[shot,damage],all);
  collectObservedFriendlyMelee(cache,state,[{type:"respawn",heroId:source,tick:state.tick,at:state.time}],all);
  assert.equal(cache.size,0);
});
