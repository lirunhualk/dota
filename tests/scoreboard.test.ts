import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,stepGame} from "../app/game/engine";
import {buildScoreboard} from "../app/game/scoreboard";

test("scoreboard shows five stable rows per team, one real player, and actual current match totals without mutation",()=>{
  const state=createGameState("ranger",20261228);
  const before=JSON.stringify(state);const teams=buildScoreboard(state);
  assert.deepEqual(teams.map(t=>[t.team,t.rows.length,t.alive,t.towers,t.kills]),[["verdant",5,5,6,0],["ember",5,5,6,0]]);
  assert.equal(teams.flatMap(t=>t.rows).filter(r=>r.isPlayer).length,1);
  assert.equal(teams.flatMap(t=>t.rows).find(r=>r.isPlayer)?.id,state.playerHeroId);
  assert.equal(JSON.stringify(state),before);
  assert.ok(teams.flatMap(t=>t.rows).every(r=>r.level===1&&r.alive&&r.healthPercent===100&&r.respawnSeconds===0&&!Object.hasOwn(r,"gold")));
});

test("native full match ticks update deaths, respawn, stats, and team totals exactly",()=>{
  const state=createGameState("guardian",20261229);
  let found=false;
  for(let i=0;i<1800&&state.status==="playing";i++){
    stepGame(state,1);
    const dead=state.heroes.find(h=>!h.alive&&h.respawnRemaining>1);
    if(!dead)continue;
    const before=JSON.stringify(state);const teams=buildScoreboard(state);const rows=teams.flatMap(t=>t.rows);
    for(const hero of state.heroes){
      const r=rows.find(x=>x.id===hero.id)!;
      assert.equal(r.level,hero.level);assert.equal(r.lastHits,hero.lastHitCount);
      assert.deepEqual([r.kills,r.deaths,r.assists],[hero.kills,hero.deaths,hero.assists]);
      assert.equal(r.alive,hero.alive);
      assert.equal(r.respawnSeconds,hero.alive?0:Math.ceil(hero.respawnRemaining));
      assert.equal(r.healthPercent,hero.alive?Math.ceil(100*hero.health/hero.stats.maxHealth):0);
    }
    for(const team of teams){
      assert.equal(team.kills,state.heroes.filter(h=>h.team===team.team).reduce((n,h)=>n+h.kills,0));
      assert.equal(team.alive,state.heroes.filter(h=>h.team===team.team&&h.alive).length);
      assert.equal(team.towers,state.towers.filter(t=>t.team===team.team&&t.alive).length);
    }
    assert.equal(JSON.stringify(state),before);
    const first=rows.find(r=>r.id===dead.id)!;stepGame(state,1);
    const second=buildScoreboard(state).flatMap(t=>t.rows).find(r=>r.id===dead.id)!;
    assert.ok(second.alive||second.respawnSeconds<first.respawnSeconds);
    found=true;break;
  }
  assert.ok(found,"native game produced no death observation");
});
