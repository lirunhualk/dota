import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,holdPosition,issueAttack,issueMove,stepGame} from "../app/game/engine";
import {pickEnemy,playerInspectionSelection,previewMoveAim} from "../app/game/render";
import {isAbilityAim} from "../app/game/player-input";

const fixedFight=()=>{
  const state=createGameState("ranger",20260728),player=state.heroes.find(h=>h.isPlayer)!;
  while(state.tick<294){
    if(state.tick===30)assert.ok(issueMove(state,{x:1458.8235294117646,y:1161.9718309859154}).ok);
    if(state.tick===255)assert.ok(holdPosition(state).ok);
    stepGame(state,1/30);
  }
  return {state,player};
};

test("actual natural enemy halo is attack-selectable but explicit ground move keeps the intended destination and does not attack",()=>{
  const {state,player}=fixedFight(),point={x:1726,y:989};
  const enemy=pickEnemy(state,point,32)!;
  assert.equal(enemy.id,"hero-ember-3-8");
  const distance=Math.hypot(point.x-enemy.position.x,point.y-enemy.position.y);
  assert.ok(distance>enemy.radius&&distance<enemy.radius+32);
  const prior=JSON.stringify(state);
  assert.deepEqual(previewMoveAim(state,point),point);
  assert.equal(playerInspectionSelection(state,point,"moveTarget"),null);
  assert.equal(JSON.stringify(state),prior);
  assert.ok(issueAttack(state,enemy.id).ok);
  assert.equal(player.order.type,"attack");
  assert.ok(issueMove(state,point).ok);
  assert.deepEqual(player.order,{type:"move",destination:point});
  const old={...player.position},mana=player.mana;
  drainEvents(state);for(let i=0;i<6;i++)stepGame(state,1/30);
  assert.ok(Math.hypot(player.position.x-point.x,player.position.y-point.y)<Math.hypot(old.x-point.x,old.y-point.y)-20);
  assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===player.id));
  assert.ok(player.mana>=mana);
});

test("forced ground preview uses exact native map-edge clamp, rejects unavailable state, never becomes ability aim",()=>{
  const {state,player}=fixedFight();
  for(const point of [{x:0,y:0},{x:3200,y:2200},{x:1600,y:1100}]){
    const preview=previewMoveAim(state,point);
    assert.ok(preview);assert.ok(issueMove(state,point).ok);
    assert.deepEqual(player.order.destination,preview);
  }
  assert.equal(previewMoveAim(state,{x:NaN,y:0}),null);
  assert.equal(previewMoveAim(state,null),null);
  player.alive=false;assert.equal(previewMoveAim(state,{x:20,y:20}),null);
  player.alive=true;state.status="defeat";assert.equal(previewMoveAim(state,{x:20,y:20}),null);
  assert.ok(["Q","W","E","R"].every(k=>isAbilityAim(k as "Q"|"W"|"E"|"R")));
  assert.equal(isAbilityAim("moveTarget"),false);assert.equal(isAbilityAim("attackMove"),false);assert.equal(isAbilityAim(null),false);
});
