import assert from "node:assert/strict";
import test from "node:test";
import {buyItem,createGameState,drainEvents,previewPlayerPurchase,previewPlayerShop,returnPlayerToShop,stopHero,stepGame,FIXED_STEP_SECONDS,CORE_POSITIONS,SHOP_RADIUS,SHOP_ITEMS,MAX_INVENTORY_SLOTS} from "../app/game/engine";
import type {ShopItemId} from "../app/game/types";

function fixture(){
  const state=createGameState("ranger","player-shop");
  const player=state.heroes.find(h=>h.isPlayer)!;
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};}
  for(const tower of state.towers)tower.attackCooldown=999;
  state.creeps=[];state.nextWaveAt=9999;
  drainEvents(state);
  return {state,player,home:CORE_POSITIONS[player.team]};
}

test("shop preview and actual purchase share exact priority, inclusive range and consumable capacity",()=>{
  const {state,player,home}=fixture();
  const item=SHOP_ITEMS.ironwood_blade;
  const compare=(itemId:ShopItemId,expected:boolean,reason?:string)=>{
    const before=structuredClone(state),preview=previewPlayerPurchase(state,itemId);
    assert.deepEqual(state,before,"preview changes no state/events");
    assert.equal(preview.ok,expected);assert.equal(preview.reason,reason);
    const actual=buyItem(structuredClone(state),itemId);
    assert.deepEqual(actual,preview);
  };
  player.gold=2000;player.position={x:home.x+SHOP_RADIUS,y:home.y};
  assert.deepEqual(previewPlayerShop(state),{status:"in-range",distanceOutside:0});
  compare(item.id,true);
  player.position.x+=.25;
  assert.equal(previewPlayerShop(state).status,"out-of-range");
  assert.ok(Math.abs(previewPlayerShop(state).distanceOutside-.25)<1e-8);
  compare(item.id,false,"必须在己方基地商店范围内购买");
  player.position={...home};player.gold=0;
  compare(item.id,false,"金币不足");
  player.gold=2000;player.inventory=Array(MAX_INVENTORY_SLOTS).fill(item.id);
  compare(item.id,false,"物品栏已满");compare("renewal_tonic",true);
  const gold=player.gold;assert.equal(buyItem(state,"renewal_tonic").ok,true);
  assert.equal(player.gold,gold-SHOP_ITEMS.renewal_tonic.cost);assert.equal(player.inventory.length,MAX_INVENTORY_SLOTS);
  player.alive=false;assert.equal(previewPlayerShop(state).status,"dead");
  compare(item.id,false,"死亡时无法购物");compare("__proto__" as ShopItemId,false,"未知物品");
  state.status="defeat";assert.equal(previewPlayerShop(state).status,"unavailable");
  compare(item.id,false,"比赛已经结束");
});

test("explicit return is an ordinary cancelable move and never teleports, buys, or changes shop access prematurely",()=>{
  const {state,player,home}=fixture();
  player.position={x:home.x+SHOP_RADIUS+200,y:home.y};
  const start={...player.position},gold=player.gold,inventory=[...player.inventory];
  assert.equal(previewPlayerShop(state).status,"out-of-range");
  assert.equal(returnPlayerToShop(state).ok,true);
  assert.deepEqual(player.order,{type:"move",destination:home});
  assert.deepEqual(player.position,start);
  assert.equal(player.gold,gold);assert.deepEqual(player.inventory,inventory);
  assert.equal(stopHero(state).ok,true);assert.equal(player.order.type,"idle");
  assert.equal(returnPlayerToShop(state).ok,true);
  for(let i=0;i<300&&previewPlayerShop(state).status!=="in-range";i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(previewPlayerShop(state).status,"in-range");
  assert.deepEqual(player.inventory,inventory);assert.ok(!drainEvents(state).some(e=>e.type==="purchase"&&e.heroId===player.id));
  assert.deepEqual(previewPlayerPurchase(state,"renewal_tonic"),{ok:true});
  player.alive=false;
  assert.equal(returnPlayerToShop(state).ok,false);
  state.status="defeat";assert.equal(returnPlayerToShop(state).ok,false);
});
