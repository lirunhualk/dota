import type { AbilitySlot, AimMode, GameEvent, GameState } from "./types";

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

export type BattlePanel = "shop" | "scoreboard" | "help" | null;

/** Only the matching, unmodified modal shortcut may dismiss an open panel.
 * Text editing, composition, repeated keys and cross-panel keys remain inert. */
export function panelShortcutCloses(panel:BattlePanel,key:string,options:{
  editable:boolean;modified:boolean;composing:boolean;repeat:boolean;
}):boolean {
  if(options.editable||options.modified||options.composing||options.repeat)return false;
  const normalized=key.length===1?key.toUpperCase():key;
  return (panel==="shop"&&normalized==="B")||(panel==="scoreboard"&&normalized==="T");
}

/** Ground-order modes are not skill slots. */
export function isAbilityAim(aim:AimMode|null):aim is AbilitySlot {
  return aim==="Q"||aim==="W"||aim==="E"||aim==="R";
}

/** Preserve browser/system shortcuts and text composition outside battle commands.
 * Shift remains a normal key modifier; Escape retains its existing cancellation. */
export function shouldIgnoreBattleShortcut(key:string,event:{ctrlKey:boolean;altKey:boolean;metaKey:boolean;isComposing:boolean}):boolean {
  return key!=="Escape"&&(event.ctrlKey||event.altKey||event.metaKey||event.isComposing);
}
