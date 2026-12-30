/** A pure siege-rule extraction must leave every actual event and state
 * unchanged across the already frozen six real matches. */
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import * as candidate from "../app/game/engine.ts";
const parent=await import(pathToFileURL(resolve(process.argv[2],"app/game/engine.ts")).href);
function run(engine,klass,seed){
  const s=engine.createGameState(klass,seed),events=createHash("sha256");let count=0,waves=0;
  while(s.status==="playing"&&s.time<1200){
    engine.stepGame(s,engine.FIXED_STEP_SECONDS);
    const packets=engine.drainEvents(s);
    if(packets.length){events.update(JSON.stringify(packets));count+=packets.length;waves+=packets.filter(e=>e.type==="wave").length;}
  }
  return {status:s.status,time:s.time,tick:s.tick,waves,count,events:events.digest("hex"),state:createHash("sha256").update(JSON.stringify(s)).digest("hex")};
}
for(const klass of ["guardian","ranger","arcanist"])for(const i of [1,2]){
  const seed="r63-focus-fire-"+klass+"-"+i,a=run(parent,klass,seed),b=run(candidate,klass,seed);
  assert.deepEqual(b,a,seed);console.log(JSON.stringify({seed,exactStateAndEvents:true,...b}));
}
