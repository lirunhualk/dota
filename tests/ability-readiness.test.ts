import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,issueMove,previewPlayerAbility,previewPlayerAbilityReadiness,returnPlayerToShop,stepGame} from "../app/game/engine";
import {HERO_CLASSES} from "../app/game/config";
import type {AbilitySlot,HeroClass} from "../app/game/types";

test("fixed natural Guardian drains 330 mana, cooldown clears but real resource refusal remains, fountain restores castability",()=>{
  const state=createGameState("guardian",20260728),hero=state.heroes.find(h=>h.isPlayer)!;
  while(state.tick<150){
    if(state.tick===30)assert.ok(issueMove(state,{x:705.8823529411765,y:1595.774647887324}).ok);
    stepGame(state,1/30);drainEvents(state);
  }
  assert.equal(hero.mana,330);
  for(const slot of ["Q","W","E","R"] as const){
    const ability=HERO_CLASSES.guardian.abilities[slot],before=structuredClone(state);
    const ready=previewPlayerAbilityReadiness(state,slot)!;
    assert.equal(ready.status,"ready");assert.equal(ready.manaCost,ability.manaCost);
    assert.deepEqual(state,before);
    const mana:number=hero.mana,target=ability.targetMode==="point"?{x:hero.position.x+50,y:hero.position.y+20}:undefined;
    assert.ok(castAbility(state,slot,target).ok);
    assert.equal(mana-hero.mana,ready.manaCost);
    assert.equal(previewPlayerAbilityReadiness(state,slot)?.status,"cooldown");
  }
  assert.equal(hero.mana,0);
  while(state.tick<306){stepGame(state,1/30);drainEvents(state);}
  const s=previewPlayerAbilityReadiness(state,"Q")!;
  assert.equal(s.status,"mana");assert.equal(s.cooldown,0);assert.equal(s.reason,"法力不足");
  assert.ok(Math.abs(s.manaShortage-52.72)<1e-8);
  for(const slot of ["W","E","R"] as const){
    const waiting=previewPlayerAbilityReadiness(state,slot)!;assert.equal(waiting.status,"cooldown");assert.ok(waiting.manaShortage>0);
  }
  const mana:number=hero.mana,target={x:hero.position.x+50,y:hero.position.y+20};
  assert.equal(castAbility(state,"Q",target).reason,s.reason);assert.equal(hero.mana,mana);
  assert.ok(returnPlayerToShop(state).ok);
  for(let i=0;i<15&&hero.mana<60;i++)stepGame(state,1);
  assert.ok(hero.mana>=60);
  assert.equal(previewPlayerAbilityReadiness(state,"Q")?.status,"ready");
  const regained=hero.mana;
  assert.ok(castAbility(state,"Q",{x:hero.position.x+50,y:hero.position.y+20}).ok);
  assert.equal(regained-hero.mana,60);
});

test("native readiness priority is exact for all classes and slots; preview never changes state or targets",()=>{
  for(const klass of ["guardian","ranger","arcanist"] as HeroClass[])for(const slot of ["Q","W","E","R"] as AbilitySlot[]){
    const state=createGameState(klass,"r40-readiness"),hero=state.heroes.find(h=>h.isPlayer)!;
    const ability=HERO_CLASSES[klass].abilities[slot],enemy=state.heroes.find(h=>h.team!==hero.team)!;
    enemy.position={x:hero.position.x+50,y:hero.position.y};
    const target=ability.targetMode==="unit"?enemy.id:ability.targetMode==="point"?enemy.position:undefined;
    const compare=(status:string,reason:string)=>{
      const before=structuredClone(state),r=previewPlayerAbilityReadiness(state,slot)!;
      assert.equal(r.status,status);assert.equal(r.reason,reason);assert.equal(r.ready,false);
      assert.deepEqual(state,before);
      const preview=previewPlayerAbility(state,slot,target);assert.equal(preview?.reason,reason);
      assert.equal(castAbility(structuredClone(state),slot,target).reason,reason);
    };
    hero.mana=0;hero.cooldowns[slot]=2;
    hero.statuses.push({type:"stun",remaining:1,magnitude:1,sourceId:enemy.id});
    hero.alive=false;state.status="defeat";
    compare("ended","比赛已经结束");state.status="playing";
    compare("dead","英雄尚未复活");hero.alive=true;
    compare("stunned","英雄正在被控制");hero.statuses=[];
    compare("cooldown","技能尚未冷却");hero.cooldowns[slot]=0;
    compare("mana","法力不足");hero.mana=ability.manaCost;
    const before=structuredClone(state),r=previewPlayerAbilityReadiness(state,slot)!;
    assert.equal(r.status,"ready");assert.equal(r.ready,true);assert.equal(r.manaShortage,0);assert.deepEqual(state,before);
    assert.ok(castAbility(state,slot,target).ok);assert.equal(hero.mana,0);
  }
});

test("ready means resources and cooldown only, never that a particular ground or unit target is legal",()=>{
  const state=createGameState("ranger","r40-target"),hero=state.heroes.find(h=>h.isPlayer)!;
  assert.equal(previewPlayerAbilityReadiness(state,"Q")?.ready,true);
  const p=previewPlayerAbility(state,"Q",{x:hero.position.x+1000,y:hero.position.y});
  assert.equal(p?.valid,false);assert.equal(p?.reason,"目标位置超出施法距离");
  assert.equal(previewPlayerAbilityReadiness(state,"x" as AbilitySlot),null);
});
