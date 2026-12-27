/** Fixed controlled chase and six passive-human paired games. Freeze before
 * running; both AI teams share policy, not evidence of actual player difficulty.
 * node --import tsx scripts/benchmark-ai-kiting.mjs <frozen-parent-checkout> */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import * as candidate from '../app/game/engine.ts';
const parentFile=resolve(process.argv[2]??'', 'app/game/engine.ts');
const hash=p=>createHash('sha256').update(readFileSync(p)).digest('hex');
assert.equal(hash(parentFile),'bb47614937a9266de6c2668ca0e4daf475647cd4a5e8e02e0de224a4bcbf7264','parent drift');
const parent=await import(pathToFileURL(parentFile).href);
// First fixed run hit a baseline-only time cap. Confirm once with new
// seeds and a larger cap; do not change the candidate or acceptance ratios.
const confirm=process.argv.includes('--confirm'),maximumGameSeconds=confirm?1800:1200;
const classes=['guardian','ranger','arcanist'],gates={controlledNoLostShots:true,controlledLowerDamage:true,naturalCompleted:6,naturalMinAttackRatio:.90,naturalMinDamageRatio:.90,naturalMaxDeathRatio:1.10};
function duel(engine,klass){
 const state=engine.createGameState('guardian',`r11-fixed-chase-${klass}`),hero=state.heroes.find(h=>!h.isPlayer&&h.heroClass===klass),target=state.heroes.find(h=>h.team!==hero.team&&h.heroClass==='guardian');
 for(const h of state.heroes){h.alive=h===hero||h===target;h.respawnRemaining=999;h.aiDecisionRemaining=999;h.order={type:'idle'};h.attackCooldown=0;h.cooldowns={Q:999,W:999,E:999,R:999};}
 for(const t of state.towers)t.alive=false;state.creeps=[];state.nextWaveAt=999;
 hero.position={x:1600,y:1100};const home=engine.CORE_POSITIONS[hero.team],dx=hero.position.x-home.x,dy=hero.position.y-home.y,m=Math.hypot(dx,dy);
 target.position={x:hero.position.x+dx/m*95,y:hero.position.y+dy/m*95};hero.aiState='fight';hero.order={type:'attack',targetId:target.id};target.order={type:'attack',targetId:hero.id};
 hero.health=hero.stats.maxHealth;target.health=target.stats.maxHealth;engine.drainEvents(state);
 let shots=0,damageReceived=0,meleeHits=0,damageDealt=0,travel=0,previous={...hero.position};
 for(let i=0;i<240&&hero.alive&&target.alive;i++){
  engine.stepGame(state,engine.FIXED_STEP_SECONDS);travel+=Math.hypot(hero.position.x-previous.x,hero.position.y-previous.y);previous={...hero.position};
  for(const e of engine.drainEvents(state)){
   if(e.type==='attack'&&e.sourceId===hero.id&&e.targetId===target.id)shots++;
   if(e.type==='attack'&&e.sourceId===target.id&&e.targetId===hero.id)meleeHits++;
   if(e.type==='damage'&&e.sourceId===target.id&&e.targetId===hero.id)damageReceived+=e.amount;
   if(e.type==='damage'&&e.sourceId===hero.id&&e.targetId===target.id)damageDealt+=e.amount;
  }
 }
 return {seconds:state.time,shots,meleeHits,damageReceived,damageDealt,travel,heroAlive:hero.alive,targetAlive:target.alive};
}
function simulate(engine,klass,seed){
 const state=engine.createGameState(klass,seed),ranged=state.heroes.filter(h=>!h.isPlayer&&h.heroClass!=='guardian'),rangedIds=new Set(ranged.map(h=>h.id)),heroes=new Set(state.heroes.map(h=>h.id));
 let attacks=0,damageDealt=0,damageReceived=0;
 while(state.time<maximumGameSeconds&&state.status==='playing'){
  engine.stepGame(state,1);for(const e of engine.drainEvents(state)){
   if(e.type==='attack'&&rangedIds.has(e.sourceId)&&heroes.has(e.targetId))attacks++;
   if(e.type==='damage'&&rangedIds.has(e.sourceId)&&heroes.has(e.targetId))damageDealt+=e.amount;
   if(e.type==='damage'&&rangedIds.has(e.targetId)&&heroes.has(e.sourceId))damageReceived+=e.amount;
  }
 }
 return {time:state.time,status:state.status,rangedAiCount:ranged.length,attacks,damageDealt,damageReceived,deaths:ranged.reduce((n,h)=>n+h.deaths,0)};
}
const duels=['ranger','arcanist'].map(klass=>({klass,parent:duel(parent,klass),candidate:duel(candidate,klass)}));
const rows=[];for(const klass of classes)for(const n of [1,2]){const seed=`r11-kiting-${confirm?"confirm":"fixed"}-${klass}-${n}`;rows.push({klass,seed,parent:simulate(parent,klass,seed),candidate:simulate(candidate,klass,seed)});}
function summarize(key){const s=rows.map(r=>r[key]).reduce((a,b)=>({heroMinutes:a.heroMinutes+b.time*b.rangedAiCount/60,attacks:a.attacks+b.attacks,damageDealt:a.damageDealt+b.damageDealt,damageReceived:a.damageReceived+b.damageReceived,deaths:a.deaths+b.deaths,completed:a.completed+Number(b.status!=='playing')}),{heroMinutes:0,attacks:0,damageDealt:0,damageReceived:0,deaths:0,completed:0});return {...s,attacksPerRangedAiMinute:s.attacks/s.heroMinutes,damageDealtPerRangedAiMinute:s.damageDealt/s.heroMinutes,damageReceivedPerRangedAiMinute:s.damageReceived/s.heroMinutes,deathsPerRangedAiMinute:s.deaths/s.heroMinutes};}
const baseline=summarize('parent'),trial=summarize('candidate');
const checks={controlledNoLostShots:duels.every(r=>r.candidate.shots>=r.parent.shots),controlledLowerDamage:duels.every(r=>r.candidate.damageReceived<r.parent.damageReceived),naturalCompleted:trial.completed===gates.naturalCompleted&&baseline.completed===gates.naturalCompleted,naturalMinAttackRatio:trial.attacksPerRangedAiMinute>=baseline.attacksPerRangedAiMinute*gates.naturalMinAttackRatio,naturalMinDamageRatio:trial.damageDealtPerRangedAiMinute>=baseline.damageDealtPerRangedAiMinute*gates.naturalMinDamageRatio,naturalMaxDeathRatio:trial.deathsPerRangedAiMinute<=baseline.deathsPerRangedAiMinute*gates.naturalMaxDeathRatio};
const passed=Object.values(checks).every(Boolean);
console.log(JSON.stringify({protocol:confirm?'r11-independent-confirm-six-pair-v1':'r11-fixed-chase-plus-six-pair-v1',maximumGameSeconds,parentCommit:'2be6065e9433f2703815f6c4da0405df55d510cc',parentEngineSha256:hash(parentFile),candidateEngineSha256:hash(new URL('../app/game/engine.ts',import.meta.url)),gates,duels,rows,summary:{parent:baseline,candidate:trial},checks,passed,limitations:'Controlled eight-second melee chase with fixed native orders and no spells; six paired passive-human games both AI teams same policy. Not a claim of overall skill or player winrate.'},null,2));
if(!passed)process.exitCode=1;
