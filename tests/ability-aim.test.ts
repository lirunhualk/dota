import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,previewPlayerAbility} from "../app/game/engine";
import {abilityPointerTarget,previewAbilityAtPoint} from "../app/game/render";
import type {HeroClass,Vec2} from "../app/game/types";

const fixture=(heroClass:HeroClass)=>{
  const state=createGameState(heroClass,"ability-aim");
  const hero=state.heroes.find(h=>h.isPlayer)!;
  hero.position={x:1300,y:1100};
  for(const h of state.heroes)if(h!==hero){h.alive=false;h.respawnRemaining=999;}
  for(const c of state.creeps)c.alive=false;
  for(const t of state.towers)t.alive=false;
  drainEvents(state);
  return {state,hero};
};
const at=(position:Vec2,dx:number,dy=0)=>({x:position.x+dx,y:position.y+dy});

test("out-of-range point preview and cast agree; no projected legal position or resource spend",()=>{
  const {state,hero}=fixture("ranger");
  const far=at(hero.position,300.02),before=JSON.stringify(state),mana=hero.mana;
  const p=previewAbilityAtPoint(state,"E",far)!;
  assert.equal(JSON.stringify(state),before);
  assert.equal(p.valid,false);assert.equal(p.reason,"目标位置超出施法距离");
  assert.deepEqual(p.position,far);assert.equal(p.range,300);
  assert.equal(castAbility(state,"E",far).reason,p.reason);
  assert.equal(hero.mana,mana);assert.equal(hero.cooldowns.E,0);
  const close=at(hero.position,300);
  const valid=previewAbilityAtPoint(state,"E",close)!;assert.ok(valid.valid);
  assert.deepEqual(valid.position,close);assert.equal(castAbility(state,"E",close).ok,true);
  assert.deepEqual(hero.position,valid.position);assert.ok(hero.mana<mana&&hero.cooldowns.E>0);
});

test("pointer preview draws full actual Ranger Q ray and native attack hits beyond the click",()=>{
  const {state,hero}=fixture("ranger");
  const enemy=state.creeps.find(c=>c.team!==hero.team)!;
  enemy.alive=true;enemy.position=at(hero.position,650,0);enemy.health=600;
  const click=at(hero.position,90),before=JSON.stringify(state),p=previewAbilityAtPoint(state,"Q",click)!;
  assert.ok(p.valid);assert.deepEqual(p.position,click);
  assert.deepEqual(p.beamEnd,at(hero.position,720));assert.equal(p.radius,55);
  assert.equal(JSON.stringify(state),before);
  assert.ok(castAbility(state,"Q",click).ok);
  assert.ok(drainEvents(state).some(e=>e.type==="damage"&&e.sourceId===hero.id&&e.targetId===enemy.id));
  assert.ok(enemy.health<600);
});

test("unit preview snaps to the actual enemy center and includes its radius; buildings are not spell targets",()=>{
  const {state,hero}=fixture("arcanist");
  const enemy=state.creeps.find(c=>c.team!==hero.team)!;
  enemy.alive=true;enemy.health=500;enemy.position=at(hero.position,560+enemy.radius);
  const cursor=at(enemy.position,0,20);
  const p=previewAbilityAtPoint(state,"Q",cursor)!;
  assert.ok(p.valid);assert.equal(p.targetId,enemy.id);
  assert.equal(p.range,560+enemy.radius);assert.deepEqual(p.position,enemy.position);
  assert.equal(abilityPointerTarget(state,"Q",cursor),enemy.id);
  enemy.position.x+=.02;
  const q=previewAbilityAtPoint(state,"Q",enemy.position)!;assert.equal(q.valid,false);
  assert.equal(q.reason,castAbility(state,"Q",enemy.id).reason);
  enemy.position.x-=.02;assert.ok(castAbility(state,"Q",enemy.id).ok);
  hero.cooldowns.Q=0;
  const tower=state.towers.find(t=>t.team!==hero.team)!;tower.alive=true;tower.position=at(hero.position,100);
  assert.equal(abilityPointerTarget(state,"Q",tower.position),undefined);
  assert.equal(previewAbilityAtPoint(state,"Q",tower.position)?.reason,"需要选择一个敌方单位");
});

test("point preview follows native map clamping and readiness, without mutating state",()=>{
  const {state,hero}=fixture("arcanist");
  hero.position={x:50,y:50};
  const boundary={x:0,y:0};
  const p=previewAbilityAtPoint(state,"E",boundary)!;
  assert.deepEqual(p.position,{x:24,y:24});assert.ok(p.valid);
  assert.ok(castAbility(state,"E",boundary).ok);assert.deepEqual(hero.position,p.position);
  const pos=at(hero.position,100),prior=JSON.stringify(state);
  assert.equal(previewPlayerAbility(state,"E",pos)?.reason,"技能尚未冷却");
  assert.equal(JSON.stringify(state),prior);
  hero.cooldowns.E=0;hero.mana=0;
  assert.equal(previewPlayerAbility(state,"E",pos)?.reason,"法力不足");
  hero.statuses=[{type:"stun",remaining:1,magnitude:1,sourceId:"fixture"}];
  assert.equal(previewPlayerAbility(state,"E",pos)?.reason,"英雄正在被控制");
  assert.equal(previewPlayerAbility(state,"E",pos)?.reason,castAbility(state,"E",pos).reason);
  hero.alive=false;assert.equal(previewPlayerAbility(state,"E",pos)?.reason,"英雄尚未复活");
});
