/** Six fixed, paired 12-minute native match windows, both AI teams receive
 * the candidate. Controlled retreat proof and natural no-regression screens.
 * No claim of overall player win rate or match completion. */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import * as candidate from "../app/game/engine.ts";
const path=resolve(process.argv[2]??"","app/game/engine.ts"),sha=p=>createHash("sha256").update(readFileSync(p)).digest("hex");
assert.equal(sha(path),"fc15f9d07d8ce786ac5ecdaed51b8e4b500179d275bc2ad6f698d98200a277e9","parent drift");
const parent=await import(pathToFileURL(path).href),horizon=720;
const cases=[
 {name:"shield-cooldown",mana:150,w:6,e:0,ratio:.15},
 {name:"shield-mana",mana:72,w:0,e:0,ratio:.15},
 {name:"shield-first",mana:200,w:0,e:0,ratio:.15},
 {name:"no-mana",mana:65,w:3,e:0,ratio:.15},
 {name:"both-cooldown",mana:200,w:3,e:2,ratio:.15},
 {name:"outside-critical",mana:200,w:3,e:0,ratio:.25},
];
function controlled(engine,c){
 const state=engine.createGameState("guardian","r17-control-"+c.name),hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass==="guardian");
 for(const h of state.heroes){h.alive=h===hero;h.respawnRemaining=999;h.aiDecisionRemaining=999;h.order={type:"idle"};}
 for(const t of state.towers)t.alive=false;
 state.nextWaveAt=999;state.creeps=[];hero.position={x:1500,y:1100};hero.aiDecisionRemaining=0;hero.aiState="fight";
 hero.health=hero.stats.maxHealth*c.ratio;hero.mana=c.mana;hero.cooldowns={Q:999,W:c.w,E:c.e,R:999};
 const before=hero.health;engine.drainEvents(state);engine.stepGame(state,engine.FIXED_STEP_SECONDS);
 return {casts:engine.drainEvents(state).filter(e=>e.type==="cast"&&e.heroId===hero.id).map(e=>e.slot),healthDelta:hero.health-before,
  mana:hero.mana,moveBoost:hero.statuses.some(s=>s.type==="move-speed"),order:hero.order,aiState:hero.aiState};
}
function simulate(engine,klass,seed){
 const state=engine.createGameState(klass,seed),guardians=state.heroes.filter(h=>!h.isPlayer&&h.heroClass==="guardian"),ids=new Set(guardians.map(h=>h.id));
 let retreatECasts=0,retreatWCasts=0,heroMinutes=0,retreatMinutes=0;
 while(state.time<horizon&&state.status==="playing"){
  engine.stepGame(state,engine.FIXED_STEP_SECONDS);
  for(const hero of guardians){heroMinutes+=engine.FIXED_STEP_SECONDS/60;if(hero.alive&&hero.aiState==="retreat")retreatMinutes+=engine.FIXED_STEP_SECONDS/60;}
  for(const event of engine.drainEvents(state))if(event.type==="cast"&&ids.has(event.heroId)){
   const hero=guardians.find(h=>h.id===event.heroId);
   if(hero.aiState==="retreat"){if(event.slot==="E")retreatECasts++;if(event.slot==="W")retreatWCasts++;}
  }
 }
 return {time:state.time,status:state.status,guardians:guardians.length,heroMinutes,retreatMinutes,retreatECasts,retreatWCasts,
  deaths:guardians.reduce((n,h)=>n+h.deaths,0),heroDamage:guardians.reduce((n,h)=>n+h.heroDamage,0),buildingDamage:guardians.reduce((n,h)=>n+h.buildingDamage,0)};
}
const controlledRows=cases.map(c=>({name:c.name,parent:controlled(parent,c),candidate:controlled(candidate,c)}));
const rows=[];
for(const klass of ["guardian","ranger","arcanist"])for(const n of [1,2]){
 const seed=`r17-retreat-frozen-${klass}-${n}`;rows.push({klass,seed,parent:simulate(parent,klass,seed),candidate:simulate(candidate,klass,seed)});
 console.error("paired",klass,n,rows.at(-1).candidate.retreatECasts);
}
function sum(key){
 const totals=rows.map(r=>r[key]).reduce((a,b)=>{for(const k of Object.keys(a))a[k]+=b[k];return a;},{heroMinutes:0,retreatMinutes:0,retreatECasts:0,retreatWCasts:0,deaths:0,heroDamage:0,buildingDamage:0});
 return {...totals,deathsPerHeroMinute:totals.deaths/totals.heroMinutes,heroDamagePerHeroMinute:totals.heroDamage/totals.heroMinutes,buildingDamagePerHeroMinute:totals.buildingDamage/totals.heroMinutes};
}
const baseline=sum("parent"),trial=sum("candidate");
const gates={minimumRetreatECasts:6,minimumExposedMatches:3,maxDeathRatio:1.10,minHeroDamageRatio:.90,minBuildingDamageRatio:.90};
const checks={
 controlledNewE:controlledRows.slice(0,2).every(r=>r.parent.casts.length===0&&r.candidate.casts.join("")==="E"&&r.candidate.healthDelta>100&&r.candidate.moveBoost&&r.candidate.mana>=0&&r.candidate.aiState==="retreat"&&JSON.stringify(r.parent.order)===JSON.stringify(r.candidate.order)),
 controlledPriorities:controlledRows.slice(2).every(r=>JSON.stringify(r.parent)===JSON.stringify(r.candidate)),
 exposure:trial.retreatECasts>=gates.minimumRetreatECasts&&rows.filter(r=>r.candidate.retreatECasts>0).length>=gates.minimumExposedMatches,
 deathGuard:trial.deathsPerHeroMinute<=baseline.deathsPerHeroMinute*gates.maxDeathRatio,
 heroDamageGuard:trial.heroDamagePerHeroMinute>=baseline.heroDamagePerHeroMinute*gates.minHeroDamageRatio,
 buildingDamageGuard:trial.buildingDamagePerHeroMinute>=baseline.buildingDamagePerHeroMinute*gates.minBuildingDamageRatio,
};
const passed=Object.values(checks).every(Boolean);
console.log(JSON.stringify({protocol:"r17-critical-retreat-guard-v1",parentCommit:"352fef74d44b3f885af71d1b3ccb28aae9ac0dbc",parentEngineSha:sha(path),candidateEngineSha:sha(new URL("../app/game/engine.ts",import.meta.url)),horizon,gates,controlled:controlledRows,rows,summary:{parent:baseline,candidate:trial},checks,passed,limitations:"Both AI teams same candidate; fixed native 720-second windows ending sooner if final outcome, no player win-rate claim. Counts from actual cast events in retreat state at fixed tick."},null,2));
if(!passed)process.exitCode=1;
