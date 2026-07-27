import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const appRoot = new URL("../app/", import.meta.url);

async function readAppSource(fileName: string): Promise<string> {
  return readFile(new URL(fileName, appRoot), "utf8");
}

test("the home page mounts the real game instead of the starter skeleton", async () => {
  const page = await readAppSource("page.tsx");

  assert.match(page, /import\s+\{\s*MobaGame\s*\}\s+from\s+"\.\/MobaGame"/);
  assert.match(page, /return\s+<MobaGame\s*\/>/);
  assert.match(page, /远古守卫：三线战场/);
  assert.match(page, /一名玩家与九名 AI/);
  assert.doesNotMatch(
    page,
    /SkeletonPreview|react-loading-skeleton|codex-preview|taking shape/i,
  );
});

test("the client game exposes stable controls and diagnostics for real play tests", async () => {
  const game = await readAppSource("MobaGame.tsx");

  assert.match(game, /^"use client";/);
  assert.match(game, /createGameState/);
  assert.match(game, /stepGame/);
  assert.match(game, /renderBattle/);
  assert.match(game, /renderMinimap/);
  assert.match(game, /window\.__TRILANE_TEST__/);

  const staticTestIds = [
    "main-menu",
    "start-game",
    "game-ready",
    "battle-canvas",
    "debug-summary",
    "shop-toggle",
    "pause-toggle",
    "minimap",
    "game-result",
    "restart-game",
  ];
  for (const testId of staticTestIds) {
    assert.match(
      game,
      new RegExp(`data-testid=["']${testId}["']`),
      `missing stable test marker: ${testId}`,
    );
  }

  assert.match(
    game,
    /const abilitySlots\s*=\s*\["Q",\s*"W",\s*"E",\s*"R"\]\s+as const/,
  );
  assert.match(game, /data-testid=\{`ability-\$\{slot\}`\}/);
  assert.match(game, /onContextMenu=\{\(event\)\s*=>\s*event\.preventDefault\(\)\}/);
  assert.match(game, /heroes=\{state\.heroes\.length\}\s+ai=/);
  assert.doesNotMatch(
    game,
    /SkeletonPreview|react-loading-skeleton|Building your site|taking shape/i,
  );
});
