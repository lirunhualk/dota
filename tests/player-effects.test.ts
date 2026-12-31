import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,FIXED_STEP_SECONDS,issueMove,stepGame} from "../app/game/engine";
import {effectSeconds,effectShield,heroStunRemaining,heroEffectSummaries,playerEffectSummaries} from "../app/game/player-effects";

function fixture(){
  const state=createGameState("guardian","player-effects");
  const player=state.heroes.find(hero=>hero.isPlayer)!;
  const enemy=state.heroes.find(hero=>hero.team!==player.team&&hero.heroClass==="arcanist")!;
  const tower=state.towers.find(tower=>tower.team!==player.team&&tower.lane==="mid"&&tower.tier===1)!;
  for(const hero of state.heroes){hero.aiDecisionRemaining=999;hero.order={type:"idle"};}
  for(const tower of state.towers)tower.attackCooldown=999;
  state.creeps=[];state.nextWaveAt=9999;
  drainEvents(state);
  return {state,player,enemy,tower};
}

test("native guardian shield and speed buff show actual remaining strength, damage absorption and expiration",()=>{
  const {state,player,tower}=fixture();
  assert.deepEqual(playerEffectSummaries(state),[]);
  assert.equal(castAbility(state,"W").ok,true);assert.equal(castAbility(state,"E").ok,true);
  let effects=playerEffectSummaries(state);
  let shield=effects.find(effect=>effect.type==="shield")!;
  assert.equal(shield.shield,180+player.level*18+player.stats.spellPower);
  assert.equal(shield.remaining,5);assert.equal(effects.find(effect=>effect.type==="move-speed")!.remaining,4);
  const snapshot=structuredClone(state);assert.deepEqual(playerEffectSummaries(state),effects);assert.deepEqual(state,snapshot);
  player.position={...tower.position};tower.targetId=player.id;tower.attackCooldown=0;tower.attackDamage=50;
  const health=player.health,initialShield=shield.shield!;
  stepGame(state,FIXED_STEP_SECONDS);effects=playerEffectSummaries(state);shield=effects.find(effect=>effect.type==="shield")!;
  assert.equal(player.health,health);assert.ok(shield.shield!<initialShield&&shield.shield!>0);
  assert.equal(shield.shield,player.statuses.find(status=>status.type==="shield")!.magnitude);
  assert.ok(shield.remaining<5&&shield.remaining>4.9);
  tower.attackCooldown=999;
  for(let i=0;i<160;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.deepEqual(playerEffectSummaries(state),[]);
  player.cooldowns.W=0;assert.equal(castAbility(state,"W").ok,true);assert.ok(playerEffectSummaries(state).length);
  player.health=1;tower.attackCooldown=0;tower.attackDamage=1_000_000;
  stepGame(state,FIXED_STEP_SECONDS);assert.equal(player.alive,false);assert.deepEqual(playerEffectSummaries(state),[]);
  tower.attackCooldown=999;for(let i=0;i<400;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(player.alive,true);assert.deepEqual(playerEffectSummaries(state),[]);
});

test("real enemy meteor stun uses exact native restriction while preserving ordinary move order",()=>{
  const {state,player,enemy}=fixture();
  const destination={x:player.position.x+350,y:player.position.y};
  assert.equal(issueMove(state,destination).ok,true);
  state.scheduledEffects.push({id:"fixture-meteor",kind:"meteor",executeAt:0,sourceId:enemy.id,sourceTeam:enemy.team,
    position:{...player.position},radius:30,damage:10,stunDuration:1.5});
  const initialPosition={...player.position};stepGame(state,FIXED_STEP_SECONDS);
  const stun=playerEffectSummaries(state).find(effect=>effect.type==="stun")!;
  assert.ok(stun.remaining>1.4&&stun.remaining<=1.5);assert.equal(stun.harmful,true);
  assert.equal(stun.remaining,heroStunRemaining(player));
  assert.deepEqual(player.position,initialPosition);assert.equal(player.order.type,"move");
  const mana=player.mana,cooldown=player.cooldowns.W;
  assert.equal(castAbility(state,"W").ok,false);assert.equal(player.mana,mana);assert.equal(player.cooldowns.W,cooldown);
  for(let i=0;i<50;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(heroStunRemaining(player),0);assert.equal(playerEffectSummaries(state).some(effect=>effect.type==="stun"),false);
  assert.ok(player.position.x>initialPosition.x);assert.equal(castAbility(state,"W").ok,true);
});

test("multiple sources show actual total shield and latest duration, excluding inactive and nonplayer effects",()=>{
  const {state,player,enemy}=fixture();
  player.statuses=[
    {type:"shield",remaining:1.23,magnitude:15.5,sourceId:"one"},
    {type:"shield",remaining:3.1,magnitude:8.25,sourceId:"two"},
    {type:"stun",remaining:.04,magnitude:1,sourceId:"one"},
    {type:"stun",remaining:.62,magnitude:1,sourceId:"two"},
    {type:"slow",remaining:0,magnitude:.5,sourceId:"one"},
    {type:"attack-speed",remaining:2,magnitude:.75,sourceId:"one"},
    {type:"move-speed",remaining:2,magnitude:0,sourceId:"three"},
  ];
  enemy.statuses=[{type:"slow",remaining:10,magnitude:.5,sourceId:"one"}];
  const effects=playerEffectSummaries(state);
  assert.deepEqual(effects.map(effect=>effect.type),["stun","shield","attack-speed"]);
  assert.equal(effects[0].count,2);assert.equal(effects[0].remaining,.62);assert.equal(heroStunRemaining(player),.62);
  assert.equal(effects[1].count,2);assert.equal(effects[1].shield,23.75);assert.equal(effects[1].remaining,3.1);
  assert.equal(effectSeconds(.004),"0.1");assert.equal(effectSeconds(3.00000000001),"3.0");assert.equal(effectShield(.01),"<0.1");
  state.status="victory";assert.deepEqual(playerEffectSummaries(state),[]);
});

test("shared read-only hero status summary preserves local player selection and exact active enemy values",()=>{
  const {state,player,enemy}=fixture();
  player.statuses=[{type:"shield",remaining:2,magnitude:10,sourceId:player.id}];
  enemy.statuses=[
    {type:"shield",remaining:1.2,magnitude:100,sourceId:enemy.id},
    {type:"shield",remaining:3.5,magnitude:37.75,sourceId:enemy.id},
    {type:"shield",remaining:0,magnitude:99,sourceId:player.id},
    {type:"shield",remaining:2,magnitude:0,sourceId:player.id},
    {type:"stun",remaining:.4,magnitude:1,sourceId:player.id},
    {type:"stun",remaining:1.2,magnitude:1,sourceId:player.id},
  ];
  const before=structuredClone(state);
  const local=playerEffectSummaries(state),selected=heroEffectSummaries(state,enemy.id);
  assert.equal(local.length,1);assert.equal(local[0].shield,10);
  assert.deepEqual(local,heroEffectSummaries(state,player.id));
  assert.deepEqual(selected.map(x=>[x.type,x.count,x.remaining,x.shield]),[["stun",2,1.2,null],["shield",2,3.5,137.75]]);
  assert.equal(selected[0].remaining,heroStunRemaining(enemy));assert.deepEqual(state,before);
  assert.deepEqual(heroEffectSummaries(state,"not-a-hero"),[]);
  enemy.alive=false;assert.deepEqual(heroEffectSummaries(state,enemy.id),[]);
  assert.deepEqual(playerEffectSummaries(state),local);
  state.status="victory";assert.deepEqual(heroEffectSummaries(state,player.id),[]);
});
