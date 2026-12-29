import type { GameState, Lane, Team } from "./types";

const LANES = ["top", "mid", "bottom"] as const;
const LANE_NAMES: Record<Lane, string> = { top: "上路", mid: "中路", bottom: "下路" };

export type CoreObjective = {
  status: "unknown" | "shielded" | "exposed" | "destroyed";
  openLanes: Lane[];
  label: string;
  description: string;
};

/** Read only actual core state and explicitly destroyed inner towers. */
export function coreObjective(state: GameState, team: Team): CoreObjective {
  const core = state.cores.find(candidate => candidate.team === team);
  const openLanes = LANES.filter(lane => state.towers.some(tower =>
    tower.team === team && tower.lane === lane && tower.tier === 2 && !tower.alive));
  if (!core) return { status: "unknown", openLanes: [], label: "核心未知", description: "核心状态未知" };
  if (!core.alive) return { status: "destroyed", openLanes, label: "核心已毁", description: "核心已被摧毁" };
  if (core.shielded) return { status: "shielded", openLanes, label: "核心护盾", description: "核心受护盾保护，需摧毁任一路内塔" };
  const shortLanes = openLanes.map(lane => LANE_NAMES[lane][0]).join("");
  return {
    status: "exposed", openLanes,
    label: shortLanes ? `可攻·${shortLanes}` : "核心可攻",
    description: shortLanes ? `核心可攻，已破内塔：${openLanes.map(lane => LANE_NAMES[lane]).join("、")}` : "核心可攻",
  };
}
