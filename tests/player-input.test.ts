import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,issueAttack,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {panelShortcutCloses,shouldCancelPlayerAim,shouldIgnoreBattleShortcut} from "../app/game/player-input";

function fixture(){
  const state=createGameState("ranger","player-input-life");
  const player=state.heroes.find(h=>h.isPlayer)!;
  const enemy=state.heroes.find(h=>h.team!==player.team)!;
  for(const h of state.heroes){h.aiDecisionRemaining=999;h.order={type:"idle"};}
  for(const t of state.towers)t.attackCooldown=999;
  for(const c of state.creeps){c.attackCooldown=999;c.moveSpeed=0;}
  drainEvents(state);
  return {state,player,enemy};
}

test("actual AI hero death must not clear a living player's unfinished aim",()=>{
  const {state,player,enemy}=fixture();
  enemy.position={x:player.position.x+80,y:player.position.y};enemy.health=1;
  assert.equal(issueAttack(state,enemy.id).ok,true);
  stepGame(state,FIXED_STEP_SECONDS);
  const events=drainEvents(state);
  assert.ok(events.some(e=>e.type==="death"&&e.entityId===enemy.id));
  const before=structuredClone(state);
  assert.equal(shouldCancelPlayerAim(state,events),false);
  assert.deepEqual(state,before);
});

test("native player death and respawn invalidate aim even in a single event batch; finished games also clear it",()=>{
  const {state,player}=fixture();
  const tower=state.towers.find(t=>t.team!==player.team&&t.lane==="mid"&&t.tier===1)!;
  player.position={...tower.position};player.health=1;
  tower.attackCooldown=0;tower.targetId=player.id;
  stepGame(state,FIXED_STEP_SECONDS);
  const death=drainEvents(state);
  assert.ok(death.some(e=>e.type==="death"&&e.entityId===player.id));
  assert.equal(player.alive,false);assert.equal(shouldCancelPlayerAim(state,death),true);
  assert.equal(shouldCancelPlayerAim(state,[]),true);
  tower.attackCooldown=999;
  for(let i=0;i<400;i++)stepGame(state,FIXED_STEP_SECONDS);
  const respawn=drainEvents(state);
  assert.ok(respawn.some(e=>e.type==="respawn"&&e.heroId===player.id));
  assert.ok(player.alive);assert.equal(shouldCancelPlayerAim(state,[]),false);
  assert.equal(shouldCancelPlayerAim(state,death.concat(respawn)),true);
  assert.equal(shouldCancelPlayerAim(state,respawn),true);
  state.status="defeat";assert.equal(shouldCancelPlayerAim(state,[]),true);
});


test("only the active panel's own unmodified nonediting shortcut closes it",()=>{
  const normal={editable:false,modified:false,composing:false,repeat:false};
  assert.equal(panelShortcutCloses("shop","B",normal),true);
  assert.equal(panelShortcutCloses("scoreboard","t",normal),true);
  for(const [panel,key] of [["shop","T"],["scoreboard","B"],["help","B"],["help","T"],["shop","Q"],["shop","H"],[null,"B"]] as const)
    assert.equal(panelShortcutCloses(panel,key,normal),false);
  for(const key of ["editable","modified","composing","repeat"] as const){
    assert.equal(panelShortcutCloses("shop","B",{...normal,[key]:true}),false);
    assert.equal(panelShortcutCloses("scoreboard","T",{...normal,[key]:true}),false);
  }
});


test("ordinary battle shortcuts leave Ctrl/Alt/Meta/IME chords alone while preserving Shift and Escape",()=>{
  const normal={ctrlKey:false,altKey:false,metaKey:false,isComposing:false};
  for(const key of ["A","M","Q","W","E","R","S","H","B","T","F","P"," ","ArrowRight"]){
    assert.equal(shouldIgnoreBattleShortcut(key,normal),false);
    const shifted={...normal,shiftKey:true};
    assert.equal(shouldIgnoreBattleShortcut(key,shifted),false);
    for(const modifier of ["ctrlKey","altKey","metaKey","isComposing"] as const){
      const options={...normal,[modifier]:true};
      assert.equal(shouldIgnoreBattleShortcut(key,options),true);
      assert.equal(shouldIgnoreBattleShortcut("Escape",options),false);
    }
  }
});
