import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,FIXED_STEP_SECONDS,issueAttack,stepGame} from "../app/game/engine";
import {coreObjective} from "../app/game/core-objectives";
import type { Lane } from "../app/game/types";

function fixture(){
  const state=createGameState("guardian","core-objectives");
  const player=state.heroes.find(hero=>hero.isPlayer)!;
  const enemy=state.cores.find(core=>core.team!==player.team)!;
  for(const hero of state.heroes){hero.aiDecisionRemaining=999;hero.order={type:"idle"};}
  for(const tower of state.towers)tower.attackCooldown=999;
  state.creeps=[];state.nextWaveAt=9999;
  player.stats.attackDamage=1_000_000;
  function destroyTower(lane:Lane,tier:1|2){
    const tower=state.towers.find(tower=>tower.team===enemy.team&&tower.lane===lane&&tower.tier===tier)!;
    player.position={...tower.position};player.attackCooldown=0;tower.health=1;
    assert.equal(issueAttack(state,tower.id).ok,true);
    stepGame(state,FIXED_STEP_SECONDS);
    assert.equal(tower.alive,false);
    return drainEvents(state);
  }
  return {state,player,enemy,destroyTower};
}

test("objective status follows actual native outer and inner tower destruction, not total tower count",()=>{
  const {state,player,enemy,destroyTower}=fixture();
  assert.equal(coreObjective(state,enemy.team).status,"shielded");
  assert.equal(coreObjective(state,player.team).status,"shielded");
  const outer=destroyTower("mid",1);
  assert.ok(outer.some(event=>event.type==="towerDestroyed"&&event.tier===1));
  assert.equal(coreObjective(state,enemy.team).status,"shielded");
  assert.deepEqual(coreObjective(state,enemy.team).openLanes,[]);
  const first=destroyTower("mid",2);
  assert.ok(first.some(event=>event.type==="coreExposed"&&event.team===enemy.team));
  assert.equal(coreObjective(state,enemy.team).status,"exposed");
  assert.equal(coreObjective(state,enemy.team).label,"可攻·中");
  assert.deepEqual(coreObjective(state,enemy.team).openLanes,["mid"]);
  assert.equal(coreObjective(state,player.team).status,"shielded");
  destroyTower("top",2);
  assert.deepEqual(coreObjective(state,enemy.team).openLanes,["top","mid"]);
  assert.equal(coreObjective(state,enemy.team).label,"可攻·上中");
  const before=structuredClone(state);
  assert.match(coreObjective(state,enemy.team).description,/上路、中路/);
  assert.deepEqual(state,before);
  player.position={...enemy.position};player.attackCooldown=0;enemy.health=1;
  assert.equal(issueAttack(state,enemy.id).ok,true);
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(enemy.alive,false);
  assert.equal(coreObjective(state,enemy.team).status,"destroyed");
  assert.equal(coreObjective(state,enemy.team).label,"核心已毁");
});

test("shield flag is authoritative; absence or inconsistent data cannot invent a route",()=>{
  const {state,enemy}=fixture();
  state.towers=state.towers.filter(tower=>!(tower.team===enemy.team&&tower.tier===2&&tower.lane==="bottom"));
  assert.equal(coreObjective(state,enemy.team).status,"shielded");
  assert.deepEqual(coreObjective(state,enemy.team).openLanes,[]);
  enemy.shielded=false;
  assert.equal(coreObjective(state,enemy.team).label,"核心可攻");
  assert.deepEqual(coreObjective(state,enemy.team).openLanes,[]);
  state.cores=state.cores.filter(core=>core!==enemy);
  assert.equal(coreObjective(state,enemy.team).status,"unknown");
});
