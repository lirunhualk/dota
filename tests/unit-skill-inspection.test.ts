import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,issueMove,stepGame} from "../app/game/engine";
import {playerInspectionSelection,previewAbilityAtPoint} from "../app/game/render";

const routeTo=(tick:number)=>{
  const state=createGameState("arcanist",20260728),player=state.heroes.find(h=>h.isPlayer)!;
  while(state.tick<tick){
    if(state.tick===30)assert.ok(issueMove(state,{x:1458.8235294117646,y:1161.9718309859154}).ok);
    stepGame(state,1/30);
  }
  return {state,player};
};

test("natural overlapping tower and creep preview selects the native unit spell target, not attack hover",()=>{
  const {state,player}=routeTo(45),point={x:2588,y:397},before=JSON.stringify(state);
  assert.equal(playerInspectionSelection(state,point,null)?.target.id,"tower-ember-top-t2-19");
  assert.equal(playerInspectionSelection(state,point,"attackMove")?.target.id,"tower-ember-top-t2-19");
  const selected=playerInspectionSelection(state,point,"Q")!;
  assert.equal(selected.source,"ability");
  assert.equal(selected.target.id,"creep-ember-top-melee-37");
  assert.equal(selected.ability?.preview.targetId,selected.target.id);
  assert.equal(selected.ability?.preview.valid,false);
  assert.equal(selected.ability?.preview.reason,"目标超出施法距离");
  assert.equal(JSON.stringify(state),before);
  const mana=player.mana;
  assert.equal(castAbility(state,"Q",selected.target.id).reason,selected.ability?.preview.reason);
  assert.equal(player.mana,mana);
});

test("natural valid spell-only halo selects exactly the real recipient including exact damage",()=>{
  const {state,player}=routeTo(255),point={x:1956,y:953},before=JSON.stringify(state);
  assert.equal(playerInspectionSelection(state,point,null),null);
  const selected=playerInspectionSelection(state,point,"Q")!;
  assert.equal(selected.source,"ability");
  assert.equal(selected.target.id,"creep-ember-mid-melee-41");
  const delta=Math.hypot(point.x-selected.target.position.x,point.y-selected.target.position.y);
  assert.ok(delta>selected.target.radius+32&&delta<=selected.target.radius+55);
  assert.equal(selected.ability?.preview.valid,true);
  assert.deepEqual(selected.ability?.preview,previewAbilityAtPoint(state,"Q",point));
  assert.equal(JSON.stringify(state),before);
  const mana=player.mana;drainEvents(state);
  assert.ok(castAbility(state,"Q",selected.target.id).ok);
  assert.equal(mana-player.mana,65);
  const events=drainEvents(state);
  assert.ok(events.some(e=>e.type==="cast"&&e.targetId===selected.target.id&&e.heroId===player.id));
  assert.ok(events.some(e=>e.type==="damage"&&e.targetId===selected.target.id&&e.sourceId===player.id&&e.amount>0));
  const cd=playerInspectionSelection(state,point,"Q")!;
  assert.equal(cd.ability?.preview.reason,"技能尚未冷却");
  assert.equal(castAbility(state,"Q",cd.target.id).reason,cd.ability?.preview.reason);
});

test("unit spell no-target never falls back to a building or stale order; ground and attack aims retain their inspection",()=>{
  const {state,player}=routeTo(45),tower=state.towers.find(t=>t.id==="tower-ember-top-t2-19")!;
  player.order={type:"attack",targetId:tower.id};
  const before=JSON.stringify(state);
  assert.equal(playerInspectionSelection(state,tower.position,"Q"),null);
  assert.equal(playerInspectionSelection(state,null,"Q"),null);
  for(const aim of [null,"W","attackMove"] as const){
    assert.equal(playerInspectionSelection(state,tower.position,aim)?.target.id,tower.id);
    assert.equal(playerInspectionSelection(state,null,aim)?.source,"order");
    assert.equal(playerInspectionSelection(state,tower.position,aim)?.source,"hover");
  }
  assert.equal(JSON.stringify(state),before);
  const target=state.creeps.find(c=>c.id==="creep-ember-top-melee-37")!;
  target.alive=false;
  const point={x:2588,y:397};
  assert.notEqual(playerInspectionSelection(state,point,"Q")?.target.id,target.id);
  player.alive=false;
  assert.equal(playerInspectionSelection(state,point,"Q"),null);
});
