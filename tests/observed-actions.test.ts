import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {collectObservedHeroActions,observedHeroAction,pruneObservedHeroActions,type ObservedHeroAction} from "../app/game/observed-actions";
import type {GameEvent,Vec2} from "../app/game/types";

function natural(){
  const state=createGameState("ranger",20260728),actions=new Map<string,ObservedHeroAction>();
  const events:GameEvent[]=[];
  for(let i=0;i<486;i++){stepGame(state,FIXED_STEP_SECONDS);const batch=drainEvents(state);if(i===485)events.push(...batch);}
  const firing=events.find((event):event is Extract<GameEvent,{type:"attack"}>=>event.type==="attack"&&event.sourceId==="hero-ember-4-9"&&event.targetId==="hero-verdant-4-4");
  assert.ok(firing);return {state,actions,events,firing};
}
const all=()=>true;
test("actual natural enemy hero attack labels original source and target, with no engine mutation",()=>{
  const {state,actions,events,firing}=natural();const before=structuredClone(state);
  collectObservedHeroActions(actions,state,events,all);
  const action=observedHeroAction(actions,firing.sourceId,state,all);
  assert.deepEqual(action,{sourceId:firing.sourceId,targetId:firing.targetId,kind:"attack",label:"最近普攻",targetName:"灵杉",at:firing.at});
  assert.deepEqual(state,before);assert.ok(actions.size<=5);
  // An actual order placed before its shot supplies no record by itself.
  actions.clear();collectObservedHeroActions(actions,state,[],all);assert.equal(actions.size,0);
});
test("both receipt positions and live source/target must be visible, and panning away destroys record",()=>{
  const {state,actions,firing}=natural();
  const only=(p:Vec2)=>Math.hypot(p.x-firing.sourcePosition.x,p.y-firing.sourcePosition.y)<10;
  collectObservedHeroActions(actions,state,[firing],only);assert.equal(actions.size,0);
  collectObservedHeroActions(actions,state,[firing],all);assert.ok(actions.has(firing.sourceId));
  pruneObservedHeroActions(actions,state,only);assert.equal(actions.size,0);
  assert.equal(observedHeroAction(actions,firing.sourceId,state,all),null);
});
test("game-time expiry, source/target death, player death and restart invalidate recent actions",()=>{
  const {state,actions,firing}=natural();collectObservedHeroActions(actions,state,[firing],all);
  const t=state.time;state.time=t+1.2;assert.ok(observedHeroAction(actions,firing.sourceId,state,all));
  state.time=t+1.201;assert.equal(observedHeroAction(actions,firing.sourceId,state,all),null);
  for(const id of [firing.sourceId,firing.targetId,state.playerHeroId]){
    state.time=t;collectObservedHeroActions(actions,state,[firing],all);
    const hero=state.heroes.find(h=>h.id===id)!;hero.alive=false;
    pruneObservedHeroActions(actions,state,all);assert.equal(actions.size,0);hero.alive=true;
  }
  state.time=t;collectObservedHeroActions(actions,state,[firing],all);collectObservedHeroActions(actions,state,[{type:"respawn",heroId:firing.sourceId,tick:state.tick,at:state.time}],all);assert.equal(actions.size,0);
});
test("only actual unit-target casting gets a cast label; no ground or non-hero attack attribution",()=>{
  const state=createGameState("ranger",20260728),actions=new Map<string,ObservedHeroAction>();let receipt:Extract<GameEvent,{type:"cast"}>|undefined;
  for(let i=0;i<1266;i++){stepGame(state,FIXED_STEP_SECONDS);const batch=drainEvents(state);if(i===1265){receipt=batch.find((e):e is Extract<GameEvent,{type:"cast"}>=>e.type==="cast"&&e.heroId==="hero-ember-2-7"&&e.targetId==="hero-verdant-2-2");collectObservedHeroActions(actions,state,batch,all);}}
  assert.ok(receipt);const observed=observedHeroAction(actions,receipt.heroId,state,all);
  assert.equal(observed?.label,"最近 奥术弹");assert.equal(observed?.targetName,"岩卫");assert.equal(observed?.kind,"cast");
  actions.clear();collectObservedHeroActions(actions,state,[{...receipt,targetId:undefined}],all);assert.equal(actions.size,0);
});
