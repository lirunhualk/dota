import type { GameState, HeroState, StatusEffectType } from "./types";

const STATUS_ORDER = ["stun", "slow", "shield", "move-speed", "attack-speed"] as const;
const STATUS_LABELS: Record<StatusEffectType, string> = {
  stun: "眩晕", slow: "减速", shield: "护盾", "move-speed": "加速", "attack-speed": "攻速",
};

export interface PlayerEffectSummary {
  type: StatusEffectType;
  label: string;
  remaining: number;
  count: number;
  shield: number | null;
  harmful: boolean;
}

/** Native control restriction: simultaneous stuns last until the latest ends. */
export function heroStunRemaining(hero: HeroState): number {
  return hero.statuses.reduce((remaining,status)=>
    status.type==="stun"&&status.remaining>0?Math.max(remaining,status.remaining):remaining,0);
}

/** Read actual active effects for a chosen hero; callers enforce visibility. */
export function heroEffectSummaries(state:GameState,heroId:HeroState["id"]):PlayerEffectSummary[] {
  const hero=state.heroes.find(unit=>unit.id===heroId);
  if(!hero?.alive||state.status!=="playing")return [];
  return STATUS_ORDER.flatMap(type=>{
    const active=hero.statuses.filter(status=>status.type===type&&status.remaining>0&&
      (type==="stun"||status.magnitude>0));
    if(!active.length)return [];
    return [{type,label:STATUS_LABELS[type],remaining:Math.max(...active.map(status=>status.remaining)),
      count:active.length,shield:type==="shield"?active.reduce((total,status)=>total+status.magnitude,0):null,
      harmful:type==="stun"||type==="slow"}];
  });
}

/** Preserve the existing local-player-only status readout. */
export function playerEffectSummaries(state:GameState):PlayerEffectSummary[] {
  return heroEffectSummaries(state,state.playerHeroId);
}

export function effectSeconds(remaining:number):string {
  return (Math.max(1,Math.ceil(remaining*10-1e-8))/10).toFixed(1);
}

export function effectShield(shield:number):string {
  return shield<0.1?"<0.1":String(Math.round(shield*10)/10);
}
