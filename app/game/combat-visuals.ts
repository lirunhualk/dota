import { HERO_CLASSES } from "./config";
import type { GameEvent, Team, Vec2 } from "./types";

export const MAX_COMBAT_VISUALS = 320;
type VisualKind = "melee" | "arrow" | "orb" | "siege" | "tower" | "beam" | "area" | "dash" | "aura" | "meteor" | "impact";
export type CombatVisual = {
  kind: VisualKind;
  start: number;
  duration: number;
  from: Vec2;
  to: Vec2;
  color: string;
  radius: number;
  label?: string;
};
const teamColor = (team: Team) => team === "verdant" ? "#69e5a7" : "#ff886f";
const clamp = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n));
const distance = (a: Vec2,b:Vec2) => Math.hypot(a.x-b.x,a.y-b.y);
const travel = (a:Vec2,b:Vec2,speed:number) => clamp(distance(a,b)/speed,0.19,0.65);
const copy = (p:Vec2):Vec2 => ({x:p.x,y:p.y});

/** Convert authoritative events into transient render-only feedback. The
 * simulator still resolves damage at its existing tick, not after the tracer. */
export function visualFromEvent(event:GameEvent):CombatVisual|null{
  if(event.type==="attack"){
    const from=copy(event.sourcePosition),to=copy(event.targetPosition);
    const duration=event.attackStyle==="melee"?0.24:travel(from,to,event.attackStyle==="tower"?900:1050);
    return {kind:event.attackStyle,start:event.at,duration,from,to,color:teamColor(event.sourceTeam),radius:event.attackStyle==="tower"?7:event.attackStyle==="siege"?5:3};
  }
  if(event.type==="damage"){
    // Actual hit/absorption tick remains visible independently of the tracer.
    const to=copy(event.targetPosition);
    return {kind:"impact",start:event.at,duration:0.24,from:to,to,color:event.amount>0?"#ffdc9a":"#b7e0ff",radius:event.targetRadius+6};
  }
  if(event.type==="abilityImpact"){
    const to=copy(event.position);
    return {kind:"meteor",start:event.at,duration:0.45,from:{x:to.x+100,y:to.y-250},to,color:teamColor(event.sourceTeam),radius:event.radius,label:event.abilityName};
  }
  if(event.type!=="cast")return null;
  const ability=HERO_CLASSES[event.heroClass].abilities[event.slot];
  const from=copy(event.sourcePosition),to=copy(event.position),color=teamColor(event.sourceTeam);
  const base={start:event.at,from,to,color,label:ability.name};
  if(ability.targetMode==="self")return {...base,kind:"aura",duration:0.55,radius:45};
  if(event.slot==="E"&&(event.heroClass==="arcanist"||event.heroClass==="ranger"))
    return {...base,kind:"dash",duration:0.36,radius:16};
  if(event.heroClass==="ranger"&&event.slot==="Q"){
    const len=distance(from,to);
    // The actual penetrating shot extends to its configured range regardless
    // of how close the aim point was. Mirror executeAbility's zero vector.
    const end=len>0.00001?{x:from.x+(to.x-from.x)*ability.range/len,y:from.y+(to.y-from.y)*ability.range/len}:from;
    return {...base,kind:"beam",duration:0.48,to:end,radius:ability.radius};
  }
  if(event.heroClass==="arcanist"&&event.slot==="Q")
    return {...base,kind:"orb",duration:travel(from,to,850),radius:9};
  if(event.heroClass==="arcanist"&&event.slot==="R")
    return {...base,kind:"area",duration:Math.max(0.35,ability.delay??1),radius:ability.radius};
  return {...base,kind:"area",duration:0.52,radius:ability.radius};
}

export function collectCombatVisuals(
  current:readonly CombatVisual[],events:readonly GameEvent[],time:number,
):CombatVisual[]{
  const output=current.filter(v=>v.start+v.duration>=time);
  for(const event of events){
    const visual=visualFromEvent(event);
    if(visual&&visual.start+visual.duration>=time)output.push(visual);
  }
  return output.slice(-MAX_COMBAT_VISUALS);
}

export function visualProgress(visual:CombatVisual, time:number):number{
  return clamp((time-visual.start)/visual.duration,0,1);
}
