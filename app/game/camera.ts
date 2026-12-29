import type { Vec2 } from "./types";
import { clampCamera, type Camera, type Viewport } from "./render";

export const DEFAULT_TIME_SCALE = 0.5;
export const TIME_SCALES = [0.5, 1, 2] as const;
export const CAMERA_SPEED = 760;
export const EDGE_SCROLL_ZONE = 28;

export function nextTimeScale(scale: number): number {
  const i = TIME_SCALES.findIndex((value) => value === scale);
  return TIME_SCALES[(i + 1) % TIME_SCALES.length];
}

/** The game draws a virtual cursor while the browser owns the physical mouse. */
export function clampCursor(point: Vec2, viewport: Viewport): Vec2 {
  return {
    x: Math.max(0, Math.min(Math.max(0, viewport.width - 1), point.x)),
    y: Math.max(0, Math.min(Math.max(0, viewport.height - 1), point.y)),
  };
}

export function moveCursor(point: Vec2, delta: Vec2, viewport: Viewport): Vec2 {
  return clampCursor({ x: point.x + delta.x, y: point.y + delta.y }, viewport);
}

/** Edge pressure ramps smoothly to full speed. Opposing keyboard input cancels
 * the edge rather than creating a double-speed diagonal. */
export function cameraDirection(
  cursor: Vec2 | null,
  viewport: Viewport,
  keys: ReadonlySet<string>,
): Vec2 {
  const axis = (point: number, size: number) => {
    const zone = Math.min(EDGE_SCROLL_ZONE, size / 3);
    if (zone <= 0) return 0;
    if (point < zone) return -(1 - Math.max(0, point) / zone);
    if (point >= size - zone) return 1 - Math.max(0, size - 1 - point) / zone;
    return 0;
  };
  const keyboardX = Number(keys.has("ArrowRight")) - Number(keys.has("ArrowLeft"));
  const keyboardY = Number(keys.has("ArrowDown")) - Number(keys.has("ArrowUp"));
  const combine = (a: number, b: number) => Math.max(-1, Math.min(1, a + b));
  const x = combine(keyboardX, cursor ? axis(cursor.x, viewport.width) : 0);
  const y = combine(keyboardY, cursor ? axis(cursor.y, viewport.height) : 0);
  const magnitude = Math.max(1, Math.hypot(x, y));
  return { x: x / magnitude, y: y / magnitude };
}

export function panCamera(camera: Camera, viewport: Viewport, direction: Vec2, wallSeconds: number): Camera {
  return clampCamera({
    x: camera.x + direction.x * CAMERA_SPEED * wallSeconds,
    y: camera.y + direction.y * CAMERA_SPEED * wallSeconds,
  }, viewport);
}

/** Space is a temporary camera override, not a hero instruction. The map
 * remains clamped even when the followed hero is near its boundary. */
export function cameraForFrame(
  camera: Camera, viewport: Viewport, cursor: Vec2 | null,
  keys: ReadonlySet<string>, wallSeconds: number, canNavigate: boolean,
  playerPosition: Vec2 | null,
  pointerOverBattlefield = true,
): Camera {
  if (!canNavigate) return clampCamera(camera, viewport);
  if (keys.has(" ") && playerPosition) return clampCamera(playerPosition, viewport);
  // HUD overlap must not create incidental pointer pressure. Keyboard and
  // Space follow still work even when the physical pointer is over controls.
  return panCamera(camera, viewport, cameraDirection(pointerOverBattlefield?cursor:null, viewport, keys), wallSeconds);
}
