import assert from "node:assert/strict";
import {test} from "node:test";
import {CORE_POSITIONS,SHOP_ITEMS} from "../app/game/config";
import {buyItem,castAbility,createGameState,drainEvents,issueAttackMove,issueMove,stepGame} from "../app/game/engine";
import type {ShopItemId,Vec2} from "../app/game/types";
import {playerExperienceReadout} from "../app/player-experience";

test("fractional native experience is preserved without rounding up to a level and maxed progress is complete",()=>{
  const own={level:3,xp:339.95,xpToNext:340};
  const before={...own},readout=playerExperienceReadout(own);
  assert.equal(readout.label,"等级 3 · 经验 339/340");
  assert.equal(readout.value,339.95);
  assert.equal(readout.maximum,340);
  assert.ok(readout.percent<100&&readout.percent>99);
  assert.deepEqual(own,before);
  assert.deepEqual(playerExperienceReadout({level:12,xp:0,xpToNext:0}),{
    label:"等级 12 · 满级",percent:100,maxed:true,value:1,maximum:1,
  });
});

test("legal native play produces all eleven level-up events, and true max-level zero threshold displays full progress",()=>{
  // Reproducible actual seeded play. Only ordinary move/attack-move, purchase
  // and cast APIs are used; no mutation of player stats, experience or AI.
  const s=createGameState("arcanist",20260728),h=s.heroes.find(h=>h.isPlayer)!;
  const dist=(a:Vec2,b:Vec2)=>Math.hypot(a.x-b.x,a.y-b.y);
  const home=CORE_POSITIONS[h.team],items:ShopItemId[]=["watchers_plate","sage_orb","blood_fang","swift_gloves","wind_boots","wayfarer_stone"];
  const levels:number[]=[],times:number[]=[];
  let last=0,lastMove=0,lastLevel=1,partialExperience=false;
  while(s.status==="playing"&&s.time<1400&&h.level<12){
    stepGame(s,1);
    for(const ev of drainEvents(s)){
      if(ev.type==="levelUp"&&ev.heroId===h.id)levels.push(ev.level);
    }
    if(h.level!==lastLevel){lastLevel=h.level;times.push(s.time);}
    if(h.xp>0&&h.xpToNext>0)partialExperience=true;
    const before={level:h.level,xp:h.xp,xpToNext:h.xpToNext};
    const readout=playerExperienceReadout(h);
    assert.equal(readout.label,h.xpToNext===0?`等级 ${h.level} · 满级`:`等级 ${h.level} · 经验 ${Math.floor(h.xp)}/${h.xpToNext}`);
    assert.deepEqual({level:h.level,xp:h.xp,xpToNext:h.xpToNext},before);
    if(!h.alive)continue;
    if(s.time-last>=1){
      last=s.time;
      if(dist(h.position,home)<360){
        for(const id of items)if(!h.inventory.includes(id)&&h.gold>=SHOP_ITEMS[id].cost){buyItem(s,id);break;}
      }
      const enemy=[...s.creeps,...s.heroes].filter(x=>x.alive&&x.team!==h.team&&dist(h.position,x.position)<690);
      const target=enemy.map(x=>({x,count:enemy.filter(y=>dist(x.position,y.position)<=200).length})).sort((a,b)=>b.count-a.count||a.x.health-b.x.health)[0];
      if(target&&target.count>=2){castAbility(s,"R",target.x.position);castAbility(s,"W",target.x.position);}
      const low=enemy.filter(x=>dist(h.position,x.position)<550).sort((a,b)=>a.health-b.health)[0];
      if(low)castAbility(s,"Q",low.id);
      if(h.health/h.stats.maxHealth<.35){
        const d=dist(h.position,home),scale=d?Math.min(1,330/d):0;
        const dest={x:h.position.x+(home.x-h.position.x)*scale,y:h.position.y+(home.y-h.position.y)*scale};
        castAbility(s,"E",dest);issueMove(s,home);continue;
      }
      if(s.time-lastMove>=5){
        lastMove=s.time;
        const friendly=s.heroes.filter(x=>x.alive&&!x.isPlayer&&x.team===h.team),creeps=s.creeps.filter(x=>x.alive&&x.team!==h.team);
        const ally=friendly.map(x=>({x,count:creeps.filter(y=>dist(x.position,y.position)<=650).length})).sort((a,b)=>b.count-a.count||dist(h.position,a.x.position)-dist(h.position,b.x.position))[0]?.x;
        if(ally)issueAttackMove(s,{x:ally.position.x+(home.x-ally.position.x)*.12,y:ally.position.y+(home.y-ally.position.y)*.12});
      }
    }
  }
  // A successful cast can award the final experience after the step's
  // observation above; drain the true final native event before asserting.
  for(const ev of drainEvents(s))if(ev.type==="levelUp"&&ev.heroId===h.id)levels.push(ev.level);
  if(h.level!==lastLevel)times.push(s.time);
  assert.deepEqual(levels,[2,3,4,5,6,7,8,9,10,11,12]);
  assert.equal(h.level,12);assert.equal(h.xp,0);assert.equal(h.xpToNext,0);
  assert.ok(partialExperience&&s.status==="playing");
  assert.equal(playerExperienceReadout(h).label,"等级 12 · 满级");
  assert.equal(playerExperienceReadout(h).percent,100);
  console.log(JSON.stringify({seed:20260728,levels,times,actualMaxLevel:h.level,nativeXp:h.xp,nativeNext:h.xpToNext,actualTime:s.time,deaths:h.deaths,status:s.status}));
});
