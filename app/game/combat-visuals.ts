import { HERO_CLASSES } from "./config";
import type { EntityId, GameEvent, Team, Vec2 } from "./types";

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
  playerRelation?: "outgoing" | "incoming";
};
const teamColor = (team: Team) => team === "verdant" ? "#69e5a7" : "#ff886f";
const clamp = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n));
const distance = (a: Vec2,b:Vec2) => Math.hypot(a.x-b.x,a.y-b.y);
// A settled attack is a brief trace, not a projectile awaiting collision.
export const SETTLED_HIT_DURATION = 0.32;
const copy = (p:Vec2):Vec2 => ({x:p.x,y:p.y});

/** Convert authoritative events into transient render-only feedback. The
 * simulator still resolves damage at its existing tick, not after the tracer. */
function relatedTracer(playerId:EntityId|undefined,source:EntityId,target?:EntityId):Pick<CombatVisual,"playerRelation">{
  if(!playerId)return {};
  if(source===playerId)return {playerRelation:"outgoing"};
  if(target===playerId)return {playerRelation:"incoming"};
  return {};
}
export function visualFromEvent(event:GameEvent,playerId?:EntityId):CombatVisual|null{
  if(event.type==="attack"){
    const from=copy(event.sourcePosition),to=copy(event.targetPosition);
    const duration=SETTLED_HIT_DURATION;
    return {kind:event.attackStyle,start:event.at,duration,from,to,color:teamColor(event.sourceTeam),radius:event.attackStyle==="tower"?7:event.attackStyle==="siege"?5:3,
      ...(event.attackStyle==="melee"?{}:relatedTracer(playerId,event.sourceId,event.targetId))};
  }
  if(event.type==="damage"){
    // Actual hit/absorption tick remains visible independently of the tracer.
    const to=copy(event.targetPosition);
    return {kind:"impact",start:event.at,duration:SETTLED_HIT_DURATION,from:to,to,color:event.amount>0?"#ffdc9a":"#b7e0ff",radius:event.targetRadius+6};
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
    return {...base,kind:"beam",duration:SETTLED_HIT_DURATION,to:end,radius:ability.radius,...relatedTracer(playerId,event.heroId)};
  }
  if(event.heroClass==="arcanist"&&event.slot==="Q")
    return {...base,kind:"orb",duration:SETTLED_HIT_DURATION,radius:9,...relatedTracer(playerId,event.heroId,event.targetId)};
  if(event.heroClass==="arcanist"&&event.slot==="R")
    return {...base,kind:"area",duration:Math.max(0.35,ability.delay??1),radius:ability.radius};
  return {...base,kind:"area",duration:0.52,radius:ability.radius};
}

export function collectCombatVisuals(
  current:readonly CombatVisual[],events:readonly GameEvent[],time:number,playerId?:EntityId,
):CombatVisual[]{
  const output=current.filter(v=>v.start+v.duration>=time);
  for(const event of events){
    const visual=visualFromEvent(event,playerId);
    if(visual&&visual.start+visual.duration>=time)output.push(visual);
  }
  return output.slice(-MAX_COMBAT_VISUALS);
}

export function visualProgress(visual:CombatVisual, time:number):number{
  return clamp((time-visual.start)/visual.duration,0,1);
}

/** A ray whose leading tip is already at the target on the damage tick.
 * Retract/fade the tail only; never imply a second collision is pending.
 * Penetrating beams use the endpoint of their actual range (not a hit marker). */
export function settledTracerGeometry(visual:CombatVisual,time:number):{head:Vec2;tail:Vec2;alpha:number}|null{
  if(!["arrow","orb","siege","tower","beam"].includes(visual.kind))return null;
  const p=visualProgress(visual,time),fade=1-p;
  return {
    head:copy(visual.to),
    tail:{x:visual.from.x+(visual.to.x-visual.from.x)*p*.72,y:visual.from.y+(visual.to.y-visual.from.y)*p*.72},
    alpha:fade,
  };
}

export const tracerStrokeWidth=(visual:CombatVisual):number=>visual.kind==="beam"?7:Math.max(2,visual.radius*.85);
export const tracerSourceRingRadius=(visual:CombatVisual):number=>Math.min(13,Math.max(10,visual.radius+3));
export const impactFlashRadius=(visual:CombatVisual,time:number):number=>visual.radius*(.65+visualProgress(visual,time)*.5);

/** An actual impact flashing where an emphasized settled trace intersects
 * its ring must paint afterward, once, with its existing fade and radius.
 * Unrelated impacts stay in chronological order. All geometry is from the
 * native event, not a unit's subsequently moved position. */
export function impactIntersectsPlayerTrace(impact:CombatVisual,trace:CombatVisual,time:number):boolean{
  if(impact.kind!=="impact"||!trace.playerRelation||time<impact.start||time>=impact.start+impact.duration||
     time<trace.start||time>=trace.start+trace.duration||distance(trace.from,trace.to)<=1)return false;
  const ray=settledTracerGeometry(trace,time);if(!ray)return false;
  const r=impactFlashRadius(impact,time);
  const intersectsSegment=(a:Vec2,b:Vec2,width:number)=>{
    const dx=b.x-a.x,dy=b.y-a.y,den=dx*dx+dy*dy;
    const t=den?clamp(((impact.to.x-a.x)*dx+(impact.to.y-a.y)*dy)/den,0,1):0;
    const nearest=distance(impact.to,{x:a.x+dx*t,y:a.y+dy*t}),farthest=Math.max(distance(impact.to,a),distance(impact.to,b));
    const extent=width/2+1;
    return nearest<=r+extent&&farthest>=Math.max(0,r-extent);
  };
  const sourceRadius=tracerSourceRingRadius(trace),sourceDistance=distance(impact.to,trace.from);
  return intersectsSegment(ray.tail,ray.head,tracerStrokeWidth(trace)+5)||
    intersectsSegment(trace.from,trace.to,trace.kind==="beam"?trace.radius*1.15:2)||
    (sourceDistance<=r+sourceRadius+2&&sourceDistance>=Math.max(0,Math.abs(r-sourceRadius)-2));
}
