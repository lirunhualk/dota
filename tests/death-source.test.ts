import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";

function fixture(){
  const s=createGameState("ranger","death-source-fixture");
  const player=s.heroes.find(h=>h.isPlayer)!;
  const enemy=s.heroes.find(h=>h.team!==player.team)!;
  const tower=s.towers.find(t=>t.team!==player.team&&t.lane==="mid"&&t.tier===1)!;
  player.position={...tower.position};
  player.health=110;
  for(const hero of s.heroes){hero.order={type:"idle"};hero.aiDecisionRemaining=999;}
  s.creeps=[];s.nextWaveAt=9999;
  // Preserve native tower selection/attacks but disable all other towers.
  for(const t of s.towers){t.attackCooldown=9999;}
  drainEvents(s);
  return {s,player,enemy,tower};
}

test("final blow is the lethal tower packet, not the earlier larger hero hit or hero-only kill credit",()=>{
  const {s,player,enemy,tower}=fixture();
  s.scheduledEffects.push({id:"meteor-fixture",kind:"meteor",executeAt:0,sourceId:enemy.id,sourceTeam:enemy.team,
    position:{...player.position},radius:10,damage:110,stunDuration:0});
  tower.targetId=player.id;tower.attackCooldown=0;tower.attackDamage=40;
  stepGame(s,FIXED_STEP_SECONDS);
  const events=drainEvents(s), hits=events.filter(e=>e.type==="damage"&&e.targetId===player.id);
  assert.equal(hits.length,2);
  assert.ok(hits[0].type==="damage"&&hits[1].type==="damage"&&hits[0].amount>hits[1].amount);
  assert.equal(hits[0].sourceId,enemy.id);assert.equal(hits[1].sourceId,tower.id);
  const death=events.find(e=>e.type==="death"&&e.entityId===player.id);
  assert.ok(death?.type==="death");assert.equal(death.killerId,undefined);
  assert.equal(player.alive,false);assert.equal(s.playerDeathSource,"中路外塔");
  for(const t of s.towers)t.attackCooldown=9999;
  for(let i=0;i<90;i++)stepGame(s,FIXED_STEP_SECONDS);
  assert.equal(player.alive,false);assert.equal(s.playerDeathSource,"中路外塔");
  for(let i=0;i<400;i++)stepGame(s,FIXED_STEP_SECONDS);
  assert.equal(player.alive,true);assert.equal(s.playerDeathSource,null);
  assert.equal(createGameState("ranger","new").playerDeathSource,null);
});

test("a completely shielded source does not become the readout; a delayed lethal packet does",()=>{
  const {s,player,enemy,tower}=fixture();
  player.health=5;
  player.statuses.push({type:"shield",remaining:3,magnitude:20,sourceId:player.id});
  tower.targetId=player.id;tower.attackCooldown=0;tower.attackDamage=10;
  stepGame(s,FIXED_STEP_SECONDS);
  const hit=drainEvents(s).find(e=>e.type==="damage"&&e.targetId===player.id);
  assert.ok(hit?.type==="damage");assert.equal(hit.amount,0);assert.equal(s.playerDeathSource,null);
  enemy.alive=false;enemy.health=0;enemy.respawnRemaining=100;
  s.scheduledEffects.push({id:"delayed",kind:"meteor",executeAt:s.time+FIXED_STEP_SECONDS,sourceId:enemy.id,sourceTeam:enemy.team,
    position:{...player.position},radius:10,damage:90,stunDuration:0});
  stepGame(s,FIXED_STEP_SECONDS);
  assert.equal(player.alive,false);assert.equal(s.playerDeathSource,enemy.name);
});

test("creep identity is retained after the source leaves the entity list; missing source has truthful fallback",()=>{
  const {s,player}=fixture();
  const original=createGameState("ranger","creep-source").creeps.find(c=>c.team!==player.team&&c.creepType==="ranged")!;
  const creep={...original,position:{...player.position},targetId:player.id,attackCooldown:0,attackDamage:100};
  s.creeps=[creep];player.health=1;
  stepGame(s,FIXED_STEP_SECONDS);
  assert.equal(player.alive,false);
  assert.equal(s.playerDeathSource,{top:"上路",mid:"中路",bottom:"下路"}[creep.lane]+"远程兵");
  s.creeps=[];stepGame(s,FIXED_STEP_SECONDS);assert.ok(s.playerDeathSource.endsWith("远程兵"));
  const other=fixture();other.player.health=1;
  other.s.scheduledEffects.push({id:"missing",kind:"meteor",executeAt:0,sourceId:"unavailable",sourceTeam:other.enemy.team,
    position:{...other.player.position},radius:10,damage:100,stunDuration:0});
  stepGame(other.s,FIXED_STEP_SECONDS);
  assert.equal(other.player.alive,false);assert.equal(other.s.playerDeathSource,"来源不明");
});
