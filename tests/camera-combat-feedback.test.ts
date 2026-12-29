import assert from "node:assert/strict";
import test from "node:test";
import { cameraForFrame, cameraDirection, clampCursor, DEFAULT_TIME_SCALE, moveCursor, nextTimeScale, panCamera, CAMERA_SPEED } from "../app/game/camera";
import { collectCombatVisuals, MAX_COMBAT_VISUALS, SETTLED_HIT_DURATION, settledTracerGeometry, visualFromEvent, visualProgress } from "../app/game/combat-visuals";
import { HERO_CLASSES, MAP_HEIGHT, MAP_WIDTH } from "../app/game/config";
import { castAbility, createGameState, drainEvents, issueAttack, issueMove, issueAttackMove, holdPosition, stepGame, FIXED_STEP_SECONDS } from "../app/game/engine";
import { screenToWorld, minimapToWorld, minimapRoute, directPlayerAttackTarget } from "../app/game/render";
import type { GameEvent, HeroClass } from "../app/game/types";

const viewport={width:1000,height:700};
const keys=new Set<string>();

test("default game time is half speed; fixed-step rules remain identical at equal game time",()=>{
  assert.equal(DEFAULT_TIME_SCALE,.5);
  assert.deepEqual([nextTimeScale(.5),nextTimeScale(1),nextTimeScale(2)],[1,2,.5]);
  const slow=createGameState("guardian","tempo"),normal=createGameState("guardian","tempo");
  for(let i=0;i<240;i++)stepGame(slow,(1/60)*DEFAULT_TIME_SCALE);
  for(let i=0;i<120;i++)stepGame(normal,1/60);
  assert.equal(slow.tick,60);assert.deepEqual(slow,normal);
});

test("virtual cursor cannot escape any edge; edge pressure scrolls continuously without mouse movement",()=>{
  const point=moveCursor({x:500,y:350},{x:20000,y:-20000},viewport);
  assert.deepEqual(point,{x:999,y:0});
  assert.deepEqual(clampCursor({x:-1,y:999},viewport),{x:0,y:699});
  const r=cameraDirection({x:999,y:350},viewport,keys);
  assert.deepEqual(r,{x:1,y:0});
  const a={x:1200,y:1000},b=panCamera(a,viewport,r,0.25),c=panCamera(b,viewport,r,0.25);
  assert.equal(b.x-a.x,CAMERA_SPEED/4);
  assert.equal(c.x-b.x,CAMERA_SPEED/4);
  assert.deepEqual(cameraDirection({x:500,y:350},viewport,keys),{x:0,y:0});
  assert.ok(cameraDirection({x:990,y:350},viewport,keys).x<1);
  assert.deepEqual(cameraDirection(null,viewport,keys),{x:0,y:0});
});

test("diagonal and keys never exceed camera speed; map clamps on every viewport and aim updates",()=>{
  const dir=cameraDirection({x:999,y:699},viewport,new Set(["ArrowRight","ArrowDown"]));
  assert.ok(Math.abs(Math.hypot(dir.x,dir.y)-1)<1e-10);
  assert.deepEqual(cameraDirection({x:999,y:350},viewport,new Set(["ArrowLeft"])),{x:0,y:0});
  assert.deepEqual(panCamera({x:MAP_WIDTH,y:MAP_HEIGHT},viewport,dir,10),{x:MAP_WIDTH-500,y:MAP_HEIGHT-350});
  assert.deepEqual(panCamera({x:1000,y:1000},{width:MAP_WIDTH+100,height:MAP_HEIGHT+100},dir,10),{x:MAP_WIDTH/2,y:MAP_HEIGHT/2});
  const cursor={x:999,y:350},a={x:1200,y:1000},b=panCamera(a,viewport,{x:1,y:0},.1);
  assert.equal(screenToWorld(cursor,b,viewport).x-screenToWorld(cursor,a,viewport).x,CAMERA_SPEED*.1);
});

test("HUD overlap suppresses only pointer edge pressure; battlefield, keys and Space follow retain exact camera speed",()=>{
  const camera={x:1600,y:1100},cursor={x:500,y:699};
  const ms=.5;
  assert.deepEqual(cameraForFrame(camera,viewport,cursor,keys,ms,true,null,false),camera);
  assert.deepEqual(cameraForFrame(camera,viewport,cursor,keys,ms,true,null,true),{x:1600,y:1100+CAMERA_SPEED*ms});
  assert.deepEqual(cameraForFrame(camera,viewport,cursor,new Set(["ArrowUp"]),ms,true,null,false),{x:1600,y:1100-CAMERA_SPEED*ms});
  const player={x:1500,y:1000};
  assert.deepEqual(cameraForFrame(camera,viewport,cursor,new Set([" ","ArrowUp"]),ms,true,player,false),player);
  assert.deepEqual(cameraForFrame(camera,viewport,cursor,keys,ms,false,null,true),camera);
});

test("native hero attack and actual damage share the exact impact tick, trail remembers dead/moved targets",()=>{
  const state=createGameState("ranger","feedback-attack");
  const hero=state.heroes.find(h=>h.isPlayer)!;
  const enemy=state.heroes.find(h=>h.team!==hero.team)!;
  enemy.position={x:hero.position.x+100,y:hero.position.y};
  enemy.health=1;
  for(const ai of state.heroes.filter(h=>!h.isPlayer))ai.aiDecisionRemaining=999;
  const targetBefore={...enemy.position};const fromBefore={...hero.position};
  drainEvents(state);
  assert.equal(issueAttack(state,enemy.id).ok,true);
  stepGame(state,FIXED_STEP_SECONDS);
  const events=drainEvents(state);
  const attack=events.find(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===enemy.id);
  const hit=events.find(e=>e.type==="damage"&&e.sourceId===hero.id&&e.targetId===enemy.id);
  assert.ok(attack?.type==="attack"&&hit?.type==="damage");
  assert.equal(attack.tick,hit.tick);assert.equal(attack.attackStyle,"arrow");
  assert.deepEqual(attack.sourcePosition,fromBefore);
  // AI may have moved before the attack, so validate actual event geometry.
  assert.deepEqual(attack.targetPosition,hit.targetPosition);
  assert.ok(Math.hypot(attack.targetPosition.x-targetBefore.x,attack.targetPosition.y-targetBefore.y)<20);
  const arrow=visualFromEvent(attack)!;const flash=visualFromEvent(hit)!;
  enemy.position={x:1000,y:1000};hero.position={x:20,y:20};
  assert.deepEqual(arrow.from,fromBefore);assert.deepEqual(arrow.to,hit.targetPosition);
  assert.deepEqual(flash.to,hit.targetPosition);assert.equal(flash.kind,"impact");
  assert.equal(visualProgress(arrow,arrow.start),0);assert.equal(visualProgress(arrow,arrow.start+arrow.duration*2),1);
});

test("all hero skills produce accurate visual geometry; dash captures pre-cast origin",()=>{
  for(const heroClass of ["guardian","ranger","arcanist"] as HeroClass[]){
    const state=createGameState(heroClass,`skills-${heroClass}`),hero=state.heroes.find(h=>h.isPlayer)!;
    const enemy=state.heroes.find(h=>h.team!==hero.team)!;
    for(const slot of ["Q","W","E","R"] as const){
      const a=HERO_CLASSES[heroClass].abilities[slot];
      const origin={...hero.position};
      enemy.position={x:origin.x+40,y:origin.y};
      const target=a.targetMode==="self"?undefined:a.targetMode==="unit"?enemy.id:{x:origin.x+40,y:origin.y};
      hero.mana=hero.stats.maxMana;
      drainEvents(state);assert.equal(castAbility(state,slot,target).ok,true,`${heroClass} ${slot}`);
      const cast=drainEvents(state).find(e=>e.type==="cast");
      assert.ok(cast?.type==="cast");
      assert.deepEqual(cast.sourcePosition,origin);
      const visual=visualFromEvent(cast)!;assert.deepEqual(visual.from,origin);
      assert.equal(visual.label,a.name);
      if(heroClass==="ranger"&&slot==="Q"){
        assert.equal(visual.kind,"beam");assert.equal(visual.to.x,origin.x+a.range);
        assert.equal(visual.radius,a.radius);
      }
      if(a.targetMode==="self")assert.equal(visual.kind,"aura");
      if(slot==="E"&&heroClass!=="guardian"){
        assert.equal(visual.kind,"dash");assert.deepEqual(visual.to,hero.position);assert.notDeepEqual(visual.from,visual.to);
      }
      assert.equal(castAbility(state,slot,target).ok,false);
      assert.ok(!drainEvents(state).some(e=>e.type==="cast"));
    }
    if(heroClass==="arcanist"){
      for(let i=0;i<90;i++)stepGame(state,1/30);
      const impact=drainEvents(state).find(e=>e.type==="abilityImpact"&&e.sourceId===hero.id);
      assert.ok(impact?.type==="abilityImpact");
      const visual=visualFromEvent(impact)!;assert.equal(visual.kind,"meteor");
      assert.equal(visual.radius,HERO_CLASSES.arcanist.abilities.R.radius);
      assert.deepEqual(visual.to,impact.position);
    }
  }
});

test("visible effects are bounded and stale events are never replayed after time advances",()=>{
  const event:GameEvent={type:"attack",at:4,tick:120,sourceId:"a",targetId:"b",sourcePosition:{x:0,y:0},targetPosition:{x:400,y:20},sourceTeam:"verdant",attackStyle:"tower"};
  const visuals=collectCombatVisuals([],Array.from({length:500},()=>event),4);
  assert.equal(visuals.length,MAX_COMBAT_VISUALS);assert.ok(visuals.every(v=>v.kind==="tower"));
  assert.deepEqual(collectCombatVisuals(visuals,[event],10),[]);
});

test("native lane fights produce distinct melee, ranged, siege and tower tracers",()=>{
  const state=createGameState("guardian","all-attack-sources");
  const styles=new Set<string>();
  for(let i=0;i<120;i++){
    stepGame(state,1);
    for(const event of drainEvents(state)){
      if(event.type!=="attack")continue;
      const visual=visualFromEvent(event);
      assert.equal(visual?.kind,event.attackStyle);
      assert.deepEqual(visual?.from,event.sourcePosition);
      assert.deepEqual(visual?.to,event.targetPosition);
      styles.add(event.attackStyle);
    }
  }
  for(const style of ["melee","arrow","siege","tower"])assert.ok(styles.has(style),style);
});


test("a legal long-range lethal tower attack has an immediate settled tip and no later impact",()=>{
  const state=createGameState("guardian","settled-tower"),hero=state.heroes.find(h=>h.isPlayer)!;
  const tower=state.towers.find(t=>t.team!==hero.team)!;
  for(const h of state.heroes)h.aiDecisionRemaining=999;
  hero.position={x:tower.position.x+Math.min(420,tower.attackRange),y:tower.position.y};
  hero.health=1;tower.attackCooldown=0;tower.targetId=hero.id;
  for(const t of state.towers)if(t.id!==tower.id)t.attackCooldown=999;
  drainEvents(state);stepGame(state,FIXED_STEP_SECONDS);
  const events=drainEvents(state),attack=events.find(e=>e.type==="attack"&&e.sourceId===tower.id&&e.targetId===hero.id),hit=events.find(e=>e.type==="damage"&&e.sourceId===tower.id&&e.targetId===hero.id);
  assert.ok(attack?.type==="attack"&&hit?.type==="damage");
  assert.equal(attack.tick,hit.tick);assert.ok(events.some(e=>e.type==="death"&&e.entityId===hero.id));assert.equal(hero.alive,false);
  const ray=visualFromEvent(attack)!,impact=visualFromEvent(hit)!;
  assert.equal(ray.duration,SETTLED_HIT_DURATION);assert.equal(ray.duration,impact.duration);assert.equal(ray.start,impact.start);
  const first=settledTracerGeometry(ray,ray.start)!,half=settledTracerGeometry(ray,ray.start+ray.duration/2)!;
  assert.deepEqual(first.head,hit.targetPosition);assert.deepEqual(first.tail,attack.sourcePosition);assert.equal(first.alpha,1);
  assert.deepEqual(half.head,first.head);assert.ok(Math.abs(half.alpha-.5)<1e-9);assert.notDeepEqual(half.tail,first.tail);
  const end=ray.start+ray.duration+.001;
  assert.deepEqual(collectCombatVisuals([ray,impact],[],end),[]);
  assert.equal(settledTracerGeometry(impact,impact.start),null);
});

test("true delayed meteor warns before authoritative impact; never creates an early settled tracer",()=>{
  const state=createGameState("arcanist","settled-meteor"),hero=state.heroes.find(h=>h.isPlayer)!;
  const target={x:hero.position.x+100,y:hero.position.y};
  drainEvents(state);assert.equal(castAbility(state,"R",target).ok,true);
  const casts=drainEvents(state),cast=casts.find(e=>e.type==="cast");assert.ok(cast?.type==="cast");
  const warning=visualFromEvent(cast)!;assert.equal(warning.kind,"area");assert.equal(settledTracerGeometry(warning,warning.start),null);
  assert.ok(!casts.some(e=>e.type==="abilityImpact"));
  const delay=HERO_CLASSES.arcanist.abilities.R.delay!;
  stepGame(state,delay/2);assert.ok(!drainEvents(state).some(e=>e.type==="abilityImpact"));
  for(let i=0;i<Math.ceil(delay/FIXED_STEP_SECONDS)+3;i++)stepGame(state,FIXED_STEP_SECONDS);
  const impact=drainEvents(state).find(e=>e.type==="abilityImpact"&&e.sourceId===hero.id);
  assert.ok(impact?.type==="abilityImpact");assert.ok(impact.at>=cast.at+delay-FIXED_STEP_SECONDS);
  const visual=visualFromEvent(impact)!;assert.equal(visual.kind,"meteor");assert.equal(visual.start,impact.at);
  assert.equal(settledTracerGeometry(visual,visual.start),null);
});


test("minimap coordinates map independently of camera and pure movement overrides hold without targeting",()=>{
  for(const viewport of [{width:204,height:142},{width:174,height:120}]){
    const center=minimapToWorld({x:viewport.width*.5,y:viewport.height*.5},viewport);
    assert.deepEqual(center,{x:MAP_WIDTH/2,y:MAP_HEIGHT/2});
    const corner=minimapToWorld({x:-1,y:viewport.height+1},viewport);
    assert.deepEqual(corner,{x:0,y:MAP_HEIGHT});
    const state=createGameState("ranger","minimap-order"),hero=state.heroes.find(h=>h.isPlayer)!;
    const enemy=state.heroes.find(h=>h.team!==hero.team)!;
    enemy.position={...center};
    assert.equal(holdPosition(state).ok,true);
    assert.equal(issueMove(state,center).ok,true);
    assert.deepEqual(hero.order,{type:"move",destination:center});
    assert.equal(issueAttackMove(state,corner).ok,true);
    assert.deepEqual(hero.order,{type:"attackMove",destination:{x:24,y:MAP_HEIGHT-24}});
  }
});


test("minimap route follows actual player order and position; never persists after stop, hold, death, or match end",()=>{
  const state=createGameState("ranger","minimap-route"),player=state.heroes.find(h=>h.isPlayer)!;
  const view={width:174,height:120},destination={x:MAP_WIDTH*.8,y:MAP_HEIGHT*.65};
  player.position={x:MAP_WIDTH*.25,y:MAP_HEIGHT*.75};
  assert.equal(minimapRoute(state,view),null);
  assert.equal(issueMove(state,destination).ok,true);
  const route=minimapRoute(state,view)!;
  assert.deepEqual(route,{kind:"move",from:{x:view.width*.25,y:view.height*.75},to:{x:view.width*.8,y:view.height*.65}});
  player.position={x:MAP_WIDTH*.5,y:MAP_HEIGHT*.5};
  assert.deepEqual(minimapRoute(state,view)?.from,{x:87,y:60});
  assert.deepEqual(minimapRoute(state,view)?.to,route.to);
  assert.equal(issueAttackMove(state,destination).ok,true);
  assert.equal(minimapRoute(state,view)?.kind,"attackMove");
  assert.equal(holdPosition(state).ok,true);assert.equal(minimapRoute(state,view),null);
  const nearby={x:player.position.x+5,y:player.position.y};
  assert.equal(issueMove(state,nearby).ok,true);assert.ok(minimapRoute(state,view));
  for(let i=0;i<5;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.deepEqual(player.position,nearby);assert.equal(player.order.type,"idle");assert.equal(minimapRoute(state,view),null);
  issueMove(state,destination);player.alive=false;assert.equal(minimapRoute(state,view),null);
  player.alive=true;state.status="victory";assert.equal(minimapRoute(state,view),null);
});

test("direct attack route follows the actual live enemy, not a predicted destination or hold/attack-move target",()=>{
  const state=createGameState("ranger","minimap-direct-attack"),player=state.heroes.find(h=>h.isPlayer)!;
  const enemy=state.heroes.find(h=>h.team!==player.team)!;
  const view={width:160,height:110};
  player.position={x:800,y:1650};enemy.position={x:1600,y:550};
  assert.equal(issueAttack(state,enemy.id).ok,true);
  const before=structuredClone(state);
  assert.equal(directPlayerAttackTarget(state)?.id,enemy.id);
  assert.deepEqual(minimapRoute(state,view),{kind:"attack",from:{x:40,y:82.5},to:{x:80,y:27.5}});
  assert.deepEqual(state,before,"read-only route and focus query");
  enemy.position={x:2400,y:1100};
  assert.deepEqual(minimapRoute(state,view)?.to,{x:120,y:55});
  enemy.alive=false;assert.equal(directPlayerAttackTarget(state),null);assert.equal(minimapRoute(state,view),null);
  enemy.alive=true;issueAttack(state,enemy.id);holdPosition(state);player.order.targetId=enemy.id;
  assert.equal(directPlayerAttackTarget(state),null);assert.equal(minimapRoute(state,view),null);
  issueAttackMove(state,{x:2000,y:1200});player.order.targetId=enemy.id;
  assert.equal(directPlayerAttackTarget(state),null);assert.equal(minimapRoute(state,view)?.kind,"attackMove");
  issueAttack(state,enemy.id);player.alive=false;assert.equal(minimapRoute(state,view),null);
  player.alive=true;state.status="victory";assert.equal(directPlayerAttackTarget(state),null);
});

test("held Space follows native hero movement within map, overrides edge/arrow only until release",()=>{
  const state=createGameState("ranger","camera-follow");
  const hero=state.heroes.find(h=>h.isPlayer)!;
  const held=new Set([" ","ArrowRight"]);
  const pos0={...hero.position},camera={x:1600,y:1100};
  assert.deepEqual(cameraForFrame(camera,viewport,{x:999,y:350},held,.15,true,pos0),
    {x:Math.max(500,pos0.x),y:Math.min(1850,pos0.y)});
  for(const h of state.heroes.filter(h=>!h.isPlayer))h.aiDecisionRemaining=999;
  assert.equal(issueMove(state,{x:1800,y:1000}).ok,true);
  for(let i=0;i<90;i++)stepGame(state,FIXED_STEP_SECONDS);
  assert.notDeepEqual(hero.position,pos0);
  const before=structuredClone(state);
  const followed=cameraForFrame(camera,viewport,{x:999,y:350},held,.15,true,hero.position);
  assert.deepEqual(followed,hero.position);
  assert.deepEqual(state,before);
  // Modal, game-end and explicit key clear stop continuous tracking without
  // changing camera position or altering any hero instruction.
  assert.deepEqual(cameraForFrame(camera,viewport,{x:999,y:350},held,.15,false,hero.position),camera);
  held.delete(" ");
  assert.deepEqual(cameraForFrame(camera,viewport,null,held,.15,true,hero.position),
    {x:camera.x+CAMERA_SPEED*.15,y:camera.y});
  assert.deepEqual(cameraForFrame(camera,viewport,null,new Set([" "]),.1,true,{x:99999,y:-10}),
    {x:MAP_WIDTH-viewport.width/2,y:viewport.height/2});
});
