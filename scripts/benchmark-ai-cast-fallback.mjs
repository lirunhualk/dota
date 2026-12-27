/** Fixed six-pair passive-human smoke. This is not a player difficulty test.
 * Run from this repo: node --import tsx scripts/benchmark-ai-cast-fallback.mjs <frozen-parent-checkout>
 * Parent is a6668be201dd0455b2791f19602dae2611d4253e; the hash prevents baseline drift.
 */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import * as candidate from "../app/game/engine.ts";

const baseline = resolve(process.argv[2] ?? "");
const parentFile = resolve(baseline, "app/game/engine.ts");
const hash = p => createHash("sha256").update(readFileSync(p)).digest("hex");
assert.equal(hash(parentFile), "6636f8cac3a246719ea6c94646d9f9f2e25d9aa3075282950dc3802c5a936591", "baseline drift");
const parent = await import(pathToFileURL(parentFile).href);
const classes = ["guardian","ranger","arcanist"];
const rows = [];
function simulate(engine,klass,seed) {
  const state=engine.createGameState(klass,seed);
  const ai=new Set(state.heroes.filter(h=>!h.isPlayer).map(h=>h.id));
  const heroes=new Map(state.heroes.map(h=>[h.id,h.heroClass]));
  const byClass=Object.fromEntries(classes.map(k=>[k,0]));
  let casts=0,heroDamage=0;
  while(state.time<1200&&state.status==="playing") {
    engine.stepGame(state,1);
    for(const event of engine.drainEvents(state)){
      if(event.type==="cast"&&ai.has(event.heroId)){casts++;byClass[heroes.get(event.heroId)]++;}
      if(event.type==="damage"&&ai.has(event.sourceId)&&heroes.has(event.targetId))heroDamage+=event.amount;
    }
  }
  return {time:state.time,status:state.status,casts,byClass,heroDamage,aiDeaths:state.heroes.filter(h=>!h.isPlayer).reduce((n,h)=>n+h.deaths,0)};
}
for(const klass of classes)for(const n of [1,2]){
  const seed="r9-cast-fallback-fixed-"+klass+"-"+n;
  rows.push({klass,seed,parent:simulate(parent,klass,seed),candidate:simulate(candidate,klass,seed)});
}
const summarize=key=>{
  const sums=rows.map(r=>r[key]).reduce((a,b)=>({time:a.time+b.time,casts:a.casts+b.casts,heroDamage:a.heroDamage+b.heroDamage,aiDeaths:a.aiDeaths+b.aiDeaths,completed:a.completed+(b.status!=="playing"?1:0)}),{time:0,casts:0,heroDamage:0,aiDeaths:0,completed:0});
  const aiMinutes=sums.time/60*9;
  return {...sums,castsPerAiMinute:sums.casts/aiMinutes,heroDamagePerAiMinute:sums.heroDamage/aiMinutes,deathsPerAiMinute:sums.aiDeaths/aiMinutes};
};
console.log(JSON.stringify({protocol:"fixed-passive-human-six-pair-v1",parentCommit:"a6668be201dd0455b2791f19602dae2611d4253e",parentEngineSha256:hash(parentFile),candidateEngineSha256:hash(new URL("../app/game/engine.ts",import.meta.url)),maximumGameSeconds:1200,rows,summary:{parent:summarize("parent"),candidate:summarize("candidate")},limitations:"Both AI teams use the same policy; passive human, six paired games only. More casts or damage are not proof of overall difficulty or optimal spell choice."},null,2));
