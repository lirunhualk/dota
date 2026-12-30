import {test} from "node:test";
import assert from "node:assert/strict";
import {createGameState,drainEvents,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {nextWavePreview} from "../app/game/wave-preview";
import type {GameEvent} from "../app/game/types";

test("next-wave cue matches actual native ordinary and siege waves, without changing state",()=>{
  const state=createGameState("ranger","wave-preview");
  const initial=drainEvents(state).filter(e=>e.type==="spawn"&&e.entityKind==="creep");
  assert.equal(initial.length,24);
  assert.deepEqual(nextWavePreview(state),{number:2,seconds:20,siege:false});
  for(const [n,tick,total,siege] of [[2,600,24,0],[3,1200,30,6],[4,1800,24,0]]){
    while(state.tick<tick-30)stepGame(state,FIXED_STEP_SECONDS);
    drainEvents(state);
    const before=structuredClone(state);
    assert.deepEqual(nextWavePreview(state),{number:n,seconds:1,siege:siege>0});
    assert.deepEqual(state,before);
    while(state.tick<tick)stepGame(state,FIXED_STEP_SECONDS);
    const ev=drainEvents(state);
    assert.deepEqual(ev.filter(e=>e.type==="wave").map(e=>e.waveNumber),[n]);
    const spawn=ev.filter((e):e is Extract<GameEvent,{type:"spawn"}>=>e.type==="spawn"&&e.entityKind==="creep");
    assert.equal(spawn.length,total);
    assert.equal(spawn.filter(e=>e.entityId.includes("-siege-")).length,siege);
    assert.equal(spawn.filter(e=>e.team==="verdant").length,total/2);
    assert.equal(nextWavePreview(state)?.seconds,20);
  }
  state.status="victory";
  assert.equal(nextWavePreview(state),null);
});
