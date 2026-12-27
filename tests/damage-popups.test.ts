import assert from "node:assert/strict";
import test from "node:test";
import {collectDamagePopups,damagePopupColor,damagePopupDisplay,damagePopupLabel,DAMAGE_POPUP_DURATION,MAX_DAMAGE_POPUPS} from "../app/game/damage-popups";
import {createGameState,issueAttack,stepGame,drainEvents,FIXED_STEP_SECONDS} from "../app/game/engine";
import type {GameEvent} from "../app/game/types";
const hit=(sourceId:string,targetId:string,amount:number,tick=30,at=1):Extract<GameEvent,{type:"damage"}>=>({type:"damage",sourceId,targetId,amount,tick,at,damageType:"physical",targetPosition:{x:100,y:200},targetRadius:18});

test("damage popups read native player outgoing and incoming settled packets, not AI-only traffic",()=>{
  const state=createGameState("ranger","damage-popups"),player=state.heroes.find(h=>h.isPlayer)!,
    enemy=state.heroes.find(h=>h.team!==player.team)!;
  enemy.position={x:player.position.x+80,y:player.position.y};enemy.health=1;
  for(const h of state.heroes.filter(h=>!h.isPlayer)){h.aiDecisionRemaining=999;h.order={type:"idle"};}
  drainEvents(state);issueAttack(state,enemy.id);stepGame(state,FIXED_STEP_SECONDS);
  const events=drainEvents(state),actual=events.find(e=>e.type==="damage"&&e.sourceId===player.id&&e.targetId===enemy.id);
  assert.ok(actual?.type==="damage"&&actual.amount>1);assert.equal(enemy.alive,false);
  const before=structuredClone(state),popups=collectDamagePopups([],events,state.time,player.id),p=popups.find(p=>p.targetId===enemy.id);
  assert.ok(p);assert.equal(p.amount,actual.amount);assert.equal(p.direction,"outgoing");assert.deepEqual(p.position,actual.targetPosition);
  assert.equal(damagePopupLabel(p),String(Math.round(actual.amount)));
  assert.deepEqual(state,before);enemy.position={x:0,y:0};assert.deepEqual(p.position,actual.targetPosition);
  const mixed=collectDamagePopups([], [hit("ai","other",20),hit("ai",player.id,24),hit(player.id,"other",0)],1,player.id);
  assert.deepEqual(mixed.map(p=>[p.direction,damagePopupLabel(p),damagePopupColor(p)]),[["incoming","−24","#ff8a8a"],["outgoing","0","#b7e0ff"]]);
});

test("same-target same-tick packets combine without changing source event, successive impacts use different lanes and expire",()=>{
  const original=hit("player","enemy",14.2),raw=structuredClone(original);
  let p=collectDamagePopups([], [original,hit("player","enemy",2.3),hit("player","other",3)],1,"player");
  assert.deepEqual(original,raw);assert.equal(p.length,2);assert.equal(p[0].amount,16.5);assert.equal(p[0].packets,2);
  p=collectDamagePopups(p,[hit("player","enemy",.1,31,1.033333333)],1.05,"player");
  assert.equal(p.length,3);assert.notEqual(p[0].lane,p[2].lane);assert.equal(damagePopupLabel(p[2]),"<1");
  const first=damagePopupDisplay(p[0],1.05)!,later=damagePopupDisplay(p[0],1.6)!;
  assert.ok(later.offset.y<first.offset.y&&later.alpha<first.alpha);
  assert.equal(damagePopupDisplay(p[0],1+DAMAGE_POPUP_DURATION+.01),null);
  assert.deepEqual(collectDamagePopups(p,[],2,"player"),[]);
});

test("damage numbers have independent bounded storage and skip stale/non-player events",()=>{
  const events=Array.from({length:100},(_,i)=>hit("player","e"+i,7));
  const out=collectDamagePopups([],events,1,"player");
  assert.equal(out.length,MAX_DAMAGE_POPUPS);assert.equal(out.at(-1)?.targetId,"e99");
  assert.deepEqual(collectDamagePopups([],events,2,"player"),[]);
  assert.deepEqual(collectDamagePopups([],events,0,"player"),[]);
  assert.deepEqual(collectDamagePopups([],events,1,"other"),[]);
});
