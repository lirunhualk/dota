import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,issueAttack,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {recentPlayerHit,PLAYER_HIT_SECONDS} from "../app/game/player-hit";

function fixture(){
  const state=createGameState("ranger","recent-player-hit");
  const player=state.heroes.find(h=>h.isPlayer)!;
  const enemy=state.heroes.find(h=>h.team!==player.team)!;
  const tower=state.towers.find(t=>t.team!==player.team&&t.lane==="mid"&&t.tier===1)!;
  player.position={...tower.position};
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};}
  state.creeps=[];state.nextWaveAt=9999;
  for(const t of state.towers)t.attackCooldown=9999;
  drainEvents(state);
  return {state,player,enemy,tower};
}

test("latest nonlethal source is the actual last positive packet, not the larger earlier hit; shields do not replace it",()=>{
  const {state,player,enemy,tower}=fixture();
  state.scheduledEffects.push({id:"earlier-meteor",kind:"meteor",executeAt:0,sourceId:enemy.id,sourceTeam:enemy.team,
    position:{...player.position},radius:10,damage:100,stunDuration:0});
  tower.targetId=player.id;tower.attackCooldown=0;tower.attackDamage=40;
  stepGame(state,FIXED_STEP_SECONDS);
  const hits=drainEvents(state).filter(e=>e.type==="damage"&&e.targetId===player.id);
  assert.equal(hits.length,2);
  assert.ok(hits[0].type==="damage"&&hits[1].type==="damage"&&hits[0].amount>hits[1].amount);
  assert.equal(hits[0].sourceId,enemy.id);assert.equal(hits[1].sourceId,tower.id);
  const receipt=recentPlayerHit(state)!;
  assert.ok(player.alive);assert.equal(receipt.source,"中路外塔");
  assert.ok(Math.abs(receipt.healthLost-hits[1].amount)<1e-9);
  const before=structuredClone(state);assert.deepEqual(recentPlayerHit(state),receipt);assert.deepEqual(state,before);
  player.statuses.push({type:"shield",remaining:3,magnitude:200,sourceId:player.id});
  tower.attackCooldown=0;tower.attackDamage=10;
  stepGame(state,FIXED_STEP_SECONDS);
  const shielded=drainEvents(state).find(e=>e.type==="damage"&&e.targetId===player.id);
  assert.ok(shielded?.type==="damage");assert.equal(shielded.amount,0);
  assert.deepEqual(recentPlayerHit(state),receipt);
  tower.attackCooldown=9999;
  for(let i=0;i<Math.ceil(PLAYER_HIT_SECONDS/FIXED_STEP_SECONDS)+2;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(recentPlayerHit(state),null);
  player.health=1;player.statuses=[];tower.attackCooldown=0;tower.attackDamage=40;
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(player.alive,false);assert.equal(state.playerDeathSource,"中路外塔");
  assert.equal(recentPlayerHit(state),null);assert.equal(state.playerLastDamage,null);
  tower.attackCooldown=9999;
  for(let i=0;i<400;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(player.alive,true);assert.equal(state.playerLastDamage,null);
});

test("transient creep source remains truthful after removal; unrelated damage does not create a readout",()=>{
  const {state,player}=fixture();
  const original=createGameState("ranger","creep-receipt").creeps.find(c=>c.team!==player.team&&c.creepType==="ranged")!;
  const creep={...original,position:{...player.position},targetId:player.id,attackCooldown:0,attackDamage:20};
  state.creeps=[creep];
  stepGame(state,FIXED_STEP_SECONDS);
  const receipt=recentPlayerHit(state)!;
  assert.ok(player.alive);assert.equal(receipt.source,{top:"上路",mid:"中路",bottom:"下路"}[creep.lane]+"远程兵");
  state.creeps=[];stepGame(state,FIXED_STEP_SECONDS);assert.deepEqual(recentPlayerHit(state),receipt);
  const other=fixture();
  other.enemy.position={x:other.player.position.x+80,y:other.player.position.y};
  other.enemy.health=1;
  assert.equal(issueAttack(other.state,other.enemy.id).ok,true);
  stepGame(other.state,FIXED_STEP_SECONDS);
  assert.ok(drainEvents(other.state).some(e=>e.type==="damage"&&e.targetId===other.enemy.id));
  assert.equal(other.state.playerLastDamage,null);
  state.status="defeat";assert.equal(recentPlayerHit(state),null);
});
