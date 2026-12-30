import type {
  CreepType,
  HeroClass,
  HeroClassDefinition,
  HeroStats,
  Lane,
  ShopItemDefinition,
  ShopItemId,
  Team,
  Vec2,
} from "./types";

export const FIXED_STEP_SECONDS = 1 / 30;
export const MAP_WIDTH = 3200;
export const MAP_HEIGHT = 2200;
export const WAVE_INTERVAL_SECONDS = 20;
// The native spawn rule and the read-only upcoming-wave cue share this predicate.
export const waveHasSiege = (waveNumber:number):boolean => waveNumber % 3 === 0;
export const SHOP_RADIUS = 360;
export const XP_SHARE_RADIUS = 650;
export const PASSIVE_GOLD_PER_SECOND = 3;
export const MAX_INVENTORY_SLOTS = 6;

export const TEAMS: readonly Team[] = ["verdant", "ember"];
export const LANES: readonly Lane[] = ["top", "mid", "bottom"];
export const ABILITY_SLOTS = ["Q", "W", "E", "R"] as const;

export const TEAM_SPAWNS: Record<Team, Vec2> = {
  verdant: { x: 310, y: 1900 },
  ember: { x: 2890, y: 300 },
};

export const CORE_POSITIONS: Record<Team, Vec2> = {
  verdant: { x: 245, y: 1970 },
  ember: { x: 2955, y: 230 },
};

/**
 * Paths are authored from Verdant to Ember. Ember creeps use a reversed copy.
 * They are intentionally original rather than a trace of an existing MOBA map.
 */
export const LANE_PATHS: Record<Lane, readonly Vec2[]> = {
  top: [
    { x: 390, y: 1770 },
    { x: 430, y: 1420 },
    { x: 450, y: 950 },
    { x: 520, y: 510 },
    { x: 1050, y: 350 },
    { x: 1870, y: 310 },
    { x: 2540, y: 330 },
    { x: 2810, y: 430 },
  ],
  mid: [
    { x: 420, y: 1780 },
    { x: 760, y: 1540 },
    { x: 1110, y: 1300 },
    { x: 1600, y: 1090 },
    { x: 2070, y: 820 },
    { x: 2500, y: 540 },
    { x: 2800, y: 410 },
  ],
  bottom: [
    { x: 420, y: 1800 },
    { x: 800, y: 1890 },
    { x: 1370, y: 1920 },
    { x: 2130, y: 1880 },
    { x: 2630, y: 1660 },
    { x: 2780, y: 1160 },
    { x: 2800, y: 420 },
  ],
};

export interface TowerPlacement {
  position: Vec2;
  tier: 1 | 2;
}

export const TOWER_PLACEMENTS: Record<
  Team,
  Record<Lane, readonly TowerPlacement[]>
> = {
  verdant: {
    top: [
      { position: { x: 455, y: 920 }, tier: 1 },
      { position: { x: 425, y: 1490 }, tier: 2 },
    ],
    mid: [
      { position: { x: 1120, y: 1300 }, tier: 1 },
      { position: { x: 680, y: 1590 }, tier: 2 },
    ],
    bottom: [
      { position: { x: 1380, y: 1920 }, tier: 1 },
      { position: { x: 720, y: 1870 }, tier: 2 },
    ],
  },
  ember: {
    top: [
      { position: { x: 1880, y: 310 }, tier: 1 },
      { position: { x: 2570, y: 345 }, tier: 2 },
    ],
    mid: [
      { position: { x: 2080, y: 815 }, tier: 1 },
      { position: { x: 2530, y: 520 }, tier: 2 },
    ],
    bottom: [
      { position: { x: 2635, y: 1650 }, tier: 1 },
      { position: { x: 2790, y: 1030 }, tier: 2 },
    ],
  },
};

export const TOWER_STATS = {
  1: {
    maxHealth: 2200,
    armor: 12,
    attackDamage: 105,
    attackRange: 430,
    attackInterval: 1.05,
  },
  2: {
    maxHealth: 3000,
    armor: 16,
    attackDamage: 135,
    attackRange: 450,
    attackInterval: 0.95,
  },
} as const;

export const CORE_STATS = {
  maxHealth: 6500,
  armor: 20,
} as const;

export interface CreepDefinition {
  maxHealth: number;
  attackDamage: number;
  armor: number;
  moveSpeed: number;
  attackRange: number;
  attackInterval: number;
  aggroRange: number;
  goldReward: number;
  xpReward: number;
  radius: number;
}

export const CREEP_CONFIGS: Record<CreepType, CreepDefinition> = {
  melee: {
    maxHealth: 390,
    attackDamage: 24,
    armor: 2,
    moveSpeed: 118,
    attackRange: 32,
    attackInterval: 1.2,
    aggroRange: 235,
    goldReward: 35,
    xpReward: 34,
    radius: 16,
  },
  ranged: {
    maxHealth: 275,
    attackDamage: 31,
    armor: 0,
    moveSpeed: 112,
    attackRange: 235,
    attackInterval: 1.45,
    aggroRange: 285,
    goldReward: 43,
    xpReward: 42,
    radius: 14,
  },
  siege: {
    maxHealth: 650,
    attackDamage: 62,
    armor: 5,
    moveSpeed: 88,
    attackRange: 285,
    attackInterval: 1.8,
    aggroRange: 320,
    goldReward: 68,
    xpReward: 62,
    radius: 20,
  },
};

const base = (
  maxHealth: number,
  maxMana: number,
  attackDamage: number,
  armor: number,
  moveSpeed: number,
  attackRange: number,
  attackInterval: number,
  spellPower: number,
): HeroStats => ({
  maxHealth,
  maxMana,
  attackDamage,
  armor,
  moveSpeed,
  attackRange,
  attackInterval,
  spellPower,
  lifeSteal: 0,
  healthRegen: 2,
  manaRegen: 1.4,
});

export const HERO_CLASSES: Record<HeroClass, HeroClassDefinition> = {
  guardian: {
    id: "guardian",
    name: "守卫者",
    baseStats: base(840, 330, 58, 6, 205, 58, 1.25, 0),
    itemBuild: [
      "watchers_plate",
      "wind_boots",
      "ironwood_blade",
      "blood_fang",
      "swift_gloves",
      "wayfarer_stone",
    ],
    abilities: {
      Q: {
        slot: "Q",
        name: "裂地斩",
        description: "斩击目标区域，对小范围敌人造成伤害。",
        targetMode: "point",
        manaCost: 60,
        cooldown: 5,
        range: 260,
        radius: 125,
        damage: 105,
      },
      W: {
        slot: "W",
        name: "磐石护盾",
        description: "获得一个持续数秒的伤害护盾。",
        targetMode: "self",
        manaCost: 75,
        cooldown: 10,
        range: 0,
        radius: 0,
        damage: 0,
        duration: 5,
      },
      E: {
        slot: "E",
        name: "战意怒吼",
        description: "回复生命并短暂提高移动速度。",
        targetMode: "self",
        manaCost: 70,
        cooldown: 12,
        range: 0,
        radius: 0,
        damage: 0,
        duration: 4,
      },
      R: {
        slot: "R",
        name: "山崩震击",
        description: "重击目标区域，伤害并眩晕敌人。",
        targetMode: "point",
        manaCost: 125,
        cooldown: 32,
        range: 430,
        radius: 235,
        damage: 230,
        duration: 1.5,
      },
    },
  },
  ranger: {
    id: "ranger",
    name: "游侠",
    baseStats: base(660, 420, 54, 3.5, 225, 310, 1.08, 0),
    itemBuild: [
      "wind_boots",
      "swift_gloves",
      "ironwood_blade",
      "blood_fang",
      "watchers_plate",
      "wayfarer_stone",
    ],
    abilities: {
      Q: {
        slot: "Q",
        name: "贯风箭",
        description: "向目标方向射出穿透箭矢。",
        targetMode: "point",
        manaCost: 55,
        cooldown: 5.5,
        range: 720,
        radius: 55,
        damage: 115,
      },
      W: {
        slot: "W",
        name: "箭雨",
        description: "攻击目标区域并使敌人减速。",
        targetMode: "point",
        manaCost: 85,
        cooldown: 9,
        range: 620,
        radius: 190,
        damage: 95,
        duration: 3,
      },
      E: {
        slot: "E",
        name: "疾影翻滚",
        description: "朝目标方向快速位移。",
        targetMode: "point",
        manaCost: 45,
        cooldown: 8,
        range: 300,
        radius: 0,
        damage: 0,
      },
      R: {
        slot: "R",
        name: "猎手专注",
        description: "数秒内显著提高攻击速度。",
        targetMode: "self",
        manaCost: 110,
        cooldown: 30,
        range: 0,
        radius: 0,
        damage: 0,
        duration: 7,
      },
    },
  },
  arcanist: {
    id: "arcanist",
    name: "秘术师",
    baseStats: base(610, 590, 46, 2.5, 215, 285, 1.35, 22),
    itemBuild: [
      "sage_orb",
      "wind_boots",
      "watchers_plate",
      "swift_gloves",
      "ironwood_blade",
      "wayfarer_stone",
    ],
    abilities: {
      Q: {
        slot: "Q",
        name: "奥术弹",
        description: "对一个敌方单位造成魔法伤害。",
        targetMode: "unit",
        manaCost: 65,
        cooldown: 4.5,
        range: 560,
        radius: 0,
        damage: 125,
      },
      W: {
        slot: "W",
        name: "霜冻领域",
        description: "伤害目标区域并使敌人减速。",
        targetMode: "point",
        manaCost: 90,
        cooldown: 9,
        range: 610,
        radius: 205,
        damage: 105,
        duration: 3.5,
      },
      E: {
        slot: "E",
        name: "相位跃迁",
        description: "瞬移到附近目标位置。",
        targetMode: "point",
        manaCost: 70,
        cooldown: 11,
        range: 360,
        radius: 0,
        damage: 0,
      },
      R: {
        slot: "R",
        name: "星陨",
        description: "短暂延迟后轰击目标区域，造成伤害和眩晕。",
        targetMode: "point",
        manaCost: 150,
        cooldown: 38,
        range: 720,
        radius: 245,
        damage: 285,
        duration: 1.25,
        delay: 1,
      },
    },
  },
};

export const SHOP_ITEMS: Record<ShopItemId, ShopItemDefinition> = {
  ironwood_blade: {
    id: "ironwood_blade",
    name: "铁木战刃",
    description: "提高攻击力。",
    cost: 420,
    bonuses: { attackDamage: 18 },
  },
  watchers_plate: {
    id: "watchers_plate",
    name: "守望护甲",
    description: "提高生命与护甲。",
    cost: 560,
    bonuses: { maxHealth: 180, armor: 4 },
  },
  wind_boots: {
    id: "wind_boots",
    name: "疾风长靴",
    description: "提高移动速度。",
    cost: 480,
    bonuses: { moveSpeed: 34 },
  },
  sage_orb: {
    id: "sage_orb",
    name: "智者法珠",
    description: "提高法力与技能强度。",
    cost: 620,
    bonuses: { maxMana: 180, spellPower: 24 },
  },
  blood_fang: {
    id: "blood_fang",
    name: "吸血獠牙",
    description: "提高攻击力并获得普攻吸血。",
    cost: 760,
    bonuses: { attackDamage: 12, lifeSteal: 0.12 },
  },
  swift_gloves: {
    id: "swift_gloves",
    name: "迅捷手套",
    description: "提高攻击速度。",
    cost: 510,
    bonuses: { attackSpeed: 0.22 },
  },
  renewal_tonic: {
    id: "renewal_tonic",
    name: "再生药剂",
    description: "购买后立即恢复 300 点生命，不占物品栏。",
    cost: 125,
    bonuses: {},
    consumable: "heal",
    consumableAmount: 300,
  },
  wayfarer_stone: {
    id: "wayfarer_stone",
    name: "远行符石",
    description: "昂贵的综合型后期装备。",
    cost: 1450,
    bonuses: {
      maxHealth: 240,
      maxMana: 150,
      attackDamage: 20,
      armor: 3,
      moveSpeed: 18,
      attackSpeed: 0.12,
      spellPower: 16,
    },
  },
};

export const HERO_NAMES: Record<Team, readonly string[]> = {
  verdant: ["青岚", "岩卫", "白羽", "灵杉", "晨星"],
  ember: ["赤烬", "灰锋", "暮弦", "炎咒", "黑曜"],
};

