import type { GameEvent } from "./game/types";

export interface PlayerHealReceipt {
  amount: number;
  at: number;
}

export const PLAYER_HEAL_SECONDS = 1.2;

/** undefined means no relevant native event (no presentation state update). */
export function playerHealReceiptUpdate(events: readonly GameEvent[], playerId: string): PlayerHealReceipt | null | undefined {
  let receipt: PlayerHealReceipt | null | undefined;
  for (const event of events) {
    if (event.type === "gameOver" ||
        (event.type === "death" && event.entityId === playerId) ||
        (event.type === "respawn" && event.heroId === playerId)) {
      receipt = null;
    } else if (event.type === "heal" && event.targetId === playerId &&
        Number.isFinite(event.amount) && event.amount > 0 && Number.isFinite(event.at)) {
      receipt = { amount: event.amount, at: event.at };
    }
  }
  return receipt;
}

export function recentPlayerHeal(receipt: PlayerHealReceipt | null, time: number, alive: boolean, playing: boolean): PlayerHealReceipt | null {
  if (!receipt || !alive || !playing) return null;
  const age = time - receipt.at;
  return age >= 0 && age < PLAYER_HEAL_SECONDS - 1e-8 ? receipt : null;
}

export function playerHealLabel(amount: number): string {
  return "+" + (amount < 1 ? "<1" : Math.round(amount));
}
