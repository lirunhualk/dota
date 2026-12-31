/** Reproduce the frozen actual native local and six independent OOS pairs.
 * The temporary modules observe real native execution; they are never
 * production code. A disabled-policy copy also runs the original parity gate. */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync,writeFileSync,mkdtempSync,cpSync,mkdirSync,rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {resolve,join,dirname} from "node:path";
import {fileURLToPath,pathToFileURL} from "node:url";
import {spawnSync} from "node:child_process";
const root=resolve(dirname(fileURLToPath(import.meta.url)),".."),parentDir=resolve(process.argv[2]);
const parentText=readFileSync(join(parentDir,"app/game/engine.ts"),"utf8"),candidateText=readFileSync(join(root,"app/game/engine.ts"),"utf8");
const fixture=JSON.parse(readFileSync(join(root,"scripts/r77-qkill-reference.json"),"utf8"));
const start=candidateText.indexOf("/** Normal-fight Arcanist Q may finish"),end=candidateText.indexOf("const tryAICast = (",start);
assert.ok(start>=0&&end>start);const picker=candidateText.slice(start,end);
const oldBranch='  if (hero.cooldowns.Q <= 0 && cast("Q", target.id)) return true;';
const newBranch=`  if (hero.cooldowns.Q <= 0) {
    const alternative=arcanistLethalQTarget(state,hero,target);
    if(alternative&&cast("Q",alternative.id))return true;
    if(cast("Q",target.id))return true;
  }`;
assert.ok(candidateText.includes(newBranch));
const disabled=candidateText.replace(picker,"").replace(newBranch,oldBranch);
assert.equal(disabled,parentText,"the only native diff is the audited Q selector");
const temp=mkdtempSync(join(tmpdir(),"r77-native-proof-"));
try{
  const copy=join(temp,"disabled");mkdirSync(join(copy,"app"),{recursive:true});mkdirSync(join(copy,"scripts"),{recursive:true});
  cpSync(join(root,"package.json"),join(copy,"package.json"));cpSync(join(root,"app/game"),join(copy,"app/game"),{recursive:true});writeFileSync(join(copy,"app/game/engine.ts"),disabled);
  cpSync(join(root,"scripts/verify-wave-rule-parity.mjs"),join(copy,"scripts/verify-wave-rule-parity.mjs"));
  const parity=spawnSync(process.execPath,["--import","tsx",join(copy,"scripts/verify-wave-rule-parity.mjs"),parentDir],{cwd:root,stdio:"inherit"});
  assert.equal(parity.status,0,"original native state/event parity with only new Q policy disabled");
  // Create test-only copies with exactly the same imports and source, one
  // observes the original natural selection and one observes the actual
  // proposed production branch. Neither writes to the real checkout.
  const localDir=join(temp,"local"),oosDir=join(temp,"oos");
  for(const d of [localDir,oosDir]){mkdirSync(join(d,"app"),{recursive:true});cpSync(join(root,"package.json"),join(d,"package.json"));cpSync(join(root,"app/game"),join(d,"app/game"),{recursive:true});}
  const insert=(text,a,b)=>{assert.equal(text.split(a).length,2,"observer insertion identity "+a.slice(0,70));return text.replace(a,b);};
  let local=insert(parentText,"const tryAICast = (",picker+"const tryAICast = (");
  local=insert(local,"const castAbilityForHero = (","let r77LocalReentry=false;\nconst castAbilityForHero = (");
  local=insert(local,"  hero.mana -= ability.manaCost;\n",`  const observe=!r77LocalReentry&&hero.heroClass==="arcanist"&&!hero.isPlayer&&hero.aiState==="fight"&&slot==="Q"&&state.time>=240&&validation.unit?.kind==="hero";
  const original=observe&&validation.unit?.kind==="hero"?validation.unit:null;
  const chosen=original?arcanistLethalQTarget(state,hero,original):undefined;
  const before=chosen?structuredClone(state):null;
  const mana=hero.mana;
  hero.mana -= ability.manaCost;
`);
  local=insert(local,`  );
  return { ok: true };
};

const processScheduledEffects`,`  );
  if(before&&chosen&&original){
    const h=before.heroes.find(e=>e.id===hero.id)!,alt=before.heroes.find(e=>e.id===chosen.id)!;
    const maxMana=h.stats.maxMana,level=h.level,events=before.events.length;
    let ok=false;r77LocalReentry=true;
    try{ok=castAbilityForHero(before,h,"Q",alt.id).ok;}finally{r77LocalReentry=false;}
    if(ok&&original.alive&&!alt.alive){
      const ups=before.events.slice(events).filter(e=>e.type==="levelUp"&&e.heroId===h.id);
      const net=mana-h.mana,cost=ability.manaCost;
      if(Math.abs(net+h.stats.maxMana-maxMana-cost)<1e-7&&h.level-level===ups.length&&h.cooldowns.Q===hero.cooldowns.Q
        &&Math.abs(mana-hero.mana-cost)<1e-7){
        (globalThis as any).r77Local({tick:state.tick,hero:hero.id,target:original.id,alternative:alt.id,cost,net,cooldown:h.cooldowns.Q,levelUp:ups.length});
      }
    }
  }
  return { ok: true };
};

const processScheduledEffects`);
  writeFileSync(join(localDir,"app/game/engine.ts"),local);
  const observedPolicy=insert(candidateText,"    if(alternative&&cast(\"Q\",alternative.id))return true;",`    if(alternative){
      const manaBefore=hero.mana,levelBefore=hero.level,maxManaBefore=hero.stats.maxMana,healthBefore=alternative.health,preEvents=state.events.length;
      if(cast("Q",alternative.id)){
        (globalThis as any).r77Changed({tick:state.tick,time:state.time,hero:hero.id,team:hero.team,originalTarget:target.id,originalHealth:target.health,alternative:alternative.id,alternativeHealth:healthBefore,killed:!alternative.alive,rawCost:HERO_CLASSES.arcanist.abilities.Q.manaCost,cooldown:hero.cooldowns.Q,manaNet:manaBefore-hero.mana,levelBefore,levelAfter:hero.level,maxManaDelta:hero.stats.maxMana-maxManaBefore,events:state.events.slice(preEvents)});
        return true;
      }
    }`);
  writeFileSync(join(oosDir,"app/game/engine.ts"),observedPolicy);
  const P=await import(pathToFileURL(join(parentDir,"app/game/engine.ts")).href);
  const L=await import(pathToFileURL(join(localDir,"app/game/engine.ts")).href);
  const C=await import(pathToFileURL(join(oosDir,"app/game/engine.ts")).href);
  function run(E,klass,seed){
    const s=E.createGameState(klass,seed),changes=[],windows=[];
    globalThis.r77Changed=x=>changes.push(x);globalThis.r77Local=x=>windows.push(x);
    const hash=createHash("sha256");let count=0;
    while(s.status==="playing"&&s.time<1200){E.stepGame(s,E.FIXED_STEP_SECONDS);const es=E.drainEvents(s);hash.update(JSON.stringify(es));count+=es.length;}
    const ai=s.heroes.filter(h=>!h.isPlayer).map(h=>({id:h.id,team:h.team,class:h.heroClass,heroDamage:h.heroDamage,buildingDamage:h.buildingDamage,kills:h.kills,deaths:h.deaths,assists:h.assists}));
    return {seed,status:s.status,time:s.time,tick:s.tick,count,eventHash:hash.digest("hex"),changes,windows,ai};
  }
  for(const e of fixture.local){
    const klass=e.seed.split("-").at(-2),r=run(L,klass,e.seed);
    assert.equal(r.eventHash,e.eventHash);assert.deepEqual(r.windows,e.windows);
    console.log(JSON.stringify({local:e.seed,exactParentEventHash:r.eventHash,actualWindows:r.windows}));
  }
  const rows=[];
  const metrics=r=>({hero:r.ai.reduce((a,h)=>a+h.heroDamage,0),building:r.ai.reduce((a,h)=>a+h.buildingDamage,0),deaths:r.ai.reduce((a,h)=>a+h.deaths,0),time:r.time,
    verdant:r.ai.filter(h=>h.team==="verdant").reduce((a,h)=>a+h.heroDamage,0),ember:r.ai.filter(h=>h.team==="ember").reduce((a,h)=>a+h.heroDamage,0)});
  for(const e of fixture.oos){
    const klass=e.seed.split("-").at(-2),a=run(P,klass,e.seed),b=run(C,klass,e.seed);
    assert.equal(a.eventHash,e.parentHash);assert.equal(b.eventHash,e.candidateHash);
    assert.equal(a.status,e.parentStatus);assert.equal(b.status,e.candidateStatus);assert.equal(a.time,e.parentTime);assert.equal(b.time,e.candidateTime);
    assert.ok(a.status!=="playing"&&b.status!=="playing"&&a.time<=1200&&b.time<=1200,"both real natural terminal");
    for(const x of b.changes){
      assert.ok(x.killed&&x.rawCost===65&&x.cooldown===4.5);
      assert.ok(Math.abs(x.manaNet+x.maxManaDelta-65)<1e-7);
      assert.equal(x.levelAfter-x.levelBefore,x.events.filter(i=>i.type==="levelUp"&&i.heroId===x.hero).length);
    }
    assert.deepEqual(b.changes.map(x=>({tick:x.tick,hero:x.hero,team:x.team,original:x.originalTarget,alternative:x.alternative,cost:x.rawCost,cooldown:x.cooldown,net:x.manaNet,maxManaDelta:x.maxManaDelta})),e.changes);
    rows.push({seed:e.seed,a,b});console.log(JSON.stringify({oos:e.seed,parent:{status:a.status,hash:a.eventHash,...metrics(a),ai:a.ai},candidate:{status:b.status,hash:b.eventHash,...metrics(b),ai:b.ai,changes:b.changes}}));
  }
  const sum=side=>Object.fromEntries(Object.keys(metrics(rows[0][side])).map(k=>[k,rows.reduce((n,r)=>n+metrics(r[side])[k],0)]));
  const a=sum("a"),b=sum("b"),ratio=Object.fromEntries(Object.keys(a).map(k=>[k,b[k]/a[k]]));
  const exposures=rows.reduce((n,r)=>n+r.b.changes.length,0),exposed=rows.filter(r=>r.b.changes.length).length,nonlower=rows.filter(r=>metrics(r.b).hero>=metrics(r.a).hero).length;
  assert.ok(exposures>=8&&exposed>=3&&ratio.hero>=1.02&&nonlower>=4&&ratio.verdant>=.95&&ratio.ember>=.95&&ratio.building>=.95&&ratio.deaths<=1.10&&ratio.time<=1.05);
  console.log(JSON.stringify({r77FrozenGate:true,exposures,exposed,nonlower,parent:a,candidate:b,ratio}));
}finally{rmSync(temp,{recursive:true,force:true});}
