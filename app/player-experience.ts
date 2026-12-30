import type { HeroState } from "./game/types";

/** Own current native progression; no experience is awarded or changed here. */
export function playerExperienceReadout(player: Pick<HeroState,"level"|"xp"|"xpToNext">) {
  const {level,xp,xpToNext}=player;
  const maxed=xpToNext<=0;
  return {
    label:maxed?`等级 ${level} · 满级`:`等级 ${level} · 经验 ${Math.floor(xp)}/${xpToNext}`,
    percent:maxed?100:Math.max(0,Math.min(100,xp/xpToNext*100)),
    maxed,
    // A completed progressbar has a meaningful full range even though
    // the native engine clears XP and the next threshold at maximum level.
    value:maxed?1:xp,
    maximum:maxed?1:xpToNext,
  };
}
