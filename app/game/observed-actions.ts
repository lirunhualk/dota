import type { GameEvent, GameState, HeroState, TargetableEntity, Vec2 } from "./types";

export const OBSERVED_ACTION_SECONDS=1.2;
export interface ObservedHeroAction {
  sourceId:string;
  targetId:string;
  kind:"attack"|"cast";
  label:string;
  targetName:string;
  at:number;
}
type Visibility=(position:Vec2)=>boolean;
const laneName={top:"上路",mid:"中路",bottom:"下路"};
const creepName={melee:"近战兵",ranged:"远程兵",siege:"攻城兵"};

const player=(state:GameState)=>state.heroes.find(hero=>hero.id===state.playerHeroId);
const targetEntity=(state:GameState,id:string):TargetableEntity|undefined=>
  state.heroes.find(hero=>hero.id===id)??state.creeps.find(creep=>creep.id===id)??
  state.towers.find(tower=>tower.id===id)??state.cores.find(core=>core.id===id);
const targetLabel=(target:TargetableEntity,own:HeroState):string=>
  target.id===own.id?"你":target.kind==="hero"?target.name:
  target.kind==="creep"?`${laneName[target.lane]}${creepName[target.creepType]}`:
  target.kind==="tower"?`${laneName[target.lane]}${target.tier===1?"外塔":"内塔"}`:"己方核心";

/** A bounded presentation cache keyed only by observed enemy hero sources.
 * Never derive a target from an AI order, target preference or future spell. */
export function pruneObservedHeroActions(actions:Map<string,ObservedHeroAction>,state:GameState,visible:Visibility):void{
  if(!actions.size)return;
  const own=player(state);
  if(!own?.alive||state.status!=="playing"){actions.clear();return;}
  for(const [sourceId,action] of actions){
    const source=state.heroes.find(hero=>hero.id===sourceId),target=targetEntity(state,action.targetId);
    if(state.time-action.at>OBSERVED_ACTION_SECONDS+1e-9||!source?.alive||source.team===own.team||
      !target?.alive||target.team!==own.team||!visible(source.position)||!visible(target.position))actions.delete(sourceId);
  }
}

export function collectObservedHeroActions(actions:Map<string,ObservedHeroAction>,state:GameState,events:readonly GameEvent[],visible:Visibility):void{
  const own=player(state);
  if(!own?.alive||state.status!=="playing"){actions.clear();return;}
  pruneObservedHeroActions(actions,state,visible);
  for(const event of events){
    if(event.type==="death"||event.type==="respawn"){
      const id=event.type==="death"?event.entityId:event.heroId;
      if(id===own.id)actions.clear();
      else for(const [sourceId,action] of actions)if(sourceId===id||action.targetId===id)actions.delete(sourceId);
      continue;
    }
    if(event.type!=="attack"&&event.type!=="cast")continue;
    if(event.sourceTeam===own.team||!event.targetId)continue;
    const sourceId=event.type==="attack"?event.sourceId:event.heroId;
    // A later targeted action by the same source supersedes the earlier one,
    // even when the later event is offscreen or its target is already gone.
    const source=state.heroes.find(hero=>hero.id===sourceId);
    if(!source)continue;
    actions.delete(sourceId);
    const target=targetEntity(state,event.targetId);
    const destination=event.type==="attack"?event.targetPosition:event.position;
    if(!source.alive||source.team===own.team||!target?.alive||target.team!==own.team||
      state.time-event.at>OBSERVED_ACTION_SECONDS+1e-9||!visible(event.sourcePosition)||!visible(destination)||
      !visible(source.position)||!visible(target.position))continue;
    actions.set(sourceId,{sourceId,targetId:target.id,kind:event.type,label:event.type==="attack"?"最近普攻":`最近 ${event.abilityName}`,
      targetName:targetLabel(target,own),at:event.at});
  }
}

export function observedHeroAction(actions:Map<string,ObservedHeroAction>,sourceId:string,state:GameState,visible:Visibility):ObservedHeroAction|null{
  pruneObservedHeroActions(actions,state,visible);
  return actions.get(sourceId)??null;
}
