"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  HERO_CLASSES,
  SHOP_ITEMS,
} from "./game/config";
import {
  buyItem,
  previewPlayerPurchase,
  previewPlayerItemEffect,
  previewPlayerAbilityReadiness,
  effectiveMoveSpeed,
  effectiveAttackInterval,
  currentInstantAbilityTargets,
  type PlayerAbilityReadiness,
  type PlayerItemEffect,
  previewPlayerShop,
  returnPlayerToShop,
  castAbility,
  createGameState,
  drainEvents,
  issueAttack,
  issueAttackMove,
  holdPosition,
  issueMove,
  previewPlayerAttack,
  previewEnemyTowerThreat,
  playerTowerThreat,
  type PlayerTowerThreat,
  type PlayerAttackPreview,
  type PlayerAbilityPreview,
  stepGame,
  stopHero,
} from "./game/engine";
import {
  abilityPointerTarget,
  clampCamera,
  directPlayerAttackTarget,
  automaticPlayerAttackTarget,
  playerAttackFocus,
  playerCommandReadout,
  attackAimText,
  previewAttackAimAtPoint,
  previewAbilityAtPoint,
  previewMoveAim,
  playerInspectionSelection,
  visibleFriendlyTowerInspection,
  visibleFriendlyHeroInspection,
  type FriendlyTowerInspection,
  type FriendlyHeroInspection,
  type PlayerInspectionSelection,
  type AttackAimGuide,
  minimapToWorld,
  pickEnemy,
  renderBattle,
  renderMinimap,
  screenToWorld,
  worldToScreen,
  type Camera,
  type Viewport,
  type MinimapPendingDestination,
} from "./game/render";
import { cameraForFrame, clampCursor, DEFAULT_TIME_SCALE, moveCursor, nextTimeScale, TIME_SCALES } from "./game/camera";
import { collectCombatVisuals, settledTracerGeometry, type CombatVisual } from "./game/combat-visuals";
import {collectDamagePopups,damagePopupLabel,type DamagePopup} from "./game/damage-popups";
import {buildScoreboard,type ScoreboardTeam} from "./game/scoreboard";
import {isAbilityAim,panelShortcutCloses,shouldCancelPlayerAim,shouldIgnoreBattleShortcut} from "./game/player-input";
import {playerHitLossLabel,recentPlayerHit} from "./game/player-hit";
import {playerHealReceiptUpdate,recentPlayerHeal,playerHealLabel,type PlayerHealReceipt} from "./player-heal-receipt";
import {coreObjective,type CoreObjective} from "./game/core-objectives";
import {nextWavePreview} from "./game/wave-preview";
import {playerExperienceReadout} from "./player-experience";
import {effectSeconds,effectShield,heroStunRemaining,heroEffectSummaries,playerEffectSummaries,type PlayerEffectSummary} from "./game/player-effects";
import {meteorExitLabel,playerMeteorThreats} from "./game/player-danger";
import {collectObservedHeroActions,observedHeroAction,pruneObservedHeroActions,type ObservedHeroAction} from "./game/observed-actions";
import {collectObservedFriendlyMelee,pruneObservedFriendlyMelee,visibleObservedFriendlyMelee,type ObservedFriendlyMelee} from "./friendly-observed-melee";
import type {
  AbilitySlot,
  AimMode,
  UnitOrder,
  CommandResult,
  GameEvent,
  GameState,
  HeroClass,
  HeroState,
  HeroStats,
  ShopItemId,
  StatusEffect,
  Team,
  TargetableEntity,
  Vec2,
} from "./game/types";

type Screen = "menu" | "battle";

interface FeedEntry {
  id: number;
  text: string;
}

interface TestBridge {
  snapshot: (includeTowerTactics?:boolean) => {
    tick: number;
    seed: number;
    time: number;
    status: GameState["status"];
    playerDeathSource: string | null;
    playerAttackCooldown: number | null;
    playerLastDamage: ReturnType<typeof recentPlayerHit>;
    heroes: number;
    ai: number;
    aiTactics: {id:string;team:Team;alive:boolean;state:HeroState["aiState"];order:UnitOrder;position:Vec2;health:number;maxHealth:number;heroDamage:number;attackRange:number;radius:number;lane:HeroState["lane"]}[];
    towerTactics?: {id:string;team:Team;alive:boolean;position:Vec2;radius:number;attackRange:number;targetId?:string;lane:HeroState["lane"]}[];
    creepTactics?: {id:string;team:Team;alive:boolean;position:Vec2;radius:number;lane:HeroState["lane"]}[];
    coreTactics: {id:string;team:Team;alive:boolean;shielded:boolean;position:Vec2;radius:number;health:number}[];
    creeps: number;
    towersAlive: number;
    camera: Camera;
    timeScale: number;
    cursor: Vec2 | null;
    pointerLocked: boolean;
    order: UnitOrder | null;
    inspection: TargetInspection | null;
    abilityAim: PlayerAbilityPreview | null;
    attackAim: AttackAimGuide | null;
    moveAim: Vec2 | null;
    visuals: {kind:string;from:Vec2;to:Vec2;start:number;duration:number;settledHead:Vec2|null;settledTail:Vec2|null}[];
    scoreboard: ScoreboardTeam[];
    damagePopups: {targetId:string;position:Vec2;direction:"outgoing"|"incoming";amount:number;label:string;packets:number;start:number;targetRadius:number;lane:number}[];
    player: {
      position: Vec2;
      health: number;
      mana: number;
      gold: number;
      level: number;
      xp: number;
      xpToNext: number;
      alive: boolean;
      statuses: StatusEffect[];
      stats: HeroStats;
      inventory: ShopItemId[];
    } | null;
  } | null;
  advanceSeconds: (seconds: number, includeEvents?:boolean) => void|GameEvent[];
  setTimeScale: (scale: number) => void;
}

declare global {
  interface Window {
    __TRILANE_TEST__?: TestBridge;
  }
}

const HERO_OPTIONS: Array<{
  id: HeroClass;
  title: string;
  role: string;
  glyph: string;
  color: string;
  glow: string;
  summary: string;
}> = [
  {
    id: "guardian",
    title: "守卫者",
    role: "近战 · 坦克 · 控制",
    glyph: "盾",
    color: "#397c59",
    glow: "rgba(99, 211, 155, .18)",
    summary: "正面承伤并震慑战场，适合第一次进入三线战场的玩家。",
  },
  {
    id: "ranger",
    title: "游侠",
    role: "远程 · 输出 · 机动",
    glyph: "弓",
    color: "#84652e",
    glow: "rgba(228, 188, 98, .19)",
    summary: "用射程控制交战距离，以贯风箭和箭雨清理成群敌人。",
  },
  {
    id: "arcanist",
    title: "秘术师",
    role: "法术 · 爆发 · 位移",
    glyph: "星",
    color: "#4c5b8b",
    glow: "rgba(122, 145, 232, .2)",
    summary: "在安全距离施放奥术与星陨，拥有最高的技能爆发。",
  },
];

const ABILITY_GLYPHS: Record<AbilitySlot, string> = {
  Q: "✦",
  W: "❈",
  E: "➳",
  R: "✺",
};

/** Read-only, explicit skill guide for touch and keyboard users; the live
 * ability buttons remain the separate actual gameplay commands. */
function HeroAbilityGuide({heroClass,location,state}:{heroClass:HeroClass;location:"menu"|"help";state?:GameState}){
  const [expanded,setExpanded]=useState(false);
  const hero=HERO_CLASSES[heroClass],panelId=`ability-guide-${location}`;
  return <section className="hero-ability-guide" aria-label={`${hero.name}技能说明`}>
    <button type="button" className="secondary-button ability-guide-toggle" data-testid={`ability-guide-toggle-${location}`}
      aria-expanded={expanded} aria-controls={panelId} onClick={()=>setExpanded(value=>!value)}>
      {expanded?"收起":"查看"}{hero.name}技能说明 Q/W/E/R
    </button>
    {expanded&&<div className="ability-guide-panel" id={panelId} data-testid={panelId}>
      {(["Q","W","E","R"] as const).map(slot=>{
        const ability=hero.abilities[slot],live=state?previewPlayerAbilityReadiness(state,slot):null;
        const targeting=ability.targetMode==="self"?"自身":ability.targetMode==="unit"?"敌方单位":"地面";
        return <article key={slot} className="ability-guide-row" data-testid={`ability-guide-row-${slot}`}
          data-mana-cost={ability.manaCost} data-cooldown-seconds={ability.cooldown} data-target-mode={ability.targetMode}
          data-base-range={ability.range} data-readiness={live?.status} data-mana-shortage={live?.manaShortage}>
          <strong><kbd>{slot}</kbd> {ability.name}</strong>
          <p>{ability.description}</p>
          <small>{ability.manaCost} 法力 · {ability.cooldown} 游戏秒冷却 · {targeting}{ability.targetMode!=="self"?` · 基础距离 ${ability.range}`:""}</small>
          {live&&<small className="ability-guide-live">当前：{live.ready?"资源与冷却就绪（目标仍需合法）":live.status==="cooldown"?`冷却剩余 ${live.cooldown.toFixed(1)} 游戏秒`:live.status==="mana"?`法力不足 · 缺 ${live.manaShortage.toFixed(2)}`:live.reason??"不可用"}</small>}
        </article>;
      })}
    </div>}
  </section>;
}

const ITEM_GLYPHS: Record<ShopItemId, string> = {
  ironwood_blade: "刃",
  watchers_plate: "甲",
  wind_boots: "靴",
  sage_orb: "珠",
  blood_fang: "牙",
  swift_gloves: "迅",
  renewal_tonic: "药",
  wayfarer_stone: "符",
};

const TEAM_LABELS: Record<Team, string> = {
  verdant: "苍翠军团",
  ember: "烬火军团",
};

const LANE_LABELS = {
  top: "上路",
  mid: "中路",
  bottom: "下路",
} as const;

type LockedAttackContext={id:string;name:string;status:"approach"|"ready"|"cooldown"|"blocked"};
type AutomaticAttackContext={id:string;name:string;mode:"hold"|"attackMove";status:"ready"|"cooldown"};

function shortTargetName(target:TargetableEntity):string{
  return target.kind==="hero"?target.name:
    target.kind==="tower"?`${LANE_LABELS[target.lane]}${target.tier===1?"外塔":"内塔"}`:
    target.kind==="core"?`${TEAM_LABELS[target.team]}核心`:
    `${LANE_LABELS[target.lane]}${{melee:"近战兵",ranged:"远程兵",siege:"攻城兵"}[target.creepType]}`;
}

/** A direct attack is an existing authoritative player order, not the
 * hovered enemy, attack-move automation, or a pending spell selection. */
function currentLockedAttack(state:GameState):LockedAttackContext|null{
  const target=directPlayerAttackTarget(state);
  const view=target?previewPlayerAttack(state,target.id):null;
  if(!target||!view)return null;
  return {id:target.id,name:shortTargetName(target),status:view.blocked?"blocked":
    !view.inRange?"approach":view.cooldown>0?"cooldown":"ready"};
}

/** A/H may have a real temporary native attack target while inspecting
 * a different visible enemy. Never call this a direct lock or pursuit. */
function currentAutomaticAttack(state:GameState,hoverId:string,visible:(point:Vec2)=>boolean):AutomaticAttackContext|null{
  const engagement=automaticPlayerAttackTarget(state);
  if(!engagement||engagement.target.id===hoverId||!visible(engagement.target.position))return null;
  const {target,mode,preview}=engagement;
  return {id:target.id,name:shortTargetName(target),mode,status:preview.cooldown>0?"cooldown":"ready"};
}

interface TargetInspection {
  id:string;kind:TargetableEntity["kind"];name:string;team:Team;
  health:number;maxHealth:number;armor:number;attack:number|null;
  source:PlayerInspectionSelection["source"];preview:PlayerAttackPreview;towerThreat:PlayerTowerThreat|null;
  ability?:PlayerInspectionSelection["ability"];
  observedAction?:ObservedHeroAction|null;
  visibleTowerLock?:{id:string;name:string};
  towerRangeMargin?:number;
  visibleEffects?:PlayerEffectSummary[];
  automaticAttack?:AutomaticAttackContext|null;
}

// Receipt coordinates and the live endpoints must hit the actual battlefield,
// not a HUD control or a point outside the current camera viewport. Lazily
// obtain layout only when at least one action needs checking.
function observedVisibility(canvas:HTMLCanvasElement|null,camera:Camera):(point:Vec2)=>boolean{
  let rect:DOMRect|null=null;
  return point=>{
    if(!canvas)return false;
    rect??=canvas.getBoundingClientRect();
    const p=worldToScreen(point,camera,{width:rect.width,height:rect.height});
    return p.x>=0&&p.y>=0&&p.x<rect.width&&p.y<rect.height&&
      document.elementFromPoint(rect.left+p.x,rect.top+p.y)===canvas;
  };
}

function inspectTarget(state:GameState,mouseWorld:Vec2|null,aim:AimMode|null,actions:Map<string,ObservedHeroAction>,visible:(point:Vec2)=>boolean):TargetInspection|null{
  const selected=playerInspectionSelection(state,mouseWorld,aim);
  if(!selected)return null;
  const {target,source,ability}=selected;
  const preview=previewPlayerAttack(state,target.id);if(!preview)return null;
  const name=target.kind==="hero"?`${shortTargetName(target)} · ${HERO_CLASSES[target.heroClass].name} Lv.${target.level}`:shortTargetName(target);
  // The underlying target panel may follow an offscreen attack order;
  // transient enemy status is only read for an actually visible hero.
  const visibleEffects=target.kind==="hero"&&target.statuses.some(effect=>effect.remaining>0&&
    (effect.type==="stun"||(effect.type==="shield"&&effect.magnitude>0)))&&visible(target.position)
    ?heroEffectSummaries(state,target.id).filter(effect=>effect.type==="stun"||effect.type==="shield"):[];
  const towerThreat=target.kind==="tower"?previewEnemyTowerThreat(state,target.id):null;
  // Only the enemy tower's actual valid lock, not its predicted next target.
  // Resolve a living non-player ally only while both are on the real canvas.
  const visibleTowerLock=target.kind==="tower"&&source==="hover"&&aim===null&&
    towerThreat?.targetLocked&&!towerThreat.playerLocked&&towerThreat.targetKind==="hero"&&visible(target.position)
    ?state.heroes.find(h=>h.id===target.targetId&&h.id!==state.playerHeroId&&h.alive&&h.team!==target.team&&visible(h.position)):undefined;
  return {id:target.id,kind:target.kind,name,team:target.team,health:target.health,maxHealth:target.kind==="hero"?target.stats.maxHealth:target.maxHealth,
    ...(visibleTowerLock?{visibleTowerLock:{id:visibleTowerLock.id,name:visibleTowerLock.name}}:{}),
    ...(towerThreat&&source==="hover"&&aim===null&&visible(target.position)?{towerRangeMargin:towerThreat.centerRange-towerThreat.centerDistance}:{}),
    ...(visibleEffects.length?{visibleEffects}:{}),
    armor:target.kind==="hero"?target.stats.armor:target.armor,attack:target.kind==="hero"?target.stats.attackDamage:target.kind==="core"?null:target.attackDamage,
    source,ability,preview,towerThreat,
    ...(target.kind==="hero"&&source!=="ability"?{observedAction:observedHeroAction(actions,target.id,state,visible)}:{}),
    ...(aim===null&&source==="hover"?{automaticAttack:currentAutomaticAttack(state,target.id,visible)}:{})};
}

function CoreObjectiveMeter({team,info,health,maxHealth}:{team:Team;info:CoreObjective;health:number;maxHealth:number}) {
  return <div className="core-objective" data-testid={`core-objective-${team}`} data-status={info.status}
    data-open-lanes={info.openLanes.join(",")} role="group" aria-label={`${TEAM_LABELS[team]}：${info.description}`} title={info.description}>
    <span className="core-objective-label">{info.label}</span>
    <span className="core-meter" title={`${TEAM_LABELS[team]}核心生命`}>
      <span style={{width:`${percent(health,maxHealth)}%`}} />
    </span>
  </div>;
}

function towerThreatText(info:PlayerTowerThreat):string{
  if(!info.inRange)return "塔射程外";
  if(info.playerLocked)return "敌塔已锁定你";
  if(info.predictedPlayerTarget)return "你在塔射程内，可能被锁定";
  return info.targetKind?(info.targetLocked?"塔射程内 · 当前目标为友军":"塔射程内 · 预计优先攻击友军"):"塔射程内 · 目标待定";
}
function TargetInspectionPanel({info,paused,lockedAttack,showAutomatic}:{info:TargetInspection;paused:boolean;lockedAttack:LockedAttackContext|null;showAutomatic:boolean}){
  const view=info.preview;
  const blocked=view.blocked==="shielded-core"?"核心仍受内塔护盾保护":view.blocked==="stunned"?"你的英雄被眩晕":view.blocked==="dead-player"?"英雄尚未复活":view.blocked==="match-ended"?"比赛已结束":null;
  const skill=info.ability;
  const ready=!skill&&info.kind==="creep"&&view.lethal&&!blocked;
  return <aside className={`target-inspection${ready?" last-hit-ready":""}`} data-testid="target-inspection" data-target-id={info.id} data-source={info.source} aria-label="敌方单位信息">
    <div className="inspection-heading"><span>{skill?`技能目标 · ${skill.name}`:info.source==="hover"?"鼠标指向":"攻击目标"} · 敌方</span><b>{info.name}</b></div>
    {lockedAttack&&<div className="inspection-locked-attack" data-testid="locked-attack-context" data-locked-id={lockedAttack.id} data-status={lockedAttack.status}>
      <span>普攻锁定：</span><strong className="locked-attack-name">{lockedAttack.name}</strong><span className="locked-attack-status">
        {{approach:"接近",ready:"射程内",cooldown:"待普攻",blocked:"受阻"}[lockedAttack.status]}
      </span>
    </div>}
    {showAutomatic&&info.automaticAttack&&<div className="inspection-auto-attack" data-testid="automatic-attack-context"
      data-auto-id={info.automaticAttack.id} data-auto-mode={info.automaticAttack.mode} data-status={info.automaticAttack.status}>
      <span>{info.automaticAttack.mode==="hold"?"原地防守":"沿途交战"}：</span>
      <strong>{info.automaticAttack.name}</strong>
      <span>{info.automaticAttack.status==="cooldown"?"待普攻":"射程内"}</span>
      <span>{info.automaticAttack.mode==="hold"?"不追击":"交战后继续前进"}</span>
    </div>}
    <div className="status-bar inspection-health"><span style={{width:`${percent(info.health,info.maxHealth)}%`}}/><b>{Math.ceil(info.health)} / {Math.round(info.maxHealth)}</b></div>
    <div className="inspection-stats"><span>护甲 {info.armor.toFixed(1)}</span>{info.attack!==null&&<span>攻击 {Math.round(info.attack)}</span>}{!skill&&<span>你的普攻 ≈ {view.damage.toFixed(1)}</span>}</div>
    {!!info.visibleEffects?.length&&<div className="inspected-enemy-effects" data-testid="inspected-enemy-effects" role="group" aria-label="当前画面内敌方英雄状态">
      {info.visibleEffects.map(effect=><span key={effect.type} className={`inspected-enemy-effect ${effect.type}`}
        data-testid={`inspected-enemy-effect-${effect.type}`} data-count={effect.count} data-remaining={effect.remaining} data-shield={effect.shield??undefined}
        aria-label={`${effect.label}${effect.shield!==null?`总剩余 ${effectShield(effect.shield)}`:""}，${effect.count>1?`${effect.count} 个效果，最长剩余`:"剩余"} ${effectSeconds(effect.remaining)} 游戏秒`}>
        {effect.label}{effect.shield!==null?` ${effectShield(effect.shield)}`:""}{effect.count>1?` ×${effect.count}`:""} · {effectSeconds(effect.remaining)}s
      </span>)}
    </div>}
    {skill?<div className="inspection-range">施法距离 {Math.ceil(skill.distance)} / {Math.round(skill.preview.range)}</div>:
      <div className="inspection-range">距离 {Math.ceil(view.edgeDistance)} / 射程 {Math.round(view.range)} · {view.inRange?"已在射程内":"需要接近"}</div>}
    {info.observedAction&&<div className="inspection-observed-action" data-testid="observed-enemy-action"
      data-action-source={info.observedAction.sourceId} data-action-target={info.observedAction.targetId} data-action-kind={info.observedAction.kind}>
      {info.observedAction.label} → {info.observedAction.targetName}
    </div>}
    {info.towerThreat&&<div className={"inspection-tower-threat"+(info.towerThreat.playerLocked?" locked":"")} data-testid="tower-inspection-threat">
      {towerThreatText(info.towerThreat)} · 塔冷却 {info.towerThreat.cooldown.toFixed(1)} 秒
      {info.towerRangeMargin!==undefined&&<> · <span data-testid="tower-range-margin" title="当前自身与这一座敌塔的射程边缘几何距离，不保证安全或命中">{info.towerRangeMargin>=0?"射程内·距边缘约 ":"距射程边缘约 "}{Math.ceil(Math.abs(info.towerRangeMargin))}</span></>}
    </div>}
    {info.visibleTowerLock&&<div className="inspection-observed-action" data-testid="inspected-enemy-tower-lock"
      data-target-id={info.visibleTowerLock.id}>当前可见锁定：{info.visibleTowerLock.name}</div>}
    {skill?<div className={`inspection-advice ${skill.preview.valid?"aim-valid":"aim-invalid"}`} data-testid="unit-skill-target-readiness">{paused?"暂停中 · ":""}{skill.preview.valid?"可施放 · 实际技能目标":skill.preview.reason??"暂不可施放"}</div>:<div className="inspection-advice" data-testid="target-readiness">{paused?"暂停中 · ":""}{blocked??(ready?
      (view.canAttackNow?"当前一击可补刀":"一击可补刀，"+(view.inRange?`等普攻 ${view.cooldown.toFixed(1)} 秒`:"需进入射程")):
      !view.inRange?"射程外 · 需接近":view.cooldown>0?`普攻冷却 ${view.cooldown.toFixed(1)} 秒`:"普攻可用 · 以实际命中为准")}</div>}
  </aside>;
}

function FriendlyTowerInspectionPanel({info}:{info:FriendlyTowerInspection}){
  return <aside className="target-inspection friendly-tower-inspection" data-testid="friendly-tower-inspection"
    data-tower-id={info.id} data-health={info.health} data-range={info.baseRange} aria-label="当前画面内友方防御塔信息">
    <div className="inspection-heading"><span>鼠标指向 · 友方</span><b>{LANE_LABELS[info.lane]}{info.tier===1?"外塔":"内塔"}</b></div>
    <div className="status-bar inspection-health"><span style={{width:`${percent(info.health,info.maxHealth)}%`}}/><b>{Math.ceil(info.health)} / {Math.round(info.maxHealth)}</b></div>
    <div className="inspection-range">基础射程 {Math.round(info.baseRange)} · 实际射程另计目标半径</div>
    {info.lockedTarget&&<div className="friendly-tower-lock" data-testid="friendly-tower-lock" data-target-id={info.lockedTarget.id}>
      当前可见锁定：{shortTargetName(info.lockedTarget)}
    </div>}
  </aside>;
}

type FriendlyHeroReadout=FriendlyHeroInspection&{observedMelee?:ObservedFriendlyMelee&{targetName:string}};
function FriendlyHeroInspectionPanel({info}:{info:FriendlyHeroReadout}){
  return <aside className="target-inspection friendly-hero-inspection" data-testid="friendly-hero-inspection"
    data-hero-id={info.id} data-health={info.health} data-max-health={info.maxHealth} aria-label="当前画面内友方英雄信息">
    <div className="inspection-heading"><span>友方英雄</span><b>{info.name} · {HERO_CLASSES[info.heroClass].name} Lv.{info.level}</b></div>
    <div className="status-bar inspection-health"><span style={{width:`${percent(info.health,info.maxHealth)}%`}}/><b>{Math.ceil(info.health)} / {Math.round(info.maxHealth)}</b></div>
    {info.observedMelee&&<div className="inspection-observed-action" data-testid="observed-friendly-action"
      data-action-source={info.observedMelee.sourceId} data-action-target={info.observedMelee.targetId} data-action-kind="attack">
      最近普攻 → {info.observedMelee.targetName}
    </div>}
  </aside>;
}

const SHOP_EFFECT_LABELS: Partial<Record<keyof HeroStats,string>>={
  maxHealth:"生命上限",maxMana:"法力上限",attackDamage:"攻击",armor:"护甲",
  moveSpeed:"移速",attackInterval:"攻击间隔",spellPower:"技能强度",lifeSteal:"吸血",
};
const shopNumber=(value:number)=>value>0&&value<.005?"<0.01":Number(value.toFixed(2)).toString();
const shopStatNumber=(key:keyof HeroStats,value:number):string=>
  key==="lifeSteal"?`${shopNumber(value*100)}%`:key==="attackInterval"?`${value.toFixed(2)}秒`:shopNumber(value);
function ShopItemEffect({itemId,effect}:{itemId:ShopItemId;effect:PlayerItemEffect|null}){
  if(!effect)return null;
  const item=SHOP_ITEMS[itemId],eligible=effect.eligibility.ok;
  const keys=(Object.keys(SHOP_EFFECT_LABELS) as (keyof HeroStats)[]).filter(k=>effect.statsBefore[k]!==effect.statsAfter[k]);
  const healing=effect.kind==="heal";
  return <div className="shop-effect" data-testid={`item-effect-${itemId}`} data-eligible={eligible} data-effective-heal={healing?effect.healthGain:undefined}>
    <span className="shop-effect-caption">{eligible?(healing?"购买后":"购买后 · 基础属性"):"若购买 · 当前不可购买"}</span>
    {healing?<span className={effect.healthGain===0?"shop-effect-waste":"shop-effect-value"}>
      {effect.healthGain===0?`满血 · 实际回复 0（仍耗${item.cost}金）`:`实际回复 ${shopNumber(effect.healthGain)} / ${item.consumableAmount??0} 生命`}
    </span>:<>
      {keys.map(k=><span className="shop-effect-value" data-stat={k} data-before={effect.statsBefore[k]} data-after={effect.statsAfter[k]} key={k}>
        {SHOP_EFFECT_LABELS[k]} {shopStatNumber(k,effect.statsBefore[k])} → {shopStatNumber(k,effect.statsAfter[k])}
      </span>)}
      {effect.healthGain>0&&<span className="shop-effect-value">当前生命 +{shopNumber(effect.healthGain)}</span>}
      {effect.manaGain>0&&<span className="shop-effect-value">当前法力 +{shopNumber(effect.manaGain)}</span>}
      {item.bonuses.attackSpeed!==undefined&&effect.statsBefore.attackInterval===effect.statsAfter.attackInterval&&<span className="shop-effect-caption">装备攻击间隔已达下限</span>}
      <span className="shop-effect-caption">不含临时效果</span>
    </>}
  </div>;
}

function readinessLabel(view:PlayerAbilityReadiness):string{
  switch(view.status){
    case "mana": return `缺${Math.ceil(view.manaShortage)}蓝`;
    case "stunned": return "眩晕";
    case "dead": return "阵亡";
    case "ended": return "已结束";
    case "cooldown": return view.cooldown.toFixed(1);
    case "unavailable": return "不可用";
    default:return "";
  }
}

const formatTime = (seconds: number): string => {
  const whole = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(whole / 60);
  return `${minutes.toString().padStart(2, "0")}:${(whole % 60)
    .toString()
    .padStart(2, "0")}`;
};

const percent = (value: number, max: number): number =>
  Math.max(0, Math.min(100, (value / Math.max(1, max)) * 100));

const getPlayer = (state: GameState | null): HeroState | null =>
  state?.heroes.find((hero) => hero.id === state.playerHeroId) ?? null;

const snapshotForUi = (state: GameState): GameState => ({
  ...state,
  heroes: [...state.heroes],
  creeps: [...state.creeps],
  towers: [...state.towers],
  cores: [...state.cores],
  scheduledEffects: [...state.scheduledEffects],
  events: [],
});

const describeEvent = (
  event: GameEvent,
  state: GameState,
): string | null => {
  if (event.type === "wave") {
    return `第 ${event.waveNumber} 波士兵已向三路推进`;
  }
  if (event.type === "levelUp") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    return `${hero?.name ?? "英雄"} 升到了 ${event.level} 级`;
  }
  if (event.type === "purchase") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    if (!hero?.isPlayer) return null;
    return `购入 ${SHOP_ITEMS[event.itemId].name}`;
  }
  if (event.type === "towerDestroyed") {
    return `${TEAM_LABELS[event.team]}的${LANE_LABELS[event.lane]} ${
      event.tier === 1 ? "外塔" : "内塔"
    }已被摧毁`;
  }
  if (event.type === "coreExposed") {
    return `${TEAM_LABELS[event.team]}核心护盾已经解除`;
  }
  if (event.type === "respawn") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    return hero?.isPlayer ? "你已在泉水复活" : null;
  }
  if (event.type === "death" && event.entityKind === "hero") {
    const hero = state.heroes.find((unit) => unit.id === event.entityId);
    return hero ? `${hero.name} 已阵亡` : null;
  }
  if (event.type === "gameOver") {
    return `${TEAM_LABELS[event.winner]}摧毁了敌方核心`;
  }
  return null;
};

const canvasViewport = (
  canvas: HTMLCanvasElement,
  maxDpr: number,
): {
  context: CanvasRenderingContext2D;
  viewport: Viewport;
} | null => {
  const context = canvas.getContext("2d");
  if (!context) return null;
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(maxDpr, window.devicePixelRatio || 1);
  const width = Math.max(1, Math.round(rect.width * dpr));
  const height = Math.max(1, Math.round(rect.height * dpr));
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  return {
    context,
    viewport: { width: rect.width, height: rect.height },
  };
};

const DISPLAY_DPR = { sharp: 2, smooth: 1.35 } as const;
type DisplayQuality = keyof typeof DISPLAY_DPR;

type BrowserFullscreen="unsupported"|"windowed"|"active";
// A native locked mouse uses the existing virtual-cursor relay. Only the
// particular one-shot event produced by a verified physical left release
// on the same fullscreen button is trusted by this display control.
const trustedFullscreenRelay=new WeakSet<MouseEvent>();
const browserFullscreen=():BrowserFullscreen=>{
  if(typeof document==="undefined")return "unsupported";
  if(document.fullscreenElement)return "active";
  return document.fullscreenEnabled&&typeof document.documentElement.requestFullscreen==="function"&&typeof document.exitFullscreen==="function"
    ?"windowed":"unsupported";
};
const serverFullscreen=():BrowserFullscreen=>"unsupported";
const subscribeFullscreen=(changed:()=>void)=>{
  document.addEventListener("fullscreenchange",changed);
  return ()=>document.removeEventListener("fullscreenchange",changed);
};

function DisplayQualityControl({quality,onToggle,location}:{quality:DisplayQuality;onToggle:()=>void;location:"menu"|"help"}) {
  // Browser-native state, not an optimistic game flag. The root document
  // remains fullscreen when explicitly returning to selection. No automatic
  // request or pointer-lock change is made by game startup or the renderer.
  const fullscreen=useSyncExternalStore(subscribeFullscreen,browserFullscreen,serverFullscreen);
  const [fullscreenError,setFullscreenError]=useState<string|null>(null);
  const toggleFullscreen=(event:ReactMouseEvent<HTMLButtonElement>)=>{
    setFullscreenError(null);
    // A programmatic DOM click cannot borrow another control's transient
    // browser activation. The exact internally relayed physical click is
    // consumed once; the browser still decides whether fullscreen is legal.
    if(!event.nativeEvent.isTrusted&&!trustedFullscreenRelay.delete(event.nativeEvent)){
      setFullscreenError("未能切换全屏，请直接点按全屏按钮。");
      return;
    }
    const current=browserFullscreen();
    if(current==="unsupported")return;
    const fail=()=>setFullscreenError("浏览器未能切换全屏，请重试或继续窗口模式。");
    try{
      // Called directly by the user's native button click, so browser
      // transient activation and permission checks remain in force.
      const transition=current==="active"?document.exitFullscreen():document.documentElement.requestFullscreen();
      void transition.catch(fail);
    }catch{fail();}
  };
  return <div className="display-quality-setting">
    <button type="button" className="secondary-button" data-testid={`display-quality-${location}`} aria-pressed={quality==="smooth"} onClick={onToggle}>画质：{quality==="smooth"?"流畅":"清晰"}</button>
    <button type="button" className="secondary-button" data-testid={`fullscreen-${location}`}
      aria-pressed={fullscreen==="active"} disabled={fullscreen==="unsupported"} onClick={toggleFullscreen}>
      {fullscreen==="active"?"退出全屏":"全屏"}
    </button>
    <span>流畅模式降低高分屏渲染精度，边缘可能较柔；不改变游戏速度、命令或镜头。<small
      className={`fullscreen-status${fullscreenError?" fullscreen-error":""}`} role="status" data-testid={`fullscreen-status-${location}`}>
      {fullscreenError??(fullscreen==="unsupported"?"当前浏览器不支持或禁止全屏，仍可正常游戏。":fullscreen==="active"?"已全屏；可点击退出或使用系统退出键。":"可自行进入全屏，不会自动锁定鼠标。")}
    </small></span>
  </div>;
}

const isTouchGeneratedMouse=(event:MouseEvent):boolean=>
  (event instanceof PointerEvent&&event.pointerType==="touch")||
  !!(event as MouseEvent&{sourceCapabilities?:{firesTouchEvents?:boolean}}).sourceCapabilities?.firesTouchEvents;

const commandMessage = (result: CommandResult, fallback: string): string =>
  result.ok ? fallback : result.reason ?? "指令未能执行";

export function MobaGame() {
  const [screen, setScreen] = useState<Screen>("menu");
  const [selectedClass, setSelectedClass] =
    useState<HeroClass>("guardian");
  // A manual seed is a one-match draft. Blank preserves the existing
  // deterministic session sequence and never changes a running match.
  const [seedDraft,setSeedDraft]=useState("");
  const [seedPanelOpen,setSeedPanelOpen]=useState(false);
  const parsedSeed=/^[0-9]{1,10}$/.test(seedDraft)?Number(seedDraft):null;
  const validSeed=parsedSeed!==null&&parsedSeed>=1&&parsedSeed<=0xffffffff?parsedSeed:null;
  const invalidSeed=seedDraft!==""&&validSeed===null;
  const randomizeSeed=()=>{
    const value=new Uint32Array(1);
    do{window.crypto.getRandomValues(value);}while(value[0]===0);
    setSeedDraft(String(value[0]));
  };
  const [gameState, setGameState] = useState<GameState | null>(null);
  const [paused, setPaused] = useState(false);
  const [timeScale, setTimeScale] = useState<number>(DEFAULT_TIME_SCALE);
  const [displayQuality,setDisplayQuality]=useState<DisplayQuality>("sharp");
  const displayQualityRef=useRef<DisplayQuality>("sharp");
  const toggleDisplayQuality=()=>{
    const next=displayQualityRef.current==="sharp"?"smooth":"sharp";
    displayQualityRef.current=next;setDisplayQuality(next);
  };
  const [pointerLocked,setPointerLocked]=useState(false);
  const [aiming, setAiming] = useState<AimMode | null>(null);
  const [shopOpen, setShopOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [exitConfirm,setExitConfirm]=useState(false);
  const [scoreboardOpen,setScoreboardOpen]=useState(false);
  const [feed, setFeed] = useState<FeedEntry[]>([]);
  const [healReceipt,setHealReceipt]=useState<PlayerHealReceipt|null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [inspection,setInspection]=useState<TargetInspection|null>(null);
  const [friendlyTowerInspection,setFriendlyTowerInspection]=useState<FriendlyTowerInspection|null>(null);
  const [friendlyHeroInspection,setFriendlyHeroInspection]=useState<FriendlyHeroReadout|null>(null);
  const [abilityAim,setAbilityAim]=useState<(PlayerAbilityPreview&{visibleCoverage?:{heroes:number;creeps:number}})|null>(null);
  const [attackAim,setAttackAim]=useState<AttackAimGuide|null>(null);

  const stateRef = useRef<GameState | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const shellRef=useRef<HTMLElement|null>(null);
  const virtualCursorRef=useRef<HTMLSpanElement|null>(null);
  const pointerLockedRef=useRef(false);
  const pointerLockPendingRef=useRef(false);
  const pointerEdgeArmedRef=useRef(true);
  // Real pointer input belongs to the CSS viewport in which it happened.
  const pointerEdgeViewportRef=useRef<Viewport|null>(null);
  const modalOpenRef=useRef(false);
  const restoreBattleFocusRef=useRef(false);
  const combatVisualsRef=useRef<CombatVisual[]>([]);
  const observedActionsRef=useRef(new Map<string,ObservedHeroAction>());
  const observedFriendlyMeleeRef=useRef(new Map<string,ObservedFriendlyMelee>());
  const damagePopupsRef=useRef<DamagePopup[]>([]);

  const minimapRef = useRef<HTMLCanvasElement | null>(null);
  const minimapDragRef=useRef(false);
  // A true middle-button grab is a camera-only gesture in one coordinate
  // mode. Native lock changes or a lost button terminate that gesture.
  const middleDragRef=useRef<{locked:boolean;last:Vec2}|null>(null);
  // A single unarmed native touch begins as a normal tap. Only deliberate
  // movement promotes it to a camera grab, never a hero command.
  const battleTouchRef=useRef<{id:number;start:Vec2;last:Vec2;dragging:boolean}|null>(null);
  // Physical touch on the existing recenter control is a temporary camera
  // hold, independent of the physical keyboard Space key.
  const recenterTouchRef=useRef<{id:number;target:HTMLButtonElement}|null>(null);
  const suppressBattleTouchMouseRef=useRef(false);
  const minimapTouchPointerRef=useRef<number|null>(null);
  // A left gesture is classified on mouse-down, so changing aim while
  // dragging a camera cannot turn its eventual click into a hero order.
  const minimapGestureRef=useRef<"camera"|"attackMove"|"moveTarget"|"cancelled"|null>(null);
  const shopDialogRef = useRef<HTMLElement | null>(null);
  const helpDialogRef = useRef<HTMLElement | null>(null);
  const exitRequestRef=useRef<HTMLButtonElement|null>(null);
  const exitCancelRef=useRef<HTMLButtonElement|null>(null);
  const scoreboardDialogRef=useRef<HTMLElement|null>(null);
  const resultDialogRef=useRef<HTMLElement|null>(null);
  const cameraRef = useRef<Camera>({ x: 520, y: 1660 });
  const viewportRef = useRef<Viewport>({ width: 1280, height: 720 });
  const mouseWorldRef = useRef<Vec2 | null>(null);
  const mouseScreenRef = useRef<Vec2 | null>(null);
  const mouseInsideRef = useRef(false);
  const keysRef = useRef(new Set<string>());
  const pausedRef = useRef(paused);
  const timeScaleRef = useRef(timeScale);
  const aimingRef = useRef(aiming);
  const feedSerialRef = useRef(0);
  const seedSerialRef = useRef(20_260_727);
  const toastTimerRef = useRef<number | null>(null);

  const armPointerEdge=useCallback((rect?:DOMRect)=>{
    pointerEdgeArmedRef.current=true;
    const box=rect??canvasRef.current?.getBoundingClientRect();
    const last=pointerEdgeViewportRef.current;
    if(!box||box.width<=0||box.height<=0)pointerEdgeViewportRef.current=null;
    else if(!last||last.width!==box.width||last.height!==box.height)pointerEdgeViewportRef.current={width:box.width,height:box.height};
  },[]);

  const cancelRecenterTouch=useCallback(()=>{
    const held=recenterTouchRef.current;
    if(!held)return;
    recenterTouchRef.current=null;
    if(held.target.hasPointerCapture(held.id))held.target.releasePointerCapture(held.id);
  },[]);
  const cancelBattleTouch=useCallback(()=>{
    cancelRecenterTouch();
    const touch=battleTouchRef.current;
    if(!touch)return;
    battleTouchRef.current=null;suppressBattleTouchMouseRef.current=true;
    const canvas=canvasRef.current;
    if(canvas?.hasPointerCapture(touch.id))canvas.releasePointerCapture(touch.id);
  },[cancelRecenterTouch]);

  const player = getPlayer(gameState);
  const heroDefinition = player ? HERO_CLASSES[player.heroClass] : null;
  const gameStatus=gameState?.status;
  const terminal=gameStatus!==undefined&&gameStatus!=="playing";

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    timeScaleRef.current = timeScale;
  }, [timeScale]);

  useEffect(() => {
    aimingRef.current = aiming;
    if(aiming!==null)cancelBattleTouch();
  }, [aiming,cancelBattleTouch]);
  useEffect(() => {
    modalOpenRef.current=terminal||shopOpen||helpOpen||scoreboardOpen;
    if(modalOpenRef.current){
      cancelBattleTouch();
      middleDragRef.current=null;
      minimapDragRef.current=false;
      if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
      keysRef.current.clear();
      mouseWorldRef.current=null;
    }
  },[shopOpen,helpOpen,scoreboardOpen,terminal,cancelBattleTouch]);

  const cancelExit=useCallback(()=>{
    setExitConfirm(false);
    exitRequestRef.current?.focus({preventScroll:true});
  },[]);
  useEffect(()=>{
    // Destructive confirmation opens with the safe cancel action focused.
    // Repeated Enter on the first request or the default cannot end the game.
    if(helpOpen&&exitConfirm)exitCancelRef.current?.focus({preventScroll:true});
  },[helpOpen,exitConfirm]);

  const notify = useCallback((message: string) => {
    setToast(message);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null);
      toastTimerRef.current = null;
    }, 2400);
  }, []);

  const pushEvents = useCallback((events: GameEvent[], state: GameState) => {
    collectObservedHeroActions(observedActionsRef.current,state,events,observedVisibility(canvasRef.current,cameraRef.current));
    collectObservedFriendlyMelee(observedFriendlyMeleeRef.current,state,events,observedVisibility(canvasRef.current,cameraRef.current));
    const heal=playerHealReceiptUpdate(events,state.playerHeroId);
    if(heal!==undefined)setHealReceipt(heal);
    // The native death/respawn batch invalidates a targeting gesture even
    // when multiple simulation ticks complete before a UI render.
    if (aimingRef.current !== null && shouldCancelPlayerAim(state, events)) {
      aimingRef.current=null;
      setAiming(null);
      setAbilityAim(null);
      setAttackAim(null);
    }
    if(state.status!=="playing"){
      // A genuinely finished game replaces the prior live panel. Do not
      // leave its focus trap or actions beneath the terminal dialog.
      setShopOpen(false);setHelpOpen(false);setScoreboardOpen(false);setExitConfirm(false);
    }
    const messages = events
      .map((event) => describeEvent(event, state))
      .filter((message): message is string => Boolean(message))
      .map((text) => ({
        id: (feedSerialRef.current += 1),
        text,
      }));
    if (messages.length > 0) {
      setFeed((current) => [...messages, ...current].slice(0, 5));
    }
  }, []);

  const requestMouseLock=useCallback(()=>{
    const shell=shellRef.current;
    if(!shell||typeof shell.requestPointerLock!=="function"){
      notify("此浏览器不支持锁定鼠标；仍可触边滚屏、使用方向键。");
      return;
    }
    // Browser owns the physical cursor. A clamped virtual cursor remains
    // free to point, click, and scroll, rather than using FPS-style control.
    if(document.pointerLockElement===shell||pointerLockPendingRef.current)return;
    pointerLockPendingRef.current=true;
    mouseInsideRef.current=false;
    try{
      const request=shell.requestPointerLock();
      if(request&&typeof request.catch==="function")void request.catch(()=>{
        pointerLockPendingRef.current=false;
        notify("鼠标未锁定，仍可触边滚屏；可点击锁鼠标重试。");
      });
    }catch{pointerLockPendingRef.current=false;notify("鼠标未锁定，仍可触边滚屏。");}
  },[notify]);

  const startMatch = useCallback(
    (heroClass: HeroClass = selectedClass, autoLock = true, seedOverride?:number) => {
      seedSerialRef.current += 1;
      const nextState = createGameState(heroClass, seedOverride??seedSerialRef.current);
      setSeedDraft("");setSeedPanelOpen(false);
      stateRef.current = nextState;
      setGameState(snapshotForUi(nextState));
      const nextPlayer = getPlayer(nextState);
      if (nextPlayer) {
        cameraRef.current = { ...nextPlayer.position };
      }
      mouseWorldRef.current = null;
      setInspection(null);setFriendlyTowerInspection(null);setFriendlyHeroInspection(null);
      setAbilityAim(null);
      setAttackAim(null);
      aimingRef.current=null;
      mouseScreenRef.current=null;
      mouseInsideRef.current=false;
      cancelBattleTouch();suppressBattleTouchMouseRef.current=false;
      middleDragRef.current=null;
      minimapDragRef.current=false;minimapGestureRef.current=null;minimapTouchPointerRef.current=null;
      combatVisualsRef.current=[];damagePopupsRef.current=[];observedActionsRef.current.clear();observedFriendlyMeleeRef.current.clear();
      keysRef.current.clear();
      setHealReceipt(null);
      setFeed([
        {
          id: (feedSerialRef.current += 1),
          text: "第一波士兵已经出发 · 先在泉水购买装备",
        },
        {
          id: (feedSerialRef.current += 1),
          text: "右键移动，A 攻击移动，H 原地防守，Q/W/E/R 施法",
        },
      ]);
      setPaused(false);
      timeScaleRef.current=DEFAULT_TIME_SCALE;
      setTimeScale(DEFAULT_TIME_SCALE);
      setAiming(null);
      setShopOpen(false);
      setHelpOpen(false);
      setExitConfirm(false);
      setScoreboardOpen(false);
      setScreen("battle");
      // Touch uses absolute coordinates, never a virtual relative cursor.
      if(autoLock)requestMouseLock();
    },
    [selectedClass,requestMouseLock,cancelBattleTouch],
  );

  // Used by the established result-return button and the explicit live
  // two-step confirmation. No battle state is discarded on opening/cancel.
  const returnToSelection=useCallback(()=>{
    cancelBattleTouch();
    const mapTouch=minimapTouchPointerRef.current;
    minimapTouchPointerRef.current=null;
    if(mapTouch!==null&&minimapRef.current?.hasPointerCapture(mapTouch))minimapRef.current.releasePointerCapture(mapTouch);
    minimapDragRef.current=false;minimapGestureRef.current=null;middleDragRef.current=null;
    if(document.pointerLockElement===shellRef.current)document.exitPointerLock();
    pointerLockedRef.current=false;pointerLockPendingRef.current=false;pointerEdgeArmedRef.current=false;
    setPointerLocked(false);
    mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;keysRef.current.clear();
    aimingRef.current=null;setAiming(null);setAbilityAim(null);setAttackAim(null);setInspection(null);setFriendlyTowerInspection(null);setFriendlyHeroInspection(null);
    combatVisualsRef.current=[];damagePopupsRef.current=[];observedActionsRef.current.clear();observedFriendlyMeleeRef.current.clear();
    modalOpenRef.current=false;restoreBattleFocusRef.current=false;
    pausedRef.current=false;setPaused(false);timeScaleRef.current=DEFAULT_TIME_SCALE;setTimeScale(DEFAULT_TIME_SCALE);
    if(toastTimerRef.current!==null){window.clearTimeout(toastTimerRef.current);toastTimerRef.current=null;}
    setToast(null);setFeed([]);setHealReceipt(null);
    setShopOpen(false);setHelpOpen(false);setScoreboardOpen(false);setExitConfirm(false);
    stateRef.current=null;setGameState(null);setScreen("menu");
    // Display-quality preference and the monotonically increasing seed
    // serial belong to the session, not the discarded match.
  },[cancelBattleTouch]);

  const openScoreboard=useCallback(()=>{
    if(stateRef.current?.status!=="playing"||modalOpenRef.current)return;
    aimingRef.current=null;setAiming(null);setAbilityAim(null);
    keysRef.current.clear();modalOpenRef.current=true;setScoreboardOpen(true);
  },[]);

  const perform = useCallback(
    (result: CommandResult, successMessage?: string) => {
      if (!result.ok) {
        notify(result.reason ?? "指令未能执行");
      } else if (successMessage) {
        notify(successMessage);
      }
      const state = stateRef.current;
      if (state) setGameState(snapshotForUi(state));
      return result.ok;
    },
    [notify],
  );

  const beginAttackMove=useCallback(()=>{
    const state=stateRef.current,hero=getPlayer(state);
    if(!state||state.status!=="playing"||!hero?.alive){notify("当前无法下达攻击移动指令");return;}
    cancelBattleTouch();minimapDragRef.current=false;
    if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
    aimingRef.current="attackMove";
    setAttackAim(previewAttackAimAtPoint(state,mouseWorldRef.current));
    setAiming("attackMove");
    canvasRef.current?.focus({preventScroll:true});
  },[notify,cancelBattleTouch]);

  const beginMoveTarget=useCallback(()=>{
    const state=stateRef.current,hero=getPlayer(state);
    if(!state||state.status!=="playing"||!hero?.alive){notify("当前无法下达移动指令");return;}
    cancelBattleTouch();minimapDragRef.current=false;
    if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
    aimingRef.current="moveTarget";setAiming("moveTarget");
    setAttackAim(null);setAbilityAim(null);setInspection(null);
    canvasRef.current?.focus({preventScroll:true});
  },[notify,cancelBattleTouch]);

  // Cancelling a pending selection is not a native Stop order. A pointer
  // control can retract its own aim without interrupting travel or attack.
  const cancelPendingAim=useCallback(()=>{
    aimingRef.current=null;setAiming(null);setAttackAim(null);setAbilityAim(null);setInspection(null);
    if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
    minimapDragRef.current=false;
  },[]);

  const toggleMoveTarget=useCallback(()=>{
    if(aimingRef.current!=="moveTarget"){beginMoveTarget();return;}
    cancelPendingAim();
    canvasRef.current?.focus({preventScroll:true});
  },[beginMoveTarget,cancelPendingAim]);

  const toggleAttackMove=useCallback(()=>{
    if(aimingRef.current!=="attackMove"){beginAttackMove();return;}
    cancelPendingAim();
    canvasRef.current?.focus({preventScroll:true});
  },[beginAttackMove,cancelPendingAim]);

  const beginHold=useCallback(()=>{
    const state=stateRef.current;
    if(!state)return;
    cancelBattleTouch();aimingRef.current=null;
    setAiming(null);
    perform(holdPosition(state), "原地防守：只攻击射程内敌人，不追击");
    canvasRef.current?.focus({preventScroll:true});
  },[perform,cancelBattleTouch]);

  // A one-shot camera recenter uses the same world point as Space.
  // Physical Space and a held trusted touch may temporarily follow; an
  // ordinary mouse click or completed short tap stays a one-shot operation.
  const recenterPlayer=useCallback((follow=false)=>{
    const state=stateRef.current,currentPlayer=getPlayer(state);
    if(state?.status!=="playing"||!currentPlayer)return;
    cancelBattleTouch();middleDragRef.current=null;
    minimapDragRef.current=false;
    if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
    if(follow)keysRef.current.add(" ");
    cameraRef.current={...currentPlayer.position};
  },[cancelBattleTouch]);

  const beginTouchRecenter=(event:ReactPointerEvent<HTMLButtonElement>)=>{
    if(!event.isTrusted||event.pointerType!=="touch"||!event.isPrimary||
       document.pointerLockElement||pointerLockPendingRef.current||modalOpenRef.current||stateRef.current?.status!=="playing")return;
    event.preventDefault();
    // Same immediate player location as a short tap. Capture only this
    // one physical finger so release/cancel can never replay a command.
    recenterPlayer();
    recenterTouchRef.current={id:event.pointerId,target:event.currentTarget};
    event.currentTarget.setPointerCapture(event.pointerId);
    mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;
    // This trusted touch is already deliberate input. The original touch
    // compatibility mousedown armed hybrid mouse edge input; preventDefault
    // suppresses it here. Arm that same path without restoring a stale cursor.
    // Real window blur/lock changes retain their original release protection.
    if(document.hasFocus())armPointerEdge();
    canvasRef.current?.focus({preventScroll:true});
  };
  const finishTouchRecenter=(event:ReactPointerEvent<HTMLButtonElement>,commit:boolean)=>{
    if(event.pointerType!=="touch"||recenterTouchRef.current?.id!==event.pointerId)return;
    event.preventDefault();
    cancelRecenterTouch();
    // Recenter at the actual release point in game time, including very
    // short taps that started and ended between animation frames.
    if(commit)recenterPlayer();
  };

  // Focus an existing legal direct order or the player's own currently
  // engaged A/H target. Neither a hover nor a predicted target is eligible.
  const focusAttackTarget=useCallback(()=>{
    const state=stateRef.current,focus=state?playerAttackFocus(state):null;
    if(!focus){notify("没有可定位的当前攻击目标");return;}
    const {target}=focus;
    cancelBattleTouch();middleDragRef.current=null;
    keysRef.current.delete(" ");minimapDragRef.current=false;
    if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
    cameraRef.current={...target.position};
  },[notify,cancelBattleTouch]);

  // Stop is a momentary command, distinct from persistent H/hold. Both
  // keyboard and single-touch activation use the original native S order.
  const beginStop=useCallback(()=>{
    const state=stateRef.current;
    if(!state)return;
    cancelBattleTouch();aimingRef.current=null;setAiming(null);setAttackAim(null);setAbilityAim(null);
    perform(stopHero(state),"已停止当前指令");
    canvasRef.current?.focus({preventScroll:true});
  },[perform,cancelBattleTouch]);

  const beginAbility = useCallback(
    (slot: AbilitySlot) => {
      const state = stateRef.current;
      const currentPlayer = getPlayer(state);
      if (!state || !currentPlayer) return;
      const ability = HERO_CLASSES[currentPlayer.heroClass].abilities[slot];
      const readiness=previewPlayerAbilityReadiness(state,slot);
      if(!readiness)return;
      if(!readiness.ready){
        if(readiness.status==="dead")notify(`等待复活：${currentPlayer.respawnRemaining.toFixed(1)} 秒`);
        else if(readiness.status==="stunned")notify(`英雄正在被控制 · 眩晕 ${effectSeconds(readiness.stunRemaining)} 秒`);
        else if(readiness.status==="cooldown")notify(`${ability.name}还有 ${readiness.cooldown.toFixed(1)} 秒`);
        else notify(readiness.reason??"当前不可施放");
        return;
      }
      cancelBattleTouch();
      if (ability.targetMode === "self") {
        perform(castAbility(state, slot), `施放 ${ability.name}`);
        setAiming(null);
        return;
      }
      // A new aim supersedes a previous attempt's transient rejection.
      if(toastTimerRef.current!==null){window.clearTimeout(toastTimerRef.current);toastTimerRef.current=null;}
      setToast(null);
      aimingRef.current=slot;setAbilityAim(null);setAiming(slot);
    },
    [notify, perform, cancelBattleTouch],
  );

  // Mouse/touch activation of an immediate battle control should return
  // to gameplay instead of leaving the keyboard captured by a HUD button.
  // A native keyboard activation has detail=0 and retains accessible focus.
  const restoreFocusAfterPointerControl=(event:ReactMouseEvent<HTMLButtonElement>)=>{
    if(event.detail>0)canvasRef.current?.focus({preventScroll:true});
  };

  // A pointer-dismissed modal explicitly resumes gameplay focus. Its
  // cleanup performs the transfer after the overlay closes; keyboard
  // activation (detail=0) keeps the accessible return-to-opener path.
  const restoreFocusAfterPointerClose=(event:ReactMouseEvent<HTMLButtonElement>)=>{
    if(event.detail>0)restoreBattleFocusRef.current=true;
  };

  // Pointer lock is confined to this game shell, never re-acquired after
  // Escape/blur without a new user gesture. Synthetic events target only UI
  // elements within the shell and preserve the actual virtual coordinates.
  useEffect(()=>{
    const clear=()=>{
      cancelBattleTouch();middleDragRef.current=null;
      mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;
      minimapDragRef.current=false;
      const touch=minimapTouchPointerRef.current;minimapTouchPointerRef.current=null;
      if(touch!==null&&minimapRef.current?.hasPointerCapture(touch))minimapRef.current.releasePointerCapture(touch);
      if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
      keysRef.current.clear();
    };
    let pressedTarget:Element|null=null;
    // The DOM can already be unlocked before its asynchronous change event
    // updates React/ref state. Interpret real input by the native lock, not
    // the cached indicator: otherwise absolute movement becomes a bogus
    // relative delta and a single frame can pan or relay the wrong click.
    const lockedNow=()=>!!shellRef.current&&document.pointerLockElement===shellRef.current;
    const viewport=()=>{
      const rect=(canvasRef.current??shellRef.current)?.getBoundingClientRect();
      return rect&&rect.width>0&&rect.height>0?rect:null;
    };
    const update=(point:Vec2,rect:DOMRect)=>{
      const cursor=clampCursor(point,{width:rect.width,height:rect.height});
      mouseScreenRef.current=cursor;mouseInsideRef.current=true;
      if(virtualCursorRef.current)virtualCursorRef.current.style.transform=`translate(${cursor.x}px,${cursor.y}px)`;
      if(minimapDragRef.current&&!modalOpenRef.current&&stateRef.current?.status==="playing"){
        const map=minimapRef.current?.getBoundingClientRect();
        if(map&&map.width>0&&map.height>0){
          const x=rect.left+cursor.x-map.left,y=rect.top+cursor.y-map.top;
          // While held, only points within the map move its camera. Leaving
          // the map freezes its last position; release outside still ends drag.
          if(x>=0&&x<=map.width&&y>=0&&y<=map.height){
            keysRef.current.delete(" ");
            cameraRef.current=minimapToWorld({x,y},{width:map.width,height:map.height});
          }
        }
      }
      return cursor;
    };
    const onLockChange=()=>{
      cancelBattleTouch();middleDragRef.current=null;
      const locked=lockedNow();
      const wasLocked=pointerLockedRef.current;
      pointerLockPendingRef.current=false;pointerLockedRef.current=locked;setPointerLocked(locked);pressedTarget=null;
      if(locked){
        const rect=viewport();
        if(rect)update({x:rect.width/2,y:rect.height/2},rect);
        canvasRef.current?.focus({preventScroll:true});
      }else{
        if(wasLocked){aimingRef.current=null;setAiming(null);}
        clear();
      }
    };
    const onLockError=()=>{
      pointerLockPendingRef.current=false;
      if(!pointerLockedRef.current)notify("鼠标未锁定；仍可触边滚屏，点击锁鼠标可以重试。");
    };
    const onMove=(event:MouseEvent)=>{
      if(suppressBattleTouchMouseRef.current&&event.target===canvasRef.current&&isTouchGeneratedMouse(event))return;
      if(pointerLockPendingRef.current)return;
      // A browser tab returning to focus may report a trusted zero-delta
      // mousemove at the restored pointer position, even at (0,0). It is
      // not a new edge-scroll gesture. Real movement restores edge input.
      const rect=viewport();
      if(!rect)return;
      if(event.isTrusted&&document.hasFocus()&&(event.movementX!==0||event.movementY!==0))armPointerEdge(rect);
      const drag=middleDragRef.current;
      const nativeLocked=lockedNow();
      if(drag){
        if(!event.isTrusted)return;
        const x=event.clientX-rect.left,y=event.clientY-rect.top;
        if(drag.locked!==nativeLocked||!(event.buttons&4)||modalOpenRef.current||stateRef.current?.status!=="playing"||
           (!nativeLocked&&(x<0||x>=rect.width||y<0||y>=rect.height))){
          middleDragRef.current=null;
        }else{
          const dx=nativeLocked?event.movementX:event.clientX-drag.last.x;
          const dy=nativeLocked?event.movementY:event.clientY-drag.last.y;
          drag.last={x:event.clientX,y:event.clientY};
          if(Number.isFinite(dx)&&Number.isFinite(dy)&&(dx!==0||dy!==0)){
            // Grab the visible world rather than add another scroll speed.
            // Each CSS pixel of deliberate motion is one current world unit.
            cameraRef.current=clampCamera({x:cameraRef.current.x-dx,y:cameraRef.current.y-dy},{width:rect.width,height:rect.height});
          }
        }
      }
      if(nativeLocked){
        if(event.movementX===0&&event.movementY===0)return;
        const point=mouseScreenRef.current??{x:rect.width/2,y:rect.height/2};
        update(moveCursor(point,{x:event.movementX,y:event.movementY},{width:rect.width,height:rect.height}),rect);
      }else{
        const x=event.clientX-rect.left,y=event.clientY-rect.top;
        if(x>=0&&y>=0&&x<rect.width&&y<rect.height)update({x,y},rect);
        else {mouseInsideRef.current=false;mouseWorldRef.current=null;mouseScreenRef.current=null;}
      }
    };
    const hitTarget=()=>{
      const rect=viewport(),p=mouseScreenRef.current,shell=shellRef.current;
      if(!rect||!p||!shell)return null;
      const x=rect.left+p.x,y=rect.top+p.y;
      const hit=document.elementFromPoint(x,y);
      if(!hit||!shell.contains(hit))return null;
      return {target:hit.closest("button,canvas")??hit,clientX:x,clientY:y};
    };
    const relay=(kind:string,hit:NonNullable<ReturnType<typeof hitTarget>>,event:MouseEvent)=>{
      const forwarded=new MouseEvent(kind,{
        bubbles:true,cancelable:true,view:window,clientX:hit.clientX,clientY:hit.clientY,
        button:event.button,buttons:event.buttons,detail:kind==="click"?1:event.detail,
        altKey:event.altKey,ctrlKey:event.ctrlKey,shiftKey:event.shiftKey,metaKey:event.metaKey,
      });
      if(kind==="click"&&event.isTrusted&&event.type==="mouseup"&&event.button===0&&lockedNow()&&
        hit.target instanceof HTMLButtonElement&&hit.target.dataset.testid?.startsWith("fullscreen-")){
        trustedFullscreenRelay.add(forwarded);
      }
      hit.target.dispatchEvent(forwarded);
    };
    const onButton=(event:MouseEvent)=>{
      if(suppressBattleTouchMouseRef.current&&event.target===canvasRef.current&&isTouchGeneratedMouse(event)){event.preventDefault();event.stopImmediatePropagation();return;}
      if(event.isTrusted&&event.type==="mousedown"&&!isTouchGeneratedMouse(event))cancelBattleTouch();
      // Native release ends a map drag wherever the pointer currently is,
      // before locked-mode relay synthesizes its final HUD click.
      if(event.isTrusted&&event.type==="mouseup"&&event.button===0)minimapDragRef.current=false;
      if(event.isTrusted&&event.type==="mousedown"&&document.hasFocus())armPointerEdge();
      if(event.isTrusted&&event.button===1){
        if(event.type==="mouseup"&&middleDragRef.current){
          middleDragRef.current=null;event.preventDefault();event.stopImmediatePropagation();return;
        }
        if(event.type==="mousedown"&&!modalOpenRef.current&&stateRef.current?.status==="playing"&&!pointerLockPendingRef.current){
          const nativeLocked=lockedNow();
          const target=nativeLocked?hitTarget()?.target:document.elementFromPoint(event.clientX,event.clientY);
          if(nativeLocked===pointerLockedRef.current&&target===canvasRef.current){
            // The browser's middle-button autoscroll is not a game order.
            event.preventDefault();event.stopImmediatePropagation();
            middleDragRef.current={locked:nativeLocked,last:{x:event.clientX,y:event.clientY}};
            keysRef.current.delete(" ");minimapDragRef.current=false;
            if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
            canvasRef.current?.focus({preventScroll:true});
            return;
          }
        }
      }
      // Another deliberate mouse command may take over an unfinished grab.
      if(event.isTrusted&&event.type==="mousedown"&&event.button!==1)middleDragRef.current=null;
      // Right-click retracts a pending aim even over our battle HUD. It is
      // never a new movement/attack order, and keeps native menu behavior.
      if(event.isTrusted&&!isTouchGeneratedMouse(event)&&event.type==="mousedown"&&event.button===2&&
         aimingRef.current&&!modalOpenRef.current&&stateRef.current?.status==="playing"&&!pointerLockPendingRef.current){
        const nativeLocked=lockedNow();
        if(nativeLocked===pointerLockedRef.current){
          const target=nativeLocked?hitTarget()?.target:event.target;
          if(target instanceof Element&&shellRef.current?.contains(target)&&target.closest(".hud-bottom"))cancelPendingAim();
        }
      }
      if(!event.isTrusted||!lockedNow())return;
      event.preventDefault();event.stopImmediatePropagation();
      if(pointerLockPendingRef.current||!pointerLockedRef.current)return;
      const hit=hitTarget();
      if(!hit){pressedTarget=null;return;}
      // Only real left clicks activate HUD; right clicks are gameplay orders.
      if(event.button===2){
        if(event.type==="mousedown"&&(hit.target===canvasRef.current||hit.target===minimapRef.current))relay("mousedown",hit,event);
        return;
      }
      if(event.button!==0)return;
      if(event.type==="mousedown"){
        pressedTarget=hit.target;
        relay("mousedown",hit,event);
        if(hit.target===canvasRef.current)canvasRef.current.focus({preventScroll:true});
      }else{
        relay("mouseup",hit,event);
        if(pressedTarget===hit.target&&!(hit.target instanceof HTMLButtonElement&&hit.target.disabled))relay("click",hit,event);
        pressedTarget=null;
      }
    };
    const stopLockedClick=(event:MouseEvent)=>{
      if(suppressBattleTouchMouseRef.current&&event.target===canvasRef.current&&isTouchGeneratedMouse(event)){event.preventDefault();event.stopImmediatePropagation();return;}
      if(event.isTrusted&&lockedNow()&&event.target===shellRef.current){
        event.preventDefault();event.stopImmediatePropagation();
      }
    };
    const stopMiddleAux=(event:MouseEvent)=>{
      if(event.isTrusted&&event.button===1&&(lockedNow()||event.target===canvasRef.current)){
        event.preventDefault();event.stopImmediatePropagation();
      }
    };
    const onLeave=(event:MouseEvent)=>{if(!lockedNow()&&!event.relatedTarget)clear();};
    const release=()=>{
      pointerEdgeArmedRef.current=false;
      pointerLockPendingRef.current=false;
      if(document.pointerLockElement===shellRef.current)document.exitPointerLock();
      clear();pressedTarget=null;
    };
    const onVisibility=()=>{if(document.visibilityState!=="visible")release();};
    const onOtherTouch=(event:PointerEvent)=>{
      if(!event.isTrusted||event.pointerType!=="touch"||event.isPrimary)return;
      cancelBattleTouch();
      // A second real finger anywhere cancels the active minimap gesture.
      // Retain capture until its original release/cancel so neither a pan
      // nor a pending A/M order can replay when the first finger lifts.
      if(minimapTouchPointerRef.current!==null){
        minimapDragRef.current=false;
        minimapGestureRef.current="cancelled";
      }
    };
    document.addEventListener("pointerdown",onOtherTouch,true);
    document.addEventListener("pointerlockchange",onLockChange);
    document.addEventListener("pointerlockerror",onLockError);
    document.addEventListener("mousemove",onMove,true);
    document.addEventListener("mousedown",onButton,true);
    document.addEventListener("mouseup",onButton,true);
    document.addEventListener("click",stopLockedClick,true);
    document.addEventListener("contextmenu",stopLockedClick,true);
    document.addEventListener("auxclick",stopMiddleAux,true);
    document.addEventListener("mouseout",onLeave);
    document.addEventListener("visibilitychange",onVisibility);
    window.addEventListener("blur",release);
    return ()=>{
      document.removeEventListener("pointerdown",onOtherTouch,true);
      document.removeEventListener("pointerlockchange",onLockChange);
      document.removeEventListener("pointerlockerror",onLockError);
      document.removeEventListener("mousemove",onMove,true);
      document.removeEventListener("mousedown",onButton,true);
      document.removeEventListener("mouseup",onButton,true);
      document.removeEventListener("click",stopLockedClick,true);
      document.removeEventListener("contextmenu",stopLockedClick,true);
      document.removeEventListener("auxclick",stopMiddleAux,true);
      document.removeEventListener("mouseout",onLeave);
      document.removeEventListener("visibilitychange",onVisibility);
      window.removeEventListener("blur",release);
      release();
    };
  },[notify,cancelBattleTouch,armPointerEdge,cancelPendingAim]);

  useEffect(()=>{
    if(screen==="menu"||(gameStatus&&gameStatus!=="playing")){
      cancelBattleTouch();
      if(document.pointerLockElement===shellRef.current)document.exitPointerLock();
    }
  },[screen,gameStatus,cancelBattleTouch]);

  useEffect(() => {
    if (screen !== "battle") return;
    let animationFrame = 0;
    let previousTime = performance.now();
    let lastUiUpdate = 0;
    let lastMinimapUpdate = 0;
    let lastBattleViewport:Viewport|null=null;

    const frame = (now: number) => {
      const elapsed = Math.min(0.1, Math.max(0, (now - previousTime) / 1000));
      previousTime = now;
      const state = stateRef.current;
      const canvas = canvasRef.current;

      if (state && !pausedRef.current && state.status === "playing") {
        stepGame(state, elapsed * timeScaleRef.current);
      }
      if(state){
        const events=drainEvents(state);
        if(events.length)pushEvents(events,state);
        combatVisualsRef.current=collectCombatVisuals(combatVisualsRef.current,events,state.time+state.accumulator);
        damagePopupsRef.current=collectDamagePopups(damagePopupsRef.current,events,state.time+state.accumulator,state.playerHeroId);
      }

      if (canvas && state) {
        const prepared = canvasViewport(canvas,DISPLAY_DPR[displayQualityRef.current]);
        if (prepared) {
          const { context, viewport } = prepared;
          const nativeLocked=!!shellRef.current&&document.pointerLockElement===shellRef.current;
          if(lastBattleViewport&&(lastBattleViewport.width!==viewport.width||lastBattleViewport.height!==viewport.height)){
            // A resize can put an old interior cursor at the new edge,
            // including a still-locked virtual cursor. Only actual input
            // in the new CSS viewport may renew edge pressure. Preserve a
            // real move/click arriving after resize but before this frame.
            const armedAt=pointerEdgeViewportRef.current;
            if(!armedAt||armedAt.width!==viewport.width||armedAt.height!==viewport.height)pointerEdgeArmedRef.current=false;
            const oldPointer=mouseScreenRef.current;
            if(!nativeLocked&&oldPointer&&(oldPointer.x<0||oldPointer.y<0||oldPointer.x>=viewport.width||oldPointer.y>=viewport.height)){
              mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;
            }
          }
          lastBattleViewport=viewport;
          viewportRef.current = viewport;
          const pointer=mouseScreenRef.current;
          const cursor=pointer&&mouseInsideRef.current?clampCursor(pointer,viewport):null;
          if(cursor&&pointerLockedRef.current&&nativeLocked){
            mouseScreenRef.current=cursor;
            if(virtualCursorRef.current)virtualCursorRef.current.style.transform=`translate(${cursor.x}px,${cursor.y}px)`;
          }
          if(state.status!=="playing"){minimapDragRef.current=false;middleDragRef.current=null;}
          const canScroll=state.status==="playing"&&!modalOpenRef.current&&!minimapDragRef.current&&!middleDragRef.current&&!battleTouchRef.current;
          const rect=canvas.getBoundingClientRect();
          const hit=cursor&&canScroll?document.elementFromPoint(rect.left+cursor.x,rect.top+cursor.y):null;
          // The actual hit-tested battlefield (not a HUD panel or minimap)
          // accepts edge pressure. Passive pointer-transparent cues preserve
          // access to the canvas; keyboard navigation and Space remain independent.
          // Browser lock release can restore the physical pointer at an
          // edge before pointerlockchange clears the cached mode. Do not
          // turn that transient restoration into camera motion. Once the
          // modes agree, actual edge scrolling works exactly as before.
          const overBattlefield=hit===canvas&&nativeLocked===pointerLockedRef.current&&pointerEdgeArmedRef.current;
          const keys=keysRef.current;
          const touchFollowing=canScroll&&recenterTouchRef.current!==null;
          const followPosition=canScroll&&(keys.has(" ")||touchFollowing)?getPlayer(state)?.position??null:null;
          cameraRef.current=touchFollowing&&followPosition
            ?clampCamera(followPosition,viewport)
            :cameraForFrame(cameraRef.current,viewport,cursor,keys,elapsed,canScroll,followPosition,overBattlefield);
          // Cheap geometric pruning after every camera move: a later return
          // cannot resurrect a trace that left the viewport. Actual HUD hit
          // testing is also checked at receipt and inspection time.
          pruneObservedHeroActions(observedActionsRef.current,state,point=>{
            const p=worldToScreen(point,cameraRef.current,viewport);
            return p.x>=0&&p.y>=0&&p.x<viewport.width&&p.y<viewport.height;
          });
          pruneObservedFriendlyMelee(observedFriendlyMeleeRef.current,state,point=>{
            const p=worldToScreen(point,cameraRef.current,viewport);
            return p.x>=0&&p.y>=0&&p.x<viewport.width&&p.y<viewport.height;
          });
          // Target against the actual current camera after any permitted pan.
          mouseWorldRef.current=cursor&&hit===canvas?screenToWorld(cursor,cameraRef.current,viewport):null;
          renderBattle(context, state, cameraRef.current, viewport, {
            aiming: aimingRef.current,
            mouseWorld: mouseWorldRef.current,
            combatVisuals:combatVisualsRef.current,
            damagePopups:damagePopupsRef.current,
          });
        }
      }

      if (now - lastMinimapUpdate > 80 && minimapRef.current && state) {
        lastMinimapUpdate = now;
        const prepared = canvasViewport(minimapRef.current,DISPLAY_DPR[displayQualityRef.current]);
        if (prepared) {
          let pending:MinimapPendingDestination|null=null;
          const aim=aimingRef.current,point=mouseScreenRef.current;
          const nativeLocked=!!shellRef.current&&document.pointerLockElement===shellRef.current;
          // Only actual map hover during an armed ground command. The
          // existing touch gesture clears the old pointer; no stored target,
          // extra command or camera change is introduced here.
          if(canvas&&point&&mouseInsideRef.current&&!modalOpenRef.current&&!pointerLockPendingRef.current&&
             nativeLocked===pointerLockedRef.current&&(aim==="moveTarget"||aim==="attackMove")){
            const battleRect=canvas.getBoundingClientRect(),mapRect=minimapRef.current.getBoundingClientRect();
            const x=battleRect.left+point.x,y=battleRect.top+point.y;
            if(mapRect.width>0&&mapRect.height>0&&document.elementFromPoint(x,y)===minimapRef.current){
              pending={kind:aim,destination:minimapToWorld({x:x-mapRect.left,y:y-mapRect.top},{width:mapRect.width,height:mapRect.height})};
            }
          }
          renderMinimap(
            prepared.context,
            state,
            cameraRef.current,
            viewportRef.current,
            prepared.viewport,
            pending,
          );
        }
      }

      if (now - lastUiUpdate > 100) {
        lastUiUpdate = now;
        if (state) {
          if(state.status!=="playing")setScoreboardOpen(false);
          setGameState(snapshotForUi(state));
          const visible=observedVisibility(canvasRef.current,cameraRef.current);
          const currentInspection=modalOpenRef.current?null:inspectTarget(state,mouseWorldRef.current,aimingRef.current,observedActionsRef.current,visible);
          setInspection(currentInspection);
          const currentFriendlyTower=modalOpenRef.current||currentInspection?null:visibleFriendlyTowerInspection(state,mouseWorldRef.current,aimingRef.current,visible);
          setFriendlyTowerInspection(currentFriendlyTower);
          const currentFriendlyHero=modalOpenRef.current||currentInspection||currentFriendlyTower?null:visibleFriendlyHeroInspection(state,mouseWorldRef.current,aimingRef.current,visible);
          const observedMelee=currentFriendlyHero?visibleObservedFriendlyMelee(observedFriendlyMeleeRef.current,currentFriendlyHero.id,state,visible):null;
          setFriendlyHeroInspection(currentFriendlyHero&&observedMelee?{...currentFriendlyHero,observedMelee}:currentFriendlyHero);
          const aim=aimingRef.current,point=mouseWorldRef.current;
          let aimPreview:(PlayerAbilityPreview&{visibleCoverage?:{heroes:number;creeps:number}})|null=null;
          if(!modalOpenRef.current&&isAbilityAim(aim)&&point){
            const preview=previewAbilityAtPoint(state,aim,point);
            const targets=currentInstantAbilityTargets(state,aim,preview);
            if(preview&&targets){
              const visibleCoverage={heroes:0,creeps:0};
              for(const target of targets)if(visible(target.position)){
                if(target.kind==="hero")visibleCoverage.heroes++;
                else visibleCoverage.creeps++;
              }
              aimPreview={...preview,visibleCoverage};
            }else aimPreview=preview;
          }
          setAbilityAim(aimPreview);
          setAttackAim(!modalOpenRef.current&&aim==="attackMove"?previewAttackAimAtPoint(state,point):null);
        }
      }
      animationFrame = window.requestAnimationFrame(frame);
    };

    animationFrame = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(animationFrame);
  }, [pushEvents, screen]);

  useEffect(() => {
    if (screen !== "battle") return;
    const pressedKeys = keysRef.current;
    const onKeyDown = (event: KeyboardEvent) => {
      // Finished matches belong to the result dialog and browser-native
      // keyboard navigation, not battlefield shortcuts.
      if(stateRef.current?.status!=="playing")return;
      const key = event.key.length === 1 ? event.key.toUpperCase() : event.key;
      // Browser, system and IME chords are not new battlefield orders.
      // Escape remains the existing cancellation/native lock-release path.
      if(shouldIgnoreBattleShortcut(key,event))return;
      if (event.repeat && !event.key.startsWith("Arrow")) {
        // Repeated Space is not a new toggle or command, but prevent native
        // page scrolling while the gameplay key is still held.
        if(event.key===" "&&pressedKeys.has(" "))event.preventDefault();
        return;
      }
      if(key==="Escape"){cancelBattleTouch();pressedKeys.delete(" ");middleDragRef.current=null;minimapDragRef.current=false;if(minimapGestureRef.current)minimapGestureRef.current="cancelled";}
      if(key==="Escape"&&helpOpen&&exitConfirm){
        event.preventDefault();
        if(pointerLockedRef.current&&document.pointerLockElement)document.exitPointerLock();
        cancelExit();
        return;
      }
      if(key==="Escape"&&pointerLockedRef.current){
        document.exitPointerLock();
        aimingRef.current=null;setAiming(null);
        if(scoreboardOpen)setScoreboardOpen(false);
        else if(helpOpen)setHelpOpen(false);
        else if(shopOpen)setShopOpen(false);
        return;
      }
      const target = event.target;
      const panel = scoreboardOpen?"scoreboard":helpOpen?"help":shopOpen?"shop":null;
      const editable=target instanceof HTMLElement&&Boolean(target.closest("input, textarea, select, [contenteditable]:not([contenteditable='false'])"));
      // The active dialog owns its matching close shortcut even when its
      // focused element is a button. Do not release actual pointer lock or
      // allow any other gameplay command through a modal.
      if(panelShortcutCloses(panel,key,{editable,modified:event.ctrlKey||event.altKey||event.metaKey,composing:event.isComposing,repeat:event.repeat})){
        event.preventDefault();restoreBattleFocusRef.current=true;
        if(panel==="shop")setShopOpen(false);else if(panel==="scoreboard")setScoreboardOpen(false);
        return;
      }
      const isInteractive =
        target instanceof HTMLElement &&
        Boolean(
          target.closest(
            "button, input, select, textarea, a, [contenteditable='true']",
          ),
        );
      if (isInteractive && key !== "Escape") return;
      if ((shopOpen || helpOpen || scoreboardOpen) && key !== "Escape") return;
      if (
        ["Q", "W", "E", "R", "A", "M", "B", "P", "S", "H", "T", "F", " ", "Escape"].includes(key) ||
        key.startsWith("Arrow")
      ) {
        event.preventDefault();
      }
      if (key.startsWith("Arrow")) {
        pressedKeys.add(key);
        return;
      }
      if (key === "Escape") {
        if (scoreboardOpen) setScoreboardOpen(false);
        else if (helpOpen) setHelpOpen(false);
        else if (shopOpen) setShopOpen(false);
        else {aimingRef.current=null;setAiming(null);}
        return;
      }
      if(key==="T"){openScoreboard();return;}
      if(key==="F"){focusAttackTarget();return;}
      if (key === "P") {
        setPaused((value) => !value);
        return;
      }
      if (key === "B") {
        setHelpOpen(false);
        setShopOpen((value) => !value);
        setAiming(null);
        return;
      }
      if(key==="M"){beginMoveTarget();return;}
      if(key==="A"){
        beginAttackMove();
        return;
      }
      if (key === "H") {
        beginHold();
        return;
      }
      if (key === "S") {beginStop();return;}
      if (key === " ") {recenterPlayer(true);return;}
      if (["Q", "W", "E", "R"].includes(key)) {
        beginAbility(key as AbilitySlot);
      }
    };
    const onKeyUp = (event: KeyboardEvent) => {
      pressedKeys.delete(event.key);
    };
    const clearPressedKeys = () => pressedKeys.clear();
    const onVisibilityChange = () => {
      if (document.visibilityState !== "visible") clearPressedKeys();
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", clearPressedKeys);
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", clearPressedKeys);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      pressedKeys.clear();
    };
  }, [cancelBattleTouch, cancelExit, exitConfirm, beginAbility, beginAttackMove, beginMoveTarget, beginHold, beginStop, recenterPlayer, focusAttackTarget, helpOpen, openScoreboard, screen, shopOpen, scoreboardOpen, notify]);

  useEffect(() => {
    if(terminal)return;
    const dialog = scoreboardOpen
      ? scoreboardDialogRef.current
      : helpOpen
      ? helpDialogRef.current
      : shopOpen
        ? shopDialogRef.current
        : null;
    if (!dialog) return;
    const previouslyFocused =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    const currentFocusable = () => Array.from(
      dialog.querySelectorAll<HTMLElement>(
        "button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex='-1'])",
      ),
    );
    currentFocusable()[0]?.focus();

    const trapFocus = (event: KeyboardEvent) => {
      const focusable=currentFocusable();
      if (event.key !== "Tab" || focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    dialog.addEventListener("keydown", trapFocus);
    return () => {
      dialog.removeEventListener("keydown", trapFocus);
      if(restoreBattleFocusRef.current){
        restoreBattleFocusRef.current=false;
        canvasRef.current?.focus({preventScroll:true});
      }else previouslyFocused?.focus();
    };
  }, [helpOpen, shopOpen, scoreboardOpen,terminal]);

  useEffect(()=>{
    if(!terminal)return;
    const dialog=resultDialogRef.current,overlay=dialog?.parentElement,stage=overlay?.parentElement;
    if(!dialog||!overlay||!stage)return;
    // Native inert removes the actual background from pointer, keyboard and
    // accessibility navigation, without moving/reparenting the battlefield.
    const background=Array.from(stage.children).filter((element):element is HTMLElement=>element instanceof HTMLElement&&element!==overlay)
      .map(element=>({element,previous:element.inert}));
    for(const {element} of background)element.inert=true;
    dialog.querySelector<HTMLElement>("#result-title")?.focus({preventScroll:true});
    const trap=(event:KeyboardEvent)=>{
      if(event.key!=="Tab")return;
      const buttons=Array.from(dialog.querySelectorAll<HTMLButtonElement>("button:not(:disabled)"));
      if(!buttons.length)return;
      const first=buttons[0],last=buttons[buttons.length-1],active=document.activeElement;
      if(!buttons.some(button=>button===active)||(event.shiftKey&&active===first)||(!event.shiftKey&&active===last)){
        event.preventDefault();(event.shiftKey?last:first).focus();
      }
    };
    document.addEventListener("keydown",trap,true);
    return ()=>{
      document.removeEventListener("keydown",trap,true);
      for(const {element,previous} of background)element.inert=previous;
      if(stateRef.current?.status==="playing")canvasRef.current?.focus({preventScroll:true});
    };
  },[terminal]);

  useEffect(() => {
    window.__TRILANE_TEST__ = {
      snapshot: (includeTowerTactics=false) => {
        const state = stateRef.current;
        const currentPlayer = getPlayer(state);
        if (!state) return null;
        return {
          tick: state.tick,
          seed: state.seed,
          time: state.time,
          status: state.status,
          playerDeathSource:state.playerDeathSource,
          playerAttackCooldown:currentPlayer?Math.max(0,currentPlayer.attackCooldown):null,
          playerLastDamage:recentPlayerHit(state),
          heroes: state.heroes.length,
          ai: state.heroes.filter((hero) => !hero.isPlayer).length,
          aiTactics:state.heroes.filter(hero=>!hero.isPlayer).map(hero=>({id:hero.id,team:hero.team,alive:hero.alive,state:hero.aiState,
            order:{...hero.order,...(hero.order.destination?{destination:{...hero.order.destination}}:{})},position:{...hero.position},health:hero.health,
            heroDamage:hero.heroDamage,attackRange:hero.stats.attackRange,radius:hero.radius,maxHealth:hero.stats.maxHealth,lane:hero.lane})),
          ...(includeTowerTactics?{towerTactics:state.towers.map(t=>({id:t.id,team:t.team,alive:t.alive,position:{...t.position},radius:t.radius,attackRange:t.attackRange,targetId:t.targetId,lane:t.lane})),
            creepTactics:state.creeps.map(c=>({id:c.id,team:c.team,alive:c.alive,position:{...c.position},radius:c.radius,lane:c.lane}))}:{}),
          coreTactics:state.cores.map(core=>({id:core.id,team:core.team,alive:core.alive,shielded:core.shielded,position:{...core.position},radius:core.radius,health:core.health})),
          creeps: state.creeps.length,
          towersAlive: state.towers.filter((tower) => tower.alive).length,
          camera:{...cameraRef.current},
          timeScale:timeScaleRef.current,
          cursor:mouseScreenRef.current?{...mouseScreenRef.current}:null,
          pointerLocked:pointerLockedRef.current,
          order:currentPlayer?{...currentPlayer.order,...(currentPlayer.order.destination?{destination:{...currentPlayer.order.destination}}:{})}:null,
          inspection:modalOpenRef.current?null:inspectTarget(state,mouseWorldRef.current,aimingRef.current,observedActionsRef.current,observedVisibility(canvasRef.current,cameraRef.current)),
          abilityAim:!modalOpenRef.current&&isAbilityAim(aimingRef.current)&&mouseWorldRef.current
            ?previewAbilityAtPoint(state,aimingRef.current,mouseWorldRef.current):null,
          attackAim:!modalOpenRef.current&&aimingRef.current==="attackMove"
            ?previewAttackAimAtPoint(state,mouseWorldRef.current):null,
          moveAim:!modalOpenRef.current&&aimingRef.current==="moveTarget"?previewMoveAim(state,mouseWorldRef.current):null,
          visuals:combatVisualsRef.current.map(v=>{const ray=settledTracerGeometry(v,state.time);return {kind:v.kind,from:{...v.from},to:{...v.to},start:v.start,duration:v.duration,settledHead:ray?.head??null,settledTail:ray?.tail??null};}),
          scoreboard:buildScoreboard(state),
          damagePopups:damagePopupsRef.current.map(p=>({targetId:p.targetId,position:{...p.position},direction:p.direction,amount:p.amount,label:damagePopupLabel(p),packets:p.packets,start:p.start,targetRadius:p.targetRadius,lane:p.lane})),
          player: currentPlayer
            ? {
                position: { ...currentPlayer.position },
                health: currentPlayer.health,
                mana: currentPlayer.mana,
                gold: currentPlayer.gold,
                level: currentPlayer.level,
                xp: currentPlayer.xp,
                xpToNext: currentPlayer.xpToNext,
                alive: currentPlayer.alive,
                statuses: currentPlayer.statuses.map(status=>({...status})),
                stats: {...currentPlayer.stats},
                inventory: [...currentPlayer.inventory],
              }
            : null,
        };
      },
      advanceSeconds: (seconds: number,includeEvents=false) => {
        const state = stateRef.current;
        if (!state || !Number.isFinite(seconds) || seconds <= 0) return;
        let remaining = Math.min(seconds, 1_800);
        while (remaining > 0 && state.status === "playing") {
          const slice = Math.min(1, remaining);
          stepGame(state, slice);
          remaining -= slice;
        }
        const events=drainEvents(state);
        pushEvents(events,state);
        combatVisualsRef.current=collectCombatVisuals(combatVisualsRef.current,events,state.time+state.accumulator);
        damagePopupsRef.current=collectDamagePopups(damagePopupsRef.current,events,state.time+state.accumulator,state.playerHeroId);
        setGameState(snapshotForUi(state));
        // Optional read-only observation of the exact already-drained native
        // events. Existing callers retain the original void return.
        if(includeEvents)return events;
      },
      setTimeScale: (scale: number) => {
        if (!TIME_SCALES.some(value=>value===scale)) return;
        timeScaleRef.current=scale;
        setTimeScale(scale);
      },
    };
    return () => {
      delete window.__TRILANE_TEST__;
    };
  }, [pushEvents]);

  useEffect(
    () => () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    },
    [],
  );

  const pointerPosition = (
    event: ReactMouseEvent<HTMLCanvasElement>,
  ): { screen: Vec2; world: Vec2 } | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const point = clampCursor({
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    },{width:rect.width,height:rect.height});
    return {
      screen: point,
      world: screenToWorld(point, cameraRef.current, {
        width: rect.width,
        height: rect.height,
      }),
    };
  };

  const handleBattleTouchDown=(event:ReactPointerEvent<HTMLCanvasElement>)=>{
    if(!event.isTrusted||event.pointerType!=="touch"||document.pointerLockElement||pointerLockPendingRef.current)return;
    if(!event.isPrimary){cancelBattleTouch();return;}
    if(battleTouchRef.current){cancelBattleTouch();return;}
    // A fresh touch, including an aimed command, may use the original
    // compatibility mouse path. A prior drag cannot replay into this one.
    suppressBattleTouchMouseRef.current=false;
    if(aimingRef.current||modalOpenRef.current||stateRef.current?.status!=="playing")return;
    const point={x:event.clientX,y:event.clientY};
    battleTouchRef.current={id:event.pointerId,start:point,last:point,dragging:false};
    event.currentTarget.setPointerCapture(event.pointerId);
    // Do not prevent the ordinary tap's native mouse/inspection feedback.
  };
  const handleBattleTouchMove=(event:ReactPointerEvent<HTMLCanvasElement>)=>{
    const touch=battleTouchRef.current;
    if(event.pointerType!=="touch"||!touch||event.pointerId!==touch.id)return;
    if(document.pointerLockElement||aimingRef.current||modalOpenRef.current||stateRef.current?.status!=="playing"){
      cancelBattleTouch();return;
    }
    const next={x:event.clientX,y:event.clientY};
    if(!touch.dragging&&Math.hypot(next.x-touch.start.x,next.y-touch.start.y)<6)return;
    if(!touch.dragging){
      touch.dragging=true;suppressBattleTouchMouseRef.current=true;
      keysRef.current.delete(" ");middleDragRef.current=null;minimapDragRef.current=false;
      if(minimapGestureRef.current)minimapGestureRef.current="cancelled";
      mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;pointerEdgeArmedRef.current=false;
      event.currentTarget.focus({preventScroll:true});
    }
    event.preventDefault();
    const dx=next.x-touch.last.x,dy=next.y-touch.last.y;touch.last=next;
    const rect=event.currentTarget.getBoundingClientRect();
    if(Number.isFinite(dx)&&Number.isFinite(dy)&&rect.width>0&&rect.height>0){
      cameraRef.current=clampCamera({x:cameraRef.current.x-dx,y:cameraRef.current.y-dy},{width:rect.width,height:rect.height});
    }
  };
  const finishBattleTouch=(event:ReactPointerEvent<HTMLCanvasElement>,commit:boolean)=>{
    const touch=battleTouchRef.current;
    if(event.pointerType!=="touch"||!touch||event.pointerId!==touch.id)return;
    if(!commit||touch.dragging){event.preventDefault();cancelBattleTouch();return;}
    battleTouchRef.current=null;
    if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);
  };

  const handleCanvasMouseDown = (
    event: ReactMouseEvent<HTMLCanvasElement>,
  ) => {
    if(suppressBattleTouchMouseRef.current&&isTouchGeneratedMouse(event.nativeEvent)){event.preventDefault();return;}
    const state = stateRef.current;
    const position = pointerPosition(event);
    if (!state || !position || modalOpenRef.current) return;
    canvasRef.current?.focus({preventScroll:true});
    if (event.button === 2) {
      event.preventDefault();
      if (aimingRef.current) {
        aimingRef.current=null;
        setAiming(null);
        return;
      }
      const target = pickEnemy(state, position.world, 32);
      if (target) {
        perform(issueAttack(state, target.id));
      } else {
        perform(issueMove(state, position.world));
      }
      return;
    }
    if (event.button !== 0 || !aimingRef.current) return;

    const slot = aimingRef.current;
    if(slot==="moveTarget"){
      if(perform(issueMove(state,position.world),"强制移动：地面目的地")){
        aimingRef.current=null;setAiming(null);
      }
      return;
    }
    if(slot==="attackMove"){
      const target=pickEnemy(state,position.world,32);
      const result=target?issueAttack(state,target.id):issueAttackMove(state,position.world);
      if(perform(result,result.ok?(target?"已锁定攻击目标":"攻击移动：沿途交战"):undefined)){
        aimingRef.current=null;setAiming(null);
      }
      return;
    }
    const currentPlayer = getPlayer(state);
    if (!currentPlayer) return;
    const ability = HERO_CLASSES[currentPlayer.heroClass].abilities[slot];
    const target=abilityPointerTarget(state,slot,position.world);
    if(target===undefined){
      notify("请点击一个敌方单位");
      return;
    }
    const result=castAbility(state,slot,target);
    if (perform(result, result.ok ? `施放 ${ability.name}` : undefined)) {
      setAiming(null);
    }
  };

  const minimapDestination = (event:Pick<ReactMouseEvent<HTMLCanvasElement>,"clientX"|"clientY">,insideOnly=false):Vec2|null => {
    const rect=minimapRef.current?.getBoundingClientRect();
    if(!rect||rect.width<=0||rect.height<=0)return null;
    const point={x:event.clientX-rect.left,y:event.clientY-rect.top};
    if(insideOnly&&(point.x<0||point.y<0||point.x>rect.width||point.y>rect.height))return null;
    return minimapToWorld(point,{width:rect.width,height:rect.height});
  };

  // A real touch uses absolute coordinates, independent of mouse lock's
  // relative virtual cursor. Prevent the browser from treating a held map
  // gesture as a scroll/pinch, and never let its compatibility click replay
  // a camera or hero command after the native pointer release.

  const handleMinimapTouchDown=(event:ReactPointerEvent<HTMLCanvasElement>)=>{
    if(event.pointerType!=="touch"||document.pointerLockElement)return;
    event.preventDefault();
    if(modalOpenRef.current||stateRef.current?.status!=="playing")return;
    if(!event.isPrimary||minimapTouchPointerRef.current!==null){
      if(minimapTouchPointerRef.current!==null){minimapDragRef.current=false;minimapGestureRef.current="cancelled";}
      return;
    }
    const destination=minimapDestination(event,true);if(!destination)return;
    cancelBattleTouch();middleDragRef.current=null;
    minimapTouchPointerRef.current=event.pointerId;
    event.currentTarget.setPointerCapture(event.pointerId);
    // Do not let the previous physical cursor create an unrelated edge pan.
    mouseScreenRef.current=null;mouseWorldRef.current=null;mouseInsideRef.current=false;pointerEdgeArmedRef.current=false;
    canvasRef.current?.focus({preventScroll:true});
    const gesture=aimingRef.current==="attackMove"?"attackMove":aimingRef.current==="moveTarget"?"moveTarget":"camera";
    minimapGestureRef.current=gesture;minimapDragRef.current=gesture==="camera";
    if(gesture==="camera"){keysRef.current.delete(" ");cameraRef.current=destination;}
  };

  const handleMinimapTouchMove=(event:ReactPointerEvent<HTMLCanvasElement>)=>{
    if(event.pointerType!=="touch"||minimapTouchPointerRef.current!==event.pointerId)return;
    event.preventDefault();
    if(minimapGestureRef.current!=="camera"||!minimapDragRef.current||modalOpenRef.current||stateRef.current?.status!=="playing")return;
    const destination=minimapDestination(event,true);
    if(destination){keysRef.current.delete(" ");cameraRef.current=destination;}
  };

  const finishMinimapTouch=(event:ReactPointerEvent<HTMLCanvasElement>,commit:boolean)=>{
    if(event.pointerType!=="touch"||minimapTouchPointerRef.current!==event.pointerId)return;
    event.preventDefault();
    const gesture=minimapGestureRef.current;
    minimapTouchPointerRef.current=null;minimapDragRef.current=false;minimapGestureRef.current=null;
    if(event.currentTarget.hasPointerCapture(event.pointerId))event.currentTarget.releasePointerCapture(event.pointerId);
    const state=stateRef.current;
    if(!commit||modalOpenRef.current||state?.status!=="playing"||gesture!==aimingRef.current)return;
    const destination=minimapDestination(event,true);if(!destination)return;
    if(gesture==="moveTarget"||gesture==="attackMove"){
      const result=gesture==="moveTarget"?issueMove(state,destination):issueAttackMove(state,destination);
      if(perform(result,gesture==="moveTarget"?"强制移动：小地图目的地":"攻击移动：小地图目的地")){
        aimingRef.current=null;setAiming(null);
      }
      canvasRef.current?.focus({preventScroll:true});
    }
  };

  const handleMinimapMouseDown = (event: ReactMouseEvent<HTMLCanvasElement>) => {
    if(isTouchGeneratedMouse(event.nativeEvent)){event.preventDefault();return;}
    if(event.button!==0&&event.button!==2)return;
    event.preventDefault();
    if(modalOpenRef.current||stateRef.current?.status!=="playing")return;
    canvasRef.current?.focus({preventScroll:true});
    if(event.button===0){
      minimapGestureRef.current=aimingRef.current==="attackMove"?"attackMove":aimingRef.current==="moveTarget"?"moveTarget":"camera";
      if(minimapGestureRef.current==="camera"){
        const destination=minimapDestination(event);
        if(destination){
          minimapDragRef.current=true;
          keysRef.current.delete(" ");
          cameraRef.current=destination;
        }
      }else minimapDragRef.current=false;
      return;
    }
    minimapDragRef.current=false;
    // Same cancellation semantics as battlefield right-click. Cancelling aim
    // must not silently replace the hero's existing order or move the camera.
    if(aimingRef.current){
      aimingRef.current=null;setAiming(null);
      return;
    }
    const state=stateRef.current,destination=minimapDestination(event);
    if(state&&destination)perform(issueMove(state,destination),"移动：小地图目的地");
  };

  const handleMinimapClick = (event: ReactMouseEvent<HTMLCanvasElement>) => {
    if(isTouchGeneratedMouse(event.nativeEvent)){event.preventDefault();return;}
    if(event.button!==0||modalOpenRef.current)return;
    const gesture=minimapGestureRef.current;
    minimapGestureRef.current=null;minimapDragRef.current=false;
    if(gesture==="camera"||gesture==="cancelled"||(gesture==="attackMove"&&aimingRef.current!=="attackMove")||
      (gesture==="moveTarget"&&aimingRef.current!=="moveTarget"))return;
    const destination=minimapDestination(event);
    if(!destination)return;
    if(aimingRef.current==="moveTarget"&&stateRef.current){
      if(perform(issueMove(stateRef.current,destination),"强制移动：小地图目的地")){
        aimingRef.current=null;setAiming(null);
      }
      canvasRef.current?.focus({preventScroll:true});
      return;
    }
    if(aimingRef.current==="attackMove"&&stateRef.current){
      if(perform(issueAttackMove(stateRef.current,destination),"攻击移动：小地图目的地")){
        aimingRef.current=null;setAiming(null);
      }
      canvasRef.current?.focus({preventScroll:true});
      return;
    }
    // A deliberate minimap camera jump overrides a held Space gesture.
    keysRef.current.delete(" ");
    cameraRef.current=destination;
  };

  const score = useMemo(() => {
    const state = gameState;
    if (!state) return { verdant: 0, ember: 0 };
    return {
      verdant: state.heroes
        .filter((hero) => hero.team === "verdant")
        .reduce((sum, hero) => sum + hero.kills, 0),
      ember: state.heroes
        .filter((hero) => hero.team === "ember")
        .reduce((sum, hero) => sum + hero.kills, 0),
    };
  }, [gameState]);

  if (screen === "menu") {
    return (
      <main ref={shellRef} className="game-shell menu-shell" data-testid="main-menu">
        <div className="launch-screen">
          <section className="launch-copy" aria-labelledby="game-title">
            <div className="brand-mark" aria-hidden="true">
              A
            </div>
            <p className="eyebrow">Single-player three-lane battle</p>
            <h1 id="game-title">
              远古守卫
              <span>三线战场</span>
            </h1>
            <p className="launch-lead">
              一场完整的本地 5v5 单机对战。你将与四名友军 AI
              并肩，面对五名敌军 AI，沿三路推进、购买装备、摧毁防御塔并攻破核心。
            </p>
            <div className="feature-row" aria-label="游戏特性">
              <span className="feature-chip">1 真人 + 9 AI</span>
              <span className="feature-chip">三路 · 12 座塔</span>
              <span className="feature-chip">30Hz 确定性模拟</span>
              <span className="feature-chip">无需联网</span>
            </div>
          </section>

          <section className="selection-panel" aria-labelledby="hero-heading">
            <div className="selection-heading">
              <div>
                <p className="eyebrow">Choose your hero</p>
                <h2 id="hero-heading">选择本局英雄</h2>
              </div>
              <p>其余九席由 AI 接管</p>
            </div>
            <div className="hero-grid">
              {HERO_OPTIONS.map((option) => {
                const selected = selectedClass === option.id;
                return (
                  <button
                    type="button"
                    key={option.id}
                    data-testid={`hero-${option.id}`}
                    className={`hero-card${selected ? " selected" : ""}`}
                    aria-pressed={selected}
                    onClick={() => setSelectedClass(option.id)}
                    style={
                      {
                        "--hero-color": option.color,
                        "--hero-glow": option.glow,
                      } as CSSProperties
                    }
                  >
                    <span className="hero-sigil" aria-hidden="true">
                      {option.glyph}
                    </span>
                    <span className="hero-role">{option.role}</span>
                    <h3>{option.title}</h3>
                    <p>{option.summary}</p>
                    <span className="skill-pips" aria-label="四个英雄技能">
                      {(["Q", "W", "E", "R"] as const).map((slot) => (
                        <span key={slot}>{slot}</span>
                      ))}
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="start-row">
              <button
                type="button"
                className="primary-button"
                data-testid="start-game"
                disabled={invalidSeed}
                onClick={(event) => {if(!invalidSeed)startMatch(selectedClass, !(event.nativeEvent instanceof PointerEvent && event.nativeEvent.pointerType === "touch"),validSeed??undefined);}}
              >
                以{HERO_CLASSES[selectedClass].name}进入战场
              </button>
              <button type="button" className="secondary-button match-seed-toggle" data-testid="match-seed-toggle"
                aria-expanded={seedPanelOpen} aria-controls={seedPanelOpen?"match-seed-panel":undefined}
                onClick={()=>setSeedPanelOpen(open=>!open)}>
                {invalidSeed?"种子无效":validSeed!==null?"已选种子":"本局种子"}
              </button>
            </div>
            {seedPanelOpen&&<div className="match-seed-panel" id="match-seed-panel">
              <label htmlFor="match-seed-input">本局种子（可选）</label>
              <div className="match-seed-controls">
                <input id="match-seed-input" data-testid="match-seed-input" type="text" inputMode="numeric"
                  autoComplete="off" spellCheck={false} placeholder="留空：默认顺序" value={seedDraft}
                  aria-invalid={invalidSeed} aria-describedby={invalidSeed?"match-seed-error":"match-seed-note"}
                  onChange={event=>setSeedDraft(event.target.value)}/>
                <button type="button" className="secondary-button" data-testid="match-seed-random" onClick={randomizeSeed}>随机</button>
                <button type="button" className="secondary-button" data-testid="match-seed-default" onClick={()=>setSeedDraft("")}>默认</button>
              </div>
              {invalidSeed&&<p id="match-seed-error" data-testid="match-seed-error" className="match-seed-error">请输入 1–4294967295 的整数，或清空使用默认顺序。</p>}
              <p id="match-seed-note">随机或输入种子只影响下一局；相同英雄、种子和操作可复现。开始后自动恢复默认顺序。</p>
            </div>}
            <HeroAbilityGuide heroClass={selectedClass} location="menu"/>
            <DisplayQualityControl quality={displayQuality} onToggle={toggleDisplayQuality} location="menu"/>
            <p className="start-note">
              纯客户端运行 · 不使用原作模型、贴图、音乐或其他受保护素材
            </p>
          </section>
        </div>
      </main>
    );
  }

  const state = gameState;
  if (!state || !player || !heroDefinition) {
    return null;
  }

  const experience = playerExperienceReadout(player);
  // This is the live native ordinary attack timer, not the interval
  // used to set a new timer and never a prediction of a legal target.
  const ordinaryAttackCooldown=Math.max(0,player.attackCooldown);
  const ordinaryAttackStatus=state.status!=="playing"?"ended":!player.alive?"dead":
    heroStunRemaining(player)>0?"stunned":ordinaryAttackCooldown>0?"cooldown":"ready";
  const ordinaryAttackLabel=ordinaryAttackStatus==="ended"?"已结束":ordinaryAttackStatus==="dead"?"复活中":
    ordinaryAttackStatus==="stunned"?"眩晕":ordinaryAttackStatus==="ready"?"就绪":
    (Math.max(1,Math.ceil(ordinaryAttackCooldown*10-1e-8))/10).toFixed(1)+"s";
  const verdantCore = state.cores.find((core) => core.team === "verdant");
  const emberCore = state.cores.find((core) => core.team === "ember");
  const abilitySlots = ["Q", "W", "E", "R"] as const;
  const playerTeamWon = state.status === "victory";
  const towerThreat=playerTowerThreat(state);
  const lastHit=recentPlayerHit(state);
  const lastHeal=recentPlayerHeal(healReceipt,state.time,player.alive,state.status==="playing");
  const playerEffects=playerEffectSummaries(state);
  const meteorThreats=playerMeteorThreats(state),meteorThreat=meteorThreats[0];
  const unitAimActive=isAbilityAim(aiming)&&HERO_CLASSES[player.heroClass].abilities[aiming].targetMode==="unit";
  // Resolve from the current UI snapshot, not a cached hover observation:
  // stop, retarget, death or an invalidated target immediately retires it.
  // Without a hover the existing inspection already names the order target.
  const lockedAttack=aiming===null&&inspection?.source==="hover"?currentLockedAttack(state):null;
  const attackFocus=playerAttackFocus(state);
  const commandReadout=playerCommandReadout(state,attackFocus);
  const focusAutomatic=attackFocus!==null&&attackFocus.mode!=="attack";
  const shopStatus=shopOpen?previewPlayerShop(state):null;
  const upcomingWave=nextWavePreview(state);

  return (
    <main
      ref={shellRef}
      className={`game-shell battle-shell${pointerLocked?" cursor-locked":""}`}
      data-testid="game-ready"
      data-game-status={state.status}
    >
      <section className="game-stage" aria-label="三线战场">
        <canvas
          ref={canvasRef}
          className={`battle-canvas${aiming ? " targeting" : ""}`}
          data-testid="battle-canvas"
          aria-label="游戏战场；右键地面移动，右键敌人攻击；未瞄准时单指拖动镜头"
          onContextMenu={(event) => event.preventDefault()}
          onMouseDown={handleCanvasMouseDown}
          onPointerDown={handleBattleTouchDown}
          onPointerMove={handleBattleTouchMove}
          onPointerUp={event=>finishBattleTouch(event,true)}
          onPointerCancel={event=>finishBattleTouch(event,false)}
          onLostPointerCapture={event=>finishBattleTouch(event,false)}
          tabIndex={0}
        />

        <div className="topbar" aria-label="比赛比分">
          <div className="team-score verdant">
            <span className="score-dot" />
            <strong>苍翠 {score.verdant}</strong>
            <CoreObjectiveMeter team="verdant" info={coreObjective(state,"verdant")}
              health={verdantCore?.health??0} maxHealth={verdantCore?.maxHealth??1} />
          </div>
          <button type="button" className="match-clock scoreboard-toggle" data-testid="scoreboard-toggle"
            aria-label="查看双方战绩 T" aria-describedby={upcomingWave?"next-wave-countdown":undefined} title="查看双方战绩 T" onClick={openScoreboard}>
            {formatTime(state.time)}
            <small>第 {state.waveNumber} 波 · 战绩 T</small>
            {upcomingWave&&<small className={`wave-countdown${upcomingWave.siege?" siege":""}`} id="next-wave-countdown" data-testid="next-wave-countdown"
              data-next-wave={upcomingWave.number} data-seconds={upcomingWave.seconds} data-siege={upcomingWave.siege}
              title={`第${upcomingWave.number}波士兵 · ${upcomingWave.seconds}游戏秒后出生${upcomingWave.siege?"（含攻城兵）":""}`}>
              下一波 {upcomingWave.seconds}游戏秒{upcomingWave.siege?" · 攻城":""}
            </small>}
          </button>
          <div className="team-score ember">
            <CoreObjectiveMeter team="ember" info={coreObjective(state,"ember")}
              health={emberCore?.health??0} maxHealth={emberCore?.maxHealth??1} />
            <strong>{score.ember} 烬火</strong>
            <span className="score-dot" />
          </div>
        </div>

        <div className="quick-controls">
          <button
            type="button"
            className={`icon-button${paused ? " active" : ""}`}
            data-testid="pause-toggle"
            aria-label={paused ? "继续游戏" : "暂停游戏"}
            onClick={(event) => {
              setPaused((value) => !value);
              restoreFocusAfterPointerControl(event);
            }}
          >
            {paused ? "继续 P" : "暂停 P"}
          </button>
          <button
            type="button"
            className="icon-button"
            data-testid="speed-toggle"
            aria-label={`当前游戏速度 ${timeScale} 倍`}
            onClick={(event) => {
              setTimeScale(nextTimeScale);
              restoreFocusAfterPointerControl(event);
            }}
          >
            ×{timeScale}
          </button>
          <button
            type="button"
            className={`icon-button${pointerLocked?" active":""}`}
            data-testid="pointer-lock-toggle"
            aria-pressed={pointerLocked}
            title="锁定鼠标；Esc 或此按钮释放"
            onClick={(event)=>{
              if(pointerLockedRef.current){
                document.exitPointerLock();
                restoreFocusAfterPointerControl(event);
              }else requestMouseLock();
            }}
          >{pointerLocked?"释放鼠标":"锁鼠标"}</button>
          <button
            type="button"
            className="icon-button"
            data-testid="recenter-hero"
            aria-label="镜头回到英雄"
            title="回到英雄；触摸按住跟随，松手恢复自由镜头；键盘 Space 回中/按住跟随"
            disabled={state.status!=="playing"}
            onPointerDown={beginTouchRecenter}
            onPointerUp={event=>finishTouchRecenter(event,true)}
            onPointerCancel={event=>finishTouchRecenter(event,false)}
            onLostPointerCapture={event=>finishTouchRecenter(event,false)}
            onContextMenu={event=>event.preventDefault()}
            onClick={(event)=>{
              // The native touch path has already completed or cancelled.
              // Its compatibility click must not revive a cancelled hold.
              if(isTouchGeneratedMouse(event.nativeEvent))return;
              recenterPlayer();restoreFocusAfterPointerControl(event);
            }}
          >回中</button>
          <button
            type="button"
            className="icon-button"
            data-testid="focus-attack-target"
            aria-label={focusAutomatic?"镜头定位当前自动攻击目标":"镜头定位当前直接攻击目标"}
            title={focusAutomatic?"定位自己当前实际交战的自动攻击目标；键盘 F，不改变指令":"定位当前直接攻击目标；键盘 F，不改变指令"}
            disabled={!attackFocus}
            onClick={(event)=>{focusAttackTarget();restoreFocusAfterPointerControl(event);}}
          >目标</button>
          <button
            type="button"
            className="icon-button"
            aria-label="打开操作说明"
            onClick={() => {
              setShopOpen(false);
              setExitConfirm(false);
              setHelpOpen(true);
            }}
            onKeyDown={(event) => {
              if (event.key !== " ") return;
              event.preventDefault();
              setShopOpen(false);
              setExitConfirm(false);
              setHelpOpen(true);
            }}
          >
            帮助
          </button>
        </div>

        {inspection&&aiming!=="moveTarget"&&(unitAimActive===(inspection.source==="ability"))&&!shopOpen&&!helpOpen&&!scoreboardOpen&&state.status==="playing"&&player.alive&&<TargetInspectionPanel info={inspection} paused={paused} lockedAttack={lockedAttack} showAutomatic={aiming===null}/>}
        {friendlyTowerInspection&&!inspection&&aiming===null&&!shopOpen&&!helpOpen&&!scoreboardOpen&&state.status==="playing"&&player.alive&&<FriendlyTowerInspectionPanel info={friendlyTowerInspection}/>}
        {friendlyHeroInspection&&!inspection&&!friendlyTowerInspection&&aiming===null&&!shopOpen&&!helpOpen&&!scoreboardOpen&&state.status==="playing"&&player.alive&&<FriendlyHeroInspectionPanel info={friendlyHeroInspection}/>}
        {towerThreat&&!shopOpen&&!helpOpen&&!scoreboardOpen&&<div className={"tower-threat-alert"+(towerThreat.playerLocked?" locked":"")} data-testid="tower-threat-alert" role="status">
          {towerThreatText(towerThreat)}{towerThreat.playerLocked?" · 注意撤退":""}
        </div>}

        <div className="event-feed" aria-live="polite">
          {feed.map((entry) => (
            <div className="event-message" key={entry.id}>
              {entry.text}
            </div>
          ))}
        </div>

        {paused && <div className="pause-banner">游戏暂停</div>}
        {!player.alive && (
          <div className="targeting-banner" data-testid="respawn-status">
            阵亡 · {player.respawnRemaining.toFixed(1)} 秒后复活 · 最后一击：{state.playerDeathSource ?? "来源不明"}
          </div>
        )}
        {player.alive && aiming && (
          <div className="targeting-banner" data-testid="targeting-status">
            {aiming==="moveTarget"?"强制移动 M：左键地面/小地图":aiming==="attackMove"?"攻击移动 A：左键地面/小地图，或选择敌人":`${heroDefinition.abilities[aiming].name}：左键选择目标`} ·
            右键/Esc 或再点 {aiming==="moveTarget"?"M":aiming==="attackMove"?"A":aiming} 按钮取消
            {aiming==="attackMove"&&attackAim&&(
              <span data-testid="attack-aim-readiness" data-status={attackAim.status}
                className={attackAim.status==="ready"?"aim-valid":attackAim.status==="blocked"?"aim-invalid":undefined}>
                {" · "}{attackAimText(attackAim)}
              </span>
            )}
            {isAbilityAim(aiming)&&abilityAim&&(
              <span data-testid="ability-aim-validity" className={abilityAim.valid?"aim-valid":"aim-invalid"}>
                {abilityAim.valid?" · ✓ 可施放":` · × ${abilityAim.reason}`}
              </span>
            )}
            {isAbilityAim(aiming)&&abilityAim?.valid&&abilityAim.visibleCoverage&&(
              <span className="instant-ability-coverage" data-testid="instant-ability-coverage"
                data-hero-count={abilityAim.visibleCoverage.heroes} data-creep-count={abilityAim.visibleCoverage.creeps}>
                当前画面覆盖：{abilityAim.visibleCoverage.heroes}英雄 / {abilityAim.visibleCoverage.creeps}小兵
              </span>
            )}
          </div>
        )}

        <div className="minimap-wrap">
          <canvas
            ref={minimapRef}
            className="minimap"
            data-testid="minimap"
            aria-label="小地图；触摸或左键点击、拖拽移动镜头，右键移动英雄，A/M 后点击移动英雄"
            title="左键点击或拖拽移动镜头 · 右键移动英雄（青色圆圈） · A 后左键攻击移动（橙色菱形） · 红色方框为当前直接攻击目标，F 定位 · 粉红虚线圈为当前威胁你的敌方星陨"
            onPointerDown={handleMinimapTouchDown}
            onPointerMove={handleMinimapTouchMove}
            onPointerUp={event=>finishMinimapTouch(event,true)}
            onPointerCancel={event=>finishMinimapTouch(event,false)}
            onLostPointerCapture={event=>finishMinimapTouch(event,false)}
            onMouseDown={handleMinimapMouseDown}
            onContextMenu={(event) => event.preventDefault()}
            onClick={handleMinimapClick}
          />
        </div>

        <div className="hud-bottom">
          <section className="hud-panel hero-status" aria-label="英雄状态">
            <div className="portrait" aria-hidden="true">
              {HERO_OPTIONS.find((option) => option.id === player.heroClass)
                ?.glyph ?? "英"}
              <span className="level-badge">{player.level}</span>
            </div>
            {lastHit&&<div className="player-hit-readout" data-testid="player-last-hit"
              aria-label={`最近受击 −${playerHitLossLabel(lastHit)}，来源 ${lastHit.source}`}>
              <strong>受击 −{playerHitLossLabel(lastHit)}</strong>
              <span>{lastHit.source}</span>
            </div>}
            <div>
              <div className="hero-name">
                <span className="hero-name-text">{player.name} · {heroDefinition.name}</span>
                <span className="hero-attack-cycle" data-testid="player-attack-cycle" data-status={ordinaryAttackStatus}
                  data-cooldown={ordinaryAttackCooldown}
                  title="当前普通攻击剩余冷却（游戏秒）；就绪仍须合法目标且在射程内"
                  aria-label={`普攻 ${ordinaryAttackLabel}；当前剩余冷却 ${ordinaryAttackCooldown.toFixed(2)} 游戏秒，就绪仍须目标合法且在射程内`}>
                  普攻 {ordinaryAttackLabel}
                </span>
              </div>
              <div className={`status-bar${lastHeal?" has-heal-receipt":""}`}>
                <span
                  style={{
                    width: `${percent(player.health, player.stats.maxHealth)}%`,
                  }}
                />
                <b>
                  {Math.ceil(player.health)} / {Math.round(player.stats.maxHealth)}
                </b>
                {lastHeal&&<small className="player-heal-receipt" data-testid="player-last-heal"
                  data-amount={lastHeal.amount} aria-label={`最近实际回复 ${shopNumber(lastHeal.amount)} 生命`}
                  title={`最近实际回复 ${shopNumber(lastHeal.amount)} 生命`}>{playerHealLabel(lastHeal.amount)}</small>}
              </div>
              <div className="status-bar mana">
                <span
                  style={{
                    width: `${percent(player.mana, player.stats.maxMana)}%`,
                  }}
                />
                <b>
                  {Math.floor(player.mana)} / {Math.round(player.stats.maxMana)}
                </b>
              </div>
              <div className="stat-line">
                <span>
                  攻击 <b>{Math.round(player.stats.attackDamage)}</b>
                </span>
                <span>
                  护甲 <b>{player.stats.armor.toFixed(1)}</b>
                </span>
                <span>
                  K/D/A{" "}
                  <b>
                    {player.kills}/{player.deaths}/{player.assists}
                  </b>
                </span>
              </div>
              <div className="gold-line">
                <span aria-hidden="true">◆</span>
                {Math.floor(player.gold)} 金币 · 补刀 {player.lastHitCount}
              </div>
              <div className="player-command-status" data-testid="player-command-status"
                data-order={commandReadout.order} data-phase={commandReadout.phase}
                aria-label={`当前实际指令：${commandReadout.label}`}
                title="当前实际指令；不随待确认瞄准变化"
                onPointerDown={event=>{if(event.pointerType==="touch")event.preventDefault();}}
                onClick={event=>event.stopPropagation()}>
                <span aria-hidden="true">指令</span><strong>{commandReadout.label}</strong>
              </div>
            </div>
          </section>

          <section className="hud-panel action-panel" aria-label="技能栏">
            {(playerEffects.length>0||meteorThreat)&&<div className="player-effects" data-testid="player-effects" role="group" aria-label="英雄当前状态">
              {meteorThreat&&<span className="player-effect harmful meteor-warning" data-testid="player-meteor-warning"
                data-effect-id={meteorThreat.id}
                aria-label={`敌方${meteorThreat.sourceName}的星陨危险，${effectSeconds(meteorThreat.remaining)}游戏秒后落地，当前距此落点安全边界至少${meteorExitLabel(meteorThreat.exitDistance)}，共${meteorThreats.length}个危险落点`}>
                敌星陨{meteorThreats.length>1?`×${meteorThreats.length}`:""} · {effectSeconds(meteorThreat.remaining)}s · 出圈≥{meteorExitLabel(meteorThreat.exitDistance)}
              </span>}
              {playerEffects.map(effect=>{
                // Rates use the same native formulas as movement and setting
                // a new ordinary attack cooldown. A stun still blocks both.
                const move=effect.type==="slow"||effect.type==="move-speed"?effectiveMoveSpeed(player.stats.moveSpeed,player.statuses):null;
                const attack=effect.type==="attack-speed"?effectiveAttackInterval(player.stats.attackInterval,player.statuses):null;
                const rate=move!==null?`移速 ${move.toFixed(1)}/s`:attack!==null?`普攻间隔 ${attack.toFixed(2)}s`:null;
                const rateDescription=move!==null?`，叠加后的有效移速 ${move.toFixed(1)} 每游戏秒，受眩晕时不可移动`:
                  attack!==null?`，新一次普攻间隔 ${attack.toFixed(2)} 游戏秒，不是当前剩余冷却，受眩晕或目标不合法时不可攻击`:"";
                return <span key={effect.type} className={`player-effect${effect.harmful?" harmful":""}`} data-testid={`player-effect-${effect.type}`}
                  data-effective-move-speed={move??undefined} data-effective-attack-interval={attack??undefined}
                  aria-label={`${effect.label}${effect.shield!==null?`剩余 ${effectShield(effect.shield)}`:""}，${effect.count>1?`${effect.count} 个效果，最长剩余`:"剩余"} ${effectSeconds(effect.remaining)} 游戏秒${rateDescription}`}>
                  {effect.label}{effect.shield!==null?` ${effectShield(effect.shield)}`:""}{effect.count>1?` ×${effect.count}`:""} · {effectSeconds(effect.remaining)}s{rate?` · ${rate}`:""}
                </span>;
              })}
            </div>}
            <div className="ability-row">
              {abilitySlots.map((slot) => {
                const ability = heroDefinition.abilities[slot];
                const readiness=previewPlayerAbilityReadiness(state,slot);
                if(!readiness)return null;
                const unavailable=!readiness.ready;
                const activeTargetAim=player.alive&&state.status==="playing"&&ability.targetMode!=="self"&&aiming===slot;
                // A native resource/stun block cannot prevent retracting an
                // already pending selection. Only that active button remains
                // operable; it cannot cast while the native rule rejects it.
                const disabled=unavailable&&!activeTargetAim;
                const detail=readiness.status==="mana"?`法力不足 · 缺 ${readiness.manaShortage.toFixed(2)} 法力`:
                  readiness.status==="cooldown"?`技能尚未冷却 · ${readiness.cooldown.toFixed(1)} 秒`:
                  readiness.reason??"资源与冷却就绪（目标仍需合法）";
                return (
                  <button
                    type="button"
                    key={slot}
                    data-testid={`ability-${slot}`}
                    className={`ability-button${aiming === slot ? " aiming" : ""}${
                      unavailable ? " disabled" : ""
                    }`}
                    disabled={disabled}
                    aria-pressed={ability.targetMode!=="self"?activeTargetAim:undefined}
                    data-readiness={readiness.status}
                    data-mana-shortage={readiness.manaShortage}
                    aria-label={`${slot} ${ability.name}；${ability.description}；消耗 ${readiness.manaCost} 法力；${detail}${activeTargetAim?"；再次点击取消瞄准":""}`}
                    title={`${ability.description}\n法力 ${readiness.manaCost} · 冷却 ${ability.cooldown}s · ${detail}${activeTargetAim?" · 再次点击取消瞄准":""}`}
                    onClick={(event) => {
                      if(ability.targetMode!=="self"&&aimingRef.current===slot)cancelPendingAim();
                      else beginAbility(slot);
                      restoreFocusAfterPointerControl(event);
                    }}
                  >
                    <span className="ability-key">{slot}</span>
                    <span className="ability-mana-cost" data-testid={`ability-mana-cost-${slot}`} aria-hidden="true">{readiness.manaCost}</span>
                    <span className="ability-glyph" aria-hidden="true">
                      {ABILITY_GLYPHS[slot]}
                    </span>
                    <span className="ability-name">{ability.name}</span>
                    {readiness.status==="cooldown"&&<span className="cooldown-cover">{readinessLabel(readiness)}</span>}
                    {unavailable&&readiness.status!=="cooldown"&&<span className="ability-blocked-cover" data-testid={`ability-readiness-${slot}`}>
                      {readinessLabel(readiness)}
                    </span>}
                  </button>
                );
              })}
            </div>
            <div>
              {/* Chromium may retarget a touch on a tiny passive strip to
                  a nearby real command button. Keep this strip its own
                  harmless touch/click target, without issuing a game order. */}
              <div className="experience-progress" data-testid="player-experience"
                onPointerDown={event=>{if(event.pointerType==="touch")event.preventDefault();}}
                onClick={event=>event.stopPropagation()}>
                <b data-testid="player-experience-label">{experience.label}</b>
                <div className="experience-track" role="progressbar" aria-label={experience.label}
                  aria-valuemin={0} aria-valuenow={experience.value} aria-valuemax={experience.maximum}
                  aria-valuetext={experience.maxed?"满级":experience.label} title={experience.label}>
                  <span style={{width:`${experience.percent}%`}} />
                </div>
              </div>
              <div className="command-hint">
                <span>
                  <kbd>右键</kbd> 移动/攻击
                </span>
                <button type="button" className={`command-attack-move${aiming==="attackMove"?" active":""}`}
                  data-testid="attack-move-toggle" aria-pressed={aiming==="attackMove"}
                  title="A 后左键地面：沿途攻击；点击敌人：锁定攻击；再点 A 按钮取消瞄准；圆线显示当前普攻射程"
                  onClick={toggleAttackMove} disabled={!player.alive||state.status!=="playing"}>
                  <kbd>A</kbd> 攻击移动
                </button>
                <button type="button" className={`command-attack-move command-move-target${aiming==="moveTarget"?" active":""}`}
                  data-testid="move-target-toggle" aria-pressed={aiming==="moveTarget"}
                  title="M 强制移动：点击地面/小地图，只移动；再点 M 按钮取消"
                  onClick={toggleMoveTarget} disabled={!player.alive||state.status!=="playing"}>
                  <kbd>M</kbd> 强制移动
                </button>
                <button type="button" className={`command-attack-move${player.order.type==="hold"?" active":""}`}
                  data-testid="hold-position" aria-pressed={player.order.type==="hold"}
                  title="H 原地防守：自动攻击射程内敌人，不移动或追击"
                  onClick={beginHold} disabled={!player.alive||state.status!=="playing"}>
                  <kbd>H</kbd> 原地防守
                </button>
                <button type="button" className="command-attack-move command-stop"
                  data-testid="stop-command" title="S 停止当前攻击/移动及瞄准，不自动攻击（与H原地防守不同）"
                  onClick={beginStop} disabled={!player.alive||state.status!=="playing"}>
                  <kbd>S</kbd> 停止
                </button>
                <span>
                  <kbd>Space</kbd> 回中/按住跟随
                </span>
                <span>
                  <kbd>触边/方向键</kbd> 镜头
                </span>
              </div>
            </div>
          </section>

          <section className="hud-panel inventory-panel" aria-label="物品栏">
            <div className="inventory-grid">
              {Array.from({ length: 6 }, (_, index) => {
                const itemId = player.inventory[index];
                return (
                  <div
                    className={`item-slot${itemId ? " filled" : ""}`}
                    key={index}
                    title={itemId ? SHOP_ITEMS[itemId].description : "空物品栏"}
                  >
                    {itemId ? SHOP_ITEMS[itemId].name : "空"}
                  </div>
                );
              })}
            </div>
            <button
              type="button"
              className="shop-button"
              data-testid="shop-toggle"
              onClick={() => {
                setHelpOpen(false);
                setShopOpen(true);
                setAiming(null);
              }}
            >
              <span aria-hidden="true">◆</span>
              商店 B
            </button>
          </section>
        </div>

        <output
          className="debug-readout"
          data-testid="debug-summary"
          aria-label="游戏运行状态"
        >
          heroes={state.heroes.length} ai=
          {state.heroes.filter((hero) => !hero.isPlayer).length} creeps=
          {state.creeps.length} towers=
          {state.towers.filter((tower) => tower.alive).length} tick={state.tick}{" "}
          status={state.status} player=({Math.round(player.position.x)},
          {Math.round(player.position.y)}) order={player.order.type} mana=
          {Math.round(player.mana)} gold={Math.floor(player.gold)} paused=
          {paused ? "yes" : "no"}
        </output>

        {toast && <div className="toast">{toast}</div>}
        {pointerLocked&&<span ref={virtualCursorRef} aria-hidden="true" className={`virtual-cursor${aiming?" targeting":""}${aiming==="moveTarget"?" move-targeting":""}`} data-testid="virtual-cursor"/>}

        {scoreboardOpen&&state.status==="playing"&&(
          <div className="overlay" role="presentation">
            <section ref={scoreboardDialogRef} className="modal scoreboard-modal" role="dialog" aria-modal="true" aria-labelledby="scoreboard-title" data-testid="scoreboard-dialog">
              <div className="modal-header">
                <div><h2 id="scoreboard-title">对局战绩</h2><p>{paused?"游戏已暂停":"比赛仍在继续"} · 实时状态 · T / Esc 返回战场</p></div>
                <button type="button" className="secondary-button" data-testid="scoreboard-close" onClick={(event)=>{restoreFocusAfterPointerClose(event);setScoreboardOpen(false);}}>返回 T / Esc</button>
              </div>
              {buildScoreboard(state).map(team=>(
                <section key={team.team} className={`scoreboard-team ${team.team}`} data-testid={`scoreboard-${team.team}`}>
                  <h3>{team.name} · 击杀 {team.kills} · 存活 {team.alive}/{team.rows.length} · 防御塔 {team.towers}/6</h3>
                  <table><thead><tr><th>英雄 / 职业</th><th>分路</th><th>等级</th><th>K/D/A</th><th>补刀</th><th>状态</th></tr></thead>
                    <tbody>{team.rows.map(row=><tr key={row.id} className={(row.isPlayer?" own-row ":"")+(row.alive?"":"dead-row")} data-hero-id={row.id} data-testid="scoreboard-row">
                      <td>{row.name} · {row.className}{row.isPlayer?"（你）":""}</td><td>{({top:"上",mid:"中",bottom:"下"})[row.lane]}</td>
                      <td>{row.level}</td><td>{row.kills}/{row.deaths}/{row.assists}</td><td>{row.lastHits}</td>
                      <td className={row.alive?"scoreboard-alive":"scoreboard-dead"}>{row.alive?`存活 ${row.healthPercent}%`:`复活 ${row.respawnSeconds}s`}</td>
                    </tr>)}</tbody>
                  </table>
                </section>
              ))}
            </section>
          </div>
        )}

        {shopOpen && shopStatus && (
          <div className="overlay" role="presentation">
            <section
              ref={shopDialogRef}
              className="modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="shop-title"
              data-testid="shop-dialog"
            >
              <div className="modal-header">
                <div>
                  <h2 id="shop-title">泉水商店</h2>
                  <p>
                    当前 {Math.floor(player.gold)} 金币 · 物品栏 {player.inventory.length}/6
                  </p>
                  <p className="shop-access-state" data-testid="shop-access-state" data-status={shopStatus.status}>
                    {shopStatus.status==="in-range"?"已进入泉水商店范围":shopStatus.status==="out-of-range"?
                      `尚未进入商店范围 · 距边界 ${Math.ceil(shopStatus.distanceOutside)}`:
                      shopStatus.status==="dead"?"英雄阵亡，复活后可购买":"当前比赛无法购物"}
                  </p>
                </div>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={(event)=>{restoreFocusAfterPointerClose(event);setShopOpen(false);}}
                >
                  关闭 B / Esc
                </button>
              </div>
              {state.status==="playing"&&<div className="help-match-control">
                <button type="button" className="secondary-button" data-testid="shop-match-pause"
                  aria-pressed={paused} aria-describedby="shop-match-state"
                  onClick={()=>setPaused(value=>!value)}>
                  {paused?"继续比赛":"暂停比赛"}
                </button>
                <p id="shop-match-state" role="status">
                  {paused?"比赛已暂停，关闭商店仍保持暂停。":"比赛仍在继续，可暂停后慢慢查看装备。"}
                </p>
              </div>}
              {shopStatus.status==="out-of-range"&&<div className="shop-return-row">
                <button type="button" className="secondary-button" data-testid="return-to-shop" onClick={(event)=>{
                  const liveState=stateRef.current;
                  if(!liveState)return;
                  if(perform(returnPlayerToShop(liveState),"已下达返回泉水的普通移动指令")){restoreFocusAfterPointerClose(event);setShopOpen(false);}
                }}>返回泉水</button>
                <span>普通移动，可随时停止；不会自动购买</span>
              </div>}
              <section className="shop-owned-inventory" data-testid="shop-owned-inventory" aria-label="当前装备栏">
                <h3>当前装备 · {player.inventory.length}/6</h3>
                <div className="shop-owned-slots">
                  {Array.from({length:6},(_,index)=>{
                    const itemId=player.inventory[index];
                    return <div key={index} className={"shop-owned-slot"+(itemId?" filled":"")}
                      data-slot={index+1} data-item-id={itemId??""}
                      aria-label={`第 ${index+1} 槽：${itemId?SHOP_ITEMS[itemId].name:"空"}`}>
                      {itemId?SHOP_ITEMS[itemId].name:"空"}
                    </div>;
                  })}
                </div>
              </section>
              <div className="shop-grid">
                {(
                  Object.entries(SHOP_ITEMS) as Array<
                    [ShopItemId, (typeof SHOP_ITEMS)[ShopItemId]]
                  >
                ).map(([itemId, item]) => {
                  const eligibility=previewPlayerPurchase(state,itemId);
                  const effect=previewPlayerItemEffect(state,itemId);
                  const ownedCount=player.inventory.filter(id=>id===itemId).length;
                  return <article className="shop-card" key={itemId}>
                    <div className="item-glyph" aria-hidden="true">
                      {ITEM_GLYPHS[itemId]}
                    </div>
                    <div className="shop-item-details">
                      <h3>{item.name}</h3>
                      {!item.consumable&&<p className="shop-owned-count" data-owned-count={ownedCount}>已拥有 {ownedCount}</p>}
                      <p>{item.description}</p>
                      <ShopItemEffect itemId={itemId} effect={effect}/>
                    </div>
                    <button
                      type="button"
                      className="buy-button"
                      data-testid={`buy-${itemId}`}
                      disabled={!eligibility.ok}
                      title={eligibility.reason??`购买 ${item.name}`}
                      aria-label={`${item.name}，${item.cost} 金${eligibility.reason?`，${eligibility.reason}`:"，可购买"}`}
                      onClick={() => {
                        const liveState = stateRef.current;
                        if (!liveState) return;
                        const result = buyItem(liveState, itemId);
                        perform(
                          result,
                          commandMessage(result, `购入 ${item.name}`),
                        );
                      }}
                    >
                      <span>{item.cost} 金</span>
                      {!eligibility.ok&&shopStatus.status==="in-range"&&<small>{eligibility.reason}</small>}
                    </button>
                  </article>;
                })}
              </div>
            </section>
          </div>
        )}

        {helpOpen && (
          <div className="overlay" role="presentation">
            <section
              ref={helpDialogRef}
              className="modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="help-title"
            >
              <div className="modal-header">
                <div>
                  <h2 id="help-title">战场操作</h2>
                  <p>摧毁任一路敌方内塔，解除核心护盾，然后攻破核心。</p>
                  <p className="match-seed-current" data-testid="match-seed-help">本局种子：{state.seed}</p>
                </div>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={(event)=>{restoreFocusAfterPointerClose(event);setExitConfirm(false);setHelpOpen(false);}}
                >
                  返回游戏 Esc
                </button>
              </div>
              {state.status==="playing"&&<div className="help-match-control">
                <button type="button" className="secondary-button" data-testid="help-match-pause"
                  aria-pressed={paused} aria-describedby="help-match-state"
                  onClick={()=>setPaused(value=>!value)}>
                  {paused?"继续比赛":"暂停比赛"}
                </button>
                <p id="help-match-state" role="status">
                  {paused?"比赛已暂停，返回战场仍保持暂停。":"比赛仍在继续，可暂停后慢慢查看说明。"}
                </p>
              </div>}
              {state.status==="playing"&&<div className="match-exit-controls">
                <button type="button" className="secondary-button" ref={exitRequestRef} data-testid="match-exit-request"
                  aria-expanded={exitConfirm} aria-controls={exitConfirm?"match-exit-warning":undefined}
                  onClick={()=>setExitConfirm(true)}>结束本局并返回选将</button>
                {exitConfirm&&<div className="match-exit-warning" id="match-exit-warning" data-testid="match-exit-warning"
                  role="group" aria-label="确认结束当前对局">
                  <p>确定结束本局？本局战绩与进度不会保留，返回后可重新选择英雄。</p>
                  <div>
                    <button type="button" className="secondary-button" ref={exitCancelRef} data-testid="match-exit-cancel" onClick={cancelExit}>取消，继续本局</button>
                    <button type="button" className="secondary-button match-exit-danger" data-testid="match-exit-confirm"
                      onClick={()=>{if(exitConfirm&&stateRef.current?.status==="playing")returnToSelection();}}>确认结束本局</button>
                  </div>
                </div>}
              </div>}
              <HeroAbilityGuide heroClass={player.heroClass} location="help" state={state}/>
              <DisplayQualityControl quality={displayQuality} onToggle={toggleDisplayQuality} location="help"/>
              <div className="help-grid">
                <div className="help-card">
                  <b>移动与攻击</b>
                  <span>
                    右键地面或小地图纯移动；战场右键敌方单位锁定攻击；M 后左键强制移动（包括敌人旁边的地面），右键/Esc 取消，M 后小地图左键也只移动英雄。小地图左键点击或按住拖拽实时移动镜头，青色圆圈表示移动目的地，橙色菱形表示攻击移动目的地。A 后左键地面或小地图沿途自动攻击，遇敌停止交战，之后继续前进；S
                    停止（不自动攻击）；H 原地防守，只攻击射程内敌人，不追击；空格或顶部“回中”回到英雄，按住空格或单指按住“回中”持续跟随，松开恢复自由镜头；小地图可取消跟随并移动镜头。F 或点击顶部“目标”跳到当前直接攻击目标（小地图红色方框），或 A/H 此刻真实射程内交战目标，不改变英雄指令；空格或“回中”回到英雄。鼠标触边/方向键自由滚屏，也可在战场按住鼠标中键，或未瞄准时单指拖动战场移动镜头，松开即结束，不改变英雄指令。锁定鼠标时光标不会离开游戏，Esc 释放。
                  </span>
                </div>
                <div className="help-card">
                  <b>施放技能</b>
                  <span>
                    按 Q/W/E/R 后，用左键确认地点或单位；右键、Esc 或再次点击当前瞄准的屏幕技能按钮取消。A 攻击移动和 M 强制移动也可再点对应屏幕按钮取消，不停止当前指令；再次按键盘快捷键仍是进入瞄准。自身增益会立即施放。技能右上蓝色数字为法力消耗，缺N蓝表示当前法力不足；冷却计时仍按游戏秒。命中伤害数字：浅金表示你造成的伤害，红色负数表示你受到的伤害，浅蓝 0 表示零伤害。
                  </span>
                </div>
                <div className="help-card">
                  <b>推进与防守</b>
                  <span>
                    每 20 游戏秒（默认约40真实秒）三路同时出兵。跟随己方士兵进塔，避免独自承受防御塔火力。
                  </span>
                </div>
                <div className="help-card">
                  <b>成长与商店</b>
                  <span>
                    补刀、击杀和时间都会带来金币；附近敌人死亡提供经验。回到泉水按
                    B 打开或关闭商店购买装备；T 打开或关闭实时战绩，也可点击顶部时间查看双方英雄等级、补刀、战绩和复活倒计时。同键关闭面板会保留光标锁并返回战场操作。
                  </span>
                </div>
              </div>
            </section>
          </div>
        )}

        {state.status !== "playing" && (
          <div className="overlay">
            <section
              ref={resultDialogRef}
              className="modal result-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="result-title"
              data-testid="game-result"
            >
              <div className="result-kicker">
                {TEAM_LABELS[state.winner ?? "verdant"]}获胜
              </div>
              <h2 id="result-title" tabIndex={-1}>{playerTeamWon ? "守住了远古" : "核心失守"}</h2>
              <p className="result-summary">
                {playerTeamWon
                  ? "你的军团突破三线防御，摧毁了敌方核心。"
                  : "敌方军团攻入基地并摧毁了己方核心。再整备一次阵容吧。"}
              </p>
              <p className="match-seed-current" data-testid="match-seed-result">本局种子：{state.seed}</p>
              <div className="result-stats">
                <div className="result-stat">
                  <b>{formatTime(state.time)}</b>
                  <span>比赛时长</span>
                </div>
                <div className="result-stat">
                  <b>
                    {player.kills}/{player.deaths}/{player.assists}
                  </b>
                  <span>K / D / A</span>
                </div>
                <div className="result-stat">
                  <b>{player.lastHitCount}</b>
                  <span>最后一击</span>
                </div>
                <div className="result-stat">
                  <b>{Math.round(player.buildingDamage)}</b>
                  <span>建筑伤害</span>
                </div>
              </div>
              <section className="match-contributions" data-testid="match-contributions" aria-label="本局英雄贡献">
                <h3>本局英雄贡献</h3>
                <p>历史结算伤害，含过量伤害；不计对小兵伤害，不代表实际净掉血。</p>
                <div className="match-contribution-teams">
                  {(["verdant","ember"] as const).map(team=><section key={team} className={`match-contribution-team ${team}`}>
                    <h4>{TEAM_LABELS[team]}</h4>
                    <table aria-label={`${TEAM_LABELS[team]}英雄贡献`}>
                      <thead><tr><th scope="col">英雄</th><th scope="col">K/D/A</th><th scope="col">英雄伤害</th><th scope="col">建筑伤害</th></tr></thead>
                      <tbody>{state.heroes.filter(unit=>unit.team===team).map(unit=><tr key={unit.id}
                        className={unit.id===state.playerHeroId?"own-row":undefined}
                        data-contribution-id={unit.id} data-contribution-team={unit.team}
                        data-hero-damage={unit.heroDamage} data-building-damage={unit.buildingDamage}>
                        <th scope="row">{unit.name}{unit.id===state.playerHeroId?"（你）":""}<small>{HERO_CLASSES[unit.heroClass].name}</small></th>
                        <td>{unit.kills}/{unit.deaths}/{unit.assists}</td>
                        <td data-stat="hero-damage">{Math.round(unit.heroDamage)}</td>
                        <td data-stat="building-damage">{Math.round(unit.buildingDamage)}</td>
                      </tr>)}</tbody>
                    </table>
                  </section>)}
                </div>
              </section>
              <div className="start-row">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={returnToSelection}
                >
                  返回选人
                </button>
                <button
                  type="button"
                  className="primary-button"
                  data-testid="restart-game"
                  onClick={(event) => startMatch(player.heroClass, !(event.nativeEvent instanceof PointerEvent && event.nativeEvent.pointerType === "touch"))}
                >
                  再来一局
                </button>
              </div>
            </section>
          </div>
        )}
      </section>
    </main>
  );
}
