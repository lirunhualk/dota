export type EntityId = string;
export type Seed = number | string;

export type Team = "verdant" | "ember";
export type Lane = "top" | "mid" | "bottom";
export type HeroClass = "guardian" | "ranger" | "arcanist";
export type AbilitySlot = "Q" | "W" | "E" | "R";
export type ShopItemId =
  | "ironwood_blade"
  | "watchers_plate"
  | "wind_boots"
  | "sage_orb"
  | "blood_fang"
  | "swift_gloves"
  | "renewal_tonic"
  | "wayfarer_stone";

export interface Vec2 {
  x: number;
  y: number;
}

export interface HeroStats {
  maxHealth: number;
  maxMana: number;
  attackDamage: number;
  armor: number;
  moveSpeed: number;
  attackRange: number;
  attackInterval: number;
  spellPower: number;
  lifeSteal: number;
  healthRegen: number;
  manaRegen: number;
}

export interface ItemBonuses {
  maxHealth?: number;
  maxMana?: number;
  attackDamage?: number;
  armor?: number;
  moveSpeed?: number;
  attackSpeed?: number;
  spellPower?: number;
  lifeSteal?: number;
}

export interface ShopItemDefinition {
  id: ShopItemId;
  name: string;
  description: string;
  cost: number;
  bonuses: ItemBonuses;
  consumable?: "heal";
  consumableAmount?: number;
}

export type AbilityTargetMode = "self" | "point" | "unit";

export interface AbilityDefinition {
  slot: AbilitySlot;
  name: string;
  description: string;
  targetMode: AbilityTargetMode;
  manaCost: number;
  cooldown: number;
  range: number;
  radius: number;
  damage: number;
  duration?: number;
  delay?: number;
}

export interface HeroClassDefinition {
  id: HeroClass;
  name: string;
  baseStats: HeroStats;
  abilities: Record<AbilitySlot, AbilityDefinition>;
  itemBuild: ShopItemId[];
}

export type UnitOrderType = "idle" | "move" | "attack" | "attackMove" | "hold";
export type AimMode = AbilitySlot | "attackMove" | "moveTarget";

export interface UnitOrder {
  type: UnitOrderType;
  destination?: Vec2;
  targetId?: EntityId;
}

export type AIState =
  | "dead"
  | "shopping"
  | "retreat"
  | "defend-core"
  | "defend-lane"
  | "fight"
  | "push"
  | "farm";

export type StatusEffectType =
  | "shield"
  | "stun"
  | "slow"
  | "move-speed"
  | "attack-speed";

export interface StatusEffect {
  type: StatusEffectType;
  remaining: number;
  magnitude: number;
  sourceId: EntityId;
}

export interface DamageCredit {
  heroId: EntityId;
  at: number;
}

export interface HeroState {
  id: EntityId;
  kind: "hero";
  name: string;
  team: Team;
  lane: Lane;
  heroClass: HeroClass;
  isPlayer: boolean;
  position: Vec2;
  spawnPosition: Vec2;
  radius: number;
  alive: boolean;
  health: number;
  mana: number;
  stats: HeroStats;
  level: number;
  xp: number;
  xpToNext: number;
  gold: number;
  inventory: ShopItemId[];
  cooldowns: Record<AbilitySlot, number>;
  attackCooldown: number;
  respawnRemaining: number;
  order: UnitOrder;
  aiState: AIState;
  aiDecisionRemaining: number;
  statuses: StatusEffect[];
  damageCredits: DamageCredit[];
  kills: number;
  deaths: number;
  assists: number;
  heroDamage: number;
  buildingDamage: number;
  lastHitCount: number;
}

export type CreepType = "melee" | "ranged" | "siege";

export interface CreepState {
  id: EntityId;
  kind: "creep";
  team: Team;
  lane: Lane;
  creepType: CreepType;
  position: Vec2;
  radius: number;
  alive: boolean;
  health: number;
  maxHealth: number;
  attackDamage: number;
  armor: number;
  moveSpeed: number;
  attackRange: number;
  attackInterval: number;
  attackCooldown: number;
  aggroRange: number;
  path: Vec2[];
  pathIndex: number;
  targetId?: EntityId;
  goldReward: number;
  xpReward: number;
  statuses: StatusEffect[];
}

export interface TowerState {
  id: EntityId;
  kind: "tower";
  team: Team;
  lane: Lane;
  tier: 1 | 2;
  position: Vec2;
  radius: number;
  alive: boolean;
  health: number;
  maxHealth: number;
  attackDamage: number;
  armor: number;
  attackRange: number;
  attackInterval: number;
  attackCooldown: number;
  targetId?: EntityId;
}

export interface CoreState {
  id: EntityId;
  kind: "core";
  team: Team;
  position: Vec2;
  radius: number;
  alive: boolean;
  shielded: boolean;
  health: number;
  maxHealth: number;
  armor: number;
}

export type TargetableEntity =
  | HeroState
  | CreepState
  | TowerState
  | CoreState;

export interface ScheduledEffect {
  id: EntityId;
  kind: "meteor";
  executeAt: number;
  sourceId: EntityId;
  sourceTeam: Team;
  position: Vec2;
  radius: number;
  damage: number;
  stunDuration: number;
}

export type GameStatus = "playing" | "victory" | "defeat";

interface EventBase {
  at: number;
  tick: number;
}

export type GameEvent =
  | (EventBase & {
      type: "spawn";
      entityId: EntityId;
      entityKind: "hero" | "creep" | "tower" | "core";
      team: Team;
    })
  | (EventBase & {
      type: "attack";
      sourceId: EntityId;
      targetId: EntityId;
      sourcePosition: Vec2;
      targetPosition: Vec2;
      sourceTeam: Team;
      attackStyle: "melee" | "arrow" | "orb" | "siege" | "tower";
    })
  | (EventBase & {
      type: "damage";
      sourceId?: EntityId;
      targetId: EntityId;
      amount: number;
      damageType: "physical" | "magic" | "pure";
      targetPosition: Vec2;
      targetRadius: number;
    })
  | (EventBase & {
      type: "heal";
      targetId: EntityId;
      amount: number;
    })
  | (EventBase & {
      type: "death";
      entityId: EntityId;
      killerId?: EntityId;
      entityKind: "hero" | "creep" | "tower" | "core";
    })
  | (EventBase & {
      type: "respawn";
      heroId: EntityId;
    })
  | (EventBase & {
      type: "cast";
      heroId: EntityId;
      slot: AbilitySlot;
      abilityName: string;
      targetId?: EntityId;
      position: Vec2;
      sourcePosition: Vec2;
      sourceTeam: Team;
      heroClass: HeroClass;
    })
  | (EventBase & {
      type: "abilityImpact";
      sourceId: EntityId;
      abilityName: string;
      position: Vec2;
      radius: number;
      sourceTeam: Team;
    })
  | (EventBase & {
      type: "purchase";
      heroId: EntityId;
      itemId: ShopItemId;
      cost: number;
    })
  | (EventBase & {
      type: "levelUp";
      heroId: EntityId;
      level: number;
    })
  | (EventBase & {
      type: "wave";
      waveNumber: number;
    })
  | (EventBase & {
      type: "towerDestroyed";
      towerId: EntityId;
      team: Team;
      lane: Lane;
      tier: 1 | 2;
    })
  | (EventBase & {
      type: "coreExposed";
      coreId: EntityId;
      team: Team;
    })
  | (EventBase & {
      type: "gameOver";
      winner: Team;
    })
  | (EventBase & {
      type: "commandRejected";
      command: PlayerCommand["type"];
      reason: string;
    });

export interface PlayerHitReceipt {
  source: string;
  healthLost: number;
  at: number;
}

export interface GameState {
  seed: number;
  rngState: number;
  serial: number;
  tick: number;
  time: number;
  accumulator: number;
  status: GameStatus;
  winner: Team | null;
  playerHeroId: EntityId;
  /** Human-only readout, captured at lethal settlement and cleared on respawn. */
  playerDeathSource: string | null;
  /** Most recent positive nonlethal player health loss, from actual settlement. */
  playerLastDamage: PlayerHitReceipt | null;
  waveNumber: number;
  nextWaveAt: number;
  passiveGoldAccumulator: number;
  heroes: HeroState[];
  creeps: CreepState[];
  towers: TowerState[];
  cores: CoreState[];
  scheduledEffects: ScheduledEffect[];
  events: GameEvent[];
}

export type PlayerCommand =
  | { type: "move"; position: Vec2 }
  | { type: "attackMove"; position: Vec2 }
  | { type: "attack"; targetId: EntityId }
  | {
      type: "cast";
      slot: AbilitySlot;
      target?: Vec2 | EntityId;
    }
  | { type: "buy"; itemId: ShopItemId }
  | { type: "stop" }
  | { type: "hold" };

export interface CommandResult {
  ok: boolean;
  reason?: string;
}
