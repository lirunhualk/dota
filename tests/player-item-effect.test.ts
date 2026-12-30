import assert from "node:assert/strict";
import test from "node:test";
import {buyItem,createGameState,drainEvents,previewPlayerItemEffect,previewPlayerPurchase,stepGame,SHOP_ITEMS,MAX_INVENTORY_SLOTS} from "../app/game/engine";
import type {HeroClass,ShopItemId} from "../app/game/types";

test("every class and equipment preview matches actual native purchase, including duplicates and resource refill",()=>{
  const items=Object.keys(SHOP_ITEMS) as ShopItemId[];
  for(const klass of ["guardian","ranger","arcanist"] as HeroClass[])for(const id of items.filter(id=>id!=="renewal_tonic")){
    const state=createGameState(klass,"r39-preview"),hero=state.heroes.find(h=>h.isPlayer)!;
    hero.gold=10000;hero.health=hero.health*.6;hero.mana=hero.mana*.55;
    for(let n=0;n<MAX_INVENTORY_SLOTS;n++){
      const before=structuredClone(state),p=previewPlayerItemEffect(state,id)!;
      assert.equal(p.kind,"equipment");assert.deepEqual(p.statsBefore,hero.stats);
      assert.deepEqual(p.eligibility,previewPlayerPurchase(state,id));
      assert.deepEqual(state,before,"hypothetical item mutated real state");
      const result=buyItem(state,id);assert.ok(result.ok);
      assert.deepEqual(hero.stats,p.statsAfter);
      assert.equal(hero.health-p.healthBefore,p.healthGain);
      assert.equal(hero.mana-p.manaBefore,p.manaGain);
      assert.equal(p.healthAfter,hero.health);assert.equal(p.manaAfter,hero.mana);
      assert.equal(before.heroes.find(h=>h.isPlayer)!.gold-hero.gold,SHOP_ITEMS[id].cost);
      assert.equal(hero.inventory.length,n+1);
    }
    assert.equal(previewPlayerItemEffect(state,id),null,"no seventh slot projection");
    assert.ok(previewPlayerItemEffect(state,"renewal_tonic"),"consumables remain legal with full inventory");
  }
});

test("natural Ranger repeated gloves exact interval and full-health potion zero match unchanged actual gold expenditure",()=>{
  const state=createGameState("ranger",20260728),hero=state.heroes.find(h=>h.isPlayer)!;
  const p=previewPlayerItemEffect(state,"renewal_tonic")!;
  assert.equal(p.kind,"heal");assert.equal(p.healthGain,0);assert.equal(p.healthBefore,660);assert.equal(p.healthAfter,660);
  assert.equal(buyItem(state,"renewal_tonic").ok,true);assert.equal(hero.gold,525);assert.equal(hero.health,660);assert.equal(hero.inventory.length,0);
  const first=previewPlayerItemEffect(state,"swift_gloves")!;
  assert.equal(first.statsBefore.attackInterval,1.08);assert.ok(Math.abs(first.statsAfter.attackInterval-1.08/1.22)<1e-12);
  assert.ok(buyItem(state,"swift_gloves").ok);
  const blocked=previewPlayerItemEffect(state,"swift_gloves")!;
  assert.equal(blocked.eligibility.ok,false);
  while(hero.gold<510&&state.status==="playing"&&hero.alive){stepGame(state,1);drainEvents(state);}
  const second=previewPlayerItemEffect(state,"swift_gloves")!;
  assert.equal(second.eligibility.ok,true);assert.ok(Math.abs(second.statsAfter.attackInterval-.75)<1e-12);
  assert.ok(buyItem(state,"swift_gloves").ok);assert.equal(hero.stats.attackInterval,second.statsAfter.attackInterval);
});

test("actual healing projection reflects cap, zero and partially missing health without purchase or event",()=>{
  const state=createGameState("ranger",20260728),hero=state.heroes.find(h=>h.isPlayer)!;
  hero.gold=10000;
  for(const missing of [0,0.25,128.3223,300,428.3223]){
    hero.health=hero.stats.maxHealth-missing;
    const before=structuredClone(state),p=previewPlayerItemEffect(state,"renewal_tonic")!;
    assert.equal(p.kind,"heal");assert.ok(Math.abs(p.healthGain-Math.min(300,missing))<1e-9);
    assert.deepEqual(state,before);assert.ok(buyItem(state,"renewal_tonic").ok);
    assert.equal(hero.health,p.healthAfter);
    assert.equal(hero.inventory.length,0);
  }
  hero.gold=0;const blocked=previewPlayerItemEffect(state,"renewal_tonic")!;
  assert.equal(blocked.eligibility.ok,false);assert.equal(blocked.eligibility.reason,"金币不足");
  hero.position={x:1500,y:1100};
  assert.equal(previewPlayerItemEffect(state,"ironwood_blade")?.eligibility.reason,"必须在己方基地商店范围内购买");
  hero.alive=false;assert.equal(previewPlayerItemEffect(state,"renewal_tonic"),null);
  hero.alive=true;state.status="defeat";assert.equal(previewPlayerItemEffect(state,"renewal_tonic"),null);
});
