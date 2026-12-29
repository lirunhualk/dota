import type { GameState, Vec2 } from "./types";

export interface PlayerMeteorThreat {
  id: string;
  sourceName: string;
  position: Vec2;
  /** Hazard radius for the player's centre, including their collision radius. */
  centerRadius: number;
  remaining: number;
  /** Minimum distance in an unobstructed radial direction beyond the edge. */
  exitDistance: number;
}

/** Only authoritative, still-pending hostile meteor impacts covering the
 * player's actual current location. No prediction, damage or command change.
 * A dead caster's already scheduled effect remains dangerous. */
export function playerMeteorThreats(state:GameState):PlayerMeteorThreat[] {
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  if(state.status!=="playing"||!player?.alive)return [];
  return state.scheduledEffects.flatMap(effect=>{
    if(effect.kind!=="meteor"||effect.sourceTeam===player.team||effect.executeAt<=state.time)return [];
    const radius=effect.radius+player.radius;
    const distance=Math.hypot(player.position.x-effect.position.x,player.position.y-effect.position.y);
    if(distance>radius)return [];
    const source=state.heroes.find(hero=>hero.id===effect.sourceId);
    return [{id:effect.id,sourceName:source?.name??"敌方秘术师",position:{...effect.position},
      centerRadius:radius,remaining:effect.executeAt-state.time,exitDistance:radius-distance}];
  }).sort((a,b)=>a.remaining-b.remaining||a.id.localeCompare(b.id));
}

/** Inclusive hit boundary: round strictly beyond it, rather than to it. */
export function meteorExitLabel(distance:number):string {
  return String(Math.max(1,Math.floor(distance)+1));
}
