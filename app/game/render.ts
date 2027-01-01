import {damagePopupColor,damagePopupDisplay,damagePopupLabel,type DamagePopup} from "./damage-popups";
import {clampPosition,previewEnemyTowerThreat,previewPlayerAbility,previewPlayerAttack,type PlayerAbilityPreview,type PlayerAttackPreview} from "./engine";
import { settledTracerGeometry, visualProgress, type CombatVisual } from "./combat-visuals";
import {playerMeteorThreats} from "./player-danger";
import {isAbilityAim} from "./player-input";
import {
  CORE_POSITIONS,
  HERO_CLASSES,
  LANE_PATHS,
  MAP_HEIGHT,
  MAP_WIDTH,
  TEAM_SPAWNS,
} from "./config";
import type {
  AbilitySlot,
  AimMode,
  CoreState,
  CreepState,
  GameState,
  HeroState,
  Team,
  TowerState,
  TargetableEntity,
  Vec2,
} from "./types";

export interface Camera {
  x: number;
  y: number;
}

export interface Viewport {
  width: number;
  height: number;
}

export interface RenderIntent {
  aiming: AimMode | null;
  mouseWorld: Vec2 | null;
  combatVisuals?: readonly CombatVisual[];
  damagePopups?: readonly DamagePopup[];
}

const TEAM_COLORS: Record<Team, { main: string; dim: string; glow: string }> = {
  verdant: {
    main: "#63d39b",
    dim: "#1d6d4e",
    glow: "rgba(99, 211, 155, .32)",
  },
  ember: {
    main: "#ff775d",
    dim: "#8f352d",
    glow: "rgba(255, 119, 93, .32)",
  },
};

const CLASS_GLYPHS: Record<HeroState["heroClass"], string> = {
  guardian: "盾",
  ranger: "弓",
  arcanist: "星",
};

const clamp = (value: number, min: number, max: number): number =>
  Math.max(min, Math.min(max, value));

export const worldToScreen = (
  point: Vec2,
  camera: Camera,
  viewport: Viewport,
): Vec2 => ({
  x: point.x - camera.x + viewport.width / 2,
  y: point.y - camera.y + viewport.height / 2,
});

export const screenToWorld = (
  point: Vec2,
  camera: Camera,
  viewport: Viewport,
): Vec2 => ({
  x: clamp(point.x + camera.x - viewport.width / 2, 0, MAP_WIDTH),
  y: clamp(point.y + camera.y - viewport.height / 2, 0, MAP_HEIGHT),
});

export const clampCamera = (
  camera: Camera,
  viewport: Viewport,
): Camera => {
  const halfWidth = Math.min(viewport.width / 2, MAP_WIDTH / 2);
  const halfHeight = Math.min(viewport.height / 2, MAP_HEIGHT / 2);
  return {
    x: clamp(camera.x, halfWidth, MAP_WIDTH - halfWidth),
    y: clamp(camera.y, halfHeight, MAP_HEIGHT - halfHeight),
  };
};

const visible = (
  point: Vec2,
  radius: number,
  camera: Camera,
  viewport: Viewport,
): boolean => {
  const screen = worldToScreen(point, camera, viewport);
  return (
    screen.x > -radius &&
    screen.y > -radius &&
    screen.x < viewport.width + radius &&
    screen.y < viewport.height + radius
  );
};

const seededForest = (() => {
  let value = 0x6f135e21;
  const points: Array<Vec2 & { size: number; tone: number }> = [];
  for (let index = 0; index < 150; index += 1) {
    value = (Math.imul(value, 1664525) + 1013904223) >>> 0;
    const x = 80 + (value % (MAP_WIDTH - 160));
    value = (Math.imul(value, 1664525) + 1013904223) >>> 0;
    const y = 80 + (value % (MAP_HEIGHT - 160));
    const laneDistance = Math.min(
      ...Object.values(LANE_PATHS).flatMap((path) =>
        path.map((node) => Math.hypot(node.x - x, node.y - y)),
      ),
    );
    if (laneDistance > 145) {
      points.push({
        x,
        y,
        size: 9 + (value % 10),
        tone: value % 3,
      });
    }
  }
  return points;
})();

const roundedRect = (
  context: CanvasRenderingContext2D,
  x: number,
  y: number,
  width: number,
  height: number,
  radius: number,
) => {
  context.beginPath();
  context.roundRect(x, y, width, height, radius);
};

const drawHealthBar = (
  context: CanvasRenderingContext2D,
  center: Vec2,
  width: number,
  health: number,
  maxHealth: number,
  team: Team,
  yOffset: number,
) => {
  const ratio = clamp(health / Math.max(1, maxHealth), 0, 1);
  const x = center.x - width / 2;
  const y = center.y - yOffset;
  roundedRect(context, x, y, width, 5, 2);
  context.fillStyle = "rgba(0, 0, 0, .72)";
  context.fill();
  if (ratio > 0) {
    roundedRect(context, x + 1, y + 1, Math.max(1, (width - 2) * ratio), 3, 1);
    context.fillStyle =
      ratio < 0.28 ? "#ff5757" : TEAM_COLORS[team].main;
    context.fill();
  }
};

const drawTerrain = (
  context: CanvasRenderingContext2D,
  camera: Camera,
  viewport: Viewport,
) => {
  const topLeft = screenToWorld({ x: 0, y: 0 }, camera, viewport);
  const gradient = context.createLinearGradient(
    0,
    0,
    viewport.width,
    viewport.height,
  );
  gradient.addColorStop(0, "#14291c");
  gradient.addColorStop(0.48, "#102219");
  gradient.addColorStop(1, "#291713");
  context.fillStyle = gradient;
  context.fillRect(0, 0, viewport.width, viewport.height);

  context.save();
  context.globalAlpha = 0.14;
  context.strokeStyle = "#b7cbb8";
  context.lineWidth = 1;
  const grid = 100;
  for (
    let worldX = Math.floor(topLeft.x / grid) * grid;
    worldX < topLeft.x + viewport.width + grid;
    worldX += grid
  ) {
    const screenX = worldToScreen(
      { x: worldX, y: 0 },
      camera,
      viewport,
    ).x;
    context.beginPath();
    context.moveTo(screenX, 0);
    context.lineTo(screenX, viewport.height);
    context.stroke();
  }
  for (
    let worldY = Math.floor(topLeft.y / grid) * grid;
    worldY < topLeft.y + viewport.height + grid;
    worldY += grid
  ) {
    const screenY = worldToScreen(
      { x: 0, y: worldY },
      camera,
      viewport,
    ).y;
    context.beginPath();
    context.moveTo(0, screenY);
    context.lineTo(viewport.width, screenY);
    context.stroke();
  }
  context.restore();

  const riverStart = worldToScreen({ x: 150, y: 0 }, camera, viewport);
  const riverEnd = worldToScreen(
    { x: MAP_WIDTH - 120, y: MAP_HEIGHT },
    camera,
    viewport,
  );
  context.save();
  context.lineCap = "round";
  context.strokeStyle = "rgba(44, 98, 111, .58)";
  context.lineWidth = 150;
  context.beginPath();
  context.moveTo(riverStart.x, riverStart.y);
  context.lineTo(riverEnd.x, riverEnd.y);
  context.stroke();
  context.strokeStyle = "rgba(110, 176, 178, .12)";
  context.lineWidth = 104;
  context.stroke();
  context.restore();

  context.save();
  context.lineJoin = "round";
  context.lineCap = "round";
  for (const [lane, path] of Object.entries(LANE_PATHS)) {
    context.strokeStyle =
      lane === "mid" ? "rgba(185, 162, 114, .26)" : "rgba(169, 150, 105, .22)";
    context.lineWidth = lane === "mid" ? 58 : 68;
    context.beginPath();
    path.forEach((point, index) => {
      const screen = worldToScreen(point, camera, viewport);
      if (index === 0) context.moveTo(screen.x, screen.y);
      else context.lineTo(screen.x, screen.y);
    });
    context.stroke();
    context.strokeStyle = "rgba(232, 208, 149, .08)";
    context.lineWidth = 3;
    context.stroke();
  }
  context.restore();

  for (const tree of seededForest) {
    if (!visible(tree, tree.size, camera, viewport)) continue;
    const screen = worldToScreen(tree, camera, viewport);
    context.beginPath();
    context.arc(screen.x + 3, screen.y + 5, tree.size, 0, Math.PI * 2);
    context.fillStyle = "rgba(0, 0, 0, .22)";
    context.fill();
    context.beginPath();
    context.arc(screen.x, screen.y, tree.size, 0, Math.PI * 2);
    context.fillStyle =
      tree.tone === 0 ? "#183f29" : tree.tone === 1 ? "#214a30" : "#1a3827";
    context.fill();
    context.beginPath();
    context.arc(
      screen.x - tree.size * 0.2,
      screen.y - tree.size * 0.28,
      tree.size * 0.54,
      0,
      Math.PI * 2,
    );
    context.fillStyle = "rgba(93, 148, 94, .16)";
    context.fill();
  }

  for (const team of ["verdant", "ember"] as const) {
    const spawn = worldToScreen(TEAM_SPAWNS[team], camera, viewport);
    const colors = TEAM_COLORS[team];
    const baseGradient = context.createRadialGradient(
      spawn.x,
      spawn.y,
      20,
      spawn.x,
      spawn.y,
      210,
    );
    baseGradient.addColorStop(0, colors.glow);
    baseGradient.addColorStop(1, "transparent");
    context.fillStyle = baseGradient;
    context.beginPath();
    context.arc(spawn.x, spawn.y, 210, 0, Math.PI * 2);
    context.fill();
  }
};

const drawCore = (
  context: CanvasRenderingContext2D,
  core: CoreState,
  camera: Camera,
  viewport: Viewport,
) => {
  if (!visible(core.position, core.radius + 40, camera, viewport)) return;
  const screen = worldToScreen(core.position, camera, viewport);
  const colors = TEAM_COLORS[core.team];
  context.save();
  context.translate(screen.x, screen.y);
  context.shadowBlur = core.shielded ? 25 : 13;
  context.shadowColor = colors.main;
  context.fillStyle = colors.dim;
  context.strokeStyle = colors.main;
  context.lineWidth = 3;
  context.beginPath();
  for (let index = 0; index < 6; index += 1) {
    const angle = -Math.PI / 2 + (index * Math.PI) / 3;
    const x = Math.cos(angle) * core.radius;
    const y = Math.sin(angle) * core.radius;
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  }
  context.closePath();
  context.fill();
  context.stroke();
  context.shadowBlur = 0;
  context.fillStyle = "#eef7eb";
  context.font = "700 17px Georgia";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(core.shielded ? "◇" : "◆", 0, 1);
  if (core.shielded) {
    context.strokeStyle = `${colors.main}aa`;
    context.lineWidth = 2;
    context.setLineDash([5, 5]);
    context.beginPath();
    context.arc(0, 0, core.radius + 18, 0, Math.PI * 2);
    context.stroke();
  }
  context.restore();
  drawHealthBar(
    context,
    screen,
    core.radius * 2.2,
    core.health,
    core.maxHealth,
    core.team,
    core.radius + 17,
  );
};

const drawTower = (
  context: CanvasRenderingContext2D,
  tower: TowerState,
  camera: Camera,
  viewport: Viewport,
) => {
  if (!tower.alive || !visible(tower.position, 58, camera, viewport)) return;
  const screen = worldToScreen(tower.position, camera, viewport);
  const colors = TEAM_COLORS[tower.team];
  context.save();
  context.translate(screen.x, screen.y);
  context.fillStyle = "rgba(0, 0, 0, .28)";
  context.beginPath();
  context.ellipse(3, 15, 29, 14, 0, 0, Math.PI * 2);
  context.fill();
  context.fillStyle = colors.dim;
  context.strokeStyle = colors.main;
  context.lineWidth = 2;
  roundedRect(context, -16, -24, 32, 48, 5);
  context.fill();
  context.stroke();
  context.beginPath();
  context.moveTo(-23, -20);
  context.lineTo(0, -41);
  context.lineTo(23, -20);
  context.closePath();
  context.fill();
  context.stroke();
  context.fillStyle = "#d9e8d8";
  context.font = "700 9px ui-monospace";
  context.textAlign = "center";
  context.fillText(`T${tower.tier}`, 0, 2);
  context.restore();
  drawHealthBar(
    context,
    screen,
    54,
    tower.health,
    tower.maxHealth,
    tower.team,
    49,
  );
};

const drawCreep = (
  context: CanvasRenderingContext2D,
  creep: CreepState,
  camera: Camera,
  viewport: Viewport,
) => {
  if (!creep.alive || !visible(creep.position, 28, camera, viewport)) return;
  const screen = worldToScreen(creep.position, camera, viewport);
  const colors = TEAM_COLORS[creep.team];
  const size =
    creep.creepType === "siege" ? 11 : creep.creepType === "ranged" ? 8 : 9;
  context.save();
  context.translate(screen.x, screen.y);
  context.fillStyle = "rgba(0, 0, 0, .32)";
  context.beginPath();
  context.ellipse(2, size + 2, size + 4, size * 0.55, 0, 0, Math.PI * 2);
  context.fill();
  context.fillStyle = colors.dim;
  context.strokeStyle = colors.main;
  context.lineWidth = 1.5;
  if (creep.creepType === "ranged") {
    context.beginPath();
    context.moveTo(0, -size - 2);
    context.lineTo(size + 2, size);
    context.lineTo(-size - 2, size);
    context.closePath();
  } else if (creep.creepType === "siege") {
    roundedRect(context, -size - 2, -size, (size + 2) * 2, size * 2, 3);
  } else {
    context.beginPath();
    context.arc(0, 0, size, 0, Math.PI * 2);
  }
  context.fill();
  context.stroke();
  context.restore();
  drawHealthBar(
    context,
    screen,
    23,
    creep.health,
    creep.maxHealth,
    creep.team,
    19,
  );
};

const drawHero = (
  context: CanvasRenderingContext2D,
  hero: HeroState,
  camera: Camera,
  viewport: Viewport,
  isPlayer: boolean,
) => {
  if (!hero.alive || !visible(hero.position, 60, camera, viewport)) return;
  const screen = worldToScreen(hero.position, camera, viewport);
  const colors = TEAM_COLORS[hero.team];
  context.save();
  context.translate(screen.x, screen.y);
  if (isPlayer) {
    context.strokeStyle = "#f0d68b";
    context.lineWidth = 2;
    context.setLineDash([4, 3]);
    context.beginPath();
    context.ellipse(0, 13, hero.radius + 9, (hero.radius + 9) * 0.48, 0, 0, Math.PI * 2);
    context.stroke();
    context.setLineDash([]);
  }
  context.fillStyle = "rgba(0, 0, 0, .38)";
  context.beginPath();
  context.ellipse(3, 15, hero.radius + 3, hero.radius * 0.5, 0, 0, Math.PI * 2);
  context.fill();
  context.shadowBlur = isPlayer ? 18 : 9;
  context.shadowColor = colors.main;
  const bodyGradient = context.createRadialGradient(
    -8,
    -10,
    3,
    0,
    0,
    hero.radius + 5,
  );
  bodyGradient.addColorStop(0, "#dce9d9");
  bodyGradient.addColorStop(0.18, colors.main);
  bodyGradient.addColorStop(1, colors.dim);
  context.fillStyle = bodyGradient;
  context.strokeStyle = isPlayer ? "#f2d883" : colors.main;
  context.lineWidth = isPlayer ? 2.5 : 1.5;
  context.beginPath();
  context.arc(0, 0, hero.radius, 0, Math.PI * 2);
  context.fill();
  context.stroke();
  context.shadowBlur = 0;
  context.fillStyle = "#f6f9f2";
  context.font = "700 13px 'Microsoft YaHei UI'";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(CLASS_GLYPHS[hero.heroClass], 0, 0);
  context.restore();
  drawHealthBar(
    context,
    screen,
    48,
    hero.health,
    hero.stats.maxHealth,
    hero.team,
    hero.radius + 15,
  );
  context.fillStyle = isPlayer ? "#f0d68b" : "rgba(230, 238, 228, .82)";
  context.font = `${isPlayer ? 700 : 500} 9px 'Microsoft YaHei UI'`;
  context.textAlign = "center";
  context.fillText(
    `${hero.name} · ${hero.level}`,
    screen.x,
    screen.y - hero.radius - 21,
  );

  const statusOffset = hero.statuses.length > 0 ? hero.radius + 12 : 0;
  if (statusOffset > 0) {
    context.fillStyle = "rgba(228, 188, 98, .8)";
    context.font = "8px ui-monospace";
    context.fillText(
      hero.statuses
        .slice(0, 2)
        .map((status) => status.type.slice(0, 3).toUpperCase())
        .join(" "),
      screen.x,
      screen.y + statusOffset,
    );
  }
};

const drawEffects = (
  context: CanvasRenderingContext2D,
  state: GameState,
  camera: Camera,
  viewport: Viewport,
) => {
  for (const effect of state.scheduledEffects) {
    const screen = worldToScreen(effect.position, camera, viewport);
    const remaining = Math.max(0, effect.executeAt - state.time);
    context.save();
    context.strokeStyle = "rgba(255, 137, 82, .85)";
    context.fillStyle = "rgba(255, 95, 62, .1)";
    context.lineWidth = 2;
    context.setLineDash([7, 5]);
    context.beginPath();
    context.arc(screen.x, screen.y, effect.radius, 0, Math.PI * 2);
    context.fill();
    context.stroke();
    context.setLineDash([]);
    context.fillStyle = "#ffd0b6";
    context.font = "700 11px ui-monospace";
    context.textAlign = "center";
    context.fillText(remaining.toFixed(1), screen.x, screen.y + 4);
    context.restore();
  }
};

const drawCombatVisuals = (
  context:CanvasRenderingContext2D, visuals:readonly CombatVisual[], time:number,
  camera:Camera, viewport:Viewport,
) => {
  for(const visual of visuals){
    const age=time-visual.start;
    if(age<0||age>visual.duration)continue;
    const progress=visualProgress(visual,time),fade=1-progress;
    const from=worldToScreen(visual.from,camera,viewport);
    const to=worldToScreen(visual.to,camera,viewport);
    const margin=visual.radius+40;
    if(Math.max(from.x,to.x)<-margin||Math.min(from.x,to.x)>viewport.width+margin||
       Math.max(from.y,to.y)<-margin||Math.min(from.y,to.y)>viewport.height+margin)continue;
    const length=Math.hypot(to.x-from.x,to.y-from.y)||1;
    const dx=(to.x-from.x)/length,dy=(to.y-from.y)/length;
    const line=(a:Vec2,b:Vec2,width:number,alpha:number)=>{
      context.globalAlpha=alpha;context.lineWidth=width;
      context.beginPath();context.moveTo(a.x,a.y);context.lineTo(b.x,b.y);context.stroke();
    };
    const ring=(p:Vec2,radius:number,alpha:number,width=2)=>{
      context.globalAlpha=alpha;context.lineWidth=width;
      context.beginPath();context.arc(p.x,p.y,Math.max(1,radius),0,Math.PI*2);context.stroke();
    };
    context.save();
    context.strokeStyle=visual.color;context.fillStyle=visual.color;context.lineCap="round";
    if(visual.kind==="impact"){
      // This flash is tied to actual damage settlement, not visual flight.
      ring(to,visual.radius*(0.65+progress*0.5),fade*0.75,2);
    }else if(visual.kind==="aura"){
      ring(from,visual.radius*(0.65+progress*0.6),fade,3);
      ring(from,visual.radius*(0.35+progress*0.45),fade*.55);
    }else if(visual.kind==="melee"){
      // Directional bright slash; both endpoints stay anchored at attack tick.
      line(from,to,2,fade*.55);
      const cx=from.x+(to.x-from.x)*.72,cy=from.y+(to.y-from.y)*.72;
      context.globalAlpha=fade;context.lineWidth=4;
      context.beginPath();context.moveTo(cx-dy*16,cy+dx*16);
      context.quadraticCurveTo(to.x,to.y,cx+dy*16,cy-dx*16);context.stroke();
    }else if(visual.kind==="area"){
      // Link caster to marked destination, with a visible pulsing area.
      line(from,to,2.5,Math.max(.15,fade)*.75);
      context.globalAlpha=fade*.13;context.beginPath();context.arc(to.x,to.y,visual.radius,0,Math.PI*2);context.fill();
      ring(to,visual.radius,Math.max(.2,fade)*.9,3);
      ring(to,visual.radius*(.18+.82*progress),fade*.65);
    }else if(visual.kind==="dash"){
      line(from,to,visual.radius,fade*.16);line(from,to,3,fade*.8);ring(from,24,fade*.65);ring(to,24,fade);
    }else if(visual.kind==="meteor"){
      line(from,to,10,fade*.9);ring(to,visual.radius*(.55+.45*progress),fade,4);
      context.globalAlpha=fade*.22;context.beginPath();context.arc(to.x,to.y,visual.radius,0,Math.PI*2);context.fill();
    }else{
      // The damage already happened. Brightly connect the two endpoints
      // immediately; retract the fading trail from the attacker, never move
      // a bright head toward a target that may already have died.
      const ray=settledTracerGeometry(visual,time);
      if(ray){
        const head=worldToScreen(ray.head,camera,viewport),tail=worldToScreen(ray.tail,camera,viewport);
        line(from,to,visual.kind==="beam"?visual.radius*1.15:2,ray.alpha*.30);
        line(tail,head,visual.kind==="beam"?7:Math.max(2,visual.radius*.85),ray.alpha*.86);
        const tip=Math.min(18,length*.3),wing=Math.max(3,visual.radius);
        if(length>1){
          const base={x:head.x-dx*tip,y:head.y-dy*tip};
          line({x:base.x-dy*wing,y:base.y+dx*wing},head,2.5,ray.alpha);
          line({x:base.x+dy*wing,y:base.y-dx*wing},head,2.5,ray.alpha);
          ring(from,Math.min(9,visual.radius+3),ray.alpha*.55,2);
        }
      }
    }
    if(visual.label&&visual.kind!=="impact"){
      context.globalAlpha=Math.max(.25,fade);context.font="700 11px sans-serif";
      context.textAlign="center";context.lineWidth=3;context.strokeStyle="#08100b";
      const label=visual.kind==="aura"?from:to;
      context.strokeText(visual.label,label.x,label.y-30);
      context.fillStyle=visual.color;context.fillText(visual.label,label.x,label.y-30);
    }
    context.restore();
  }
};

function drawDamagePopups(context:CanvasRenderingContext2D,popups:readonly DamagePopup[],time:number,camera:Camera,viewport:Viewport):void{
  if(!popups.length)return;
  // A label may obscure another separately settled number on the same
  // target. Keep the original fading/lane geometry for isolated labels.
  type Bounds={left:number;right:number;top:number;bottom:number};
  const groups=new Map<string,number>();
  if(popups.length>1)for(const p of popups){
    if(!damagePopupDisplay(p,time))continue;
    const k=p.targetId+"/"+p.direction;groups.set(k,(groups.get(k)??0)+1);
  }
  const placed=new Map<string,Bounds[]>();
  const overlaps=(a:Bounds,b:Bounds)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
  let rect:DOMRect|null=null;
  const visible=(b:Bounds)=>{
    if(b.left<0||b.top<0||b.right>=viewport.width||b.bottom>=viewport.height)return false;
    const canvas=context.canvas;rect??=canvas.getBoundingClientRect();
    // Do not relocate a label normally obscured by the HUD or minimap
    // into open space, or push a visible number underneath those panels.
    return [[b.left,b.top],[b.right,b.top],[b.left,b.bottom],[b.right,b.bottom],
      [(b.left+b.right)/2,(b.top+b.bottom)/2]].every(([x,y])=>
      canvas.ownerDocument.elementFromPoint(rect!.left+x,rect!.top+y)===canvas);
  };
  for(const popup of popups){
    const display=damagePopupDisplay(popup,time);if(!display)continue;
    const target=worldToScreen(popup.position,camera,viewport);
    let x=target.x+display.offset.x,y=target.y+display.offset.y;
    if(x< -60||x>viewport.width+60||y< -30||y>viewport.height+30)continue;
    context.save();context.textAlign="center";context.textBaseline="middle";
    context.font="800 16px system-ui, sans-serif";context.lineWidth=3.5;context.lineJoin="round";
    context.globalAlpha=display.alpha;context.strokeStyle="rgba(5,10,12,.92)";context.fillStyle=damagePopupColor(popup);
    const label=damagePopupLabel(popup),key=popup.targetId+"/"+popup.direction;
    if((groups.get(key)??0)>1){
      const m=context.measureText(label),pad=context.lineWidth/2;
      const bounds=(px:number,py:number):Bounds=>({left:px-m.actualBoundingBoxLeft-pad,right:px+m.actualBoundingBoxRight+pad,
        top:py-m.actualBoundingBoxAscent-pad,bottom:py+m.actualBoundingBoxDescent+pad});
      const previous=placed.get(key)??[];
      const original=bounds(x,y),collisions=previous.filter(b=>overlaps(original,b));
      if(collisions.length&&visible(original)&&collisions.every(visible)){
        for(const [dx,dy] of [[-18,0],[18,0],[-36,0],[36,0],[0,-18],[0,-36]]){
          const next=bounds(x+dx,y+dy);
          if(!previous.some(b=>overlaps(next,b))&&visible(next)){x+=dx;y+=dy;break;}
        }
      }
      previous.push(bounds(x,y));placed.set(key,previous);
    }
    context.strokeText(label,x,y);context.fillText(label,x,y);
    context.restore();
  }
}

const drawIntent = (
  context: CanvasRenderingContext2D,
  state: GameState,
  camera: Camera,
  viewport: Viewport,
  intent: RenderIntent,
) => {
  const player = state.heroes.find((hero) => hero.id === state.playerHeroId);
  if (!player?.alive) return;
  const playerScreen=worldToScreen(player.position,camera,viewport);
  const destinationMarker=(target:Vec2,attackMove:boolean,preview=false)=>{
    const screen=worldToScreen(target,camera,viewport);
    context.save();
    context.strokeStyle=attackMove?"rgba(255,184,95,.9)":"rgba(121,231,240,.82)";
    context.lineWidth=attackMove?2:1.5;
    if(attackMove){
      context.setLineDash([6,6]);
      context.beginPath();context.moveTo(playerScreen.x,playerScreen.y);context.lineTo(screen.x,screen.y);context.stroke();
      context.setLineDash([]);
    }else{
      // The same cyan solid destination intent as the minimap. This is
      // the player’s current order, not a prediction of a path.
      context.setLineDash([]);
      context.beginPath();context.moveTo(playerScreen.x,playerScreen.y);context.lineTo(screen.x,screen.y);context.stroke();
    }
    context.beginPath();context.arc(screen.x,screen.y,attackMove?12:9,0,Math.PI*2);
    for(let i=0;i<4;i++){
      const angle=i*Math.PI/2,inner=attackMove?8:10,outer=attackMove?18:13;
      context.moveTo(screen.x+Math.cos(angle)*inner,screen.y+Math.sin(angle)*inner);
      context.lineTo(screen.x+Math.cos(angle)*outer,screen.y+Math.sin(angle)*outer);
    }
    context.stroke();
    if(attackMove||preview){
      context.fillStyle="#ffd495";context.font="700 11px sans-serif";context.textAlign="center";
      context.fillText(preview?"攻击移动目标":"攻击移动",screen.x,screen.y+26);
    }
    context.restore();
  };
  if((player.order.type==="move"||player.order.type==="attackMove")&&player.order.destination)
    destinationMarker(player.order.destination,player.order.type==="attackMove");

  if(player.order.type==="hold"){
    // A compact persistent marker under the hero, independent of aim/target.
    const radius=player.radius+11;
    context.save();context.strokeStyle="#86e3cf";context.fillStyle="#b6f3e4";context.lineWidth=2;
    context.setLineDash([5,4]);context.beginPath();context.arc(playerScreen.x,playerScreen.y,radius,0,Math.PI*2);context.stroke();
    context.setLineDash([]);context.font="700 11px sans-serif";context.textAlign="center";
    context.fillText("原地防守 H",playerScreen.x,playerScreen.y+radius+13);context.restore();
  }

  const targetMarker=(target:{position:Vec2;radius:number},preview=false)=>{
    const screen=worldToScreen(target.position,camera,viewport);
    context.save();context.strokeStyle=preview?"#ffd495":"#ff8f75";
    context.lineWidth=2;context.setLineDash([5,5]);context.globalAlpha=.65;
    context.beginPath();context.moveTo(playerScreen.x,playerScreen.y);context.lineTo(screen.x,screen.y);context.stroke();
    context.setLineDash([]);context.globalAlpha=1;
    const radius=target.radius+8;context.beginPath();context.arc(screen.x,screen.y,radius,0,Math.PI*2);context.stroke();
    context.fillStyle=preview?"#ffd495":"#ffb0a0";context.font="700 11px sans-serif";context.textAlign="center";
    context.fillText(preview?"锁定目标":"攻击目标",screen.x,screen.y+radius+12);
    context.restore();
  };
  if((player.order.type==="attack"||player.order.type==="attackMove"||player.order.type==="hold")&&player.order.targetId){
    const active=[...state.heroes,...state.creeps,...state.towers,...state.cores]
      .find(entity=>entity.id===player.order.targetId&&entity.alive&&entity.team!==player.team);
    if(active&&!(active.kind==="core"&&active.shielded))targetMarker(active);
  }
  if(!intent.aiming&&intent.mouseWorld&&state.status==="playing"){
    const hovered=pickEnemy(state,intent.mouseWorld,32);
    if(hovered&&hovered.id!==player.order.targetId){
      const screen=worldToScreen(hovered.position,camera,viewport);
      context.save();context.strokeStyle=hovered.kind==="core"&&hovered.shielded?"#b5bec5":"#ffb099";
      context.lineWidth=2;context.setLineDash([4,4]);
      context.beginPath();context.arc(screen.x,screen.y,hovered.radius+7,0,Math.PI*2);context.stroke();context.restore();
    }
  }
  if(intent.aiming==="attackMove"){
    const guide=previewAttackAimAtPoint(state,intent.mouseWorld);
    if(guide){
      // Ground mode measures from the hero centre to the target's nearest
      // edge; a hovered target adds its actual collision radius.
      context.save();context.strokeStyle=attackAimColor(guide);context.lineWidth=2;
      context.setLineDash([7,5]);context.beginPath();
      context.arc(playerScreen.x,playerScreen.y,guide.centerRange,0,Math.PI*2);context.stroke();context.restore();
    }
    const target=guide?.target;
    if(guide?.preview?.blocked==="shielded-core"&&target){
      const screen=worldToScreen(target.position,camera,viewport);
      context.save();context.strokeStyle="#a6b1ba";context.lineWidth=2;
      context.beginPath();context.arc(screen.x,screen.y,target.radius+8,0,Math.PI*2);context.stroke();
      context.fillStyle="#d4dae0";context.font="700 12px sans-serif";context.textAlign="center";
      context.fillText("核心受护盾保护",screen.x,screen.y+target.radius+17);context.restore();
    }else if(target)targetMarker(target,true);
    else if(intent.mouseWorld)destinationMarker(clampPosition(intent.mouseWorld),true,true);
  }
  if(intent.aiming==="moveTarget"){
    const target=previewMoveAim(state,intent.mouseWorld);
    if(target){
      const screen=worldToScreen(target,camera,viewport);
      context.save();context.strokeStyle="#76e6df";context.fillStyle="#a9f2eb";context.lineWidth=2;
      context.beginPath();context.arc(screen.x,screen.y,12,0,Math.PI*2);
      for(let i=0;i<4;i++){
        const angle=i*Math.PI/2;
        context.moveTo(screen.x+Math.cos(angle)*9,screen.y+Math.sin(angle)*9);
        context.lineTo(screen.x+Math.cos(angle)*17,screen.y+Math.sin(angle)*17);
      }
      context.stroke();context.font="700 11px sans-serif";context.textAlign="center";
      context.fillText("移动目标 M",screen.x,screen.y+26);context.restore();
    }
  }
  if (isAbilityAim(intent.aiming) && intent.mouseWorld) {
    const preview = previewAbilityAtPoint(state, intent.aiming, intent.mouseWorld);
    if (!preview) return;
    const color = preview.valid ? "#a8edbf" : "#ff8978";
    const target = worldToScreen(preview.position ?? intent.mouseWorld, camera, viewport);
    context.save();
    // Exact range, including the actual radius of a unit target.
    context.strokeStyle = color;
    context.lineWidth = 1.5;
    context.globalAlpha = .55;
    context.setLineDash([5, 4]);
    context.beginPath();context.arc(playerScreen.x,playerScreen.y,preview.range,0,Math.PI*2);context.stroke();
    context.globalAlpha = 1;
    if (!preview.valid) {
      // In particular, never show a clamped green/gold endpoint when the
      // actual out-of-range click will be rejected.
      context.setLineDash([]);
      context.lineWidth = 2.5;
      context.beginPath();context.moveTo(target.x-9,target.y-9);context.lineTo(target.x+9,target.y+9);
      context.moveTo(target.x+9,target.y-9);context.lineTo(target.x-9,target.y+9);context.stroke();
    } else if (preview.beamEnd) {
      const end = worldToScreen(preview.beamEnd,camera,viewport);
      context.setLineDash([]);
      context.lineCap="round";context.lineWidth=Math.max(4,preview.radius*2);
      context.globalAlpha=.16;context.beginPath();context.moveTo(playerScreen.x,playerScreen.y);
      context.lineTo(end.x,end.y);context.stroke();
      context.globalAlpha=1;context.lineWidth=2;context.beginPath();context.moveTo(playerScreen.x,playerScreen.y);
      context.lineTo(end.x,end.y);context.stroke();
    } else {
      context.fillStyle="rgba(168,237,191,.10)";
      context.lineWidth=2;
      const radius=preview.targetRadius!==undefined?preview.targetRadius+7:Math.max(13,preview.radius);
      context.beginPath();context.arc(target.x,target.y,radius,0,Math.PI*2);
      context.fill();context.stroke();
    }
    context.restore();
  }
};

/** One passive ring on selected enemy towers, or on towers whose current
 * hit radius contains the player's center. No ring for a dead or ally tower. */
function drawTowerDanger(context:CanvasRenderingContext2D,state:GameState,camera:Camera,viewport:Viewport,intent:RenderIntent):void{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing")return;
  const hover=intent.mouseWorld?pickEnemy(state,intent.mouseWorld,32):undefined;
  const order=(hero.order.type==="attack"||hero.order.type==="attackMove"||hero.order.type==="hold")?hero.order.targetId:undefined;
  for(const tower of state.towers){
    if(!tower.alive||tower.team===hero.team)continue;
    const radius=tower.attackRange+hero.radius;
    const near=Math.hypot(hero.position.x-tower.position.x,hero.position.y-tower.position.y)<=radius;
    if(!near&&hover?.id!==tower.id&&order!==tower.id)continue;
    if(!visible(tower.position,radius,camera,viewport))continue;
    const view=previewEnemyTowerThreat(state,tower.id);if(!view)continue;
    const point=worldToScreen(tower.position,camera,viewport);
    context.save();
    context.strokeStyle=view.playerLocked?"rgba(255,92,73,.95)":"rgba(255,171,95,.55)";
    context.fillStyle=view.playerLocked?"rgba(255,70,50,.085)":"rgba(255,175,93,.035)";
    context.lineWidth=view.playerLocked?2.5:1.5;context.setLineDash(view.playerLocked?[]:[7,6]);
    context.beginPath();context.arc(point.x,point.y,view.centerRange,0,Math.PI*2);context.fill();context.stroke();
    context.restore();
  }
}

export const renderBattle = (
  context: CanvasRenderingContext2D,
  state: GameState,
  camera: Camera,
  viewport: Viewport,
  intent: RenderIntent,
) => {
  context.clearRect(0, 0, viewport.width, viewport.height);
  drawTerrain(context, camera, viewport);
  drawTowerDanger(context,state,camera,viewport,intent);
  for (const core of state.cores) drawCore(context, core, camera, viewport);
  for (const tower of state.towers)
    drawTower(context, tower, camera, viewport);
  for (const creep of state.creeps)
    drawCreep(context, creep, camera, viewport);
  for (const hero of state.heroes) {
    drawHero(
      context,
      hero,
      camera,
      viewport,
      hero.id === state.playerHeroId,
    );
  }
  drawEffects(context, state, camera, viewport);
  drawCombatVisuals(context,intent.combatVisuals??[],state.time+state.accumulator,camera,viewport);
  drawIntent(context, state, camera, viewport, intent);
  drawDamagePopups(context,intent.damagePopups??[],state.time+state.accumulator,camera,viewport);

  const boundsTopLeft = worldToScreen({ x: 0, y: 0 }, camera, viewport);
  context.strokeStyle = "rgba(227, 237, 224, .2)";
  context.lineWidth = 3;
  context.strokeRect(
    boundsTopLeft.x,
    boundsTopLeft.y,
    MAP_WIDTH,
    MAP_HEIGHT,
  );
};

const minimapPoint = (
  point: Vec2,
  viewport: Viewport,
): Vec2 => ({
  x: (point.x / MAP_WIDTH) * viewport.width,
  y: (point.y / MAP_HEIGHT) * viewport.height,
});

export const minimapToWorld = (
  point: Vec2,
  viewport: Viewport,
): Vec2 => ({
  x: clamp((point.x / viewport.width) * MAP_WIDTH, 0, MAP_WIDTH),
  y: clamp((point.y / viewport.height) * MAP_HEIGHT, 0, MAP_HEIGHT),
});

/** A direct attack is the only order that pursues a specific target beyond
 * attack range. Ground attack-move and hold must not become pursuit. */
export function directPlayerAttackTarget(state:GameState):TargetableEntity|null {
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  if(state.status!=="playing"||!player?.alive||player.order.type!=="attack")return null;
  return [...state.heroes,...state.creeps,...state.towers,...state.cores].find(entity=>
    entity.id===player.order.targetId&&entity.alive&&entity.team!==player.team&&
    !(entity.kind==="core"&&entity.shielded))??null;
}

/** The player's own temporary A/H target must already exist in the native
 * order and still be a legal ordinary attack within the real range. No
 * target search, prediction, visibility override or new order is involved. */
export function automaticPlayerAttackTarget(state:GameState):{target:TargetableEntity;mode:"hold"|"attackMove";preview:PlayerAttackPreview}|null {
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  if(state.status!=="playing"||!player?.alive||(player.order.type!=="hold"&&player.order.type!=="attackMove")||!player.order.targetId)return null;
  const target=[...state.heroes,...state.creeps,...state.towers,...state.cores].find(entity=>
    entity.id===player.order.targetId&&entity.alive&&entity.team!==player.team);
  if(!target)return null;
  const preview=previewPlayerAttack(state,target.id);
  if(!preview||preview.blocked||!preview.inRange)return null;
  return {target,mode:player.order.type,preview};
}

/** Direct pursuit retains its original priority and may be outside range.
 * A/H can focus only its already engaged native in-range target. */
export function playerAttackFocus(state:GameState):{target:TargetableEntity;mode:"attack"|"hold"|"attackMove"}|null {
  const direct=directPlayerAttackTarget(state);
  return direct?{target:direct,mode:"attack"}:automaticPlayerAttackTarget(state);
}

/** Always describes the currently committed native player order, not a
 * pending aim or predicted action. A/H engagement uses the same legal
 * current target as camera focus; no opponent details are exposed. */
export function playerCommandReadout(state:GameState,focus=playerAttackFocus(state)):{order:HeroState["order"]["type"]|"dead"|"ended";phase:"order"|"engaged"|"unengaged";label:string} {
  if(state.status!=="playing")return {order:"ended",phase:"order",label:"对局结束"};
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  if(!player?.alive)return {order:"dead",phase:"order",label:"阵亡"};
  const order=player.order.type;
  if(order==="hold"||order==="attackMove"){
    const engaged=focus?.mode===order;
    return {order,phase:engaged?"engaged":"unengaged",
      label:order==="hold"?(engaged?"防守·交战":"原地防守"):(engaged?"攻击移动·交战":"攻击移动")};
  }
  return {order,phase:"order",label:order==="move"?"普通移动":order==="attack"?"锁定攻击":"待命"};
}

/** Ground orders show their fixed destination; direct attack tracks the
 * actual live target. Neither segment predicts a future movement path. */
export function minimapRoute(state:GameState,viewport:Viewport):{kind:"move"|"attackMove"|"attack";from:Vec2;to:Vec2}|null{
  const player=state.heroes.find(hero=>hero.id===state.playerHeroId);
  if(state.status!=="playing"||!player?.alive||viewport.width<=0||viewport.height<=0)return null;
  const order=player.order;
  const destination=order.type==="attack"?directPlayerAttackTarget(state)?.position:
    (order.type==="move"||order.type==="attackMove")?order.destination:null;
  if(!destination||!(order.type==="move"||order.type==="attackMove"||order.type==="attack"))return null;
  if(![player.position.x,player.position.y,destination.x,destination.y].every(Number.isFinite))return null;
  return {kind:order.type,from:minimapPoint(player.position,viewport),to:minimapPoint(destination,viewport)};
}

function drawMinimapRoute(context:CanvasRenderingContext2D,state:GameState,viewport:Viewport):void{
  const route=minimapRoute(state,viewport);
  if(!route)return;
  const {from,to,kind}=route,attacking=kind==="attackMove",pursuing=kind==="attack";
  // Distinct geometry as well as hue: solid cyan route/circle for ordinary
  // move; dashed orange route/diamond for attack-move; red crosshair for
  // a specific pursued target. Use CSS-pixel sizes
  // within the renderer's existing DPR transform, including compact maps.
  const color=pursuing?"#ff6689":attacking?"#ffb85f":"#79e7f0",radius=pursuing?6.5:4.5;
  context.save();context.lineCap="round";context.lineJoin="round";
  const segment=()=>{context.beginPath();context.moveTo(from.x,from.y);context.lineTo(to.x,to.y);};
  context.setLineDash(pursuing?[6,3]:attacking?[3,3]:[]);
  context.strokeStyle="rgba(4,9,10,.85)";context.lineWidth=3.5;segment();context.stroke();
  context.strokeStyle=color;context.lineWidth=1.5;segment();context.stroke();
  context.setLineDash([]);
  const marker=()=>{
    context.beginPath();
    if(attacking){context.moveTo(to.x,to.y-radius);context.lineTo(to.x+radius,to.y);context.lineTo(to.x,to.y+radius);context.lineTo(to.x-radius,to.y);context.closePath();}
    else if(pursuing)context.rect(to.x-radius,to.y-radius,radius*2,radius*2);
    else context.arc(to.x,to.y,radius,0,Math.PI*2);
  };
  marker();context.fillStyle="rgba(4,9,10,.9)";context.fill();
  context.strokeStyle=color;context.lineWidth=2;context.stroke();
  if(pursuing){context.beginPath();context.moveTo(to.x-radius-2,to.y);context.lineTo(to.x-radius+2,to.y);context.moveTo(to.x+radius-2,to.y);context.lineTo(to.x+radius+2,to.y);context.moveTo(to.x,to.y-radius-2);context.lineTo(to.x,to.y-radius+2);context.moveTo(to.x,to.y+radius-2);context.lineTo(to.x,to.y+radius+2);context.stroke();}
  context.restore();
}

export interface MinimapPendingDestination {
  kind: "moveTarget" | "attackMove";
  destination: Vec2;
}

/** A pending map click is only a destination preview, never a route or order. */
function drawMinimapPendingDestination(context:CanvasRenderingContext2D,state:GameState,viewport:Viewport,pending:MinimapPendingDestination|null):void{
  if(!pending||state.status!=="playing"||!state.heroes.find(hero=>hero.id===state.playerHeroId)?.alive)return;
  const target=minimapPoint(clampPosition(pending.destination),viewport),radius=6.5,arm=3.5;
  context.save();context.lineCap="round";context.lineJoin="round";
  context.beginPath();
  for(const dx of [-1,1])for(const dy of [-1,1]){
    context.moveTo(target.x+dx*(radius-arm),target.y+dy*radius);
    context.lineTo(target.x+dx*radius,target.y+dy*radius);
    context.lineTo(target.x+dx*radius,target.y+dy*(radius-arm));
  }
  context.strokeStyle="rgba(4,9,10,.9)";context.lineWidth=3.5;context.stroke();
  context.strokeStyle=pending.kind==="moveTarget"?"#d9f6f2":"#ffedd1";context.lineWidth=1.8;context.stroke();
  context.restore();
}

export const renderMinimap = (
  context: CanvasRenderingContext2D,
  state: GameState,
  camera: Camera,
  mainViewport: Viewport,
  viewport: Viewport,
  pending:MinimapPendingDestination|null=null,
) => {
  const background = context.createLinearGradient(
    0,
    0,
    viewport.width,
    viewport.height,
  );
  background.addColorStop(0, "#153324");
  background.addColorStop(1, "#361b17");
  context.fillStyle = background;
  context.fillRect(0, 0, viewport.width, viewport.height);

  context.save();
  context.lineCap = "round";
  for (const path of Object.values(LANE_PATHS)) {
    context.strokeStyle = "rgba(217, 196, 144, .24)";
    context.lineWidth = 4;
    context.beginPath();
    path.forEach((point, index) => {
      const mini = minimapPoint(point, viewport);
      if (index === 0) context.moveTo(mini.x, mini.y);
      else context.lineTo(mini.x, mini.y);
    });
    context.stroke();
  }
  context.restore();

  for (const team of ["verdant", "ember"] as const) {
    const point = minimapPoint(CORE_POSITIONS[team], viewport);
    context.fillStyle = TEAM_COLORS[team].main;
    context.fillRect(point.x - 4, point.y - 4, 8, 8);
  }
  for (const tower of state.towers) {
    if (!tower.alive) continue;
    const point = minimapPoint(tower.position, viewport);
    context.fillStyle = TEAM_COLORS[tower.team].main;
    context.fillRect(point.x - 2.5, point.y - 2.5, 5, 5);
  }
  for (const creep of state.creeps) {
    if (!creep.alive) continue;
    const point = minimapPoint(creep.position, viewport);
    context.fillStyle = TEAM_COLORS[creep.team].main;
    context.globalAlpha = 0.45;
    context.fillRect(point.x - 0.8, point.y - 0.8, 1.6, 1.6);
  }
  context.globalAlpha = 1;
  // A true pending hostile impact covering the local hero can be located
  // even while the main camera is elsewhere. Map anisotropy is intentional:
  // the ellipse is the native circular centre-radius projected onto the map.
  for(const threat of playerMeteorThreats(state)){
    const p=minimapPoint(threat.position,viewport);
    context.save();context.strokeStyle="#ff3c95";context.fillStyle="rgba(255,60,149,.14)";
    context.lineWidth=1.5;context.setLineDash([3,2]);context.beginPath();
    context.ellipse(p.x,p.y,threat.centerRadius/MAP_WIDTH*viewport.width,threat.centerRadius/MAP_HEIGHT*viewport.height,0,0,Math.PI*2);
    context.fill();context.stroke();context.restore();
  }
  drawMinimapRoute(context,state,viewport);
  drawMinimapPendingDestination(context,state,viewport,pending);
  for (const hero of state.heroes) {
    if (!hero.alive) continue;
    const point = minimapPoint(hero.position, viewport);
    context.beginPath();
    context.arc(
      point.x,
      point.y,
      hero.id === state.playerHeroId ? 4 : 2.5,
      0,
      Math.PI * 2,
    );
    context.fillStyle =
      hero.id === state.playerHeroId ? "#f2d67d" : TEAM_COLORS[hero.team].main;
    context.fill();
  }

  const left = clamp(
    ((camera.x - mainViewport.width / 2) / MAP_WIDTH) * viewport.width,
    0,
    viewport.width,
  );
  const top = clamp(
    ((camera.y - mainViewport.height / 2) / MAP_HEIGHT) * viewport.height,
    0,
    viewport.height,
  );
  context.strokeStyle = "rgba(242, 232, 199, .72)";
  context.lineWidth = 1;
  context.strokeRect(
    left,
    top,
    Math.min(
      viewport.width - left,
      (mainViewport.width / MAP_WIDTH) * viewport.width,
    ),
    Math.min(
      viewport.height - top,
      (mainViewport.height / MAP_HEIGHT) * viewport.height,
    ),
  );
};

export const pickEnemy = (
  state: GameState,
  position: Vec2,
  radius = 34,
  unitsOnly = false,
) => {
  const player = state.heroes.find((hero) => hero.id === state.playerHeroId);
  if (!player) return undefined;
  const candidates = [
    ...state.heroes,
    ...state.creeps,
    ...(unitsOnly ? [] : state.towers),
    ...(unitsOnly ? [] : state.cores),
  ].filter(
    (entity) =>
      entity.alive &&
      entity.team !== player.team &&
      Math.hypot(
        entity.position.x - position.x,
        entity.position.y - position.y,
      ) <= entity.radius + radius,
  );
  return candidates.sort(
    (left, right) =>
      Math.hypot(
        left.position.x - position.x,
        left.position.y - position.y,
      ) -
      Math.hypot(
        right.position.x - position.x,
        right.position.y - position.y,
      ),
  )[0];
};


export interface AttackAimGuide {
  center: Vec2;
  bodyRange: number;
  centerRange: number;
  target: {id:string;position:Vec2;radius:number} | null;
  preview: PlayerAttackPreview | null;
  status: "ground" | "approach" | "cooldown" | "ready" | "blocked";
}

/** The A cursor uses the same enemy hit-test and ordinary attack preview as
 * confirmation/inspection. Out-of-range remains a valid attack order:
 * this guide reports immediate reach, not permission to issue an order. */
export function previewAttackAimAtPoint(state:GameState,point:Vec2|null):AttackAimGuide|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(state.status!=="playing"||!hero?.alive)return null;
  const target=point?pickEnemy(state,point,32):undefined;
  const preview=target?previewPlayerAttack(state,target.id):null;
  const bodyRange=hero.stats.attackRange+hero.radius;
  const status:AttackAimGuide["status"]=!preview?"ground":preview.blocked?"blocked":
    !preview.inRange?"approach":preview.cooldown>0?"cooldown":"ready";
  return {center:{...hero.position},bodyRange,centerRange:bodyRange+(target?.radius??0),
    target:target?{id:target.id,position:{...target.position},radius:target.radius}:null,preview,status};
}

export const attackAimColor=(guide:AttackAimGuide):string=>
  guide.status==="ready"?"#a8edbf":guide.status==="ground"?"#79e7f0":
    guide.status==="blocked"?"#a6b1ba":"#ffd495";

export function attackAimText(guide:AttackAimGuide):string{
  if(guide.status==="ground")return "普攻射程 · 圆线到目标边缘";
  if(guide.status==="approach")return "射程外 · 点击后接近";
  if(guide.status==="cooldown")return `射程内 · 普攻冷却 ${guide.preview!.cooldown.toFixed(1)} 秒`;
  if(guide.status==="ready")return "射程内 · 可立即普攻";
  return guide.preview?.blocked==="shielded-core"?"核心受护盾保护":
    guide.preview?.blocked==="stunned"?"眩晕 · 暂不可普攻":"暂不可普攻";
}

/** Same pointer selection for confirmation and preview. Unit abilities
 * cannot target a building and use the native click hit radius. */
export function abilityPointerTarget(state: GameState, slot: AbilitySlot, point: Vec2): Vec2 | string | undefined {
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero)return undefined;
  return HERO_CLASSES[hero.heroClass].abilities[slot].targetMode==="unit"
    ? pickEnemy(state,point,55,true)?.id : point;
}

export function previewAbilityAtPoint(state: GameState, slot: AbilitySlot, point: Vec2): PlayerAbilityPreview | null {
  return previewPlayerAbility(state,slot,abilityPointerTarget(state,slot,point));
}

/** Inspection must agree with the actual pointer command. In unit-skill
 * aim mode use the native unit-only target (including its larger click halo)
 * and never fall back to an ordinary attack target or a stale order.
 * Point/self skills and ordinary attack inspection retain existing semantics. */
export interface PlayerInspectionSelection {
  target: TargetableEntity;
  source: "hover" | "order" | "ability";
  ability?: {name:string;preview:PlayerAbilityPreview;distance:number};
}
export function playerInspectionSelection(state:GameState,point:Vec2|null,aim:AimMode|null):PlayerInspectionSelection|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing")return null;
  if(aim==="moveTarget")return null;
  if(isAbilityAim(aim)&&HERO_CLASSES[hero.heroClass].abilities[aim].targetMode==="unit"){
    if(!point)return null;
    const preview=previewAbilityAtPoint(state,aim,point);
    const target=preview?.targetId?[...state.heroes,...state.creeps].find(e=>e.id===preview.targetId&&e.alive&&e.team!==hero.team):undefined;
    if(!target||!preview)return null;
    return {target,source:"ability",ability:{name:HERO_CLASSES[hero.heroClass].abilities[aim].name,preview,
      distance:Math.hypot(hero.position.x-target.position.x,hero.position.y-target.position.y)}};
  }
  const hover=point?pickEnemy(state,point,32):undefined;
  if(hover)return {target:hover,source:"hover"};
  const activeId=(hero.order.type==="attack"||hero.order.type==="attackMove"||hero.order.type==="hold")?hero.order.targetId:undefined;
  const target=activeId?[...state.heroes,...state.creeps,...state.towers,...state.cores]
    .find(e=>e.id===activeId&&e.alive&&e.team!==hero.team):undefined;
  return target?{target,source:"order"}:null;
}

export interface FriendlyTowerInspection {
  id:string;
  lane:TowerState["lane"];
  tier:TowerState["tier"];
  health:number;
  maxHealth:number;
  baseRange:number;
  lockedTarget:HeroState|CreepState|null;
}

/** Only a currently visible friendly tower under the unarmed inspection
 * pointer. Existing enemy/attack inspection always takes precedence.
 * Never predict a tower's next target or disclose an offscreen lock. */
export function visibleFriendlyTowerInspection(state:GameState,point:Vec2|null,aim:AimMode|null,
  visible:(point:Vec2)=>boolean):FriendlyTowerInspection|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing"||aim!==null||!point||playerInspectionSelection(state,point,aim))return null;
  const tower=state.towers.filter(t=>t.alive&&t.team===hero.team&&Math.hypot(t.position.x-point.x,t.position.y-point.y)<=t.radius+32&&visible(t.position))
    .sort((a,b)=>Math.hypot(a.position.x-point.x,a.position.y-point.y)-Math.hypot(b.position.x-point.x,b.position.y-point.y))[0];
  if(!tower)return null;
  const target=tower.targetId?[...state.heroes,...state.creeps].find(t=>t.id===tower.targetId&&t.alive&&t.team!==tower.team&&
    Math.hypot(t.position.x-tower.position.x,t.position.y-tower.position.y)<=tower.attackRange+t.radius&&visible(t.position)):undefined;
  return {id:tower.id,lane:tower.lane,tier:tower.tier,health:tower.health,maxHealth:tower.maxHealth,
    baseRange:tower.attackRange,lockedTarget:target??null};
}

export interface FriendlyHeroInspection {
  id:string;
  name:string;
  heroClass:HeroState["heroClass"];
  level:number;
  health:number;
  maxHealth:number;
}

/** Read only a currently visible, living friendly non-player hero under
 * the unarmed pointer. Existing enemy/attack and friendly tower panels win.
 * Do not expose other combat state, AI orders or any offscreen information. */
export function visibleFriendlyHeroInspection(state:GameState,point:Vec2|null,aim:AimMode|null,
  visible:(point:Vec2)=>boolean):FriendlyHeroInspection|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing"||aim!==null||!point||
    playerInspectionSelection(state,point,aim)||visibleFriendlyTowerInspection(state,point,aim,visible))return null;
  let ally:HeroState|undefined;
  let nearest=Infinity;
  for(const candidate of state.heroes){
    if(!candidate.alive||candidate.id===hero.id||candidate.team!==hero.team)continue;
    const distance=Math.hypot(candidate.position.x-point.x,candidate.position.y-point.y);
    if(distance<=candidate.radius+32&&distance<nearest&&visible(candidate.position)){
      ally=candidate;nearest=distance;
    }
  }
  return ally?{id:ally.id,name:ally.name,heroClass:ally.heroClass,level:ally.level,health:ally.health,maxHealth:ally.stats.maxHealth}:null;
}

/** The explicit pure-ground move cursor previews exactly the native
 * destination clamp, not an enemy selection halo or a new movement rule. */
export function previewMoveAim(state:GameState,point:Vec2|null):Vec2|null{
  const hero=state.heroes.find(h=>h.id===state.playerHeroId);
  if(!hero?.alive||state.status!=="playing"||!point||!Number.isFinite(point.x)||!Number.isFinite(point.y))return null;
  return clampPosition(point);
}
