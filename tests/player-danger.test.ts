import assert from "node:assert/strict";
import test from "node:test";
import {castAbility,createGameState,drainEvents,FIXED_STEP_SECONDS,issueMove,stepGame} from "../app/game/engine";
import {meteorExitLabel,playerMeteorThreats} from "../app/game/player-danger";

function fixture(){
  const state=createGameState("ranger","hostile-meteor-threat");
  const player=state.heroes.find(h=>h.isPlayer)!;
  const caster=state.heroes.find(h=>h.team!==player.team&&h.heroClass==="arcanist")!;
  const ally=state.heroes.find(h=>h.team===player.team&&!h.isPlayer)!;
  const enemyAlly=state.heroes.find(h=>h.team===caster.team&&h.id!==caster.id)!;
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};h.position={x:3000,y:2100};}
  for(const t of state.towers)t.alive=false;
  state.creeps=[];state.nextWaveAt=9999;
  player.position={x:1800,y:1000};ally.position={x:1650,y:1000};
  caster.position={x:1500,y:1000};enemyAlly.position={x:1520,y:1080};
  caster.aiDecisionRemaining=0;caster.mana=caster.stats.maxMana;
  drainEvents(state);stepGame(state,FIXED_STEP_SECONDS);
  const events=drainEvents(state);
  assert.ok(events.some(e=>e.type==="cast"&&e.heroId===caster.id&&e.slot==="R"));
  assert.equal(state.scheduledEffects.length,1);
  return {state,player,caster};
}

test("real hostile meteor pending danger matches authoritative range and actual moving escape versus impact",()=>{
  const {state,player,caster}=fixture();
  const effect=state.scheduledEffects[0],start=structuredClone(state);
  const warning=playerMeteorThreats(state)[0];
  assert.equal(warning.id,effect.id);assert.equal(warning.sourceName,caster.name);
  assert.equal(warning.centerRadius,effect.radius+player.radius);
  assert.equal(warning.remaining,effect.executeAt-state.time);
  assert.equal(warning.exitDistance,warning.centerRadius-150);
  assert.deepEqual(state,start,"read-only; no implicit command or damage");
  const stay=structuredClone(state),escape=structuredClone(state);
  assert.equal(issueMove(escape,{x:2400,y:1000}).ok,true);
  let leftBeforeImpact=false;
  for(let i=0;i<31;i++){
    stepGame(stay,FIXED_STEP_SECONDS);stepGame(escape,FIXED_STEP_SECONDS);
    if(escape.time<effect.executeAt&&playerMeteorThreats(escape).length===0)leftBeforeImpact=true;
  }
  const stayed=drainEvents(stay),moved=drainEvents(escape);
  assert.ok(leftBeforeImpact);
  const stayImpact=stayed.find(e=>e.type==="abilityImpact"&&e.sourceId===caster.id);
  const moveImpact=moved.find(e=>e.type==="abilityImpact"&&e.sourceId===caster.id);
  assert.ok(stayImpact&&moveImpact);
  assert.ok(stayed.some(e=>e.type==="damage"&&e.tick===stayImpact.tick&&e.sourceId===caster.id&&e.targetId===player.id&&e.amount>0));
  assert.ok(!moved.some(e=>e.type==="damage"&&e.tick===moveImpact.tick&&e.damageType==="magic"&&e.sourceId===caster.id&&e.targetId===player.id));
  assert.deepEqual(playerMeteorThreats(stay),[]);assert.deepEqual(playerMeteorThreats(escape),[]);
});

test("danger includes collision boundary, excludes friendly or settled impacts, and survives a dead caster only while pending",()=>{
  const {state,player,caster}=fixture();const effect=state.scheduledEffects[0],r=effect.radius+player.radius;
  player.position={x:effect.position.x+r,y:effect.position.y};
  assert.equal(playerMeteorThreats(state).length,1);assert.equal(playerMeteorThreats(state)[0].exitDistance,0);assert.equal(meteorExitLabel(0),"1");
  player.position.x+=.001;assert.deepEqual(playerMeteorThreats(state),[]);
  player.position={...effect.position};caster.alive=false;
  assert.equal(playerMeteorThreats(state).length,1);
  state.scheduledEffects.push({...effect,id:"later",executeAt:effect.executeAt+.5});
  state.scheduledEffects.push({...effect,id:"friendly",sourceTeam:player.team});
  assert.deepEqual(playerMeteorThreats(state).map(x=>x.id),[effect.id,"later"]);
  player.alive=false;assert.deepEqual(playerMeteorThreats(state),[]);
  player.alive=true;state.status="victory";assert.deepEqual(playerMeteorThreats(state),[]);
  const friendly=createGameState("arcanist","friendly-meteor");
  const local=friendly.heroes.find(h=>h.isPlayer)!;
  assert.ok(castAbility(friendly,"R",local.position).ok);
  assert.equal(friendly.scheduledEffects.length,1);assert.deepEqual(playerMeteorThreats(friendly),[]);
});
