import {waveHasSiege} from "./config";
import type {GameState} from "./types";

/** Upcoming wave is the native scheduled game time, not a wall-clock estimate.
 * Same epsilon as the fixed-step spawn boundary, to avoid a 21s rounding artifact. */
export function nextWavePreview(state:Pick<GameState,"status"|"time"|"nextWaveAt"|"waveNumber">):{number:number;seconds:number;siege:boolean}|null{
  if(state.status!=="playing")return null;
  const number=state.waveNumber+1;
  return {number,seconds:Math.max(0,Math.ceil(state.nextWaveAt-state.time-0.000001)),siege:waveHasSiege(number)};
}
