import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS,CORE_POSITIONS} from "../app/game/engine";
import type {HeroClass} from "../app/game/types";
function fixture(klass:HeroClass="ranger",targetClass:HeroClass="guardian"){
  const state=createGameState("guardian",`r11-kite-${klass}-${targetClass}`);
  const hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass===klass)!;
  const target=state.heroes.find(h=>h.team!==hero.team&&h.heroClass===targetClass)!;
  for(const h of state.heroes){h.alive=h===hero||h===target;h.respawnRemaining=999;h.aiDecisionRemaining=999;h.order={type:"idle"};h.cooldowns={Q:999,W:999,E:999,R:999};h.attackCooldown=999;}
  for(const t of state.towers)t.alive=false;
  state.creeps=[];state.nextWaveAt=999;hero.position={x:1600,y:1100};
  const home=CORE_POSITIONS[hero.team],dx=hero.position.x-home.x,dy=hero.position.y-home.y,mag=Math.hypot(dx,dy);
  target.position={x:hero.position.x+dx/mag*95,y:hero.position.y+dy/mag*95};
  hero.aiState="fight";hero.order={type:"attack",targetId:target.id};hero.attackCooldown=.5;
  target.health=target.stats.maxHealth;drainEvents(state);return {state,hero,target};
}
const tick=(s:ReturnType<typeof createGameState>)=>stepGame(s,FIXED_STEP_SECONDS);
const separation=(a:{position:{x:number;y:number}},b:{position:{x:number;y:number}})=>Math.hypot(a.position.x-b.position.x,a.position.y-b.position.y);
test("ranged AI backs toward safety during native melee-target cooldown, still keeps attack order",()=>{
  for(const klass of ["ranger","arcanist"] as const){const {state,hero,target}=fixture(klass),start=separation(hero,target),pos={...hero.position};
    tick(state);assert.ok(separation(hero,target)>start);assert.ok(Math.hypot(hero.position.x-pos.x,hero.position.y-pos.y)<=hero.stats.moveSpeed*FIXED_STEP_SECONDS+1e-6);assert.deepEqual(hero.order,{type:"attack",targetId:target.id});
    assert.ok(!drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id));
    for(let i=0;i<30;i++)tick(state);
    assert.ok(separation(hero,target)<=hero.stats.attackRange+hero.radius+target.radius);assert.ok(drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===target.id));
  }
});
test("when a shot is ready, ranged AI attacks at the existing position and uses normal cooldown",()=>{
  const {state,hero,target}=fixture(),pos={...hero.position};hero.attackCooldown=0;
  tick(state);const attacks=drainEvents(state).filter(e=>e.type==="attack"&&e.sourceId===hero.id);assert.equal(attacks.length,1);assert.deepEqual(hero.position,pos);assert.ok(hero.attackCooldown>0);assert.ok(target.health<target.stats.maxHealth);
});
test("ranged AI will not back-step into an enemy tower, toward enemy base, or toward a nearby threat",()=>{
  const a=fixture(),tower=a.state.towers.find(t=>t.team!==a.hero.team)!;
  const dx=a.hero.position.x-a.target.position.x,dy=a.hero.position.y-a.target.position.y,d=Math.hypot(dx,dy);
  tower.alive=true;tower.attackCooldown=999;tower.position={x:a.hero.position.x+dx/d*(tower.attackRange+a.hero.radius+2),y:a.hero.position.y+dy/d*(tower.attackRange+a.hero.radius+2)};
  const pos={...a.hero.position};tick(a.state);assert.deepEqual(a.hero.position,pos);
  const b=fixture();b.target.position={x:2*b.hero.position.x-b.target.position.x,y:2*b.hero.position.y-b.target.position.y};const bp={...b.hero.position};tick(b.state);assert.deepEqual(b.hero.position,bp);
  const c=fixture(),threat=c.state.heroes.find(h=>!h.alive&&h.team!==c.hero.team)!;threat.alive=true;threat.aiDecisionRemaining=999;threat.order={type:"idle"};threat.attackCooldown=999;const vx=c.hero.position.x-c.target.position.x,vy=c.hero.position.y-c.target.position.y,m=Math.hypot(vx,vy);threat.position={x:c.hero.position.x+vx/m*70,y:c.hero.position.y+vy/m*70};const cp={...c.hero.position};tick(c.state);assert.deepEqual(c.hero.position,cp);
});
test("kiting never changes melee, ranged opponents, human orders, stun or objective/retreat state",()=>{
  const cases=[fixture("guardian"),fixture("ranger","arcanist"),fixture(),fixture(),fixture(),fixture()];
  cases[2].hero.isPlayer=true;cases[3].hero.statuses=[{type:"stun",remaining:1,magnitude:1,sourceId:cases[3].target.id}];cases[4].hero.aiState="defend-core";cases[5].hero.aiState="retreat";
  for(const f of cases){const pos={...f.hero.position};tick(f.state);assert.deepEqual(f.hero.position,pos);}
});
