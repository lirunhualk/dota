import type {GameEvent,EntityId,Vec2} from "./types";

/** Render-only damage readout. Keep its own small cap so numbers never evict
 * attack tracers. Only player-involved damage is shown to avoid lane clutter. */
export const MAX_DAMAGE_POPUPS=36;
export const DAMAGE_POPUP_DURATION=.65;
export type DamagePopup={key:string;tick:number;start:number;targetId:EntityId;position:Vec2;targetRadius:number;direction:"outgoing"|"incoming";amount:number;lane:number;packets:number};

export function collectDamagePopups(current:readonly DamagePopup[],events:readonly GameEvent[],time:number,playerId:EntityId):DamagePopup[]{
  const output=current.filter(p=>p.start+DAMAGE_POPUP_DURATION>=time);
  for(const e of events){
    if(e.type!=="damage"||!Number.isFinite(e.amount)||e.amount<0||e.at>time||e.at+DAMAGE_POPUP_DURATION<time)continue;
    const direction=e.targetId===playerId?"incoming":e.sourceId===playerId?"outgoing":null;
    if(!direction)continue;
    const key=e.tick+"/"+e.targetId+"/"+direction;
    const index=output.findIndex(p=>p.key===key);
    if(index>=0){const previous=output[index];output[index]={...previous,amount:previous.amount+e.amount,packets:previous.packets+1};continue;}
    // Simultaneous damage packets on one target are summed, not each painted
    // directly on top of the other. Successive nearby ticks fan out slightly.
    const active=output.filter(p=>p.targetId===e.targetId);
    const used=new Set(active.map(p=>p.lane));
    const lane=[0,1,2,3,4,5].find(n=>!used.has(n))??(active.length%6);
    output.push({key,tick:e.tick,start:e.at,targetId:e.targetId,position:{...e.targetPosition},targetRadius:e.targetRadius,direction,amount:e.amount,lane,packets:1});
  }
  return output.slice(-MAX_DAMAGE_POPUPS);
}

/** Amount is the actual post-armor/shield damage event packet, not what the
 * remaining HP can lose when a lethal hit overkills it. Never display a fake
 * critical hit or a raw ability damage stat. */
export function damagePopupLabel(p:Pick<DamagePopup,"amount"|"direction">):string{
  if(p.amount===0)return "0";
  const amount=p.amount<.5?"<1":String(Math.round(p.amount));
  return p.direction==="incoming"?"−"+amount:amount;
}
export function damagePopupColor(p:Pick<DamagePopup,"amount"|"direction">):string{
  return p.amount===0?"#b7e0ff":p.direction==="incoming"?"#ff8a8a":"#ffe6a0";
}
export function damagePopupDisplay(p:DamagePopup,time:number):{offset:Vec2;alpha:number}|null{
  const age=time-p.start;if(age<0||age>DAMAGE_POPUP_DURATION)return null;
  const progress=age/DAMAGE_POPUP_DURATION;
  const laneOffsets=[0,-24,24,-42,42,0];
  return {offset:{x:laneOffsets[p.lane]??0,y:-p.targetRadius-38-progress*24-(p.lane===5?16:0)},alpha:progress<.6?1:Math.max(0,(1-progress)/.4)};
}
