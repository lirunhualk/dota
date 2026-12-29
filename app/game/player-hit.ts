import type { GameState, PlayerHitReceipt } from "./types";

export const PLAYER_HIT_SECONDS = 2.5;

/** Game-time limited, human-only HUD hint; pause does not age the receipt. */
export function recentPlayerHit(state: GameState): PlayerHitReceipt | null {
  const receipt=state.playerLastDamage;
  if (!receipt || state.status !== "playing") return null;
  const age=state.time-receipt.at;
  if(age<0||age>=PLAYER_HIT_SECONDS)return null;
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  return player?.alive?receipt:null;
}

export function playerHitLossLabel(receipt: PlayerHitReceipt): string {
  return receipt.healthLost<1?"<1":String(Math.round(receipt.healthLost));
}
