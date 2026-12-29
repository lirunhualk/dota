/** Frozen parent exposure windows, paired native ten-game-second settlement,
 * plus six full natural matches (both teams receive the candidate). No
 * player-win-rate inference: overlapping windows are descriptive, not IID. */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import * as candidate from "../app/game/engine.ts";
const frozen=JSON.parse(readFileSync(new URL("./r29-core-defense-windows.json",import.meta.url),"utf8"));
const path=resolve(process.argv[2]??"","app/game/engine.ts");
const sha=p=>createHash("sha256").update(readFileSync(p)).digest("hex");
assert.equal(sha(path),"2c168df802cb522653d71549e58228a036ae1724942387fbe53b372ee890c521","parent engine drift");
assert.equal(frozen.parent,"37eb0c342f1a677d04d1f46221e08d8f94b2f3f4");
const parent=await import(pathToFileURL(path).href);
const duration=10,horizon=frozen.horizonSeconds;
function windowRun(engine,snapshot,sample){
 const state=structuredClone(snapshot),home=state.cores.find(c=>c.id===sample.core),opponent=state.cores.find(c=>c.id!==sample.core);
 const homeHp=home.health,oppHp=opponent.health,ids=new Set(sample.attackerIds);
 let defenderDamage=0,defenderHits=0,firstOrder=null,defenderDead=false,defenseSteps=0,attackerCoreDamage=0;
 while(state.status==="playing"&&state.tick-snapshot.tick<duration/engine.FIXED_STEP_SECONDS){
  engine.stepGame(state,engine.FIXED_STEP_SECONDS);const hero=state.heroes.find(h=>h.id===sample.heroId);
  if(!firstOrder)firstOrder={state:hero.aiState,order:structuredClone(hero.order)};
  if(hero.aiState==="defend-core"&&hero.order.type==="hold")defenseSteps++;
  if(!hero.alive)defenderDead=true;
  for(const e of engine.drainEvents(state))if(e.type==="damage"){
   if(e.sourceId===sample.heroId&&ids.has(e.targetId)&&e.amount>0){defenderDamage+=e.amount;defenderHits++;}
   if(e.targetId===sample.core&&ids.has(e.sourceId))attackerCoreDamage+=e.amount;
  }
 }
 return {defenderDamage,defenderHits,firstOrder,defenderDead,defenseSteps,attackerCoreDamage,ownCoreLoss:homeHp-home.health,enemyCoreLoss:oppHp-opponent.health,elapsed:state.time-snapshot.time,status:state.status};
}
function run(engine,klass,seed,windows=[]){
 const state=engine.createGameState(klass,seed),snapshots=new Map(),wanted=new Set(windows.map(s=>s.tick));
 let localDefenseDecisions=0,localDefenseDamagePackets=0,localDefenseDamage=0;
 while(state.status==="playing"&&state.time<horizon){
  if(wanted.has(state.tick))snapshots.set(state.tick,structuredClone(state));
  const due=state.time>=719.95?state.heroes.filter(h=>!h.isPlayer&&h.alive&&h.aiDecisionRemaining<=engine.FIXED_STEP_SECONDS+1e-9):[];
  engine.stepGame(state,engine.FIXED_STEP_SECONDS);
  for(const h of due)if(h.aiDecisionRemaining>engine.FIXED_STEP_SECONDS&&h.aiState==="defend-core"&&h.order.type==="hold")localDefenseDecisions++;
  for(const e of engine.drainEvents(state))if(e.type==="damage"&&e.amount>0&&state.heroes.some(h=>!h.isPlayer&&h.id===e.sourceId&&h.aiState==="defend-core"&&h.order.type==="hold")){
   localDefenseDamagePackets++;localDefenseDamage+=e.amount;
  }
 }
 const ais=state.heroes.filter(h=>!h.isPlayer),aiMinutes=ais.length*state.time/60;
 return {state,snapshots,summary:{time:state.time,status:state.status,completed:state.status!=="playing",aiMinutes,
  deaths:ais.reduce((n,h)=>n+h.deaths,0),heroDamage:ais.reduce((n,h)=>n+h.heroDamage,0),buildingDamage:ais.reduce((n,h)=>n+h.buildingDamage,0),localDefenseDecisions,localDefenseDamagePackets,localDefenseDamage}};
}
const rows=[],windows=[];
for(const match of frozen.rows){
 const selected=frozen.samples.filter(s=>s.seed===match.seed),p=run(parent,match.klass,match.seed,selected),c=run(candidate,match.klass,match.seed);
 assert.equal(p.snapshots.size,new Set(selected.map(x=>x.tick)).size,"missing frozen exposure");
 assert.equal(p.summary.status,match.status);assert.ok(Math.abs(p.summary.time-match.time)<1e-6,"parent result drift");
 rows.push({klass:match.klass,seed:match.seed,parent:p.summary,candidate:c.summary});
 for(const sample of selected){
  const snapshot=p.snapshots.get(sample.tick),a=windowRun(parent,snapshot,sample),b=windowRun(candidate,snapshot,sample);
  assert.equal(a.firstOrder.state,"push");assert.equal(a.firstOrder.order.targetId,sample.baselineTarget);
  windows.push({sample,parent:a,candidate:b});
 }
 console.error(JSON.stringify({seed:match.seed,parent:p.summary,candidate:c.summary,windows:selected.length}));
}
function sumWindows(key){return windows.reduce((t,r)=>{const s=r[key];for(const k of Object.keys(t))t[k]+=s[k];return t;},{defenderDamage:0,defenderHits:0,defenseSteps:0,attackerCoreDamage:0,ownCoreLoss:0,enemyCoreLoss:0});}
function sumGames(key,source=rows){const r=source.reduce((t,row)=>{const s=row[key];for(const k of Object.keys(t))t[k]+=k==="completed"?Number(s[k]):s[k];return t;},{time:0,completed:0,aiMinutes:0,deaths:0,heroDamage:0,buildingDamage:0,localDefenseDecisions:0,localDefenseDamagePackets:0,localDefenseDamage:0});return {...r,deathsPerMinute:r.deaths/r.aiMinutes,buildingDamagePerMinute:r.buildingDamage/r.aiMinutes};}
const old=sumWindows("parent"),trial=sumWindows("candidate"),oldGames=sumGames("parent"),trialGames=sumGames("candidate");
const improved=windows.filter(row=>row.candidate.defenderDamage>row.parent.defenderDamage+1e-6),changed=windows.filter(row=>row.candidate.firstOrder.state==="defend-core"&&row.candidate.firstOrder.order.type==="hold");
const gates={minimumChanged:12,minimumImproved:6,minimumImprovedSeeds:3,minimumDamageRatio:1.1,maxOwnCoreLossRatio:1.02,minimumCompleted:5,maxTimeRatio:1.15,maxDeathsPerMinuteRatio:1.12,minBuildingDamagePerMinuteRatio:.85};
const checks={
  exposure:changed.length>=gates.minimumChanged,
  localDamage:improved.length>=gates.minimumImproved&&new Set(improved.map(r=>r.sample.seed)).size>=gates.minimumImprovedSeeds&&trial.defenderDamage>=old.defenderDamage*gates.minimumDamageRatio,
  actualCoreLoss:trial.ownCoreLoss<=old.ownCoreLoss*gates.maxOwnCoreLossRatio,
  completion:trialGames.completed>=gates.minimumCompleted&&trialGames.time<=oldGames.time*gates.maxTimeRatio,
  survival:trialGames.deathsPerMinute<=oldGames.deathsPerMinute*gates.maxDeathsPerMinuteRatio,
  objectiveProgress:trialGames.buildingDamagePerMinute>=oldGames.buildingDamagePerMinute*gates.minBuildingDamagePerMinuteRatio,
};
// Freeze a separate, never-used-before six-match seed list; do not select
// or replace seeds based on the outcome of the development windows.
const oosRows=[];
for(const klass of ["guardian","ranger","arcanist"])for(const n of [1,2]){
 const seed=`r29-core-defense-oos-${klass}-${n}`;
 const p=run(parent,klass,seed),c=run(candidate,klass,seed);
 oosRows.push({klass,seed,parent:p.summary,candidate:c.summary});
 console.error(JSON.stringify({oos:true,seed,parent:p.summary,candidate:c.summary}));
}
const oosParent=sumGames("parent",oosRows),oosCandidate=sumGames("candidate",oosRows);
const oosChecks={
 exposure:oosCandidate.localDefenseDecisions>=6&&oosRows.filter(r=>r.candidate.localDefenseDecisions>0).length>=3&&oosCandidate.localDefenseDamage>0,
 completion:oosCandidate.completed>=gates.minimumCompleted&&oosCandidate.time<=oosParent.time*gates.maxTimeRatio,
 survival:oosCandidate.deathsPerMinute<=oosParent.deathsPerMinute*gates.maxDeathsPerMinuteRatio,
 objectiveProgress:oosCandidate.buildingDamagePerMinute>=oosParent.buildingDamagePerMinute*gates.minBuildingDamagePerMinuteRatio,
};
const passed=Object.values(checks).every(Boolean)&&Object.values(oosChecks).every(Boolean);
console.log(JSON.stringify({protocol:"r29-local-core-defense-v1",parentCommit:frozen.parent,parentEngineSha:sha(path),candidateEngineSha:sha(new URL("../app/game/engine.ts",import.meta.url)),duration,horizon,gates,checks,passed,parentAudit:{qualifying:frozen.rows.reduce((n,r)=>n+r.qualifying,0),missed:frozen.rows.reduce((n,r)=>n+r.missed,0),samples:frozen.samples.length},changed:changed.length,improved:improved.length,improvedSeeds:new Set(improved.map(r=>r.sample.seed)).size,windowTotals:{parent:old,candidate:trial},gameTotals:{parent:oldGames,candidate:trialGames},rows,windows,oos:{minimumDecisions:6,minimumExposedMatches:3,checks:oosChecks,rows:oosRows,summary:{parent:oosParent,candidate:oosCandidate}},limitations:"Overlapping first-four unique parent decision windows per frozen development match; actual damage event packets after native settlement, actual core health loss. Six predeclared fresh full-match seed pairs are separate confirmation, both teams receive candidate in full matches; no universal win-rate claim."},null,2));
if(!passed)process.exitCode=1;
