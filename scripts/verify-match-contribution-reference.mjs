import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const E=await import(pathToFileURL(resolve(process.argv[2],"app/game/engine.ts")).href);
const rows=[];
for(const seed of [20260728,20260729]){
 const s=E.createGameState("ranger",seed);
 while(s.status==="playing"&&s.time<1800){
   if(seed===20260728&&s.tick===30)E.issueMove(s,{x:1458.8235294117646,y:1161.9718309859154});
   if(seed===20260728&&s.tick===255)E.holdPosition(s);
   E.stepGame(s,E.FIXED_STEP_SECONDS);E.drainEvents(s);
 }
 if(s.status==="playing")throw Error("native match did not reach actual terminal state");
 rows.push({seed,status:s.status,time:s.time,tick:s.tick,rows:s.heroes.map(h=>({id:h.id,team:h.team,name:h.name,isPlayer:h.id===s.playerHeroId,k:h.kills,d:h.deaths,a:h.assists,hero:h.heroDamage,building:h.buildingDamage}))});
}
console.log(JSON.stringify(rows));
