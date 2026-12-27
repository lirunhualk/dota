import assert from "node:assert/strict";
import test from "node:test";
import { createGameState, issueAttack, issueAttackMove, issueMove, stopHero, applyPlayerCommand,
  stepGame, drainEvents, FIXED_STEP_SECONDS } from "../app/game/engine";
import { MAP_WIDTH, MAP_HEIGHT } from "../app/game/config";

function fixture(){
  const state=createGameState("ranger","attack-move-fixture");
  const hero=state.heroes.find(h=>h.isPlayer)!;
  const enemies=state.heroes.filter(h=>h.team!==hero.team);
  state.creeps=[];state.nextWaveAt=900;
  for(const h of state.heroes){
    if(!h.isPlayer){h.aiDecisionRemaining=1000;h.order={type:"idle"};h.position={x:3000,y:100};}
  }
  for(const tower of state.towers){tower.attackCooldown=1000;if(tower.team!==hero.team)tower.position={x:3000,y:100};}
  hero.position={x:1000,y:1000};hero.attackCooldown=0;
  drainEvents(state);
  return {state,hero,enemies};
}
const tick=(state:ReturnType<typeof createGameState>)=>stepGame(state,FIXED_STEP_SECONDS);

test("attack-move engages the nearest real in-range target then continues after kill; no chasing outside actual range",()=>{
  const {state,hero,enemies}=fixture(),[near,far]=enemies;
  near.position={x:1100,y:1000};near.health=1;
  far.position={x:1250,y:1000};
  const destination={x:1800,y:1000},start={...hero.position};
  assert.deepEqual(issueAttackMove(state,destination),{ok:true});
  tick(state);
  assert.equal(near.alive,false);
  assert.deepEqual(hero.position,start);
  assert.equal(hero.order.type,"attackMove");assert.deepEqual(hero.order.destination,destination);
  assert.ok(drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===near.id));
  tick(state);
  assert.equal(hero.order.targetId,far.id);assert.deepEqual(hero.position,start);
  // Flee outside actual range in the opposite direction. The player must
  // resume the original route instead of pursuing that enemy.
  far.position={x:50,y:1000};
  tick(state);
  assert.equal(hero.order.targetId,undefined);
  assert.ok(hero.position.x>start.x);assert.equal(hero.position.y,start.y);
  for(let i=0;i<300;i++)tick(state);
  assert.deepEqual(hero.position,destination);assert.equal(hero.order.type,"idle");
});

test("attack-move preserves current legal target even if another enemy enters nearer, but switches once it leaves",()=>{
  const {state,hero,enemies}=fixture();const [first,second]=enemies;
  first.position={x:1200,y:1000};second.position={x:1300,y:1000};
  issueAttackMove(state,{x:1900,y:1000});tick(state);
  assert.equal(hero.order.targetId,first.id);
  second.position={x:1050,y:1000};tick(state);
  assert.equal(hero.order.targetId,first.id,"do not jitter between live targets");
  first.position={x:10,y:1000};tick(state);
  assert.equal(hero.order.targetId,second.id);
});

test("shielded enemy core is never an attack-move target; ordinary right-click movement ignores in-range threats",()=>{
  const {state,hero,enemies}=fixture();
  const core=state.cores.find(c=>c.team!==hero.team)!;
  hero.position={x:1500,y:1000};core.position={x:1600,y:1000};core.shielded=true;
  for(const tower of state.towers)if(tower.team!==hero.team)tower.position={x:3000,y:100};
  issueAttackMove(state,{x:1700,y:1000});tick(state);
  assert.equal(hero.order.targetId,undefined);assert.ok(hero.position.x>1500);
  assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===core.id));
  core.shielded=false;tick(state);
  assert.equal(hero.order.targetId,core.id);
  const hp=core.health,enemy=enemies[0];enemy.position={x:hero.position.x+50,y:hero.position.y};
  const before=hero.position.x;hero.attackCooldown=0;drainEvents(state);
  issueMove(state,{x:1200,y:1000});tick(state);
  assert.equal(hero.order.type,"move");assert.ok(hero.position.x<before);
  assert.equal(core.health,hp);assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id));
  assert.equal(stopHero(state).ok,true);assert.equal(hero.order.type,"idle");
});

test("attack-move command rejects invalid input, clamps map bounds, and can be replaced by direct attack or stop",()=>{
  const {state,hero,enemies}=fixture(),enemy=enemies[0];
  enemy.position={x:1200,y:1000};
  assert.ok(applyPlayerCommand(state,{type:"attackMove",position:{x:MAP_WIDTH+50,y:-70}}).ok);
  assert.deepEqual(hero.order.destination,{x:MAP_WIDTH-24,y:24});
  const order=structuredClone(hero.order);
  assert.equal(issueAttackMove(state,{x:Number.NaN,y:100}).ok,false);assert.deepEqual(hero.order,order);
  assert.equal(issueAttack(state,enemy.id).ok,true);assert.deepEqual(hero.order,{type:"attack",targetId:enemy.id});
  assert.equal(stopHero(state).ok,true);assert.deepEqual(hero.order,{type:"idle"});
  hero.alive=false;assert.equal(issueAttackMove(state,{x:5,y:5}).ok,false);
  hero.alive=true;state.status="victory";assert.equal(issueAttackMove(state,{x:5,y:5}).ok,false);
  assert.deepEqual(hero.order,{type:"idle"});
});
