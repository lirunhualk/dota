import {HERO_CLASSES} from "./config";
import type {GameState,Lane,Team} from "./types";

export type ScoreboardRow={
  id:string;name:string;className:string;lane:Lane;level:number;isPlayer:boolean;
  kills:number;deaths:number;assists:number;lastHits:number;
  alive:boolean;healthPercent:number;respawnSeconds:number;
};
export type ScoreboardTeam={team:Team;name:string;kills:number;alive:number;towers:number;rows:ScoreboardRow[]};

/** Read-only, current public match data. The game has no fog, but intentionally
 * excludes enemy gold, hidden AI decisions, planned casts and item strategy. */
export function buildScoreboard(state:GameState):ScoreboardTeam[]{
  return (["verdant","ember"] as const).map(team=>{
    const rows=state.heroes.filter(h=>h.team===team).map(h=>({
      id:h.id,name:h.name,className:HERO_CLASSES[h.heroClass].name,lane:h.lane,level:h.level,isPlayer:h.id===state.playerHeroId,
      kills:h.kills,deaths:h.deaths,assists:h.assists,lastHits:h.lastHitCount,alive:h.alive,
      healthPercent:h.alive?Math.max(0,Math.min(100,Math.ceil(100*h.health/Math.max(1,h.stats.maxHealth)))):0,
      respawnSeconds:h.alive?0:Math.max(0,Math.ceil(h.respawnRemaining)),
    }));
    return {team,name:team==="verdant"?"苍翠":"烬火",kills:rows.reduce((n,h)=>n+h.kills,0),alive:rows.filter(h=>h.alive).length,
      towers:state.towers.filter(t=>t.team===team&&t.alive).length,rows};
  });
}
