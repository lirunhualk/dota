import assert from "node:assert/strict";
import test from "node:test";
import type {GameEvent} from "../app/game/types";
import {playerHealReceiptUpdate,recentPlayerHeal,playerHealLabel} from "../app/player-heal-receipt";
const own="own", other="other";
const heal=(targetId:string,amount:number,at=10):GameEvent=>({type:"heal",targetId,amount,at,tick:300});
test("own positive native healing only; latest receipt replaces earlier, no passive or enemy",()=>{
  assert.equal(playerHealReceiptUpdate([heal(other,20),heal(own,0),heal(own,-1),heal(own,NaN)],own),undefined);
  assert.deepEqual(playerHealReceiptUpdate([heal(own,7.92),heal(other,12),heal(own,6.4,10.1)],own),{amount:6.4,at:10.1});
  assert.equal(playerHealLabel(7.92),"+8");
  assert.equal(playerHealLabel(.01),"+<1");
});
test("game-time expiry and own death/respawn clear; no future or terminal receipt",()=>{
  const r={amount:7.92,at:10};
  assert.equal(recentPlayerHeal(r,10,true,true),r);
  assert.equal(recentPlayerHeal(r,11.19,true,true),r);
  assert.equal(recentPlayerHeal(r,11.2,true,true),null);
  assert.equal(recentPlayerHeal(r,9.99,true,true),null);
  assert.equal(recentPlayerHeal(r,10,false,true),null);
  assert.equal(recentPlayerHeal(r,10,true,false),null);
  assert.equal(playerHealReceiptUpdate([heal(own,7.92),{type:"death",entityId:own,entityKind:"hero",tick:301,at:10.03}],own),null);
  assert.equal(playerHealReceiptUpdate([heal(own,7.92),{type:"respawn",heroId:own,tick:301,at:10.03}],own),null);
  assert.deepEqual(playerHealReceiptUpdate([{type:"death",entityId:own,entityKind:"hero",tick:300,at:10},{type:"respawn",heroId:own,tick:301,at:10.03},heal(own,3,10.04)],own),{amount:3,at:10.04});
});
