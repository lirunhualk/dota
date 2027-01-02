import {
  ABILITY_SLOTS,
  CORE_POSITIONS,
  CORE_STATS,
  CREEP_CONFIGS,
  FIXED_STEP_SECONDS,
  HERO_CLASSES,
  HERO_NAMES,
  LANES,
  LANE_PATHS,
  MAP_HEIGHT,
  MAP_WIDTH,
  MAX_INVENTORY_SLOTS,
  PASSIVE_GOLD_PER_SECOND,
  SHOP_ITEMS,
  SHOP_RADIUS,
  TEAM_SPAWNS,
  TEAMS,
  TOWER_PLACEMENTS,
  TOWER_STATS,
  WAVE_INTERVAL_SECONDS,
  waveHasSiege,
  XP_SHARE_RADIUS,
} from "./config";
import type {
  AbilityDefinition,
  AbilitySlot,
  AIState,
  CommandResult,
  CoreState,
  CreepState,
  CreepType,
  EntityId,
  GameEvent,
  GameState,
  HeroClass,
  HeroState,
  HeroStats,
  Lane,
  PlayerCommand,
  ScheduledEffect,
  Seed,
  ShopItemId,
  StatusEffect,
  TargetableEntity,
  Team,
  TowerState,
  Vec2,
} from "./types";

import { heroStunRemaining } from "./player-effects";

export * from "./types";
export * from "./config";

const HERO_RADIUS = 25;
const RESPAWN_BASE_SECONDS = 8;
const RECENT_DAMAGE_SECONDS = 8;
const MAX_QUEUED_EVENTS = 1200;

const oppositeTeam = (team: Team): Team =>
  team === "verdant" ? "ember" : "verdant";

const cloneVec = (position: Vec2): Vec2 => ({
  x: position.x,
  y: position.y,
});

const add = (a: Vec2, b: Vec2): Vec2 => ({ x: a.x + b.x, y: a.y + b.y });
const subtract = (a: Vec2, b: Vec2): Vec2 => ({
  x: a.x - b.x,
  y: a.y - b.y,
});
const scale = (value: Vec2, factor: number): Vec2 => ({
  x: value.x * factor,
  y: value.y * factor,
});
const length = (value: Vec2): number =>
  Math.hypot(value.x, value.y);
const distance = (a: Vec2, b: Vec2): number => length(subtract(a, b));

const normalize = (value: Vec2): Vec2 => {
  const magnitude = length(value);
  return magnitude > 0.00001
    ? scale(value, 1 / magnitude)
    : { x: 0, y: 0 };
};

const clamp = (value: number, minimum: number, maximum: number): number =>
  Math.max(minimum, Math.min(maximum, value));

export const clampPosition = (position: Vec2): Vec2 => ({
  x: clamp(position.x, 24, MAP_WIDTH - 24),
  y: clamp(position.y, 24, MAP_HEIGHT - 24),
});

const moveToward = (
  current: Vec2,
  destination: Vec2,
  maximumDistance: number,
): { position: Vec2; arrived: boolean } => {
  const delta = subtract(destination, current);
  const remaining = length(delta);
  if (remaining <= maximumDistance || remaining < 0.001) {
    return { position: cloneVec(destination), arrived: true };
  }
  return {
    position: add(current, scale(delta, maximumDistance / remaining)),
    arrived: false,
  };
};

const hashSeed = (seed: Seed): number => {
  if (typeof seed === "number" && Number.isFinite(seed)) {
    const integer = Math.trunc(seed) >>> 0;
    return integer === 0 ? 0x6d2b79f5 : integer;
  }
  const text = String(seed);
  let hash = 2166136261;
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  hash >>>= 0;
  return hash === 0 ? 0x6d2b79f5 : hash;
};

const nextRandom = (state: GameState): number => {
  let value = state.rngState >>> 0;
  value ^= value << 13;
  value ^= value >>> 17;
  value ^= value << 5;
  state.rngState = value >>> 0;
  return state.rngState / 0x100000000;
};

const nextId = (state: GameState, prefix: string): EntityId => {
  state.serial += 1;
  return `${prefix}-${state.serial}`;
};

const eventBase = (state: GameState) => ({
  at: state.time,
  tick: state.tick,
});

type UnstampedEvent<T> = T extends unknown
  ? Omit<T, "at" | "tick">
  : never;

const emit = (
  state: GameState,
  event: UnstampedEvent<GameEvent>,
): void => {
  state.events.push({ ...eventBase(state), ...event } as GameEvent);
  if (state.events.length > MAX_QUEUED_EVENTS) {
    state.events.splice(0, state.events.length - MAX_QUEUED_EVENTS);
  }
};

const emptyCooldowns = (): Record<AbilitySlot, number> => ({
  Q: 0,
  W: 0,
  E: 0,
  R: 0,
});

const xpForLevel = (level: number): number => 100 + level * 80;

const copyStats = (stats: HeroStats): HeroStats => ({ ...stats });

const calculateHeroStats = (hero: HeroState): HeroStats => {
  const classDefinition = HERO_CLASSES[hero.heroClass];
  const levelOffset = hero.level - 1;
  const stats = copyStats(classDefinition.baseStats);

  stats.maxHealth += levelOffset * 82;
  stats.maxMana += levelOffset * 38;
  stats.attackDamage += levelOffset * 4.6;
  stats.armor += levelOffset * 0.42;
  stats.healthRegen += levelOffset * 0.08;
  stats.manaRegen += levelOffset * 0.06;

  let attackSpeedBonus = 0;
  for (const itemId of hero.inventory) {
    const bonuses = SHOP_ITEMS[itemId].bonuses;
    stats.maxHealth += bonuses.maxHealth ?? 0;
    stats.maxMana += bonuses.maxMana ?? 0;
    stats.attackDamage += bonuses.attackDamage ?? 0;
    stats.armor += bonuses.armor ?? 0;
    stats.moveSpeed += bonuses.moveSpeed ?? 0;
    stats.spellPower += bonuses.spellPower ?? 0;
    stats.lifeSteal += bonuses.lifeSteal ?? 0;
    attackSpeedBonus += bonuses.attackSpeed ?? 0;
  }
  stats.attackInterval = Math.max(
    0.42,
    stats.attackInterval / (1 + attackSpeedBonus),
  );
  return stats;
};

const refreshHeroStats = (hero: HeroState, refillDelta = false): void => {
  const previousMaxHealth = hero.stats.maxHealth;
  const previousMaxMana = hero.stats.maxMana;
  hero.stats = calculateHeroStats(hero);
  if (refillDelta) {
    hero.health += Math.max(0, hero.stats.maxHealth - previousMaxHealth);
    hero.mana += Math.max(0, hero.stats.maxMana - previousMaxMana);
  }
  hero.health = clamp(hero.health, 0, hero.stats.maxHealth);
  hero.mana = clamp(hero.mana, 0, hero.stats.maxMana);
};

const heroSpawnOffset = (
  team: Team,
  lane: Lane,
  laneIndex: number,
): Vec2 => {
  const base = TEAM_SPAWNS[team];
  const sign = team === "verdant" ? 1 : -1;
  const laneOffsets: Record<Lane, Vec2> = {
    top: { x: 40, y: -100 },
    mid: { x: 105, y: -55 },
    bottom: { x: 120, y: 35 },
  };
  const offset = laneOffsets[lane];
  return clampPosition({
    x: base.x + offset.x * sign + laneIndex * 28,
    y: base.y + offset.y * sign - laneIndex * 18,
  });
};

const makeHero = (
  id: EntityId,
  name: string,
  team: Team,
  lane: Lane,
  heroClass: HeroClass,
  isPlayer: boolean,
  laneIndex: number,
): HeroState => {
  const position = heroSpawnOffset(team, lane, laneIndex);
  const baseStats = copyStats(HERO_CLASSES[heroClass].baseStats);
  const hero: HeroState = {
    id,
    kind: "hero",
    name,
    team,
    lane,
    heroClass,
    isPlayer,
    position: cloneVec(position),
    spawnPosition: cloneVec(position),
    radius: HERO_RADIUS,
    alive: true,
    health: baseStats.maxHealth,
    mana: baseStats.maxMana,
    stats: baseStats,
    level: 1,
    xp: 0,
    xpToNext: xpForLevel(1),
    gold: 650,
    inventory: [],
    cooldowns: emptyCooldowns(),
    attackCooldown: 0,
    respawnRemaining: 0,
    order: { type: "idle" },
    aiState: isPlayer ? "farm" : "shopping",
    aiDecisionRemaining: isPlayer ? Number.POSITIVE_INFINITY : 0,
    statuses: [],
    damageCredits: [],
    kills: 0,
    deaths: 0,
    assists: 0,
    heroDamage: 0,
    buildingDamage: 0,
    lastHitCount: 0,
  };
  hero.stats = calculateHeroStats(hero);
  return hero;
};

const getPathForTeam = (lane: Lane, team: Team): Vec2[] => {
  const source =
    team === "verdant"
      ? LANE_PATHS[lane]
      : [...LANE_PATHS[lane]].reverse();
  return source.map(cloneVec);
};

const getAllEntities = (state: GameState): TargetableEntity[] => [
  ...state.heroes,
  ...state.creeps,
  ...state.towers,
  ...state.cores,
];

const findEntity = (
  state: GameState,
  entityId: EntityId | undefined,
): TargetableEntity | undefined => {
  if (!entityId) return undefined;
  return (
    state.heroes.find((entity) => entity.id === entityId) ??
    state.creeps.find((entity) => entity.id === entityId) ??
    state.towers.find((entity) => entity.id === entityId) ??
    state.cores.find((entity) => entity.id === entityId)
  );
};

const enemyEntities = (
  state: GameState,
  team: Team,
): TargetableEntity[] =>
  getAllEntities(state).filter(
    (entity) => entity.alive && entity.team !== team,
  );

const enemyUnits = (
  state: GameState,
  team: Team,
): Array<HeroState | CreepState> => [
  ...state.heroes.filter((hero) => hero.alive && hero.team !== team),
  ...state.creeps.filter((creep) => creep.alive && creep.team !== team),
];

const nearestEntity = <T extends TargetableEntity>(
  origin: Vec2,
  candidates: T[],
  maximumDistance = Number.POSITIVE_INFINITY,
): T | undefined => {
  let nearest: T | undefined;
  let nearestDistance = maximumDistance;
  for (const candidate of candidates) {
    const candidateDistance = distance(origin, candidate.position);
    if (candidateDistance < nearestDistance) {
      nearest = candidate;
      nearestDistance = candidateDistance;
    }
  }
  return nearest;
};

export const effectiveMoveSpeed = (
  baseMoveSpeed: number,
  statuses: StatusEffect[],
): number => {
  let multiplier = 1;
  for (const status of statuses) {
    if (status.type === "slow") multiplier *= Math.max(0.35, 1 - status.magnitude);
    if (status.type === "move-speed") multiplier *= 1 + status.magnitude;
  }
  return baseMoveSpeed * multiplier;
};

export const effectiveAttackInterval = (
  baseInterval: number,
  statuses: StatusEffect[],
): number => {
  let bonus = 0;
  for (const status of statuses) {
    if (status.type === "attack-speed") bonus += status.magnitude;
  }
  return Math.max(0.32, baseInterval / (1 + bonus));
};

const isStunned = (hero: HeroState): boolean => heroStunRemaining(hero) > 0;

const addStatus = (
  statuses: StatusEffect[],
  effect: StatusEffect,
): void => {
  const existing = statuses.find(
    (status) =>
      status.type === effect.type && status.sourceId === effect.sourceId,
  );
  if (existing) {
    existing.remaining = Math.max(existing.remaining, effect.remaining);
    existing.magnitude = Math.max(existing.magnitude, effect.magnitude);
  } else {
    statuses.push(effect);
  }
};

const damageAfterArmor = (amount: number, armor: number): number => {
  if (armor >= 0) return amount * (100 / (100 + armor * 6));
  return amount * (2 - 100 / (100 - armor * 6));
};

const awardExperience = (
  state: GameState,
  team: Team,
  position: Vec2,
  totalXp: number,
): void => {
  const nearby = state.heroes.filter(
    (hero) =>
      hero.alive &&
      hero.team === team &&
      distance(hero.position, position) <= XP_SHARE_RADIUS,
  );
  if (nearby.length === 0) return;
  const sharedXp = totalXp / nearby.length;
  for (const hero of nearby) {
    hero.xp += sharedXp;
    while (hero.level < 12 && hero.xp >= hero.xpToNext) {
      hero.xp -= hero.xpToNext;
      hero.level += 1;
      hero.xpToNext = xpForLevel(hero.level);
      refreshHeroStats(hero, true);
      emit(state, {
        type: "levelUp",
        heroId: hero.id,
        level: hero.level,
      });
    }
    if (hero.level >= 12) {
      hero.xp = 0;
      hero.xpToNext = 0;
    }
  }
};

const creditHeroForSource = (
  state: GameState,
  sourceId: EntityId | undefined,
): HeroState | undefined => {
  if (!sourceId) return undefined;
  const source = findEntity(state, sourceId);
  return source?.kind === "hero" ? source : undefined;
};

/** Snapshot actual damage-source identity, independent of hero-only kill credit. */
const combatSourceLabel = (source: TargetableEntity | undefined): string => {
  if (!source) return "来源不明";
  if (source.kind === "hero") return source.name;
  if (source.kind === "core") return source.team === "verdant" ? "苍翠军团核心" : "烬火军团核心";
  const lane = { top: "上路", mid: "中路", bottom: "下路" }[source.lane];
  if (source.kind === "tower") return lane + (source.tier === 1 ? "外塔" : "内塔");
  return lane + { melee: "近战兵", ranged: "远程兵", siege: "攻城兵" }[source.creepType];
};

const handleDeath = (
  state: GameState,
  target: TargetableEntity,
  sourceId?: EntityId,
): void => {
  if (!target.alive) return;
  target.alive = false;
  target.health = 0;
  const killer = creditHeroForSource(state, sourceId);
  if (target.id === state.playerHeroId) {
    state.playerDeathSource = combatSourceLabel(findEntity(state, sourceId));
    state.playerLastDamage = null;
  }

  emit(state, {
    type: "death",
    entityId: target.id,
    killerId: killer?.id,
    entityKind: target.kind,
  });

  if (target.kind === "creep") {
    if (killer && killer.team !== target.team) {
      killer.gold += target.goldReward;
      killer.lastHitCount += 1;
    }
    awardExperience(
      state,
      oppositeTeam(target.team),
      target.position,
      target.xpReward,
    );
    return;
  }

  if (target.kind === "hero") {
    target.deaths += 1;
    target.respawnRemaining =
      RESPAWN_BASE_SECONDS + target.level * 1.5;
    target.order = { type: "idle" };
    target.aiState = "dead";

    if (killer && killer.team !== target.team) {
      killer.kills += 1;
      killer.gold += 150 + target.level * 20;
      awardExperience(
        state,
        killer.team,
        target.position,
        110 + target.level * 42,
      );

      const assistIds = new Set(
        target.damageCredits
          .filter(
            (credit) =>
              state.time - credit.at <= RECENT_DAMAGE_SECONDS &&
              credit.heroId !== killer.id,
          )
          .map((credit) => credit.heroId),
      );
      for (const assistId of assistIds) {
        const assistant = state.heroes.find(
          (hero) => hero.id === assistId && hero.team === killer.team,
        );
        if (assistant) {
          assistant.assists += 1;
          assistant.gold += 55;
        }
      }
    }
    target.damageCredits = [];
    return;
  }

  if (target.kind === "tower") {
    emit(state, {
      type: "towerDestroyed",
      towerId: target.id,
      team: target.team,
      lane: target.lane,
      tier: target.tier,
    });
    for (const hero of state.heroes) {
      if (hero.team !== target.team) hero.gold += 110;
    }
    if (killer) killer.gold += 75;
    if (target.tier === 2) updateCoreShield(state, target.team);
    return;
  }

  const winner = oppositeTeam(target.team);
  state.winner = winner;
  const player = state.heroes.find(
    (hero) => hero.id === state.playerHeroId,
  );
  state.status = player?.team === winner ? "victory" : "defeat";
  emit(state, { type: "gameOver", winner });
};

const updateCoreShield = (state: GameState, coreTeam: Team): void => {
  const core = state.cores.find((candidate) => candidate.team === coreTeam);
  if (!core || !core.shielded) return;
  const allInnerTowersAlive = state.towers
    .filter((tower) => tower.team === coreTeam && tower.tier === 2)
    .every((tower) => tower.alive);
  if (!allInnerTowersAlive) {
    core.shielded = false;
    emit(state, {
      type: "coreExposed",
      coreId: core.id,
      team: core.team,
    });
  }
};

const applyDamage = (
  state: GameState,
  target: TargetableEntity,
  rawAmount: number,
  sourceId: EntityId | undefined,
  damageType: "physical" | "magic" | "pure",
): number => {
  if (!target.alive || rawAmount <= 0 || state.status !== "playing") return 0;
  if (target.kind === "core" && target.shielded) return 0;

  const armor =
    target.kind === "hero"
      ? target.stats.armor
      : target.armor;
  let amount =
    damageType === "physical"
      ? damageAfterArmor(rawAmount, armor)
      : damageType === "magic"
        ? rawAmount * 0.82
        : rawAmount;

  if (target.kind === "hero") {
    for (const status of target.statuses) {
      if (status.type !== "shield" || amount <= 0) continue;
      const absorbed = Math.min(status.magnitude, amount);
      status.magnitude -= absorbed;
      amount -= absorbed;
    }
    target.statuses = target.statuses.filter(
      (status) => status.type !== "shield" || status.magnitude > 0.01,
    );
    const sourceHero = creditHeroForSource(state, sourceId);
    if (sourceHero && sourceHero.team !== target.team) {
      const previous = target.damageCredits.find(
        (credit) => credit.heroId === sourceHero.id,
      );
      if (previous) previous.at = state.time;
      else target.damageCredits.push({ heroId: sourceHero.id, at: state.time });
      sourceHero.heroDamage += amount;
    }
  } else if (target.kind === "tower" || target.kind === "core") {
    const sourceHero = creditHeroForSource(state, sourceId);
    if (sourceHero) sourceHero.buildingDamage += amount;
  }

  amount = Math.max(0, amount);
  const healthBefore=target.health;
  target.health = Math.max(0, target.health - amount);
  if(target.id===state.playerHeroId&&target.health>0&&target.health<healthBefore){
    state.playerLastDamage={
      source:combatSourceLabel(findEntity(state,sourceId)),
      healthLost:healthBefore-target.health,
      at:state.time,
    };
  }
  emit(state, {
    type: "damage",
    sourceId,
    targetId: target.id,
    amount,
    damageType,
    targetPosition: cloneVec(target.position),
    targetRadius: target.radius,
  });

  if (target.health <= 0) handleDeath(state, target, sourceId);
  return amount;
};

/** Shared exact healing cap for settlement and a read-only shop projection. */
const healingAmount = (hero:HeroState,amount:number):number => {
  if (!hero.alive || amount <= 0) return 0;
  const applied = Math.min(amount, hero.stats.maxHealth - hero.health);
  return applied <= 0 ? 0 : applied;
};

const healHero = (
  state: GameState,
  hero: HeroState,
  amount: number,
): number => {
  const applied = healingAmount(hero,amount);
  if (applied <= 0) return 0;
  hero.health += applied;
  emit(state, { type: "heal", targetId: hero.id, amount: applied });
  return applied;
};

const makeTower = (
  state: GameState,
  team: Team,
  lane: Lane,
  tier: 1 | 2,
  position: Vec2,
): TowerState => {
  const stats = TOWER_STATS[tier];
  return {
    id: nextId(state, `tower-${team}-${lane}-t${tier}`),
    kind: "tower",
    team,
    lane,
    tier,
    position: cloneVec(position),
    radius: 34,
    alive: true,
    health: stats.maxHealth,
    maxHealth: stats.maxHealth,
    attackDamage: stats.attackDamage,
    armor: stats.armor,
    attackRange: stats.attackRange,
    attackInterval: stats.attackInterval,
    attackCooldown: 0,
  };
};

const makeCore = (state: GameState, team: Team): CoreState => ({
  id: nextId(state, `core-${team}`),
  kind: "core",
  team,
  position: cloneVec(CORE_POSITIONS[team]),
  radius: 82,
  alive: true,
  shielded: true,
  health: CORE_STATS.maxHealth,
  maxHealth: CORE_STATS.maxHealth,
  armor: CORE_STATS.armor,
});

const makeCreep = (
  state: GameState,
  team: Team,
  lane: Lane,
  creepType: CreepType,
  formationIndex: number,
): CreepState => {
  const definition = CREEP_CONFIGS[creepType];
  // Waves become meaningfully stronger every minute. Besides preventing an
  // endless AI stalemate, this gives a solo match a natural late-game clock.
  const growthTier = Math.floor(Math.max(0, state.waveNumber - 1) / 3);
  const healthScale = 1 + growthTier * 0.075;
  const damageScale = 1 + growthTier * 0.2;
  const path = getPathForTeam(lane, team);
  const direction = normalize(subtract(path[1], path[0]));
  const perpendicular = { x: -direction.y, y: direction.x };
  const row = Math.floor(formationIndex / 2);
  const side = formationIndex % 2 === 0 ? -1 : 1;
  const spawnOffset = add(
    scale(direction, -row * 28),
    scale(perpendicular, side * 15),
  );
  return {
    id: nextId(state, `creep-${team}-${lane}-${creepType}`),
    kind: "creep",
    team,
    lane,
    creepType,
    position: clampPosition(add(path[0], spawnOffset)),
    radius: definition.radius,
    alive: true,
    health: definition.maxHealth * healthScale,
    maxHealth: definition.maxHealth * healthScale,
    attackDamage: definition.attackDamage * damageScale,
    armor: definition.armor,
    moveSpeed: definition.moveSpeed,
    attackRange: definition.attackRange,
    attackInterval: definition.attackInterval,
    attackCooldown: 0,
    aggroRange: definition.aggroRange,
    path,
    pathIndex: 1,
    goldReward: definition.goldReward,
    xpReward: definition.xpReward,
    statuses: [],
  };
};

const spawnWave = (state: GameState): void => {
  state.waveNumber += 1;
  const types: CreepType[] = ["melee", "melee", "melee", "ranged"];
  if (waveHasSiege(state.waveNumber)) types.push("siege");

  for (const team of TEAMS) {
    for (const lane of LANES) {
      types.forEach((creepType, formationIndex) => {
        const creep = makeCreep(
          state,
          team,
          lane,
          creepType,
          formationIndex,
        );
        state.creeps.push(creep);
        emit(state, {
          type: "spawn",
          entityId: creep.id,
          entityKind: "creep",
          team,
        });
      });
    }
  }
  emit(state, { type: "wave", waveNumber: state.waveNumber });
};

const createEmptyState = (seed: number): GameState => ({
  seed,
  rngState: seed,
  serial: 0,
  tick: 0,
  time: 0,
  accumulator: 0,
  status: "playing",
  winner: null,
  playerHeroId: "",
  playerDeathSource: null,
  playerLastDamage: null,
  waveNumber: 0,
  nextWaveAt: WAVE_INTERVAL_SECONDS,
  passiveGoldAccumulator: 0,
  heroes: [],
  creeps: [],
  towers: [],
  cores: [],
  scheduledEffects: [],
  events: [],
});

/**
 * Creates a complete deterministic 5v5 match. The first Verdant mid hero is
 * always the only human-controlled hero; all other heroes are AI controlled.
 */
export function createGameState(
  heroClass: HeroClass,
  seed: Seed = 1,
): GameState {
  if (!Object.hasOwn(HERO_CLASSES, heroClass)) {
    throw new TypeError("未知英雄职业");
  }
  const normalizedSeed = hashSeed(seed);
  const state = createEmptyState(normalizedSeed);

  const verdantAssignments: Array<{
    lane: Lane;
    classId: HeroClass;
    isPlayer: boolean;
    laneIndex: number;
  }> = [
    { lane: "mid", classId: heroClass, isPlayer: true, laneIndex: 0 },
    { lane: "top", classId: "guardian", isPlayer: false, laneIndex: 0 },
    { lane: "top", classId: "ranger", isPlayer: false, laneIndex: 1 },
    { lane: "bottom", classId: "guardian", isPlayer: false, laneIndex: 0 },
    { lane: "bottom", classId: "arcanist", isPlayer: false, laneIndex: 1 },
  ];
  const emberAssignments: Array<{
    lane: Lane;
    classId: HeroClass;
    laneIndex: number;
  }> = [
    { lane: "top", classId: "guardian", laneIndex: 0 },
    { lane: "top", classId: "arcanist", laneIndex: 1 },
    { lane: "mid", classId: "ranger", laneIndex: 0 },
    { lane: "bottom", classId: "guardian", laneIndex: 0 },
    { lane: "bottom", classId: "ranger", laneIndex: 1 },
  ];

  verdantAssignments.forEach((assignment, index) => {
    const hero = makeHero(
      nextId(state, `hero-verdant-${index + 1}`),
      HERO_NAMES.verdant[index],
      "verdant",
      assignment.lane,
      assignment.classId,
      assignment.isPlayer,
      assignment.laneIndex,
    );
    state.heroes.push(hero);
    if (assignment.isPlayer) state.playerHeroId = hero.id;
  });

  emberAssignments.forEach((assignment, index) => {
    state.heroes.push(
      makeHero(
        nextId(state, `hero-ember-${index + 1}`),
        HERO_NAMES.ember[index],
        "ember",
        assignment.lane,
        assignment.classId,
        false,
        assignment.laneIndex,
      ),
    );
  });

  for (const team of TEAMS) {
    for (const lane of LANES) {
      for (const placement of TOWER_PLACEMENTS[team][lane]) {
        state.towers.push(
          makeTower(
            state,
            team,
            lane,
            placement.tier,
            placement.position,
          ),
        );
      }
    }
    state.cores.push(makeCore(state, team));
  }

  for (const hero of state.heroes) {
    emit(state, {
      type: "spawn",
      entityId: hero.id,
      entityKind: "hero",
      team: hero.team,
    });
  }
  for (const tower of state.towers) {
    emit(state, {
      type: "spawn",
      entityId: tower.id,
      entityKind: "tower",
      team: tower.team,
    });
  }
  for (const core of state.cores) {
    emit(state, {
      type: "spawn",
      entityId: core.id,
      entityKind: "core",
      team: core.team,
    });
  }

  spawnWave(state);
  return state;
}

const inAttackRange = (
  attackerPosition: Vec2,
  attackerRange: number,
  target: TargetableEntity,
  attackerRadius: number,
): boolean =>
  distance(attackerPosition, target.position) <=
  attackerRange + attackerRadius + target.radius;

const lateGameSiegeMultiplier = (time: number): number =>
  1 + clamp((time - 480) / 240, 0, 4);

const heroPhysicalAttackRaw = (state:GameState,hero:HeroState,target:TargetableEntity):number =>
  hero.stats.attackDamage * ((target.kind==="tower"||target.kind==="core")?lateGameSiegeMultiplier(state.time):1);

export interface PlayerAttackPreview {
  damage:number;
  edgeDistance:number;
  range:number;
  inRange:boolean;
  cooldown:number;
  blocked:"shielded-core"|"dead-player"|"stunned"|"match-ended"|null;
  lethal:boolean;
  canAttackNow:boolean;
}

/** Read-only estimate of exactly one current ordinary physical hit. It does
 * not predict a future target location/health or issue an attack. */
export function previewPlayerAttack(state:GameState,targetId:EntityId):PlayerAttackPreview|null{
  const hero=state.heroes.find(c=>c.id===state.playerHeroId),target=findEntity(state,targetId);
  if(!hero||!target||!target.alive||target.team===hero.team)return null;
  const shielded=target.kind==="core"&&target.shielded;
  const blocked=state.status!=="playing"?"match-ended":!hero.alive?"dead-player":shielded?"shielded-core":isStunned(hero)?"stunned":null;
  const armor=target.kind==="hero"?target.stats.armor:target.armor;
  const shields=target.kind==="hero"?target.statuses.filter(x=>x.type==="shield").reduce((sum,x)=>sum+x.magnitude,0):0;
  const damage=shielded?0:Math.max(0,damageAfterArmor(heroPhysicalAttackRaw(state,hero,target),armor)-shields);
  const edgeDistance=Math.max(0,distance(hero.position,target.position)-hero.radius-target.radius);
  const inRange=inAttackRange(hero.position,hero.stats.attackRange,target,hero.radius);
  const cooldown=Math.max(0,hero.attackCooldown);
  return {damage,edgeDistance,range:hero.stats.attackRange,inRange,cooldown,blocked,
    lethal:damage>0&&damage>=target.health,canAttackNow:!blocked&&inRange&&cooldown===0};
}

const performHeroAttack = (
  state: GameState,
  hero: HeroState,
  target: TargetableEntity,
): void => {
  if (hero.attackCooldown > 0 || !target.alive) return;
  emit(state, {
    type: "attack", sourceId: hero.id, targetId: target.id,
    sourcePosition: cloneVec(hero.position), targetPosition: cloneVec(target.position),
    sourceTeam: hero.team, attackStyle: hero.heroClass === "guardian" ? "melee" : hero.heroClass === "ranger" ? "arrow" : "orb",
  });
  const dealt = applyDamage(
    state,
    target,
    heroPhysicalAttackRaw(state,hero,target),
    hero.id,
    "physical",
  );
  if (dealt > 0 && hero.stats.lifeSteal > 0) {
    healHero(state, hero, dealt * hero.stats.lifeSteal);
  }
  hero.attackCooldown = effectiveAttackInterval(
    hero.stats.attackInterval,
    hero.statuses,
  );
};

const performCreepAttack = (
  state: GameState,
  creep: CreepState,
  target: TargetableEntity,
): void => {
  if (creep.attackCooldown > 0 || !target.alive) return;
  emit(state, {
    type: "attack", sourceId: creep.id, targetId: target.id,
    sourcePosition: cloneVec(creep.position), targetPosition: cloneVec(target.position),
    sourceTeam: creep.team, attackStyle: creep.creepType === "melee" ? "melee" : creep.creepType === "siege" ? "siege" : "arrow",
  });
  const siegeBuildingMultiplier =
    creep.creepType === "siege" &&
    (target.kind === "tower" || target.kind === "core")
      ? 1.8
      : 1;
  const structureMultiplier =
    target.kind === "tower" || target.kind === "core"
      ? lateGameSiegeMultiplier(state.time)
      : 1;
  applyDamage(
    state,
    target,
    creep.attackDamage * siegeBuildingMultiplier * structureMultiplier,
    creep.id,
    "physical",
  );
  creep.attackCooldown = creep.attackInterval;
};

const performTowerAttack = (
  state: GameState,
  tower: TowerState,
  target: TargetableEntity,
): void => {
  if (tower.attackCooldown > 0 || !target.alive) return;
  emit(state, {
    type: "attack", sourceId: tower.id, targetId: target.id,
    sourcePosition: cloneVec(tower.position), targetPosition: cloneVec(target.position),
    sourceTeam: tower.team, attackStyle: "tower",
  });
  applyDamage(
    state,
    target,
    tower.attackDamage,
    tower.id,
    "physical",
  );
  tower.attackCooldown = tower.attackInterval;
};

const updateStatuses = (
  statuses: StatusEffect[],
  dt: number,
): StatusEffect[] => {
  for (const status of statuses) status.remaining -= dt;
  return statuses.filter(
    (status) => status.remaining > 0 && status.magnitude > 0,
  );
};

const updateHeroTimersAndRegen = (
  state: GameState,
  hero: HeroState,
  dt: number,
): void => {
  if (!hero.alive) {
    hero.respawnRemaining = Math.max(0, hero.respawnRemaining - dt);
    if (hero.respawnRemaining <= 0 && state.status === "playing") {
      hero.alive = true;
      if (hero.id === state.playerHeroId) {
        state.playerDeathSource = null;
        state.playerLastDamage = null;
      }
      hero.position = cloneVec(hero.spawnPosition);
      hero.health = hero.stats.maxHealth;
      hero.mana = hero.stats.maxMana;
      hero.statuses = [];
      hero.attackCooldown = 0;
      hero.cooldowns = emptyCooldowns();
      hero.aiState = hero.isPlayer ? "farm" : "shopping";
      hero.aiDecisionRemaining = hero.isPlayer ? Number.POSITIVE_INFINITY : 0;
      emit(state, { type: "respawn", heroId: hero.id });
    }
    return;
  }

  hero.attackCooldown = Math.max(0, hero.attackCooldown - dt);
  for (const slot of ABILITY_SLOTS) {
    hero.cooldowns[slot] = Math.max(0, hero.cooldowns[slot] - dt);
  }
  hero.statuses = updateStatuses(hero.statuses, dt);
  hero.damageCredits = hero.damageCredits.filter(
    (credit) => state.time - credit.at <= RECENT_DAMAGE_SECONDS,
  );

  const atFountain =
    distance(hero.position, CORE_POSITIONS[hero.team]) <= SHOP_RADIUS;
  const healthRegen =
    hero.stats.healthRegen +
    (atFountain ? hero.stats.maxHealth * 0.1 : 0);
  const manaRegen =
    hero.stats.manaRegen +
    (atFountain ? hero.stats.maxMana * 0.13 : 0);
  hero.health = Math.min(
    hero.stats.maxHealth,
    hero.health + healthRegen * dt,
  );
  hero.mana = Math.min(hero.stats.maxMana, hero.mana + manaRegen * dt);
};

/** Ranged AI may use otherwise idle cooldown time for a short safe back-step.
 * Keep the actual attack order and remain inside native reach; do not alter
 * ready shots, movement speed, player controls, or high-priority orders. */
const tryAIKiteStep = (state: GameState, hero: HeroState, target: TargetableEntity, dt: number): void => {
  if (hero.isPlayer || hero.aiState !== "fight" || hero.heroClass === "guardian" ||
      hero.attackCooldown <= 0 || hero.health / hero.stats.maxHealth < 0.3 ||
      target.kind !== "hero" || target.stats.attackRange > 120) return;
  const separation = distance(hero.position, target.position);
  const ownReach = hero.stats.attackRange + hero.radius + target.radius;
  const enemyReach = target.stats.attackRange + hero.radius + target.radius;
  const desiredGap = Math.min(ownReach - 40, enemyReach + 85);
  if (separation >= desiredGap || desiredGap <= enemyReach) return;
  const home = CORE_POSITIONS[hero.team];
  const away = normalize(separation > 0.001 ? subtract(hero.position, target.position) : subtract(home, hero.position));
  const travel = Math.min(desiredGap - separation, effectiveMoveSpeed(hero.stats.moveSpeed, hero.statuses) * dt);
  if (travel <= 0) return;
  const next = clampPosition(add(hero.position, scale(away, travel)));
  // Do not skirt the melee target by moving toward the enemy base, out of
  // our own attack reach, or into another visible hostile unit's hit radius.
  if (distance(next, target.position) <= separation || distance(next, target.position) > ownReach - 40 ||
      distance(next, home) > distance(hero.position, home) + 0.000001) return;
  for (const tower of state.towers) {
    if (!tower.alive || tower.team === hero.team) continue;
    const reach = tower.attackRange + hero.radius;
    const before = distance(hero.position, tower.position), after = distance(next, tower.position);
    if (after <= reach && after < before) return;
  }
  for (const enemy of state.heroes) {
    if (!enemy.alive || enemy.team === hero.team || enemy.id === target.id) continue;
    const reach = enemy.stats.attackRange + enemy.radius + hero.radius + 32;
    const before = distance(hero.position, enemy.position), after = distance(next, enemy.position);
    if (after <= reach && after < before) return;
  }
  hero.position = next;
};

const updateHeroOrder = (
  state: GameState,
  hero: HeroState,
  dt: number,
): void => {
  if (!hero.alive || isStunned(hero)) return;

  // Ground attack-move retains its destination while engaging enemies
  // already in actual attack range. It deliberately does not pursue beyond
  // attack range, so a retreating target cannot drag the hero off-course.
  // Hold shares exact target legality and normal attack cadence, but never
  // moves even if the target dies or leaves range. Explicit orders replace it.
  if (hero.order.type === "hold" || (hero.order.type === "attackMove" && hero.order.destination)) {
    const legal = (entity: TargetableEntity): boolean =>
      entity.alive && entity.team !== hero.team &&
      !(entity.kind === "core" && entity.shielded) &&
      inAttackRange(hero.position, hero.stats.attackRange, entity, hero.radius);
    const previous = findEntity(state, hero.order.targetId);
    const target = previous && legal(previous)
      ? previous
      : nearestEntity(hero.position, enemyEntities(state, hero.team).filter(legal));
    if (target) {
      hero.order.targetId = target.id;
      performHeroAttack(state, hero, target);
      return;
    }
    delete hero.order.targetId;
    if (hero.order.type === "hold" || !hero.order.destination) return;
    const movement = moveToward(
      hero.position,
      hero.order.destination,
      effectiveMoveSpeed(hero.stats.moveSpeed, hero.statuses) * dt,
    );
    hero.position = clampPosition(movement.position);
    if (movement.arrived) hero.order = { type: "idle" };
    return;
  }

  if (hero.order.type === "move" && hero.order.destination) {
    const result = moveToward(
      hero.position,
      hero.order.destination,
      effectiveMoveSpeed(hero.stats.moveSpeed, hero.statuses) * dt,
    );
    hero.position = clampPosition(result.position);
    if (result.arrived) hero.order = { type: "idle" };
    return;
  }

  if (hero.order.type !== "attack") return;
  const target = findEntity(state, hero.order.targetId);
  if (!target || !target.alive || target.team === hero.team) {
    hero.order = { type: "idle" };
    return;
  }
  if (target.kind === "core" && target.shielded) {
    const enemyTower = nearestEntity(
      hero.position,
      state.towers.filter(
        (tower) => tower.alive && tower.team !== hero.team,
      ),
      850,
    );
    if (enemyTower) hero.order = { type: "attack", targetId: enemyTower.id };
    else hero.order = { type: "idle" };
    return;
  }

  if (
    inAttackRange(
      hero.position,
      hero.stats.attackRange,
      target,
      hero.radius,
    )
  ) {
    // A ready attack always wins. The back-step uses only a cooldown tick.
    if (hero.attackCooldown > 0) tryAIKiteStep(state, hero, target, dt);
    else performHeroAttack(state, hero, target);
  } else {
    const stoppingDistance =
      hero.stats.attackRange + hero.radius + target.radius - 8;
    const separation = distance(hero.position, target.position);
    const desiredTravel = Math.max(0, separation - stoppingDistance);
    const result = moveToward(
      hero.position,
      target.position,
      Math.min(
        desiredTravel,
        effectiveMoveSpeed(hero.stats.moveSpeed, hero.statuses) * dt,
      ),
    );
    hero.position = clampPosition(result.position);
  }
};

const selectCreepTarget = (
  state: GameState,
  creep: CreepState,
): TargetableEntity | undefined => {
  const enemies = enemyEntities(state, creep.team).filter((entity) => {
    if (entity.kind === "core" && entity.shielded) return false;
    return (
      distance(creep.position, entity.position) <=
      creep.aggroRange + entity.radius
    );
  });

  if (creep.creepType === "siege") {
    const building = nearestEntity(
      creep.position,
      enemies.filter(
        (entity): entity is TowerState | CoreState =>
          entity.kind === "tower" || entity.kind === "core",
      ),
    );
    if (building) return building;
  }

  const enemyCreep = nearestEntity(
    creep.position,
    enemies.filter(
      (entity): entity is CreepState => entity.kind === "creep",
    ),
  );
  if (enemyCreep) return enemyCreep;
  const enemyHero = nearestEntity(
    creep.position,
    enemies.filter(
      (entity): entity is HeroState => entity.kind === "hero",
    ),
  );
  if (enemyHero) return enemyHero;
  return nearestEntity(
    creep.position,
    enemies.filter(
      (entity): entity is TowerState | CoreState =>
        entity.kind === "tower" || entity.kind === "core",
    ),
  );
};

const updateCreep = (
  state: GameState,
  creep: CreepState,
  dt: number,
): void => {
  if (!creep.alive) return;
  creep.attackCooldown = Math.max(0, creep.attackCooldown - dt);
  creep.statuses = updateStatuses(creep.statuses, dt);
  if (
    creep.statuses.some(
      (status) => status.type === "stun" && status.remaining > 0,
    )
  ) {
    return;
  }
  let target = findEntity(state, creep.targetId);
  if (
    !target ||
    !target.alive ||
    target.team === creep.team ||
    (target.kind === "core" && target.shielded) ||
    distance(creep.position, target.position) >
      creep.aggroRange * 1.65 + target.radius
  ) {
    target = selectCreepTarget(state, creep);
    creep.targetId = target?.id;
  }

  if (target) {
    if (
      inAttackRange(
        creep.position,
        creep.attackRange,
        target,
        creep.radius,
      )
    ) {
      performCreepAttack(state, creep, target);
      return;
    }
    const result = moveToward(
      creep.position,
      target.position,
      effectiveMoveSpeed(creep.moveSpeed, creep.statuses) * dt,
    );
    creep.position = clampPosition(result.position);
    return;
  }

  const waypoint = creep.path[creep.pathIndex];
  if (!waypoint) {
    const enemyCore = state.cores.find(
      (core) =>
        core.team !== creep.team && core.alive && !core.shielded,
    );
    if (enemyCore) creep.targetId = enemyCore.id;
    return;
  }
  const result = moveToward(
    creep.position,
    waypoint,
    effectiveMoveSpeed(creep.moveSpeed, creep.statuses) * dt,
  );
  creep.position = clampPosition(result.position);
  if (result.arrived) creep.pathIndex += 1;
};

/** Tower attack checks the target's collision radius, not the tower's. */
const towerTargetValid = (tower: TowerState, target: TargetableEntity | undefined): target is TargetableEntity =>
  !!target && target.alive && target.team !== tower.team &&
  distance(tower.position, target.position) <= tower.attackRange + target.radius;

const selectTowerTarget = (
  state: GameState,
  tower: TowerState,
): TargetableEntity | undefined => {
  const inRange = [...state.creeps, ...state.heroes].filter(
    (entity) => towerTargetValid(tower, entity),
  );
  const creep = nearestEntity(
    tower.position,
    inRange.filter(
      (entity): entity is CreepState => entity.kind === "creep",
    ),
  );
  return creep ?? nearestEntity(tower.position, inRange);
};

export interface PlayerTowerThreat {
  towerId:EntityId;
  centerRange:number;
  centerDistance:number;
  inRange:boolean;
  targetLocked:boolean;
  playerLocked:boolean;
  predictedPlayerTarget:boolean;
  targetKind:TargetableEntity["kind"]|null;
  cooldown:number;
}

/** Read-only, instantaneous view of actual targeting rules. A newly
 * predicted target may change before the next simulation tick. */
export function previewEnemyTowerThreat(state:GameState,towerId:EntityId):PlayerTowerThreat|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  const tower=state.towers.find(t=>t.id===towerId);
  if(state.status!=="playing"||!hero?.alive||!tower?.alive||tower.team===hero.team)return null;
  const previous=findEntity(state,tower.targetId);
  const valid=towerTargetValid(tower,previous);
  const target=valid?previous:selectTowerTarget(state,tower);
  return {towerId,centerRange:tower.attackRange+hero.radius,centerDistance:distance(tower.position,hero.position),
    inRange:towerTargetValid(tower,hero),targetLocked:valid,playerLocked:valid&&previous.id===hero.id,
    predictedPlayerTarget:!valid&&target?.id===hero.id,targetKind:target?.kind??null,cooldown:Math.max(0,tower.attackCooldown)};
}

/** Only the local player's current tower exposure, strongest warning first. */
export function playerTowerThreat(state:GameState):PlayerTowerThreat|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing")return null;
  return state.towers.filter(t=>t.alive&&towerTargetValid(t,hero)).map(t=>previewEnemyTowerThreat(state,t.id)!)
    .sort((a,b)=>Number(b.playerLocked)-Number(a.playerLocked)||Number(b.predictedPlayerTarget)-Number(a.predictedPlayerTarget)||
      a.centerDistance-b.centerDistance||a.towerId.localeCompare(b.towerId))[0]??null;
}

const updateTower = (
  state: GameState,
  tower: TowerState,
  dt: number,
): void => {
  if (!tower.alive) return;
  tower.attackCooldown = Math.max(0, tower.attackCooldown - dt);
  let target = findEntity(state, tower.targetId);
  if (!towerTargetValid(tower, target)) {
    target = selectTowerTarget(state, tower);
    tower.targetId = target?.id;
  }
  if (target) performTowerAttack(state, tower, target);
};

const abilityTargetPosition = (
  state: GameState,
  hero: HeroState,
  target: Vec2 | EntityId | undefined,
): Vec2 | undefined => {
  if (typeof target === "string") return findEntity(state, target)?.position;
  return target ? clampPosition(target) : cloneVec(hero.position);
};

const abilityUnitTarget = (
  state: GameState,
  hero: HeroState,
  target: Vec2 | EntityId | undefined,
): HeroState | CreepState | undefined => {
  if (typeof target === "string") {
    const entity = findEntity(state, target);
    if (
      entity &&
      (entity.kind === "hero" || entity.kind === "creep") &&
      entity.alive &&
      entity.team !== hero.team
    ) {
      return entity;
    }
    return undefined;
  }
  if (target) {
    return nearestEntity(
      target,
      enemyUnits(state, hero.team),
      90,
    );
  }
  return undefined;
};

const enemiesInRadius = (
  state: GameState,
  team: Team,
  position: Vec2,
  radius: number,
): Array<HeroState | CreepState> =>
  enemyUnits(state, team).filter(
    (entity) =>
      distance(position, entity.position) <= radius + entity.radius,
  );

const pointToSegmentDistance = (
  point: Vec2,
  start: Vec2,
  end: Vec2,
): number => {
  const segment = subtract(end, start);
  const segmentLengthSquared =
    segment.x * segment.x + segment.y * segment.y;
  if (segmentLengthSquared <= 0.00001) return distance(point, start);
  const offset = subtract(point, start);
  const projection = clamp(
    (offset.x * segment.x + offset.y * segment.y) /
      segmentLengthSquared,
    0,
    1,
  );
  return distance(point, add(start, scale(segment, projection)));
};

export const scaleAbilityDamage = (
  hero: HeroState,
  ability: AbilityDefinition,
): number =>
  ability.damage +
  hero.stats.spellPower * (ability.slot === "R" ? 1.35 : 0.8) +
  (hero.level - 1) * (ability.slot === "R" ? 10 : 5);

const validateAbilityTarget = (
  state: GameState,
  hero: HeroState,
  ability: AbilityDefinition,
  target: Vec2 | EntityId | undefined,
): { position?: Vec2; unit?: HeroState | CreepState; reason?: string } => {
  if (ability.targetMode === "self") return { position: hero.position };
  if (ability.targetMode === "unit") {
    const unit = abilityUnitTarget(state, hero, target);
    if (!unit) return { reason: "需要选择一个敌方单位" };
    if (distance(hero.position, unit.position) > ability.range + unit.radius) {
      return { unit, position: unit.position, reason: "目标超出施法距离" };
    }
    return { unit, position: unit.position };
  }
  const position = abilityTargetPosition(state, hero, target);
  if (!position) return { reason: "需要选择目标位置" };
  if (distance(hero.position, position) > ability.range + 0.01) {
    return { position, reason: "目标位置超出施法距离" };
  }
  return { position };
};

const abilityRayEnd = (hero: HeroState, position: Vec2, range: number): Vec2 =>
  add(hero.position, scale(normalize(subtract(position, hero.position)), range));

const abilityUnavailableReason = (state: GameState, hero: HeroState, slot: AbilitySlot): string | undefined => {
  if (state.status !== "playing") return "比赛已经结束";
  if (!hero.alive) return "英雄尚未复活";
  if (isStunned(hero)) return "英雄正在被控制";
  const ability = HERO_CLASSES[hero.heroClass].abilities[slot];
  if (hero.cooldowns[slot] > 0) return "技能尚未冷却";
  if (hero.mana < ability.manaCost) return "法力不足";
  return undefined;
};

export type PlayerAbilityReadinessStatus="ready"|"ended"|"dead"|"stunned"|"cooldown"|"mana"|"unavailable";
export interface PlayerAbilityReadiness {
  status:PlayerAbilityReadinessStatus;
  ready:boolean;
  reason?:string;
  manaCost:number;
  manaShortage:number;
  cooldown:number;
  stunRemaining:number;
}

/** Resource/cooldown availability only. Selecting and validating a particular
 * target remains the original native cast/preview operation. */
export function previewPlayerAbilityReadiness(state:GameState,slot:AbilitySlot):PlayerAbilityReadiness|null{
  const hero=playerHero(state);
  if(!hero||!ABILITY_SLOTS.includes(slot))return null;
  const ability=HERO_CLASSES[hero.heroClass].abilities[slot];
  const reason=abilityUnavailableReason(state,hero,slot);
  const reasonStatus:Record<string,PlayerAbilityReadinessStatus>={
    "比赛已经结束":"ended","英雄尚未复活":"dead","英雄正在被控制":"stunned","技能尚未冷却":"cooldown","法力不足":"mana",
  };
  return {status:reason?reasonStatus[reason]??"unavailable":"ready",ready:!reason,reason,
    manaCost:ability.manaCost,manaShortage:Math.max(0,ability.manaCost-hero.mana),cooldown:hero.cooldowns[slot],stunRemaining:heroStunRemaining(hero)};
}

export interface PlayerAbilityPreview {
  valid: boolean;
  reason?: string;
  position?: Vec2;
  targetId?: EntityId;
  targetRadius?: number;
  /** Point-target range, or exact center range for a selected enemy unit. */
  range: number;
  radius: number;
  beamEnd?: Vec2;
}

/** Read-only preview; use the identical target validation, resources and
 * trajectory geometry as the native cast. Never convert an illegal click
 * into a legal projected cast or spend mana during targeting. */
export function previewPlayerAbility(
  state: GameState, slot: AbilitySlot, target?: Vec2 | EntityId,
): PlayerAbilityPreview | null {
  const hero = playerHero(state);
  if (!hero || !ABILITY_SLOTS.includes(slot)) return null;
  const ability = HERO_CLASSES[hero.heroClass].abilities[slot];
  const unavailable = abilityUnavailableReason(state, hero, slot);
  const invalidPoint = typeof target === "object" && (!Number.isFinite(target.x) || !Number.isFinite(target.y));
  const validation = invalidPoint ? { reason: "技能目标位置无效" } : validateAbilityTarget(state, hero, ability, target);
  const reason = (invalidPoint ? validation.reason : unavailable) ?? validation.reason ??
    (!validation.position ? "无效的技能目标" : undefined);
  return {
    valid: !reason, reason,
    position: validation.position ? cloneVec(validation.position) : undefined,
    targetId: validation.unit?.id, targetRadius: validation.unit?.radius,
    range: ability.range + (validation.unit?.radius ?? 0), radius: ability.radius,
    beamEnd: !reason && validation.position && hero.heroClass === "ranger" && slot === "Q"
      ? abilityRayEnd(hero, validation.position, ability.range) : undefined,
  };
}

/** Current hit geometry for instantaneous player area/ray skills only.
 * This never settles damage, reveals a future position or predicts a
 * delayed effect. The HUD additionally filters against actual visible
 * canvas centers; rendering does not call this per frame. */
export type InstantAbilityTarget={id:EntityId;kind:"hero"|"creep";position:Vec2};
export function currentInstantAbilityTargets(
  state:GameState,slot:AbilitySlot,preview:PlayerAbilityPreview|null,
):InstantAbilityTarget[]|null{
  const hero=playerHero(state);
  if(!hero?.alive||state.status!=="playing"||!preview?.valid||!preview.position)return null;
  const ability=HERO_CLASSES[hero.heroClass].abilities[slot];
  let targets: Array<HeroState|CreepState>;
  if(hero.heroClass==="ranger"&&slot==="Q"){
    if(!preview.beamEnd)return null;
    const end=preview.beamEnd;
    targets=enemyUnits(state,hero.team).filter(enemy=>
      pointToSegmentDistance(enemy.position,hero.position,end)<=ability.radius+enemy.radius);
  }else if((hero.heroClass==="guardian"&&(slot==="Q"||slot==="R"))||
           ((hero.heroClass==="ranger"||hero.heroClass==="arcanist")&&slot==="W")){
    targets=enemiesInRadius(state,hero.team,preview.position,ability.radius);
  }else return null;
  return targets.map(enemy=>({id:enemy.id,kind:enemy.kind,position:cloneVec(enemy.position)}));
}

const executeAbility = (
  state: GameState,
  hero: HeroState,
  slot: AbilitySlot,
  ability: AbilityDefinition,
  position: Vec2,
  unit?: HeroState | CreepState,
): void => {
  const damage = scaleAbilityDamage(hero, ability);

  if (hero.heroClass === "guardian") {
    if (slot === "Q") {
      for (const enemy of enemiesInRadius(
        state,
        hero.team,
        position,
        ability.radius,
      )) {
        applyDamage(state, enemy, damage, hero.id, "physical");
      }
    } else if (slot === "W") {
      addStatus(hero.statuses, {
        type: "shield",
        remaining: ability.duration ?? 5,
        magnitude: 180 + hero.level * 18 + hero.stats.spellPower,
        sourceId: hero.id,
      });
    } else if (slot === "E") {
      healHero(state, hero, 115 + hero.level * 14 + hero.stats.spellPower);
      addStatus(hero.statuses, {
        type: "move-speed",
        remaining: ability.duration ?? 4,
        magnitude: 0.24,
        sourceId: hero.id,
      });
    } else {
      for (const enemy of enemiesInRadius(
        state,
        hero.team,
        position,
        ability.radius,
      )) {
        applyDamage(state, enemy, damage, hero.id, "magic");
        if (enemy.kind === "hero" && enemy.alive) {
          addStatus(enemy.statuses, {
            type: "stun",
            remaining: ability.duration ?? 1.5,
            magnitude: 1,
            sourceId: hero.id,
          });
        } else if (enemy.kind === "creep" && enemy.alive) {
          addStatus(enemy.statuses, {
            type: "stun",
            remaining: ability.duration ?? 1.5,
            magnitude: 1,
            sourceId: hero.id,
          });
        }
      }
    }
    return;
  }

  if (hero.heroClass === "ranger") {
    if (slot === "Q") {
      const end = abilityRayEnd(hero, position, ability.range);
      for (const enemy of enemyUnits(state, hero.team)) {
        if (
          pointToSegmentDistance(enemy.position, hero.position, end) <=
          ability.radius + enemy.radius
        ) {
          applyDamage(state, enemy, damage, hero.id, "physical");
        }
      }
    } else if (slot === "W") {
      for (const enemy of enemiesInRadius(
        state,
        hero.team,
        position,
        ability.radius,
      )) {
        applyDamage(state, enemy, damage, hero.id, "physical");
        if (enemy.alive) {
          addStatus(enemy.statuses, {
            type: "slow",
            remaining: ability.duration ?? 3,
            magnitude: 0.3,
            sourceId: hero.id,
          });
        }
      }
    } else if (slot === "E") {
      hero.position = clampPosition(position);
      hero.order = { type: "idle" };
    } else {
      addStatus(hero.statuses, {
        type: "attack-speed",
        remaining: ability.duration ?? 7,
        magnitude: 0.75,
        sourceId: hero.id,
      });
    }
    return;
  }

  if (slot === "Q" && unit) {
    applyDamage(state, unit, damage, hero.id, "magic");
  } else if (slot === "W") {
    for (const enemy of enemiesInRadius(
      state,
      hero.team,
      position,
      ability.radius,
    )) {
      applyDamage(state, enemy, damage, hero.id, "magic");
      if (enemy.alive) {
        addStatus(enemy.statuses, {
          type: "slow",
          remaining: ability.duration ?? 3.5,
          magnitude: 0.38,
          sourceId: hero.id,
        });
      }
    }
  } else if (slot === "E") {
    hero.position = clampPosition(position);
    hero.order = { type: "idle" };
  } else if (slot === "R") {
    const effect: ScheduledEffect = {
      id: nextId(state, "effect-meteor"),
      kind: "meteor",
      executeAt: state.time + (ability.delay ?? 1),
      sourceId: hero.id,
      sourceTeam: hero.team,
      position: cloneVec(position),
      radius: ability.radius,
      damage,
      stunDuration: ability.duration ?? 1.25,
    };
    state.scheduledEffects.push(effect);
  }
};

const castAbilityForHero = (
  state: GameState,
  hero: HeroState,
  slot: AbilitySlot,
  target?: Vec2 | EntityId,
): CommandResult => {
  const unavailable = abilityUnavailableReason(state, hero, slot);
  if (unavailable) return { ok: false, reason: unavailable };
  const ability = HERO_CLASSES[hero.heroClass].abilities[slot];
  const validation = validateAbilityTarget(
    state,
    hero,
    ability,
    target,
  );
  if (validation.reason || !validation.position) {
    return {
      ok: false,
      reason: validation.reason ?? "无效的技能目标",
    };
  }

  hero.mana -= ability.manaCost;
  hero.cooldowns[slot] = ability.cooldown;
  emit(state, {
    type: "cast",
    heroId: hero.id,
    slot,
    abilityName: ability.name,
    targetId: validation.unit?.id,
    position: cloneVec(validation.position),
    sourcePosition: cloneVec(hero.position),
    sourceTeam: hero.team,
    heroClass: hero.heroClass,
  });
  executeAbility(
    state,
    hero,
    slot,
    ability,
    validation.position,
    validation.unit,
  );
  return { ok: true };
};

const processScheduledEffects = (state: GameState): void => {
  const remaining: ScheduledEffect[] = [];
  for (const effect of state.scheduledEffects) {
    if (effect.executeAt > state.time) {
      remaining.push(effect);
      continue;
    }
    emit(state, {
      type: "abilityImpact",
      sourceId: effect.sourceId,
      abilityName: "星陨",
      position: cloneVec(effect.position),
      sourceTeam: effect.sourceTeam,
      radius: effect.radius,
    });
    for (const enemy of enemiesInRadius(
      state,
      effect.sourceTeam,
      effect.position,
      effect.radius,
    )) {
      applyDamage(
        state,
        enemy,
        effect.damage,
        effect.sourceId,
        "magic",
      );
      if (enemy.alive) {
        addStatus(enemy.statuses, {
          type: "stun",
          remaining: effect.stunDuration,
          magnitude: 1,
          sourceId: effect.sourceId,
        });
      }
    }
  }
  state.scheduledEffects = remaining;
};

const heroPower = (hero: HeroState): number => {
  const healthRatio = hero.health / hero.stats.maxHealth;
  return (
    (hero.stats.maxHealth * 0.12 +
      hero.stats.attackDamage * 3 +
      hero.stats.armor * 8 +
      hero.level * 25) *
    (0.35 + healthRatio * 0.65)
  );
};

const localHeroPower = (
  state: GameState,
  team: Team,
  position: Vec2,
  radius: number,
): number =>
  state.heroes
    .filter(
      (hero) =>
        hero.alive &&
        hero.team === team &&
        distance(hero.position, position) <= radius,
    )
    .reduce((sum, hero) => sum + heroPower(hero), 0);

const moveOrder = (hero: HeroState, destination: Vec2): void => {
  hero.order = {
    type: "move",
    destination: clampPosition(destination),
  };
};

const attackOrder = (hero: HeroState, target: TargetableEntity): void => {
  hero.order = { type: "attack", targetId: target.id };
};

const purchaseEligibility = (
  state: GameState,
  hero: HeroState,
  itemId: ShopItemId,
): CommandResult => {
  if (state.status !== "playing") {
    return { ok: false, reason: "比赛已经结束" };
  }
  if (!Object.hasOwn(SHOP_ITEMS, itemId)) {
    return { ok: false, reason: "未知物品" };
  }
  const item = SHOP_ITEMS[itemId];
  if (!hero.alive) return { ok: false, reason: "死亡时无法购物" };
  if (distance(hero.position, CORE_POSITIONS[hero.team]) > SHOP_RADIUS) {
    return { ok: false, reason: "必须在己方基地商店范围内购买" };
  }
  if (hero.gold < item.cost) return { ok: false, reason: "金币不足" };
  if (!item.consumable && hero.inventory.length >= MAX_INVENTORY_SLOTS) {
    return { ok: false, reason: "物品栏已满" };
  }

  return { ok: true };
};

const buyItemForHero = (
  state: GameState,
  hero: HeroState,
  itemId: ShopItemId,
): CommandResult => {
  const eligible = purchaseEligibility(state, hero, itemId);
  if (!eligible.ok) return eligible;
  const item = SHOP_ITEMS[itemId];
  hero.gold -= item.cost;
  if (item.consumable === "heal") {
    healHero(state, hero, item.consumableAmount ?? 0);
  } else {
    hero.inventory.push(item.id);
    refreshHeroStats(hero, true);
  }
  emit(state, {
    type: "purchase",
    heroId: hero.id,
    itemId,
    cost: item.cost,
  });
  return { ok: true };
};

const tryAIShopping = (state: GameState, hero: HeroState): boolean => {
  if (distance(hero.position, CORE_POSITIONS[hero.team]) > SHOP_RADIUS) {
    return false;
  }
  const build = HERO_CLASSES[hero.heroClass].itemBuild;
  const itemId = build.find(
    (candidate) =>
      !hero.inventory.includes(candidate) &&
      SHOP_ITEMS[candidate].cost <= hero.gold,
  );
  if (itemId) {
    buyItemForHero(state, hero, itemId);
    return true;
  }
  if (
    hero.health / hero.stats.maxHealth < 0.58 &&
    hero.gold >= SHOP_ITEMS.renewal_tonic.cost
  ) {
    buyItemForHero(state, hero, "renewal_tonic");
    return true;
  }
  return false;
};

const laneDirectionTarget = (hero: HeroState): Vec2 => {
  const path = getPathForTeam(hero.lane, hero.team);
  const progressIndex = Math.min(
    path.length - 1,
    2 + Math.floor(hero.level / 2),
  );
  return path[progressIndex];
};

const threatenedTower = (
  state: GameState,
  hero: HeroState,
): TowerState | undefined =>
  nearestEntity(
    hero.position,
    state.towers.filter(
      (tower) =>
        tower.alive &&
        tower.team === hero.team &&
        tower.lane === hero.lane &&
        enemyUnits(state, hero.team).some(
          (enemy) => distance(enemy.position, tower.position) <= 520,
        ),
    ),
    1400,
  );

const enemyNearCore = (
  state: GameState,
  hero: HeroState,
): HeroState | CreepState | undefined =>
  nearestEntity(
    CORE_POSITIONS[hero.team],
    enemyUnits(state, hero.team),
    700,
  );

/** Intercept only a real, immediately hittable attacker of our exposed core.
 * This is a local late-game exception to forced siege, not a team-wide recall. */
const localCoreAttacker = (state:GameState,hero:HeroState):HeroState|CreepState|undefined => {
  const core=state.cores.find(candidate=>candidate.alive&&candidate.team===hero.team&&!candidate.shielded);
  if(!core)return undefined;
  return nearestEntity(hero.position,enemyUnits(state,hero.team).filter(enemy=>{
    const targetingCore=enemy.kind==="hero"?enemy.order.type==="attack"&&enemy.order.targetId===core.id:enemy.targetId===core.id;
    const enemyRange=enemy.kind==="hero"?enemy.stats.attackRange:enemy.attackRange;
    return targetingCore&&inAttackRange(enemy.position,enemyRange,core,enemy.radius)&&
      inAttackRange(hero.position,hero.stats.attackRange,enemy,hero.radius);
  }));
};

const alliedCreepNear = (
  state: GameState,
  hero: HeroState,
  position: Vec2,
  radius: number,
): boolean =>
  state.creeps.some(
    (creep) =>
      creep.alive &&
      creep.team === hero.team &&
      creep.lane === hero.lane &&
      distance(creep.position, position) <= radius,
  );

/** Normal-fight Arcanist Q may finish a currently legal enemy hero rather
 * than a nonlethal original target. Native settlement and attack order
 * remain unchanged; no predicted future movement or damage. */
const arcanistLethalQTarget=(state:GameState,hero:HeroState,target:HeroState):HeroState|undefined=>{
  if(hero.isPlayer||hero.heroClass!=="arcanist"||hero.aiState!=="fight"||state.time<240||!target.alive)return undefined;
  const ability=HERO_CLASSES.arcanist.abilities.Q;
  if(abilityUnavailableReason(state,hero,"Q")||validateAbilityTarget(state,hero,ability,target.id).reason)return undefined;
  const raw=scaleAbilityDamage(hero,ability)*.82;
  const hit=(e:HeroState)=>Math.max(0,raw-e.statuses.filter(s=>s.type==="shield").reduce((sum,s)=>sum+s.magnitude,0));
  if(hit(target)>=target.health)return undefined;
  return nearestEntity(hero.position,state.heroes.filter(e=>e.alive&&e.team!==hero.team&&e.id!==target.id&&
    !validateAbilityTarget(state,hero,ability,e.id).reason&&hit(e)>=e.health));
};

const tryAICast = (
  state: GameState,
  hero: HeroState,
  target: HeroState,
): boolean => {
  const targetPosition = cloneVec(target.position);
  const healthRatio = hero.health / hero.stats.maxHealth;
  // Preserve priority order, but an unavailable/ineligible ability does not
  // consume the decision. Native casting validates range, mana, cooldown and
  // stun; only one actual successful cast is allowed per AI decision.
  const cast = (slot: AbilitySlot, destination?: Vec2 | EntityId): boolean =>
    castAbilityForHero(state, hero, slot, destination).ok;

  if (hero.heroClass === "guardian") {
    if (healthRatio < 0.48 && hero.cooldowns.W <= 0 && cast("W")) return true;
    if (
      enemiesInRadius(state, hero.team, targetPosition, 220).length >= 2 &&
      hero.cooldowns.R <= 0 && cast("R", targetPosition)
    ) return true;
    if (hero.cooldowns.Q <= 0 && cast("Q", targetPosition)) return true;
    if (healthRatio < 0.7 && hero.cooldowns.E <= 0 && cast("E")) return true;
    return false;
  }

  if (hero.heroClass === "ranger") {
    if (hero.cooldowns.R <= 0 && distance(hero.position, target.position) < 460 && cast("R")) return true;
    if (
      enemiesInRadius(state, hero.team, targetPosition, 185).length >= 2 &&
      hero.cooldowns.W <= 0 && cast("W", targetPosition)
    ) return true;
    if (hero.cooldowns.Q <= 0 && cast("Q", targetPosition)) return true;
    return false;
  }

  if (
    enemiesInRadius(state, hero.team, targetPosition, 240).length >= 2 &&
    hero.cooldowns.R <= 0 && cast("R", targetPosition)
  ) return true;
  if (hero.cooldowns.W <= 0 && cast("W", targetPosition)) return true;
  if (hero.cooldowns.Q <= 0) {
    const alternative=arcanistLethalQTarget(state,hero,target);
    if(alternative&&cast("Q",alternative.id))return true;
    if(cast("Q",target.id))return true;
  }
  return false;
};

const tryAIEscapeAbility = (
  state: GameState,
  hero: HeroState,
): boolean => {
  if (
    (hero.heroClass === "ranger" || hero.heroClass === "arcanist") &&
    hero.cooldowns.E <= 0
  ) {
    const homeDirection = normalize(
      subtract(CORE_POSITIONS[hero.team], hero.position),
    );
    const range =
      HERO_CLASSES[hero.heroClass].abilities.E.range * 0.95;
    return castAbilityForHero(
      state,
      hero,
      "E",
      clampPosition(add(hero.position, scale(homeDirection, range))),
    ).ok;
  }
  if (hero.heroClass === "guardian") {
    // The shield still takes priority in a critical retreat. If unavailable
    // (cooldown, mana, native legality), a real self-heal and speed boost can
    // save the same retreat without replacing its destination or casting twice.
    if (hero.cooldowns.W <= 0 && castAbilityForHero(state, hero, "W").ok) return true;
    if (hero.cooldowns.E <= 0 && castAbilityForHero(state, hero, "E").ok) return true;
  }
  return false;
};

const setAIState = (hero: HeroState, aiState: AIState): void => {
  hero.aiState = aiState;
};

const tryLocalCoreDefense = (state:GameState,hero:HeroState):boolean => {
  const threat=localCoreAttacker(state,hero);
  if(!threat)return false;
  setAIState(hero,"defend-core");
  if(threat.kind==="hero")tryAICast(state,hero,threat);
  // Hold uses the actual native attack range and cooldown and never chases.
  // Re-evaluate on the next standard AI decision, preserving remote siege.
  hero.order={type:"hold",targetId:threat.id};
  return true;
};

/** Briefly drop an actual tower lock onto an already in-range friendly
 * creep, without abandoning the midgame push or chasing other enemies. */
const tryTowerAggroHandoff = (state:GameState,hero:HeroState,tower:TowerState):boolean => {
  if(state.time<540||state.time>=720||hero.health/hero.stats.maxHealth>0.55||
     tower.targetId!==hero.id||!towerTargetValid(tower,hero))return false;
  if(!state.creeps.some(creep=>creep.team===hero.team&&towerTargetValid(tower,creep)))return false;
  const retreatDirection=normalize(subtract(hero.position,tower.position));
  const reach=tower.attackRange+hero.radius;
  const destination=clampPosition(add(tower.position,scale(retreatDirection,reach+18)));
  const home=CORE_POSITIONS[hero.team];
  // Only a real exit that moves toward safety. Do not run deeper into
  // another hostile tower's range or toward the enemy base.
  if(distance(destination,tower.position)<=reach||
     distance(destination,home)>=distance(hero.position,home))return false;
  if(state.towers.some(other=>other.alive&&other.team!==hero.team&&other.id!==tower.id&&
    distance(destination,other.position)<=other.attackRange+hero.radius&&
    distance(destination,other.position)<distance(hero.position,other.position)))return false;
  moveOrder(hero,destination);
  return true;
};

const updateAI = (state: GameState, hero: HeroState): void => {
  if (!hero.alive || hero.isPlayer || isStunned(hero)) return;

  tryAIShopping(state, hero);
  const healthRatio = hero.health / hero.stats.maxHealth;
  // A hero already disengaging must heal past a separate recovery
  // threshold. Crossing 30% for a single regen tick is not a safe re-entry.
  // A healthy hero that was not retreating keeps the original 30% threshold.
  if (healthRatio < 0.3 || (hero.aiState === "retreat" && healthRatio < 0.65)) {
    setAIState(hero, "retreat");
    if (healthRatio < 0.2) tryAIEscapeAbility(state, hero);
    moveOrder(hero, CORE_POSITIONS[hero.team]);
    return;
  }

  // Once a match reaches the mid/late game, healthy AI heroes value closing
  // objectives above another low-impact skirmish. This prevents symmetrical
  // 5v5 states from oscillating around lanes for an hour while still requiring
  // creeps to support tower pushes.
  const assaultCore = state.cores.find(
    (core) => core.alive && core.team !== hero.team && !core.shielded,
  );
  if (state.time >= 720 && assaultCore) {
    if(tryLocalCoreDefense(state,hero))return;
    setAIState(hero, "push");
    attackOrder(hero, assaultCore);
    return;
  }
  if (state.time >= 540) {
    const assaultTower = nearestEntity(
      hero.position,
      state.towers.filter(
        (tower) =>
          tower.alive &&
          tower.team !== hero.team &&
          tower.lane === hero.lane &&
          alliedCreepNear(state, hero, tower.position, 650),
      ),
    );
    if (assaultTower) {
      setAIState(hero, "push");
      if(tryTowerAggroHandoff(state,hero,assaultTower))return;
      attackOrder(hero, assaultTower);
      return;
    }
  }

  const coreThreat = enemyNearCore(state, hero);
  if (coreThreat) {
    setAIState(hero, "defend-core");
    if (coreThreat.kind === "hero") tryAICast(state, hero, coreThreat);
    attackOrder(hero, coreThreat);
    return;
  }

  const tower = threatenedTower(state, hero);
  if (tower) {
    const threat = nearestEntity(
      tower.position,
      enemyUnits(state, hero.team),
      600,
    );
    if (threat) {
      setAIState(hero, "defend-lane");
      if (threat.kind === "hero") tryAICast(state, hero, threat);
      attackOrder(hero, threat);
      return;
    }
  }

  const nearbyEnemyHero = nearestEntity(
    hero.position,
    state.heroes.filter(
      (candidate) => candidate.alive && candidate.team !== hero.team,
    ),
    620,
  );
  if (nearbyEnemyHero) {
    const friendlyPower = localHeroPower(
      state,
      hero.team,
      hero.position,
      650,
    );
    const hostilePower = localHeroPower(
      state,
      oppositeTeam(hero.team),
      hero.position,
      650,
    );
    if (friendlyPower >= hostilePower * 0.82) {
      setAIState(hero, "fight");
      tryAICast(state, hero, nearbyEnemyHero);
      attackOrder(hero, nearbyEnemyHero);
      return;
    }
    setAIState(hero, "retreat");
    moveOrder(hero, CORE_POSITIONS[hero.team]);
    return;
  }

  const enemyCore = state.cores.find(
    (core) => core.alive && core.team !== hero.team,
  );
  if (
    enemyCore &&
    !enemyCore.shielded &&
    (alliedCreepNear(state, hero, enemyCore.position, 850) ||
      state.time >= 900)
  ) {
    setAIState(hero, "push");
    attackOrder(hero, enemyCore);
    return;
  }

  const laneEnemies = state.creeps.filter(
    (creep) => creep.alive && creep.team !== hero.team && creep.lane === hero.lane,
  );
  // Ordinary attack damage settles immediately. Prefer an actual in-range
  // last hit after armor; do not chase hypothetical last hits beyond reach.
  // Fight, defense, retreat and siege decisions above still take precedence.
  const nearbyEnemyCreep =
    nearestEntity(hero.position, laneEnemies.filter(
      (creep) =>
        inAttackRange(hero.position, hero.stats.attackRange, creep, hero.radius) &&
        damageAfterArmor(heroPhysicalAttackRaw(state, hero, creep), creep.armor) >= creep.health,
    )) ?? nearestEntity(hero.position, laneEnemies, 450);
  if (nearbyEnemyCreep) {
    setAIState(hero, "farm");
    attackOrder(hero, nearbyEnemyCreep);
    return;
  }

  const enemyTower = nearestEntity(
    hero.position,
    state.towers.filter(
      (candidate) =>
        candidate.alive &&
        candidate.team !== hero.team &&
        candidate.lane === hero.lane,
    ),
    680,
  );
  if (
    enemyTower &&
    alliedCreepNear(state, hero, enemyTower.position, 470)
  ) {
    setAIState(hero, "push");
    attackOrder(hero, enemyTower);
    return;
  }

  setAIState(hero, "push");
  const alliedFront = nearestEntity(
    laneDirectionTarget(hero),
    state.creeps.filter(
      (creep) =>
        creep.alive &&
        creep.team === hero.team &&
        creep.lane === hero.lane,
    ),
    950,
  );
  moveOrder(
    hero,
    alliedFront?.position ?? laneDirectionTarget(hero),
  );
};

const updateAIControllers = (
  state: GameState,
  dt: number,
): void => {
  for (const hero of state.heroes) {
    if (hero.isPlayer || !hero.alive) continue;
    hero.aiDecisionRemaining -= dt;
    if (hero.aiDecisionRemaining <= 0) {
      updateAI(state, hero);
      hero.aiDecisionRemaining = 0.18 + nextRandom(state) * 0.16;
    }
  }
};

const fixedTick = (state: GameState, dt: number): void => {
  if (state.status !== "playing") return;
  state.tick += 1;
  state.time += dt;

  while (state.time + 0.000001 >= state.nextWaveAt) {
    spawnWave(state);
    state.nextWaveAt += WAVE_INTERVAL_SECONDS;
  }

  state.passiveGoldAccumulator += dt * PASSIVE_GOLD_PER_SECOND;
  if (state.passiveGoldAccumulator >= 1) {
    const wholeGold = Math.floor(state.passiveGoldAccumulator);
    state.passiveGoldAccumulator -= wholeGold;
    for (const hero of state.heroes) hero.gold += wholeGold;
  }

  processScheduledEffects(state);
  for (const hero of state.heroes) {
    updateHeroTimersAndRegen(state, hero, dt);
  }
  updateAIControllers(state, dt);
  for (const hero of state.heroes) updateHeroOrder(state, hero, dt);
  for (const creep of state.creeps) updateCreep(state, creep, dt);
  for (const tower of state.towers) updateTower(state, tower, dt);

  state.creeps = state.creeps.filter((creep) => creep.alive);
};

/**
 * Adds real elapsed time to the simulation and consumes it in deterministic
 * 1/30 second ticks. The supplied state is mutated and returned for convenient
 * use with refs or external stores.
 */
export function stepGame(state: GameState, dtSeconds: number): GameState {
  if (!Number.isFinite(dtSeconds) || dtSeconds <= 0) return state;
  if (state.status !== "playing") return state;
  state.accumulator += Math.min(dtSeconds, 1);
  while (
    state.accumulator + 0.0000001 >= FIXED_STEP_SECONDS &&
    state.status === "playing"
  ) {
    fixedTick(state, FIXED_STEP_SECONDS);
    state.accumulator -= FIXED_STEP_SECONDS;
  }
  if (state.accumulator < 0.0000001) state.accumulator = 0;
  return state;
}

const reject = (
  state: GameState,
  command: PlayerCommand["type"],
  reason: string,
): CommandResult => {
  emit(state, { type: "commandRejected", command, reason });
  return { ok: false, reason };
};

const playerHero = (state: GameState): HeroState | undefined =>
  state.heroes.find((hero) => hero.id === state.playerHeroId);

export interface PlayerShopView {
  status: "unavailable" | "dead" | "out-of-range" | "in-range";
  distanceOutside: number;
}

/** Read-only player shop access, using the same base and radius as settlement. */
export function previewPlayerShop(state: GameState): PlayerShopView {
  const hero = playerHero(state);
  if (!hero || state.status !== "playing") return { status: "unavailable", distanceOutside: 0 };
  if (!hero.alive) return { status: "dead", distanceOutside: 0 };
  const outside = Math.max(0, distance(hero.position, CORE_POSITIONS[hero.team]) - SHOP_RADIUS);
  return { status: outside > 0 ? "out-of-range" : "in-range", distanceOutside: outside };
}

/** Exact eligibility; this creates neither a rejection event nor a purchase. */
export function previewPlayerPurchase(state: GameState, itemId: ShopItemId): CommandResult {
  const hero = playerHero(state);
  return hero ? purchaseEligibility(state, hero, itemId) : { ok: false, reason: "找不到玩家英雄" };
}

export interface PlayerItemEffect {
  kind:"equipment"|"heal";
  eligibility:CommandResult;
  statsBefore:HeroStats;
  statsAfter:HeroStats;
  healthBefore:number;
  healthAfter:number;
  healthGain:number;
  manaBefore:number;
  manaAfter:number;
  manaGain:number;
}

/** Project a purchase without spending anything or emitting events. Equipment
 * uses the exact same stat-refresh routine as settlement on a private shallow
 * copy; only inventory, stats, health and mana can change on that copy.
 * A full inventory cannot create a hypothetical seventh equipment slot.
 * Range/gold restrictions still show a hypothetical effect, labelled as such. */
export function previewPlayerItemEffect(state:GameState,itemId:ShopItemId):PlayerItemEffect|null{
  const hero=playerHero(state);
  if(!hero?.alive||state.status!=="playing"||!Object.hasOwn(SHOP_ITEMS,itemId))return null;
  const item=SHOP_ITEMS[itemId];
  if(!item.consumable&&hero.inventory.length>=MAX_INVENTORY_SLOTS)return null;
  const eligibility=purchaseEligibility(state,hero,itemId),statsBefore=copyStats(hero.stats);
  const projected:HeroState={...hero,stats:copyStats(hero.stats),inventory:[...hero.inventory]};
  if(item.consumable==="heal")projected.health+=healingAmount(hero,item.consumableAmount??0);
  else{
    projected.inventory.push(item.id);
    refreshHeroStats(projected,true);
  }
  return {kind:item.consumable==="heal"?"heal":"equipment",eligibility,statsBefore,statsAfter:projected.stats,
    healthBefore:hero.health,healthAfter:projected.health,healthGain:projected.health-hero.health,
    manaBefore:hero.mana,manaAfter:projected.mana,manaGain:projected.mana-hero.mana};
}

/** Explicit ordinary movement command; does not teleport, auto-buy or change camera. */
export function returnPlayerToShop(state: GameState): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "move", "找不到玩家英雄");
  return issueMove(state, CORE_POSITIONS[hero.team]);
}

export function issueMove(
  state: GameState,
  position: Vec2,
): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "move", "找不到玩家英雄");
  if (state.status !== "playing") {
    return reject(state, "move", "比赛已经结束");
  }
  if (!hero.alive) return reject(state, "move", "英雄尚未复活");
  if (!Number.isFinite(position.x) || !Number.isFinite(position.y)) {
    return reject(state, "move", "移动位置无效");
  }
  moveOrder(hero, position);
  return { ok: true };
}

export function issueAttackMove(state:GameState,position:Vec2):CommandResult {
  const hero=playerHero(state);
  if(!hero)return reject(state,"attackMove","找不到玩家英雄");
  if(state.status!=="playing")return reject(state,"attackMove","比赛已经结束");
  if(!hero.alive)return reject(state,"attackMove","英雄尚未复活");
  if(!Number.isFinite(position.x)||!Number.isFinite(position.y))
    return reject(state,"attackMove","攻击移动位置无效");
  hero.order={type:"attackMove",destination:clampPosition(position)};
  return {ok:true};
}

export function issueAttack(
  state: GameState,
  targetId: EntityId,
): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "attack", "找不到玩家英雄");
  if (state.status !== "playing") {
    return reject(state, "attack", "比赛已经结束");
  }
  if (!hero.alive) return reject(state, "attack", "英雄尚未复活");
  const target = findEntity(state, targetId);
  if (!target || !target.alive || target.team === hero.team) {
    return reject(state, "attack", "攻击目标无效");
  }
  if (target.kind === "core" && target.shielded) {
    return reject(state, "attack", "核心仍受内塔护盾保护");
  }
  attackOrder(hero, target);
  return { ok: true };
}

export function castAbility(
  state: GameState,
  slot: AbilitySlot,
  target?: Vec2 | EntityId,
): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "cast", "找不到玩家英雄");
  if (
    typeof target === "object" &&
    (!Number.isFinite(target.x) || !Number.isFinite(target.y))
  ) {
    return reject(state, "cast", "技能目标位置无效");
  }
  if (!ABILITY_SLOTS.includes(slot)) {
    return reject(state, "cast", "未知技能");
  }
  const result = castAbilityForHero(state, hero, slot, target);
  if (!result.ok) {
    return reject(state, "cast", result.reason ?? "技能施放失败");
  }
  return result;
}

export function buyItem(
  state: GameState,
  itemId: ShopItemId,
): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "buy", "找不到玩家英雄");
  const result = buyItemForHero(state, hero, itemId);
  if (!result.ok) {
    return reject(state, "buy", result.reason ?? "购买失败");
  }
  return result;
}

export function stopHero(state: GameState): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "stop", "找不到玩家英雄");
  if (state.status !== "playing") {
    return reject(state, "stop", "比赛已经结束");
  }
  if (!hero.alive) return reject(state, "stop", "英雄尚未复活");
  hero.order = { type: "idle" };
  return { ok: true };
}

/** Hold is persistent until an explicit new order, death or mobility cast. */
export function holdPosition(state: GameState): CommandResult {
  const hero = playerHero(state);
  if (!hero) return reject(state, "hold", "找不到玩家英雄");
  if (state.status !== "playing") return reject(state, "hold", "比赛已经结束");
  if (!hero.alive) return reject(state, "hold", "英雄尚未复活");
  // Retain a previously acquired hold target on repeated H; a new hold cancels
  // pursuit and any attack-move destination before the next simulation tick.
  if (hero.order.type !== "hold") hero.order = { type: "hold" };
  return { ok: true };
}

export function applyPlayerCommand(
  state: GameState,
  command: PlayerCommand,
): CommandResult {
  switch (command.type) {
    case "move":
      return issueMove(state, command.position);
    case "attack":
      return issueAttack(state, command.targetId);
    case "attackMove":
      return issueAttackMove(state, command.position);
    case "cast":
      return castAbility(state, command.slot, command.target);
    case "buy":
      return buyItem(state, command.itemId);
    case "stop":
      return stopHero(state);
    case "hold":
      return holdPosition(state);
  }
}

export function drainEvents(state: GameState): GameEvent[] {
  return state.events.splice(0, state.events.length);
}
