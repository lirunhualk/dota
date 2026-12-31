import assert from "node:assert/strict";
import test from "node:test";
import {createGameState,drainEvents,issueAttack,issueAttackMove,holdPosition,stopHero,previewPlayerAttack,stepGame,FIXED_STEP_SECONDS} from "../app/game/engine";
import {attackAimColor,attackAimText,pickEnemy,previewAttackAimAtPoint,automaticPlayerAttackTarget,playerAttackFocus,playerCommandReadout,visibleFriendlyTowerInspection} from "../app/game/render";

const fixture=()=>{
  const state=createGameState("ranger","inspection"),hero=state.heroes.find(h=>h.isPlayer)!;
  for(const h of state.heroes)h.aiDecisionRemaining=999;
  const creep=state.creeps.find(c=>c.team!==hero.team)!;
  for(const c of state.creeps){c.attackCooldown=999;c.moveSpeed=0;}
  for(const t of state.towers)t.attackCooldown=999;
  creep.position={x:hero.position.x+100,y:hero.position.y};
  creep.armor=6;creep.health=30;hero.stats.attackDamage=54;hero.attackCooldown=0;
  drainEvents(state);
  return {state,hero,creep};
};

test("read-only creep inspection matches the actual armored hit and last-hit payout",()=>{
  const {state,hero,creep}=fixture(),before=JSON.stringify(state);
  const preview=previewPlayerAttack(state,creep.id)!;
  assert.equal(JSON.stringify(state),before);
  assert.ok(preview.damage>30&&preview.lethal&&preview.inRange&&preview.canAttackNow);
  const gold=hero.gold,lastHits=hero.lastHitCount;
  assert.equal(issueAttack(state,creep.id).ok,true);stepGame(state,FIXED_STEP_SECONDS);
  const hit=drainEvents(state).find(e=>e.type==="damage"&&e.sourceId===hero.id&&e.targetId===creep.id);
  assert.ok(hit?.type==="damage");assert.equal(hit.amount,preview.damage);
  assert.equal(hero.lastHitCount,lastHits+1);assert.ok(hero.gold>=gold+creep.goldReward);
  assert.equal(previewPlayerAttack(state,creep.id),null);
});

test("inspection respects actual reach, cooldown, shields, stun, dead and protected core",()=>{
  const {state,hero,creep}=fixture();
  const reach=hero.stats.attackRange+hero.radius+creep.radius;
  creep.position={x:hero.position.x+reach,y:hero.position.y};
  assert.ok(previewPlayerAttack(state,creep.id)?.inRange);
  creep.position.x+=.01;assert.equal(previewPlayerAttack(state,creep.id)?.inRange,false);
  creep.position.x-=.01;hero.attackCooldown=.7;
  assert.equal(previewPlayerAttack(state,creep.id)?.canAttackNow,false);assert.equal(previewPlayerAttack(state,creep.id)?.cooldown,.7);
  hero.attackCooldown=0;hero.statuses=[{type:"stun",remaining:1,magnitude:1,sourceId:"controlled"}];
  assert.equal(previewPlayerAttack(state,creep.id)?.blocked,"stunned");hero.statuses=[];
  const core=state.cores.find(c=>c.team!==hero.team)!;assert.equal(previewPlayerAttack(state,core.id)?.blocked,"shielded-core");assert.equal(previewPlayerAttack(state,core.id)?.damage,0);
  core.shielded=false;state.time=720;assert.ok(previewPlayerAttack(state,core.id)!.damage>0);
  const target=state.heroes.find(c=>c.team!==hero.team)!;
  target.stats.armor=-10;target.statuses=[{type:"shield",remaining:2,magnitude:20,sourceId:"controlled"}];
  const shielded=previewPlayerAttack(state,target.id)!.damage;target.statuses=[];assert.ok(Math.abs(previewPlayerAttack(state,target.id)!.damage-shielded-20)<1e-9);
  hero.alive=false;assert.equal(previewPlayerAttack(state,creep.id)?.blocked,"dead-player");
  assert.equal(previewPlayerAttack(state,hero.id),null);
});

test("visible hover uses the same enemy hit-test as attack and ignores dead units",()=>{
  const {state,creep}=fixture();assert.equal(pickEnemy(state,creep.position,32)?.id,creep.id);
  creep.alive=false;assert.notEqual(pickEnemy(state,creep.position,32)?.id,creep.id);
});

test("tower preview uses real range including hero radius and predicts actual next lock without mutating state",async()=>{
  const {previewEnemyTowerThreat,playerTowerThreat}=await import("../app/game/engine");
  const {state,hero}=fixture(),tower=state.towers.find(t=>t.team!==hero.team)!;
  for(const t of state.towers)if(t!==tower)t.alive=false;
  for(const h of state.heroes)if(h!==hero){h.alive=false;h.respawnRemaining=999;}
  state.creeps=[];hero.health=hero.stats.maxHealth;hero.order={type:"idle"};
  tower.position={x:3000,y:1900};tower.targetId=undefined;tower.attackCooldown=0;
  hero.position={x:tower.position.x+tower.attackRange+hero.radius+.01,y:tower.position.y};
  assert.equal(previewEnemyTowerThreat(state,tower.id)?.inRange,false);assert.equal(playerTowerThreat(state),null);
  hero.position.x-=.01;
  const before=JSON.stringify(state),view=previewEnemyTowerThreat(state,tower.id)!;
  assert.equal(JSON.stringify(state),before);assert.equal(view.centerRange,tower.attackRange+hero.radius);
  assert.ok(view.inRange&&view.predictedPlayerTarget&&!view.playerLocked&&!view.targetLocked);
  assert.equal(playerTowerThreat(state)?.towerId,tower.id);
  stepGame(state,FIXED_STEP_SECONDS);
  assert.equal(tower.targetId,hero.id);assert.equal(previewEnemyTowerThreat(state,tower.id)?.playerLocked,true);
  assert.ok(drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===tower.id&&e.targetId===hero.id));
  tower.alive=false;assert.equal(previewEnemyTowerThreat(state,tower.id),null);
});
test("friendly creep lock survives hero entry; when it dies the same native target selection can acquire hero",async()=>{
  const {previewEnemyTowerThreat}=await import("../app/game/engine");
  const {state,hero}=fixture(),tower=state.towers.find(t=>t.team!==hero.team)!;
  const ally=state.creeps.find(c=>c.team===hero.team)!;
  for(const t of state.towers)if(t!==tower)t.alive=false;
  for(const h of state.heroes)if(h!==hero){h.alive=false;h.respawnRemaining=999;}
  state.creeps=[ally];hero.order={type:"idle"};tower.position={x:3000,y:1900};
  ally.position={x:3050,y:1900};hero.position={x:3030,y:1900};tower.targetId=ally.id;
  const before=JSON.stringify(state),view=previewEnemyTowerThreat(state,tower.id)!;
  assert.equal(JSON.stringify(state),before);assert.ok(view.inRange&&!view.playerLocked&&!view.predictedPlayerTarget&&view.targetLocked);assert.equal(view.targetKind,"creep");
  stepGame(state,FIXED_STEP_SECONDS);assert.equal(tower.targetId,ally.id);
  ally.alive=false;assert.equal(previewEnemyTowerThreat(state,tower.id)?.predictedPlayerTarget,true);
  stepGame(state,FIXED_STEP_SECONDS);assert.equal(tower.targetId,hero.id);
  hero.alive=false;assert.equal(previewEnemyTowerThreat(state,tower.id),null);
});

test("A aim range and readiness use actual target radius, native reach, cooldown and shield rules without changing orders",()=>{
  const {state,hero,creep}=fixture();
  const body=hero.radius+hero.stats.attackRange;
  const ground=previewAttackAimAtPoint(state,null)!;
  assert.equal(ground.centerRange,body);assert.equal(ground.status,"ground");assert.equal(ground.target,null);
  const reach=body+creep.radius;
  creep.position={x:hero.position.x+reach+.01,y:hero.position.y};
  let guide=previewAttackAimAtPoint(state,creep.position)!;
  assert.equal(guide.centerRange,reach);assert.equal(guide.target?.id,creep.id);
  assert.equal(guide.status,"approach");assert.match(attackAimText(guide),/点击后接近/);
  assert.equal(guide.preview?.canAttackNow,false);
  // Out of range is valid as an attack order that pursues.
  assert.equal(issueAttack(state,creep.id).ok,true);
  creep.position.x-=.01;
  const before=structuredClone(state);
  guide=previewAttackAimAtPoint(state,creep.position)!;
  assert.equal(guide.status,"ready");assert.equal(guide.preview?.canAttackNow,true);
  assert.equal(attackAimColor(guide),"#a8edbf");assert.deepEqual(state,before);
  hero.attackCooldown=.8;
  guide=previewAttackAimAtPoint(state,creep.position)!;
  assert.equal(guide.status,"cooldown");assert.match(attackAimText(guide),/0.8/);
  const tower=state.towers.find(t=>t.team!==hero.team)!;
  tower.position={x:hero.position.x+body+tower.radius,y:hero.position.y+100};
  guide=previewAttackAimAtPoint(state,tower.position)!;
  assert.equal(guide.centerRange,body+tower.radius);
  const core=state.cores.find(c=>c.team!==hero.team)!;
  guide=previewAttackAimAtPoint(state,core.position)!;
  assert.equal(guide.status,"blocked");assert.match(attackAimText(guide),/护盾/);
  hero.alive=false;assert.equal(previewAttackAimAtPoint(state,null),null);
});

test("focus uses real native H/A current target only, preserving direct pursuit and rejecting stale or blocked targets",()=>{
  for(const mode of ["hold","attackMove"] as const){
    const {state,hero,creep}=fixture();
    state.creeps=[creep];state.nextWaveAt=900;hero.position={x:1000,y:1000};
    creep.position={x:1110,y:1000};creep.health=creep.maxHealth;hero.attackCooldown=0;
    for(const h of state.heroes)if(h!==hero){h.position={x:3000,y:100};h.order={type:"idle"};}
    for(const tower of state.towers)if(tower.team!==hero.team)tower.position={x:3000,y:100};
    assert.equal(playerAttackFocus(state),null);
    if(mode==="hold")assert.equal(holdPosition(state).ok,true);
    else assert.equal(issueAttackMove(state,{x:1800,y:1000}).ok,true);
    assert.equal(playerAttackFocus(state),null,"no target prediction before native acquisition");
    stepGame(state,FIXED_STEP_SECONDS);
    assert.ok(drainEvents(state).some(e=>e.type==="attack"&&e.sourceId===hero.id&&e.targetId===creep.id));
    assert.equal(hero.order.targetId,creep.id);
    const before=JSON.stringify(state),auto=automaticPlayerAttackTarget(state)!;
    assert.equal(auto.target.id,creep.id);assert.equal(auto.mode,mode);assert.ok(auto.preview.inRange&&!auto.preview.blocked);
    assert.equal(playerAttackFocus(state)?.target.id,creep.id);assert.equal(JSON.stringify(state),before);
    const current={...creep.position};creep.position={x:2800,y:1000};
    assert.equal(playerAttackFocus(state),null,"stale out-of-range auto order cannot focus");
    creep.position=current;creep.alive=false;assert.equal(playerAttackFocus(state),null);
    creep.alive=true;const enemyTeam=creep.team;creep.team=hero.team;assert.equal(playerAttackFocus(state),null);
    creep.team=enemyTeam;hero.statuses=[{type:"stun",remaining:1,magnitude:1,sourceId:"controlled"}];assert.equal(playerAttackFocus(state),null);
    hero.statuses=[];hero.alive=false;assert.equal(playerAttackFocus(state),null);
    hero.alive=true;state.status="victory";assert.equal(playerAttackFocus(state),null);state.status="playing";
    assert.equal(stopHero(state).ok,true);assert.equal(playerAttackFocus(state),null);
    const core=state.cores.find(c=>c.team!==hero.team)!;core.position={x:1050,y:1000};
    hero.order=mode==="hold"?{type:"hold",targetId:core.id}:{type:"attackMove",targetId:core.id,destination:{x:1800,y:1000}};
    core.shielded=true;assert.equal(playerAttackFocus(state),null);
    core.shielded=false;assert.equal(playerAttackFocus(state)?.target.id,core.id);
    creep.position={x:2800,y:1000};assert.equal(issueAttack(state,creep.id).ok,true);
    const direct=playerAttackFocus(state);assert.deepEqual(direct,{target:creep,mode:"attack"});assert.equal(automaticPlayerAttackTarget(state),null);
    assert.equal(stopHero(state).ok,true);assert.equal(playerAttackFocus(state),null);
  }
});

test("committed player order label stays read-only, separates real A/H engagement and clears at death or end",()=>{
  const {state,hero,creep}=fixture();
  state.creeps=[creep];state.nextWaveAt=900;hero.position={x:1000,y:1000};
  creep.position={x:1110,y:1000};creep.health=creep.maxHealth;hero.attackCooldown=0;
  for(const h of state.heroes)if(h!==hero){h.position={x:3000,y:100};h.order={type:"idle"};}
  for(const tower of state.towers)if(tower.team!==hero.team)tower.position={x:3000,y:100};
  assert.deepEqual(playerCommandReadout(state),{order:"idle",phase:"order",label:"待命"});
  assert.equal(issueAttack(state,creep.id).ok,true);
  assert.deepEqual(playerCommandReadout(state),{order:"attack",phase:"order",label:"锁定攻击"});
  for(const mode of ["hold","attackMove"] as const){
    if(mode==="hold")assert.equal(holdPosition(state).ok,true);
    else assert.equal(issueAttackMove(state,{x:1800,y:1000}).ok,true);
    assert.equal(playerCommandReadout(state).phase,"unengaged");
    stepGame(state,FIXED_STEP_SECONDS);
    const before=JSON.stringify(state),readout=playerCommandReadout(state);
    assert.equal(readout.order,mode);assert.equal(readout.phase,"engaged");assert.match(readout.label,/交战/);
    assert.ok(!readout.label.includes(creep.id));assert.equal(JSON.stringify(state),before);
  }
  hero.alive=false;assert.deepEqual(playerCommandReadout(state),{order:"dead",phase:"order",label:"阵亡"});
  state.status="victory";assert.deepEqual(playerCommandReadout(state),{order:"ended",phase:"order",label:"对局结束"});
});


test("friendly tower inspection reads an actual natural attack and health; only visible live locks, no orders or prediction",()=>{
  const state=createGameState("ranger",20260728);
  let shot=false,loss=0;
  while(state.tick<1424){
    stepGame(state,FIXED_STEP_SECONDS);
    for(const e of drainEvents(state)){
      if(e.type==="attack"&&e.tick===1424&&e.sourceId==="tower-verdant-mid-t1-13"&&e.targetId==="hero-ember-3-8")shot=true;
      if(e.type==="damage"&&e.targetId==="tower-verdant-mid-t1-13")loss+=e.amount;
    }
  }
  const tower=state.towers.find(t=>t.id==="tower-verdant-mid-t1-13")!,target=state.heroes.find(h=>h.id==="hero-ember-3-8")!;
  assert.ok(shot&&tower.alive&&target.alive&&tower.targetId===target.id);
  assert.ok(Math.abs(tower.health-(2200-loss))<1e-8);
  const before=JSON.stringify(state),view=visibleFriendlyTowerInspection(state,tower.position,null,()=>true)!;
  assert.equal(view.id,tower.id);assert.equal(view.health,tower.health);assert.equal(view.maxHealth,2200);
  assert.equal(view.baseRange,430);assert.equal(view.lockedTarget?.id,target.id);
  assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,p=>p.x===tower.position.x&&p.y===tower.position.y)?.lockedTarget,null);
  assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,()=>false),null);
  // Controlled stale-lock edge cases, restore exact natural state before continuing.
  target.alive=false;
  assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,()=>true)?.lockedTarget,null);
  target.alive=true;
  const actualPosition=target.position;
  target.position={x:tower.position.x+tower.attackRange+target.radius+.01,y:tower.position.y};
  assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,()=>true)?.lockedTarget,null);
  target.position=actualPosition;
  for(const aim of ["Q","attackMove","moveTarget"] as const)assert.equal(visibleFriendlyTowerInspection(state,tower.position,aim,()=>true),null);
  assert.equal(visibleFriendlyTowerInspection(state,target.position,null,()=>true),null);
  assert.equal(JSON.stringify(state),before);
  assert.equal(issueAttack(state,target.id).ok,true);
  assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,()=>true),null);
  assert.equal(stopHero(state).ok,true);
  let death=false;
  while(state.tick<8729){
    stepGame(state,FIXED_STEP_SECONDS);
    if(drainEvents(state).some(e=>e.type==="death"&&e.entityId===tower.id&&e.tick===8729))death=true;
  }
  assert.ok(death&&!tower.alive);assert.equal(visibleFriendlyTowerInspection(state,tower.position,null,()=>true),null);
});
