import type {GameEvent,GameState,Vec2} from "./game/types";
import {OBSERVED_ACTION_SECONDS} from "./game/observed-actions";

export interface ObservedFriendlyMelee {
  sourceId:string;targetId:string;at:number;
}
type Visibility=(point:Vec2)=>boolean;
type Cache=Map<string,ObservedFriendlyMelee>;
const localPlayer=(state:GameState)=>state.heroes.find(hero=>hero.id===state.playerHeroId);
const heroById=(state:GameState,id:string)=>state.heroes.find(hero=>hero.id===id);

/** Presentation only. The existing enemy action cache is independent. */
export function pruneObservedFriendlyMelee(actions:Cache,state:GameState,visible:Visibility):void{
  if(!actions.size)return;
  const own=localPlayer(state);
  if(!own?.alive||state.status!=="playing"){actions.clear();return;}
  for(const [id,action] of actions){
    const source=heroById(state,id),target=heroById(state,action.targetId);
    if(state.time-action.at>OBSERVED_ACTION_SECONDS+1e-9||!source?.alive||source.id===own.id||source.team!==own.team||
      !target?.alive||target.team===own.team||!visible(source.position)||!visible(target.position))actions.delete(id);
  }
}

/** Only the directly adjacent positive physical settlement of a real allied
 * hero melee event qualifies, with both receipt and current points visible.
 * No orders, target prediction, ground casts or offscreen data are read. */
export function collectObservedFriendlyMelee(actions:Cache,state:GameState,events:readonly GameEvent[],visible:Visibility):void{
  const own=localPlayer(state);
  if(!own?.alive||state.status!=="playing"){actions.clear();return;}
  pruneObservedFriendlyMelee(actions,state,visible);
  for(let i=0;i<events.length;i++){
    const event=events[i];
    if(event.type==="death"||event.type==="respawn"){
      const id=event.type==="death"?event.entityId:event.heroId;
      if(id===own.id)actions.clear();
      else for(const [sourceId,action] of actions)if(sourceId===id||action.targetId===id)actions.delete(sourceId);
      continue;
    }
    if((event.type!=="attack"&&event.type!=="cast")||event.sourceTeam!==own.team)continue;
    const sourceId=event.type==="attack"?event.sourceId:event.heroId;
    const source=heroById(state,sourceId);
    if(!source||source.id===own.id||source.team!==own.team)continue;
    // Any newer real action supersedes prior observation, even if hidden or
    // nonqualifying; do not display a cast or guess a target from it.
    actions.delete(sourceId);
    if(event.type!=="attack"||event.attackStyle!=="melee"||source.heroClass!=="guardian"||!source.alive)continue;
    const target=heroById(state,event.targetId),damage=events[i+1];
    if(!target?.alive||target.team===own.team||damage?.type!=="damage"||
      damage.tick!==event.tick||damage.sourceId!==sourceId||damage.targetId!==target.id||
      damage.damageType!=="physical"||damage.amount<=0||state.time-event.at>OBSERVED_ACTION_SECONDS+1e-9||
      !visible(event.sourcePosition)||!visible(event.targetPosition)||!visible(source.position)||!visible(target.position))continue;
    actions.set(sourceId,{sourceId,targetId:target.id,at:event.at});
  }
}

export function visibleObservedFriendlyMelee(actions:Cache,sourceId:string,state:GameState,visible:Visibility):
  (ObservedFriendlyMelee&{targetName:string})|null{
  pruneObservedFriendlyMelee(actions,state,visible);
  const action=actions.get(sourceId);
  const target=action?heroById(state,action.targetId):undefined;
  // Names are resolved only from the current, pruned visible target.
  return action&&target?{...action,targetName:target.name}:null;
}
