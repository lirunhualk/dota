/** Frozen real R31 windows plus six independent matched full natural games.
 * Both AI teams use the same policy; this is not a human win-rate experiment. */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import * as candidate from "../app/game/engine.ts";
const frozen=JSON.parse(readFileSync(new URL("./r32-tower-aggro-windows.json",import.meta.url),"utf8"));
const path=resolve(process.argv[2]??"","app/game/engine.ts");
const sha=p=>createHash("sha256").update(readFileSync(p)).digest("hex");
assert.equal(sha(path),"d846c26ab2ca7960416c9555efac388242e2c0d85c14243cf04accc8c1c9f8e1","parent engine drift");
assert.equal(frozen.parent,"7d0c3b4e189d209b665fefe7da91921c23d0436c");
const parent=await import(pathToFileURL(path).href);
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const duration=8,horizon=frozen.horizonSeconds;
const gates={minimumChanged:6,minimumImproved:4,minimumImprovedSeeds:3,maxIncomingRatio:.9,minimumHandoffs:3,minLocalBuildingRatio:.6,maxDeathIncrease:1,minimumCompleted:5,maxTimeRatio:1.15,maxDeathsPerMinuteRatio:1.12,minBuildingDamagePerMinuteRatio:.85,minimumNaturalChanged:6,minimumNaturalSeeds:3};
function eligible(state,dt){
 const out=[];
 if(state.time<539.96||state.time>=720)return out;
 for(const h of state.heroes){
  const ratio=h.health/h.stats.maxHealth;
  if(h.isPlayer||!h.alive||h.aiDecisionRemaining>dt||h.statuses.some(x=>x.type==="stun"&&x.remaining>dt)||ratio<.3||ratio>.55||(h.aiState==="retreat"&&ratio<.65))continue;
  const t=state.towers.filter(t=>t.alive&&t.team!==h.team&&t.lane===h.lane&&state.creeps.some(c=>c.alive&&c.team===h.team&&c.lane===h.lane&&dist(c.position,t.position)<=650)).sort((a,b)=>dist(h.position,a.position)-dist(h.position,b.position))[0];
  if(t&&t.targetId===h.id&&dist(h.position,t.position)<=t.attackRange+h.radius&&state.creeps.some(c=>c.alive&&c.team===h.team&&dist(c.position,t.position)<=t.attackRange+c.radius))out.push([h,t]);
 }
 return out;
}
function run(engine,klass,seed,windows=[]){
 const state=engine.createGameState(klass,seed),wanted=new Set(windows.map(x=>x.tick)),snapshots=new Map();
 let naturalChanged=0;
 while(state.status==="playing"&&state.time<horizon){
  if(wanted.has(state.tick))snapshots.set(state.tick,structuredClone(state));
  const due=eligible(state,engine.FIXED_STEP_SECONDS);
  engine.stepGame(state,engine.FIXED_STEP_SECONDS);
  for(const [h,t] of due)if(h.aiState==="push"&&h.order.type==="move"&&h.order.destination&&dist(h.order.destination,t.position)>t.attackRange+h.radius)naturalChanged++;
  engine.drainEvents(state);
 }
 const ais=state.heroes.filter(h=>!h.isPlayer),aiMinutes=ais.length*state.time/60;
 return {state,snapshots,summary:{time:state.time,status:state.status,completed:state.status!=="playing",aiMinutes,deaths:ais.reduce((n,h)=>n+h.deaths,0),buildingDamage:ais.reduce((n,h)=>n+h.buildingDamage,0),naturalChanged}};
}
function windowRun(engine,original,sample){
 const s=structuredClone(original),hero=s.heroes.find(h=>h.id===sample.heroId),tower=s.towers.find(t=>t.id===sample.towerId),originalDeaths=hero.deaths;
 let incoming=0,dealt=0,packets=0,firstOrder=null,handoff=false;
 while(s.status==="playing"&&s.tick-original.tick<duration/engine.FIXED_STEP_SECONDS){
  engine.stepGame(s,engine.FIXED_STEP_SECONDS);
  if(!firstOrder)firstOrder={state:hero.aiState,order:structuredClone(hero.order)};
  if(tower.targetId&&s.creeps.some(c=>c.alive&&c.team===hero.team&&c.id===tower.targetId))handoff=true;
  for(const ev of engine.drainEvents(s))if(ev.type==="damage"){
   if(ev.targetId===hero.id&&ev.sourceId===tower.id&&ev.amount>0){incoming+=ev.amount;packets++;}
   if(ev.sourceId===hero.id&&ev.targetId===tower.id&&ev.amount>0)dealt+=ev.amount;
  }
 }
 return {incoming,packets,dealt,firstOrder,handoff,deaths:hero.deaths-originalDeaths};
}
const rows=[],windows=[];
for(const row of frozen.rows){
 const selected=frozen.samples.filter(s=>s.seed===row.seed),p=run(parent,row.klass,row.seed,selected),c=run(candidate,row.klass,row.seed);
 assert.equal(p.snapshots.size,new Set(selected.map(x=>x.tick)).size);assert.equal(p.summary.status,row.status);assert.ok(Math.abs(p.summary.time-row.time)<1e-6);
 rows.push({seed:row.seed,klass:row.klass,parent:p.summary,candidate:c.summary});
 for(const sample of selected){
  const a=windowRun(parent,p.snapshots.get(sample.tick),sample),b=windowRun(candidate,p.snapshots.get(sample.tick),sample);
  assert.equal(a.firstOrder.state,"push");assert.equal(a.firstOrder.order.type,"attack");assert.equal(a.firstOrder.order.targetId,sample.towerId);
  windows.push({sample,parent:a,candidate:b});
 }
 console.error(JSON.stringify({seed:row.seed,parent:p.summary,candidate:c.summary,windows:selected.length}));
}
function sumWindows(key){return windows.reduce((t,r)=>{const s=r[key];for(const k of Object.keys(t))t[k]+=Number(s[k]);return t;},{incoming:0,packets:0,dealt:0,handoff:0,deaths:0});}
function sumGames(key,source){const r=source.reduce((t,row)=>{const s=row[key];for(const k of Object.keys(t))t[k]+=Number(s[k]);return t;},{time:0,completed:0,aiMinutes:0,deaths:0,buildingDamage:0,naturalChanged:0});return {...r,deathsPerMinute:r.deaths/r.aiMinutes,buildingDamagePerMinute:r.buildingDamage/r.aiMinutes};}
const old=sumWindows("parent"),trial=sumWindows("candidate"),oldGames=sumGames("parent",rows),trialGames=sumGames("candidate",rows);
const changed=windows.filter(r=>r.candidate.firstOrder.state==="push"&&r.candidate.firstOrder.order.type==="move");
const improved=windows.filter(r=>r.candidate.incoming<r.parent.incoming-1e-6);
const actualHandoffs=changed.filter(r=>r.candidate.handoff);
const safeFull=(base,trial)=>({completion:trial.completed>=gates.minimumCompleted&&trial.time<=base.time*gates.maxTimeRatio,survival:trial.deathsPerMinute<=base.deathsPerMinute*gates.maxDeathsPerMinuteRatio,objectives:trial.buildingDamagePerMinute>=base.buildingDamagePerMinute*gates.minBuildingDamagePerMinuteRatio});
const checks={exposure:changed.length>=gates.minimumChanged,lowerDamage:improved.length>=gates.minimumImproved&&new Set(improved.map(r=>r.sample.seed)).size>=gates.minimumImprovedSeeds&&trial.incoming<=old.incoming*gates.maxIncomingRatio,handoff:actualHandoffs.length>=gates.minimumHandoffs,localObjective:trial.dealt>=old.dealt*gates.minLocalBuildingRatio,localSurvival:trial.deaths<=old.deaths+gates.maxDeathIncrease,...safeFull(oldGames,trialGames)};
console.error(JSON.stringify({development:true,old,trial,changed:changed.length,improved:improved.length,actualHandoffs:actualHandoffs.length,checks}));
const oosRows=[];
for(const klass of ["guardian","ranger","arcanist"])for(const n of [1,2]){
 const seed="r32-tower-aggro-oos-"+klass+"-"+n,p=run(parent,klass,seed),c=run(candidate,klass,seed);
 oosRows.push({seed,klass,parent:p.summary,candidate:c.summary});console.error(JSON.stringify({oos:true,seed,parent:p.summary,candidate:c.summary}));
}
const oosParent=sumGames("parent",oosRows),oosCandidate=sumGames("candidate",oosRows);
const oosChecks={exposure:oosCandidate.naturalChanged>=gates.minimumNaturalChanged&&oosRows.filter(r=>r.candidate.naturalChanged>0).length>=gates.minimumNaturalSeeds,...safeFull(oosParent,oosCandidate)};
const passed=Object.values(checks).every(Boolean)&&Object.values(oosChecks).every(Boolean);
console.log(JSON.stringify({protocol:"r32-tower-aggro-v1",parentCommit:frozen.parent,parentEngineSha:sha(path),candidateEngineSha:sha(new URL("../app/game/engine.ts",import.meta.url)),horizon,duration,gates,checks,passed,parentAudit:{qualifying:frozen.rows.reduce((n,r)=>n+r.qualified,0),samples:windows.length},changed:changed.length,improved:improved.length,improvedSeeds:new Set(improved.map(r=>r.sample.seed)).size,actualHandoffs:actualHandoffs.length,windowTotals:{parent:old,candidate:trial},gameTotals:{parent:oldGames,candidate:trialGames},rows,windows,oos:{checks:oosChecks,rows:oosRows,summary:{parent:oosParent,candidate:oosCandidate}},limitations:"18 first unique focal hero/tower parent windows, overlap possible; actual damage packets and real creep target locks. Six fixed fresh full-match paired seeds separately confirm global non-regression, no universal win-rate or hardware claim."},null,2));
if(!passed)process.exitCode=1;
