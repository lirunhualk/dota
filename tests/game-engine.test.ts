import assert from "node:assert/strict";
import test from "node:test";

import {
  CORE_POSITIONS,
  FIXED_STEP_SECONDS,
  HERO_CLASSES,
  LANES,
  MAP_HEIGHT,
  MAP_WIDTH,
  SHOP_ITEMS,
  buyItem,
  castAbility,
  createGameState,
  drainEvents,
  issueAttack,
  issueMove,
  stepGame,
  type GameState,
  type HeroState,
  type Team,
  type Vec2,
} from "../app/game/engine";

const TICKS_PER_SECOND = Math.round(1 / FIXED_STEP_SECONDS);

function advanceTicks(state: GameState, tickCount: number): void {
  for (let tick = 0; tick < tickCount; tick += 1) {
    stepGame(state, FIXED_STEP_SECONDS);
  }
}

function advanceSeconds(state: GameState, seconds: number): void {
  advanceTicks(state, Math.ceil(seconds / FIXED_STEP_SECONDS));
}

function distance(a: Vec2, b: Vec2): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function playerHero(state: GameState): HeroState {
  const hero = state.heroes.find(
    (candidate) => candidate.id === state.playerHeroId,
  );
  assert.ok(hero, "the player hero must exist");
  return hero;
}

function assertFiniteWorldState(state: GameState): void {
  assert.ok(Number.isFinite(state.time));
  assert.ok(Number.isFinite(state.accumulator));
  assert.ok(Number.isFinite(state.rngState));

  for (const entity of [
    ...state.heroes,
    ...state.creeps,
    ...state.towers,
    ...state.cores,
  ]) {
    assert.ok(Number.isFinite(entity.position.x), `${entity.id} x is finite`);
    assert.ok(Number.isFinite(entity.position.y), `${entity.id} y is finite`);
    assert.ok(entity.position.x >= 0 && entity.position.x <= MAP_WIDTH);
    assert.ok(entity.position.y >= 0 && entity.position.y <= MAP_HEIGHT);
    assert.ok(Number.isFinite(entity.health), `${entity.id} health is finite`);
    assert.ok(entity.health >= 0, `${entity.id} health is non-negative`);
  }

  for (const hero of state.heroes) {
    assert.ok(Number.isFinite(hero.mana), `${hero.id} mana is finite`);
    assert.ok(Number.isFinite(hero.gold), `${hero.id} gold is finite`);
    assert.ok(hero.mana >= 0 && hero.mana <= hero.stats.maxMana);
    assert.ok(hero.health <= hero.stats.maxHealth);
    assert.ok(hero.inventory.length <= 6);
    if (!hero.isPlayer) {
      assert.ok(
        Number.isFinite(hero.aiDecisionRemaining),
        `${hero.id} AI decision timer is finite`,
      );
    }
  }
}

test("creates exactly one player, nine AI heroes, and a complete 5v5 map", () => {
  const state = createGameState("ranger", "opening-roster");

  assert.equal(state.heroes.length, 10);
  assert.equal(state.heroes.filter((hero) => hero.isPlayer).length, 1);
  assert.equal(state.heroes.filter((hero) => !hero.isPlayer).length, 9);
  assert.equal(state.heroes.filter((hero) => hero.team === "verdant").length, 5);
  assert.equal(state.heroes.filter((hero) => hero.team === "ember").length, 5);
  assert.equal(playerHero(state).heroClass, "ranger");

  assert.equal(state.towers.length, 12);
  for (const team of ["verdant", "ember"] satisfies Team[]) {
    assert.equal(
      state.towers.filter((tower) => tower.team === team).length,
      6,
    );
    for (const lane of LANES) {
      const laneTowers = state.towers.filter(
        (tower) => tower.team === team && tower.lane === lane,
      );
      assert.equal(laneTowers.length, 2);
      assert.deepEqual(
        laneTowers.map((tower) => tower.tier).sort(),
        [1, 2],
      );
    }
  }

  assert.equal(state.cores.length, 2);
  assert.deepEqual(
    state.cores.map((core) => core.team).sort(),
    ["ember", "verdant"],
  );
  assert.ok(state.cores.every((core) => core.shielded));

  assert.equal(state.waveNumber, 1);
  assert.equal(state.creeps.length, 24);
  assert.deepEqual(
    [...new Set(state.creeps.map((creep) => creep.lane))].sort(),
    ["bottom", "mid", "top"],
  );
  for (const team of ["verdant", "ember"] satisfies Team[]) {
    for (const lane of LANES) {
      assert.equal(
        state.creeps.filter(
          (creep) => creep.team === team && creep.lane === lane,
        ).length,
        4,
      );
    }
  }
});

test("prototype-like configuration keys are rejected at public boundaries", () => {
  assert.throws(
    () => createGameState("__proto__" as never, "invalid-class"),
    /未知英雄职业/,
  );

  const state = createGameState("guardian", "invalid-item");
  const hero = playerHero(state);
  const originalGold = hero.gold;
  const originalInventory = [...hero.inventory];
  const result = buyItem(state, "__proto__" as never);

  assert.equal(result.ok, false);
  assert.match(result.reason ?? "", /未知物品/);
  assert.equal(hero.gold, originalGold);
  assert.deepEqual(hero.inventory, originalInventory);
  assertFiniteWorldState(state);
});

test("creeps move down their lanes and a second wave spawns at 20 seconds", () => {
  const state = createGameState("guardian", "lane-wave");
  const trackedCreep = state.creeps.find(
    (creep) =>
      creep.team === "verdant" &&
      creep.lane === "mid" &&
      creep.creepType === "melee",
  );
  assert.ok(trackedCreep);
  const startingPosition = { ...trackedCreep.position };
  drainEvents(state);

  advanceSeconds(state, 1);
  assert.ok(
    distance(trackedCreep.position, startingPosition) > 10,
    "a lane creep should make visible forward progress",
  );

  advanceSeconds(state, 19.1);
  const events = drainEvents(state);
  assert.ok(
    events.some(
      (event) => event.type === "wave" && event.waveNumber === 2,
    ),
  );
  assert.equal(
    events.filter(
      (event) => event.type === "spawn" && event.entityKind === "creep",
    ).length,
    24,
  );
  assert.equal(state.waveNumber, 2);
});

test("casting consumes mana, starts cooldown, and rejects a recast", () => {
  const state = createGameState("ranger", "ability-cooldown");
  const hero = playerHero(state);
  const ability = HERO_CLASSES.ranger.abilities.Q;
  const initialMana = hero.mana;
  const target = {
    x: hero.position.x + Math.min(100, ability.range),
    y: hero.position.y,
  };
  drainEvents(state);

  assert.deepEqual(castAbility(state, "Q", target), { ok: true });
  assert.equal(hero.mana, initialMana - ability.manaCost);
  assert.equal(hero.cooldowns.Q, ability.cooldown);

  const manaAfterFirstCast = hero.mana;
  const rejected = castAbility(state, "Q", target);
  assert.equal(rejected.ok, false);
  assert.match(rejected.reason ?? "", /冷却/);
  assert.equal(hero.mana, manaAfterFirstCast);
  assert.equal(
    drainEvents(state).filter((event) => event.type === "cast").length,
    1,
  );

  advanceSeconds(state, ability.cooldown + FIXED_STEP_SECONDS);
  assert.equal(hero.cooldowns.Q, 0);
});

test("invalid point targets are rejected without poisoning world coordinates", () => {
  const state = createGameState("ranger", "invalid-target");
  const hero = playerHero(state);
  const originalPosition = { ...hero.position };

  const result = castAbility(state, "E", { x: Number.NaN, y: 500 });
  assert.equal(result.ok, false);
  assert.match(result.reason ?? "", /目标位置无效/);
  assert.deepEqual(hero.position, originalPosition);
  assertFiniteWorldState(state);
});

test("lane creeps never lock onto a shielded core", () => {
  const state = createGameState("guardian", "shielded-core-aggro");
  const creep = state.creeps.find((unit) => unit.team === "verdant");
  const core = state.cores.find((unit) => unit.team === "ember");
  assert.ok(creep);
  assert.ok(core);

  state.creeps = [creep];
  for (const hero of state.heroes) {
    hero.position = { x: 100, y: 100 };
  }
  creep.position = { ...core.position };
  creep.pathIndex = creep.path.length;
  creep.targetId = core.id;
  const coreHealth = core.health;

  advanceTicks(state, 2);
  assert.notEqual(creep.targetId, core.id);
  assert.equal(core.health, coreHealth);
});

test("buying at the fountain deducts gold and applies item stats", () => {
  const state = createGameState("guardian", "shop-purchase");
  const hero = playerHero(state);
  const item = SHOP_ITEMS.ironwood_blade;
  const initialGold = hero.gold;
  const initialDamage = hero.stats.attackDamage;

  assert.ok(
    distance(hero.position, CORE_POSITIONS[hero.team]) < 360,
    "the player starts inside the fountain shop",
  );
  assert.deepEqual(buyItem(state, item.id), { ok: true });
  assert.equal(hero.gold, initialGold - item.cost);
  assert.deepEqual(hero.inventory, [item.id]);
  assert.equal(
    hero.stats.attackDamage,
    initialDamage + (item.bonuses.attackDamage ?? 0),
  );

  const purchaseEvents = drainEvents(state).filter(
    (event) => event.type === "purchase",
  );
  assert.equal(purchaseEvents.length, 1);
});

test("a dead player cannot act and respawns at full health in the fountain", () => {
  const state = createGameState("ranger", "death-respawn");
  const hero = playerHero(state);
  const enemyTower = state.towers.find((tower) => tower.team === "ember");
  assert.ok(enemyTower);

  state.creeps = [];
  hero.position = { ...enemyTower.position };
  hero.health = 1;
  enemyTower.attackDamage = 10_000;
  enemyTower.attackCooldown = 0;
  enemyTower.targetId = undefined;
  drainEvents(state);

  advanceTicks(state, 1);
  assert.equal(hero.alive, false);
  assert.equal(hero.health, 0);
  assert.ok(hero.respawnRemaining > 0);
  assert.equal(issueMove(state, { x: 1000, y: 1000 }).ok, false);

  const respawnDelay = hero.respawnRemaining;
  advanceSeconds(state, respawnDelay + FIXED_STEP_SECONDS);
  assert.equal(hero.alive, true);
  assert.equal(hero.health, hero.stats.maxHealth);
  assert.equal(hero.mana, hero.stats.maxMana);
  assert.deepEqual(hero.position, hero.spawnPosition);
  assert.ok(
    drainEvents(state).some(
      (event) => event.type === "respawn" && event.heroId === hero.id,
    ),
  );
});

test("an inner tower exposes its core and core destruction ends the match once", () => {
  const state = createGameState("guardian", "core-victory");
  const hero = playerHero(state);
  const enemyCore = state.cores.find((core) => core.team === "ember");
  const innerTower = state.towers.find(
    (tower) =>
      tower.team === "ember" && tower.lane === "mid" && tower.tier === 2,
  );
  assert.ok(enemyCore);
  assert.ok(innerTower);

  assert.equal(issueAttack(state, enemyCore.id).ok, false);
  hero.stats.attackDamage = 1_000_000;
  hero.stats.attackInterval = 0.01;
  hero.attackCooldown = 0;
  hero.position = { ...innerTower.position };
  innerTower.health = 1;
  drainEvents(state);

  assert.deepEqual(issueAttack(state, innerTower.id), { ok: true });
  advanceTicks(state, 1);
  assert.equal(innerTower.alive, false);
  assert.equal(enemyCore.shielded, false);

  hero.attackCooldown = 0;
  hero.position = { ...enemyCore.position };
  enemyCore.health = 1;
  assert.deepEqual(issueAttack(state, enemyCore.id), { ok: true });
  advanceTicks(state, 1);

  assert.equal(enemyCore.alive, false);
  assert.equal(state.winner, "verdant");
  assert.equal(state.status, "victory");
  const goldAtCompletion = hero.gold;
  const postGamePurchase = buyItem(state, "renewal_tonic");
  assert.equal(postGamePurchase.ok, false);
  assert.match(postGamePurchase.reason ?? "", /比赛已经结束/);
  assert.equal(hero.gold, goldAtCompletion);
  const completedTick = state.tick;
  advanceSeconds(state, 2);
  assert.equal(state.tick, completedTick);
  assert.equal(
    drainEvents(state).filter((event) => event.type === "gameOver").length,
    1,
  );
});

test(
  "a natural nine-AI match reaches a result within the late-game clock",
  { timeout: 30_000 },
  () => {
    const state = createGameState("guardian", 1);
    while (state.status === "playing" && state.time < 1_200) {
      stepGame(state, 1);
    }

    assert.notEqual(state.status, "playing");
    assert.ok(state.winner === "verdant" || state.winner === "ember");
    assert.ok(state.time < 1_200, `match ended at ${state.time.toFixed(1)}s`);
    assert.ok(
      state.towers.some((tower) => !tower.alive),
      "the result must come through actual structure progression",
    );
    assertFiniteWorldState(state);
  },
);

test("the same seed and inputs produce an identical deterministic state", () => {
  const first = createGameState("arcanist", "repeatable-match");
  const second = createGameState("arcanist", "repeatable-match");
  const destination = { x: 950, y: 1450 };

  assert.deepEqual(issueMove(first, destination), { ok: true });
  assert.deepEqual(issueMove(second, destination), { ok: true });
  advanceTicks(first, 900);
  advanceTicks(second, 900);
  assert.deepEqual(first, second);

  const differentSeed = createGameState("arcanist", "different-match");
  issueMove(differentSeed, destination);
  advanceTicks(differentSeed, 900);
  assert.notEqual(first.rngState, differentSeed.rngState);
});

test(
  "nine AI controllers remain finite, active, and bounded in a long match",
  { timeout: 30_000 },
  () => {
    const state = createGameState("guardian", "long-ai-soak");
    const aiHeroes = state.heroes.filter((hero) => !hero.isPlayer);
    const origins = new Map(
      aiHeroes.map((hero) => [hero.id, { ...hero.position }]),
    );
    const maximumDisplacement = new Map(
      aiHeroes.map((hero) => [hero.id, 0]),
    );

    for (const tower of state.towers) {
      tower.health = 1_000_000_000;
      tower.maxHealth = 1_000_000_000;
      tower.attackDamage = 300;
    }
    for (const core of state.cores) {
      core.health = 1_000_000_000;
      core.maxHealth = 1_000_000_000;
      core.shielded = true;
    }

    const soakTicks = TICKS_PER_SECOND * 300;
    for (let tick = 0; tick < soakTicks; tick += 1) {
      stepGame(state, FIXED_STEP_SECONDS);
      if (tick % TICKS_PER_SECOND !== 0) continue;

      assertFiniteWorldState(state);
      for (const hero of aiHeroes) {
        const origin = origins.get(hero.id);
        assert.ok(origin);
        maximumDisplacement.set(
          hero.id,
          Math.max(
            maximumDisplacement.get(hero.id) ?? 0,
            distance(origin, hero.position),
          ),
        );
      }
    }

    assert.equal(state.status, "playing");
    assert.equal(state.heroes.filter((hero) => !hero.isPlayer).length, 9);
    assert.ok(state.waveNumber >= 16);
    assert.ok(state.creeps.length < 400, "living creep count stays bounded");
    assert.ok(state.events.length <= 1200, "event queue stays bounded");
    for (const hero of aiHeroes) {
      assert.ok(
        (maximumDisplacement.get(hero.id) ?? 0) > 50,
        `${hero.id} should leave its spawn area`,
      );
      assert.ok(
        hero.aiDecisionRemaining <= 0.34 + FIXED_STEP_SECONDS,
        `${hero.id} should continue making decisions`,
      );
    }
  },
);
