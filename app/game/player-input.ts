import type { GameEvent, GameState } from "./types";

/**
 * An unfinished targeting gesture belongs to one player life. Inspect the
 * native event batch as well as current state: a batched advance may contain
 * both death and respawn, leaving the player alive by the time the UI paints.
 * Other heroes' deaths and respawns must not interrupt the player's aim.
 */
export function shouldCancelPlayerAim(state: GameState, events: readonly GameEvent[]): boolean {
  if (state.status !== "playing") return true;
  const player = state.heroes.find(hero => hero.id === state.playerHeroId);
  if (!player?.alive) return true;
  return events.some(event =>
    (event.type === "death" && event.entityId === state.playerHeroId) ||
    (event.type === "respawn" && event.heroId === state.playerHeroId),
  );
}
