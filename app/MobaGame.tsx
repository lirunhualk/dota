"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent as ReactMouseEvent,
} from "react";
import {
  HERO_CLASSES,
  SHOP_ITEMS,
} from "./game/config";
import {
  buyItem,
  castAbility,
  createGameState,
  drainEvents,
  issueAttack,
  issueMove,
  stepGame,
  stopHero,
} from "./game/engine";
import {
  clampCamera,
  minimapToWorld,
  pickEnemy,
  renderBattle,
  renderMinimap,
  screenToWorld,
  type Camera,
  type Viewport,
} from "./game/render";
import type {
  AbilitySlot,
  CommandResult,
  GameEvent,
  GameState,
  HeroClass,
  HeroState,
  ShopItemId,
  Team,
  Vec2,
} from "./game/types";

type Screen = "menu" | "battle";

interface FeedEntry {
  id: number;
  text: string;
}

interface TestBridge {
  snapshot: () => {
    tick: number;
    time: number;
    status: GameState["status"];
    heroes: number;
    ai: number;
    creeps: number;
    towersAlive: number;
    player: {
      position: Vec2;
      health: number;
      mana: number;
      gold: number;
      alive: boolean;
    } | null;
  } | null;
  advanceSeconds: (seconds: number) => void;
  setTimeScale: (scale: number) => void;
}

declare global {
  interface Window {
    __TRILANE_TEST__?: TestBridge;
  }
}

const HERO_OPTIONS: Array<{
  id: HeroClass;
  title: string;
  role: string;
  glyph: string;
  color: string;
  glow: string;
  summary: string;
}> = [
  {
    id: "guardian",
    title: "守卫者",
    role: "近战 · 坦克 · 控制",
    glyph: "盾",
    color: "#397c59",
    glow: "rgba(99, 211, 155, .18)",
    summary: "正面承伤并震慑战场，适合第一次进入三线战场的玩家。",
  },
  {
    id: "ranger",
    title: "游侠",
    role: "远程 · 输出 · 机动",
    glyph: "弓",
    color: "#84652e",
    glow: "rgba(228, 188, 98, .19)",
    summary: "用射程控制交战距离，以贯风箭和箭雨清理成群敌人。",
  },
  {
    id: "arcanist",
    title: "秘术师",
    role: "法术 · 爆发 · 位移",
    glyph: "星",
    color: "#4c5b8b",
    glow: "rgba(122, 145, 232, .2)",
    summary: "在安全距离施放奥术与星陨，拥有最高的技能爆发。",
  },
];

const ABILITY_GLYPHS: Record<AbilitySlot, string> = {
  Q: "✦",
  W: "❈",
  E: "➳",
  R: "✺",
};

const ITEM_GLYPHS: Record<ShopItemId, string> = {
  ironwood_blade: "刃",
  watchers_plate: "甲",
  wind_boots: "靴",
  sage_orb: "珠",
  blood_fang: "牙",
  swift_gloves: "迅",
  renewal_tonic: "药",
  wayfarer_stone: "符",
};

const TEAM_LABELS: Record<Team, string> = {
  verdant: "苍翠军团",
  ember: "烬火军团",
};

const LANE_LABELS = {
  top: "上路",
  mid: "中路",
  bottom: "下路",
} as const;

const formatTime = (seconds: number): string => {
  const whole = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(whole / 60);
  return `${minutes.toString().padStart(2, "0")}:${(whole % 60)
    .toString()
    .padStart(2, "0")}`;
};

const percent = (value: number, max: number): number =>
  Math.max(0, Math.min(100, (value / Math.max(1, max)) * 100));

const getPlayer = (state: GameState | null): HeroState | null =>
  state?.heroes.find((hero) => hero.id === state.playerHeroId) ?? null;

const snapshotForUi = (state: GameState): GameState => ({
  ...state,
  heroes: [...state.heroes],
  creeps: [...state.creeps],
  towers: [...state.towers],
  cores: [...state.cores],
  scheduledEffects: [...state.scheduledEffects],
  events: [],
});

const describeEvent = (
  event: GameEvent,
  state: GameState,
): string | null => {
  if (event.type === "wave") {
    return `第 ${event.waveNumber} 波士兵已向三路推进`;
  }
  if (event.type === "levelUp") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    return `${hero?.name ?? "英雄"} 升到了 ${event.level} 级`;
  }
  if (event.type === "purchase") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    if (!hero?.isPlayer) return null;
    return `购入 ${SHOP_ITEMS[event.itemId].name}`;
  }
  if (event.type === "towerDestroyed") {
    return `${TEAM_LABELS[event.team]}的${LANE_LABELS[event.lane]} ${
      event.tier === 1 ? "外塔" : "内塔"
    }已被摧毁`;
  }
  if (event.type === "coreExposed") {
    return `${TEAM_LABELS[event.team]}核心护盾已经解除`;
  }
  if (event.type === "respawn") {
    const hero = state.heroes.find((unit) => unit.id === event.heroId);
    return hero?.isPlayer ? "你已在泉水复活" : null;
  }
  if (event.type === "death" && event.entityKind === "hero") {
    const hero = state.heroes.find((unit) => unit.id === event.entityId);
    return hero ? `${hero.name} 已阵亡` : null;
  }
  if (event.type === "gameOver") {
    return `${TEAM_LABELS[event.winner]}摧毁了敌方核心`;
  }
  return null;
};

const canvasViewport = (
  canvas: HTMLCanvasElement,
): {
  context: CanvasRenderingContext2D;
  viewport: Viewport;
} | null => {
  const context = canvas.getContext("2d");
  if (!context) return null;
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const width = Math.max(1, Math.round(rect.width * dpr));
  const height = Math.max(1, Math.round(rect.height * dpr));
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  context.setTransform(dpr, 0, 0, dpr, 0, 0);
  return {
    context,
    viewport: { width: rect.width, height: rect.height },
  };
};

const commandMessage = (result: CommandResult, fallback: string): string =>
  result.ok ? fallback : result.reason ?? "指令未能执行";

export function MobaGame() {
  const [screen, setScreen] = useState<Screen>("menu");
  const [selectedClass, setSelectedClass] =
    useState<HeroClass>("guardian");
  const [gameState, setGameState] = useState<GameState | null>(null);
  const [paused, setPaused] = useState(false);
  const [timeScale, setTimeScale] = useState(1);
  const [aiming, setAiming] = useState<AbilitySlot | null>(null);
  const [shopOpen, setShopOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [feed, setFeed] = useState<FeedEntry[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  const stateRef = useRef<GameState | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const minimapRef = useRef<HTMLCanvasElement | null>(null);
  const shopDialogRef = useRef<HTMLElement | null>(null);
  const helpDialogRef = useRef<HTMLElement | null>(null);
  const cameraRef = useRef<Camera>({ x: 520, y: 1660 });
  const viewportRef = useRef<Viewport>({ width: 1280, height: 720 });
  const mouseWorldRef = useRef<Vec2 | null>(null);
  const mouseScreenRef = useRef<Vec2 | null>(null);
  const mouseInsideRef = useRef(false);
  const keysRef = useRef(new Set<string>());
  const followHeroRef = useRef(true);
  const pausedRef = useRef(paused);
  const timeScaleRef = useRef(timeScale);
  const aimingRef = useRef(aiming);
  const feedSerialRef = useRef(0);
  const seedSerialRef = useRef(20_260_727);
  const toastTimerRef = useRef<number | null>(null);

  const player = getPlayer(gameState);
  const heroDefinition = player ? HERO_CLASSES[player.heroClass] : null;

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    timeScaleRef.current = timeScale;
  }, [timeScale]);

  useEffect(() => {
    aimingRef.current = aiming;
  }, [aiming]);

  const notify = useCallback((message: string) => {
    setToast(message);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null);
      toastTimerRef.current = null;
    }, 2400);
  }, []);

  const pushEvents = useCallback((events: GameEvent[], state: GameState) => {
    const messages = events
      .map((event) => describeEvent(event, state))
      .filter((message): message is string => Boolean(message))
      .map((text) => ({
        id: (feedSerialRef.current += 1),
        text,
      }));
    if (messages.length > 0) {
      setFeed((current) => [...messages, ...current].slice(0, 5));
    }
  }, []);

  const startMatch = useCallback(
    (heroClass: HeroClass = selectedClass) => {
      seedSerialRef.current += 1;
      const nextState = createGameState(heroClass, seedSerialRef.current);
      stateRef.current = nextState;
      setGameState(snapshotForUi(nextState));
      const nextPlayer = getPlayer(nextState);
      if (nextPlayer) {
        cameraRef.current = { ...nextPlayer.position };
      }
      followHeroRef.current = true;
      mouseWorldRef.current = null;
      setFeed([
        {
          id: (feedSerialRef.current += 1),
          text: "第一波士兵已经出发 · 先在泉水购买装备",
        },
        {
          id: (feedSerialRef.current += 1),
          text: "右键移动，Q/W/E/R 施法，B 打开商店",
        },
      ]);
      setPaused(false);
      setTimeScale(1);
      setAiming(null);
      setShopOpen(false);
      setHelpOpen(false);
      setScreen("battle");
    },
    [selectedClass],
  );

  const perform = useCallback(
    (result: CommandResult, successMessage?: string) => {
      if (!result.ok) {
        notify(result.reason ?? "指令未能执行");
      } else if (successMessage) {
        notify(successMessage);
      }
      const state = stateRef.current;
      if (state) setGameState(snapshotForUi(state));
      return result.ok;
    },
    [notify],
  );

  const beginAbility = useCallback(
    (slot: AbilitySlot) => {
      const state = stateRef.current;
      const currentPlayer = getPlayer(state);
      if (!state || !currentPlayer) return;
      const ability = HERO_CLASSES[currentPlayer.heroClass].abilities[slot];
      if (!currentPlayer.alive) {
        notify(`等待复活：${currentPlayer.respawnRemaining.toFixed(1)} 秒`);
        return;
      }
      if (currentPlayer.cooldowns[slot] > 0) {
        notify(`${ability.name}还有 ${currentPlayer.cooldowns[slot].toFixed(1)} 秒`);
        return;
      }
      if (currentPlayer.mana < ability.manaCost) {
        notify("法力不足");
        return;
      }
      if (ability.targetMode === "self") {
        perform(castAbility(state, slot), `施放 ${ability.name}`);
        setAiming(null);
        return;
      }
      setAiming(slot);
    },
    [notify, perform],
  );

  useEffect(() => {
    if (screen !== "battle") return;
    let animationFrame = 0;
    let previousTime = performance.now();
    let lastUiUpdate = 0;
    let lastMinimapUpdate = 0;

    const frame = (now: number) => {
      const elapsed = Math.min(0.1, Math.max(0, (now - previousTime) / 1000));
      previousTime = now;
      const state = stateRef.current;
      const canvas = canvasRef.current;

      if (state && !pausedRef.current && state.status === "playing") {
        stepGame(state, elapsed * timeScaleRef.current);
        const events = drainEvents(state);
        if (events.length > 0) pushEvents(events, state);
      }

      if (canvas && state) {
        const prepared = canvasViewport(canvas);
        if (prepared) {
          const { context, viewport } = prepared;
          viewportRef.current = viewport;
          const pressed = keysRef.current;
          const cameraSpeed = 650 * elapsed;
          let xDirection = 0;
          let yDirection = 0;
          if (pressed.has("ArrowLeft")) xDirection -= 1;
          if (pressed.has("ArrowRight")) xDirection += 1;
          if (pressed.has("ArrowUp")) yDirection -= 1;
          if (pressed.has("ArrowDown")) yDirection += 1;

          const pointer = mouseScreenRef.current;
          if (mouseInsideRef.current && pointer && !aimingRef.current) {
            const edge = 16;
            if (pointer.x < edge) xDirection -= 1;
            if (pointer.x > viewport.width - edge) xDirection += 1;
            if (pointer.y < edge) yDirection -= 1;
            if (pointer.y > viewport.height - edge) yDirection += 1;
          }
          if (xDirection !== 0 || yDirection !== 0) {
            followHeroRef.current = false;
            const magnitude = Math.hypot(xDirection, yDirection) || 1;
            cameraRef.current.x += (xDirection / magnitude) * cameraSpeed;
            cameraRef.current.y += (yDirection / magnitude) * cameraSpeed;
          } else if (followHeroRef.current) {
            const currentPlayer = getPlayer(state);
            if (currentPlayer?.alive) {
              const followStrength = Math.min(1, elapsed * 8);
              cameraRef.current.x +=
                (currentPlayer.position.x - cameraRef.current.x) *
                followStrength;
              cameraRef.current.y +=
                (currentPlayer.position.y - cameraRef.current.y) *
                followStrength;
            }
          }
          cameraRef.current = clampCamera(cameraRef.current, viewport);
          renderBattle(context, state, cameraRef.current, viewport, {
            aiming: aimingRef.current,
            mouseWorld: mouseWorldRef.current,
          });
        }
      }

      if (now - lastMinimapUpdate > 80 && minimapRef.current && state) {
        lastMinimapUpdate = now;
        const prepared = canvasViewport(minimapRef.current);
        if (prepared) {
          renderMinimap(
            prepared.context,
            state,
            cameraRef.current,
            viewportRef.current,
            prepared.viewport,
          );
        }
      }

      if (now - lastUiUpdate > 100) {
        lastUiUpdate = now;
        if (state) setGameState(snapshotForUi(state));
      }
      animationFrame = window.requestAnimationFrame(frame);
    };

    animationFrame = window.requestAnimationFrame(frame);
    return () => window.cancelAnimationFrame(animationFrame);
  }, [pushEvents, screen]);

  useEffect(() => {
    if (screen !== "battle") return;
    const pressedKeys = keysRef.current;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.repeat && !event.key.startsWith("Arrow")) return;
      const key = event.key.length === 1 ? event.key.toUpperCase() : event.key;
      const target = event.target;
      const isInteractive =
        target instanceof HTMLElement &&
        Boolean(
          target.closest(
            "button, input, select, textarea, a, [contenteditable='true']",
          ),
        );
      if (isInteractive && key !== "Escape") return;
      if ((shopOpen || helpOpen) && key !== "Escape") return;
      if (
        ["Q", "W", "E", "R", "B", "P", "S", " ", "Escape"].includes(key) ||
        key.startsWith("Arrow")
      ) {
        event.preventDefault();
      }
      if (key.startsWith("Arrow")) {
        pressedKeys.add(key);
        return;
      }
      if (key === "Escape") {
        if (helpOpen) setHelpOpen(false);
        else if (shopOpen) setShopOpen(false);
        else setAiming(null);
        return;
      }
      if (key === "P") {
        setPaused((value) => !value);
        return;
      }
      if (key === "B") {
        setHelpOpen(false);
        setShopOpen((value) => !value);
        setAiming(null);
        return;
      }
      if (key === "S" && stateRef.current) {
        perform(stopHero(stateRef.current), "已停止当前指令");
        return;
      }
      if (key === " ") {
        const currentPlayer = getPlayer(stateRef.current);
        if (currentPlayer) cameraRef.current = { ...currentPlayer.position };
        followHeroRef.current = true;
        return;
      }
      if (["Q", "W", "E", "R"].includes(key)) {
        beginAbility(key as AbilitySlot);
      }
    };
    const onKeyUp = (event: KeyboardEvent) => {
      pressedKeys.delete(event.key);
    };
    const clearPressedKeys = () => pressedKeys.clear();
    const onVisibilityChange = () => {
      if (document.visibilityState !== "visible") clearPressedKeys();
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", clearPressedKeys);
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", clearPressedKeys);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      pressedKeys.clear();
    };
  }, [beginAbility, helpOpen, perform, screen, shopOpen]);

  useEffect(() => {
    const dialog = helpOpen
      ? helpDialogRef.current
      : shopOpen
        ? shopDialogRef.current
        : null;
    if (!dialog) return;
    const previouslyFocused =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    const focusable = Array.from(
      dialog.querySelectorAll<HTMLElement>(
        "button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex='-1'])",
      ),
    );
    focusable[0]?.focus();

    const trapFocus = (event: KeyboardEvent) => {
      if (event.key !== "Tab" || focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    dialog.addEventListener("keydown", trapFocus);
    return () => {
      dialog.removeEventListener("keydown", trapFocus);
      previouslyFocused?.focus();
    };
  }, [helpOpen, shopOpen]);

  useEffect(() => {
    window.__TRILANE_TEST__ = {
      snapshot: () => {
        const state = stateRef.current;
        const currentPlayer = getPlayer(state);
        if (!state) return null;
        return {
          tick: state.tick,
          time: state.time,
          status: state.status,
          heroes: state.heroes.length,
          ai: state.heroes.filter((hero) => !hero.isPlayer).length,
          creeps: state.creeps.length,
          towersAlive: state.towers.filter((tower) => tower.alive).length,
          player: currentPlayer
            ? {
                position: { ...currentPlayer.position },
                health: currentPlayer.health,
                mana: currentPlayer.mana,
                gold: currentPlayer.gold,
                alive: currentPlayer.alive,
              }
            : null,
        };
      },
      advanceSeconds: (seconds: number) => {
        const state = stateRef.current;
        if (!state || !Number.isFinite(seconds) || seconds <= 0) return;
        let remaining = Math.min(seconds, 1_800);
        while (remaining > 0 && state.status === "playing") {
          const slice = Math.min(1, remaining);
          stepGame(state, slice);
          remaining -= slice;
        }
        pushEvents(drainEvents(state), state);
        setGameState(snapshotForUi(state));
      },
      setTimeScale: (scale: number) => {
        if (![1, 2, 4].includes(scale)) return;
        setTimeScale(scale);
      },
    };
    return () => {
      delete window.__TRILANE_TEST__;
    };
  }, [pushEvents]);

  useEffect(
    () => () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    },
    [],
  );

  const pointerPosition = (
    event: ReactMouseEvent<HTMLCanvasElement>,
  ): { screen: Vec2; world: Vec2 } | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const point = {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    };
    return {
      screen: point,
      world: screenToWorld(point, cameraRef.current, {
        width: rect.width,
        height: rect.height,
      }),
    };
  };

  const handlePointerMove = (event: ReactMouseEvent<HTMLCanvasElement>) => {
    const position = pointerPosition(event);
    if (!position) return;
    mouseScreenRef.current = position.screen;
    mouseWorldRef.current = position.world;
  };

  const handleCanvasMouseDown = (
    event: ReactMouseEvent<HTMLCanvasElement>,
  ) => {
    const state = stateRef.current;
    const position = pointerPosition(event);
    if (!state || !position) return;
    if (event.button === 2) {
      event.preventDefault();
      if (aimingRef.current) {
        setAiming(null);
        return;
      }
      const target = pickEnemy(state, position.world, 32);
      if (target) {
        perform(issueAttack(state, target.id));
      } else {
        perform(issueMove(state, position.world));
      }
      return;
    }
    if (event.button !== 0 || !aimingRef.current) return;

    const slot = aimingRef.current;
    const currentPlayer = getPlayer(state);
    if (!currentPlayer) return;
    const ability = HERO_CLASSES[currentPlayer.heroClass].abilities[slot];
    let result: CommandResult;
    if (ability.targetMode === "unit") {
      const target = pickEnemy(state, position.world, 55, true);
      if (!target) {
        notify("请点击一个敌方单位");
        return;
      }
      result = castAbility(state, slot, target.id);
    } else {
      result = castAbility(state, slot, position.world);
    }
    if (perform(result, result.ok ? `施放 ${ability.name}` : undefined)) {
      setAiming(null);
    }
  };

  const handleMinimapClick = (
    event: ReactMouseEvent<HTMLCanvasElement>,
  ) => {
    const canvas = minimapRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    cameraRef.current = minimapToWorld(
      { x: event.clientX - rect.left, y: event.clientY - rect.top },
      { width: rect.width, height: rect.height },
    );
    followHeroRef.current = false;
  };

  const score = useMemo(() => {
    const state = gameState;
    if (!state) return { verdant: 0, ember: 0 };
    return {
      verdant: state.heroes
        .filter((hero) => hero.team === "verdant")
        .reduce((sum, hero) => sum + hero.kills, 0),
      ember: state.heroes
        .filter((hero) => hero.team === "ember")
        .reduce((sum, hero) => sum + hero.kills, 0),
    };
  }, [gameState]);

  if (screen === "menu") {
    return (
      <main className="game-shell menu-shell" data-testid="main-menu">
        <div className="launch-screen">
          <section className="launch-copy" aria-labelledby="game-title">
            <div className="brand-mark" aria-hidden="true">
              A
            </div>
            <p className="eyebrow">Single-player three-lane battle</p>
            <h1 id="game-title">
              远古守卫
              <span>三线战场</span>
            </h1>
            <p className="launch-lead">
              一场完整的本地 5v5 单机对战。你将与四名友军 AI
              并肩，面对五名敌军 AI，沿三路推进、购买装备、摧毁防御塔并攻破核心。
            </p>
            <div className="feature-row" aria-label="游戏特性">
              <span className="feature-chip">1 真人 + 9 AI</span>
              <span className="feature-chip">三路 · 12 座塔</span>
              <span className="feature-chip">30Hz 确定性模拟</span>
              <span className="feature-chip">无需联网</span>
            </div>
          </section>

          <section className="selection-panel" aria-labelledby="hero-heading">
            <div className="selection-heading">
              <div>
                <p className="eyebrow">Choose your hero</p>
                <h2 id="hero-heading">选择本局英雄</h2>
              </div>
              <p>其余九席由 AI 接管</p>
            </div>
            <div className="hero-grid">
              {HERO_OPTIONS.map((option) => {
                const selected = selectedClass === option.id;
                return (
                  <button
                    type="button"
                    key={option.id}
                    data-testid={`hero-${option.id}`}
                    className={`hero-card${selected ? " selected" : ""}`}
                    aria-pressed={selected}
                    onClick={() => setSelectedClass(option.id)}
                    style={
                      {
                        "--hero-color": option.color,
                        "--hero-glow": option.glow,
                      } as CSSProperties
                    }
                  >
                    <span className="hero-sigil" aria-hidden="true">
                      {option.glyph}
                    </span>
                    <span className="hero-role">{option.role}</span>
                    <h3>{option.title}</h3>
                    <p>{option.summary}</p>
                    <span className="skill-pips" aria-label="四个英雄技能">
                      {(["Q", "W", "E", "R"] as const).map((slot) => (
                        <span key={slot}>{slot}</span>
                      ))}
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="start-row">
              <button
                type="button"
                className="primary-button"
                data-testid="start-game"
                onClick={() => startMatch()}
              >
                以{HERO_CLASSES[selectedClass].name}进入战场
              </button>
            </div>
            <p className="start-note">
              纯客户端运行 · 不使用原作模型、贴图、音乐或其他受保护素材
            </p>
          </section>
        </div>
      </main>
    );
  }

  const state = gameState;
  if (!state || !player || !heroDefinition) {
    return null;
  }

  const verdantCore = state.cores.find((core) => core.team === "verdant");
  const emberCore = state.cores.find((core) => core.team === "ember");
  const abilitySlots = ["Q", "W", "E", "R"] as const;
  const playerTeamWon = state.status === "victory";

  return (
    <main
      className="game-shell battle-shell"
      data-testid="game-ready"
      data-game-status={state.status}
    >
      <section className="game-stage" aria-label="三线战场">
        <canvas
          ref={canvasRef}
          className={`battle-canvas${aiming ? " targeting" : ""}`}
          data-testid="battle-canvas"
          aria-label="游戏战场；右键地面移动，右键敌人攻击"
          onContextMenu={(event) => event.preventDefault()}
          onMouseDown={handleCanvasMouseDown}
          onMouseMove={handlePointerMove}
          onMouseEnter={() => {
            mouseInsideRef.current = true;
          }}
          onMouseLeave={() => {
            mouseInsideRef.current = false;
          }}
        />

        <div className="topbar" aria-label="比赛比分">
          <div className="team-score verdant">
            <span className="score-dot" />
            <strong>苍翠 {score.verdant}</strong>
            <span className="core-meter" title="苍翠核心生命">
              <span
                style={{
                  width: `${percent(
                    verdantCore?.health ?? 0,
                    verdantCore?.maxHealth ?? 1,
                  )}%`,
                }}
              />
            </span>
          </div>
          <div className="match-clock">
            {formatTime(state.time)}
            <small>第 {state.waveNumber} 波</small>
          </div>
          <div className="team-score ember">
            <span className="core-meter" title="烬火核心生命">
              <span
                style={{
                  width: `${percent(
                    emberCore?.health ?? 0,
                    emberCore?.maxHealth ?? 1,
                  )}%`,
                }}
              />
            </span>
            <strong>{score.ember} 烬火</strong>
            <span className="score-dot" />
          </div>
        </div>

        <div className="quick-controls">
          <button
            type="button"
            className={`icon-button${paused ? " active" : ""}`}
            data-testid="pause-toggle"
            aria-label={paused ? "继续游戏" : "暂停游戏"}
            onClick={() => setPaused((value) => !value)}
          >
            {paused ? "继续 P" : "暂停 P"}
          </button>
          <button
            type="button"
            className="icon-button"
            data-testid="speed-toggle"
            aria-label={`当前游戏速度 ${timeScale} 倍`}
            onClick={() =>
              setTimeScale((value) => (value === 1 ? 2 : value === 2 ? 4 : 1))
            }
          >
            ×{timeScale}
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label="打开操作说明"
            onClick={() => {
              setShopOpen(false);
              setHelpOpen(true);
            }}
            onKeyDown={(event) => {
              if (event.key !== " ") return;
              event.preventDefault();
              setShopOpen(false);
              setHelpOpen(true);
            }}
          >
            帮助
          </button>
        </div>

        <div className="event-feed" aria-live="polite">
          {feed.map((entry) => (
            <div className="event-message" key={entry.id}>
              {entry.text}
            </div>
          ))}
        </div>

        {paused && <div className="pause-banner">游戏暂停</div>}
        {!player.alive && (
          <div className="targeting-banner" data-testid="respawn-status">
            阵亡 · {player.respawnRemaining.toFixed(1)} 秒后复活
          </div>
        )}
        {aiming && (
          <div className="targeting-banner" data-testid="targeting-status">
            {heroDefinition.abilities[aiming].name}：左键选择目标 ·
            右键或 Esc 取消
          </div>
        )}

        <div className="minimap-wrap">
          <canvas
            ref={minimapRef}
            className="minimap"
            data-testid="minimap"
            aria-label="小地图；点击移动镜头"
            onClick={handleMinimapClick}
          />
        </div>

        <div className="hud-bottom">
          <section className="hud-panel hero-status" aria-label="英雄状态">
            <div className="portrait" aria-hidden="true">
              {HERO_OPTIONS.find((option) => option.id === player.heroClass)
                ?.glyph ?? "英"}
              <span className="level-badge">{player.level}</span>
            </div>
            <div>
              <div className="hero-name">
                {player.name} · {heroDefinition.name}
              </div>
              <div className="status-bar">
                <span
                  style={{
                    width: `${percent(player.health, player.stats.maxHealth)}%`,
                  }}
                />
                <b>
                  {Math.ceil(player.health)} / {Math.round(player.stats.maxHealth)}
                </b>
              </div>
              <div className="status-bar mana">
                <span
                  style={{
                    width: `${percent(player.mana, player.stats.maxMana)}%`,
                  }}
                />
                <b>
                  {Math.ceil(player.mana)} / {Math.round(player.stats.maxMana)}
                </b>
              </div>
              <div className="stat-line">
                <span>
                  攻击 <b>{Math.round(player.stats.attackDamage)}</b>
                </span>
                <span>
                  护甲 <b>{player.stats.armor.toFixed(1)}</b>
                </span>
                <span>
                  K/D/A{" "}
                  <b>
                    {player.kills}/{player.deaths}/{player.assists}
                  </b>
                </span>
              </div>
              <div className="gold-line">
                <span aria-hidden="true">◆</span>
                {Math.floor(player.gold)} 金币
              </div>
            </div>
          </section>

          <section className="hud-panel action-panel" aria-label="技能栏">
            <div className="ability-row">
              {abilitySlots.map((slot) => {
                const ability = heroDefinition.abilities[slot];
                const cooldown = player.cooldowns[slot];
                const disabled =
                  !player.alive ||
                  cooldown > 0 ||
                  player.mana < ability.manaCost;
                return (
                  <button
                    type="button"
                    key={slot}
                    data-testid={`ability-${slot}`}
                    className={`ability-button${aiming === slot ? " aiming" : ""}${
                      disabled ? " disabled" : ""
                    }`}
                    disabled={disabled}
                    aria-label={`${slot} ${ability.name}；${ability.description}；消耗 ${ability.manaCost} 法力`}
                    title={`${ability.description}\n法力 ${ability.manaCost} · 冷却 ${ability.cooldown}s`}
                    onClick={() => beginAbility(slot)}
                  >
                    <span className="ability-key">{slot}</span>
                    <span className="ability-glyph" aria-hidden="true">
                      {ABILITY_GLYPHS[slot]}
                    </span>
                    <span className="ability-name">{ability.name}</span>
                    {cooldown > 0 && (
                      <span className="cooldown-cover">
                        {cooldown.toFixed(1)}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
            <div>
              <div className="experience-track" title="当前等级经验">
                <span
                  style={{ width: `${percent(player.xp, player.xpToNext)}%` }}
                />
              </div>
              <div className="command-hint">
                <span>
                  <kbd>右键</kbd> 移动/攻击
                </span>
                <span>
                  <kbd>S</kbd> 停止
                </span>
                <span>
                  <kbd>Space</kbd> 回中
                </span>
                <span>
                  <kbd>方向键</kbd> 镜头
                </span>
              </div>
            </div>
          </section>

          <section className="hud-panel inventory-panel" aria-label="物品栏">
            <div className="inventory-grid">
              {Array.from({ length: 6 }, (_, index) => {
                const itemId = player.inventory[index];
                return (
                  <div
                    className={`item-slot${itemId ? " filled" : ""}`}
                    key={index}
                    title={itemId ? SHOP_ITEMS[itemId].description : "空物品栏"}
                  >
                    {itemId ? SHOP_ITEMS[itemId].name : "空"}
                  </div>
                );
              })}
            </div>
            <button
              type="button"
              className="shop-button"
              data-testid="shop-toggle"
              onClick={() => {
                setHelpOpen(false);
                setShopOpen(true);
                setAiming(null);
              }}
            >
              <span aria-hidden="true">◆</span>
              商店 B
            </button>
          </section>
        </div>

        <output
          className="debug-readout"
          data-testid="debug-summary"
          aria-label="游戏运行状态"
        >
          heroes={state.heroes.length} ai=
          {state.heroes.filter((hero) => !hero.isPlayer).length} creeps=
          {state.creeps.length} towers=
          {state.towers.filter((tower) => tower.alive).length} tick={state.tick}{" "}
          status={state.status} player=({Math.round(player.position.x)},
          {Math.round(player.position.y)}) order={player.order.type} mana=
          {Math.round(player.mana)} gold={Math.floor(player.gold)} paused=
          {paused ? "yes" : "no"}
        </output>

        {toast && <div className="toast">{toast}</div>}

        {shopOpen && (
          <div className="overlay" role="presentation">
            <section
              ref={shopDialogRef}
              className="modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="shop-title"
              data-testid="shop-dialog"
            >
              <div className="modal-header">
                <div>
                  <h2 id="shop-title">泉水商店</h2>
                  <p>
                    当前 {Math.floor(player.gold)} 金币 ·
                    只有靠近己方泉水时才能购买
                  </p>
                </div>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setShopOpen(false)}
                >
                  关闭 Esc
                </button>
              </div>
              <div className="shop-grid">
                {(
                  Object.entries(SHOP_ITEMS) as Array<
                    [ShopItemId, (typeof SHOP_ITEMS)[ShopItemId]]
                  >
                ).map(([itemId, item]) => (
                  <article className="shop-card" key={itemId}>
                    <div className="item-glyph" aria-hidden="true">
                      {ITEM_GLYPHS[itemId]}
                    </div>
                    <div>
                      <h3>{item.name}</h3>
                      <p>{item.description}</p>
                    </div>
                    <button
                      type="button"
                      className="buy-button"
                      data-testid={`buy-${itemId}`}
                      disabled={player.gold < item.cost}
                      onClick={() => {
                        const liveState = stateRef.current;
                        if (!liveState) return;
                        const result = buyItem(liveState, itemId);
                        perform(
                          result,
                          commandMessage(result, `购入 ${item.name}`),
                        );
                      }}
                    >
                      {item.cost} 金
                    </button>
                  </article>
                ))}
              </div>
            </section>
          </div>
        )}

        {helpOpen && (
          <div className="overlay" role="presentation">
            <section
              ref={helpDialogRef}
              className="modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="help-title"
            >
              <div className="modal-header">
                <div>
                  <h2 id="help-title">战场操作</h2>
                  <p>摧毁任一路敌方内塔，解除核心护盾，然后攻破核心。</p>
                </div>
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setHelpOpen(false)}
                >
                  返回游戏 Esc
                </button>
              </div>
              <div className="help-grid">
                <div className="help-card">
                  <b>移动与攻击</b>
                  <span>
                    右键地面移动，右键敌方单位锁定攻击。S
                    停止，空格让镜头回到你的英雄。
                  </span>
                </div>
                <div className="help-card">
                  <b>施放技能</b>
                  <span>
                    按 Q/W/E/R 后，用左键确认地点或单位；右键或 Esc
                    取消瞄准。自身增益会立即施放。
                  </span>
                </div>
                <div className="help-card">
                  <b>推进与防守</b>
                  <span>
                    每 20 秒三路同时出兵。跟随己方士兵进塔，避免独自承受防御塔火力。
                  </span>
                </div>
                <div className="help-card">
                  <b>成长与商店</b>
                  <span>
                    补刀、击杀和时间都会带来金币；附近敌人死亡提供经验。回到泉水按
                    B 购买装备。
                  </span>
                </div>
              </div>
            </section>
          </div>
        )}

        {state.status !== "playing" && (
          <div className="overlay">
            <section
              className="modal result-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="result-title"
              data-testid="game-result"
            >
              <div className="result-kicker">
                {TEAM_LABELS[state.winner ?? "verdant"]}获胜
              </div>
              <h2 id="result-title">{playerTeamWon ? "守住了远古" : "核心失守"}</h2>
              <p className="result-summary">
                {playerTeamWon
                  ? "你的军团突破三线防御，摧毁了敌方核心。"
                  : "敌方军团攻入基地并摧毁了己方核心。再整备一次阵容吧。"}
              </p>
              <div className="result-stats">
                <div className="result-stat">
                  <b>{formatTime(state.time)}</b>
                  <span>比赛时长</span>
                </div>
                <div className="result-stat">
                  <b>
                    {player.kills}/{player.deaths}/{player.assists}
                  </b>
                  <span>K / D / A</span>
                </div>
                <div className="result-stat">
                  <b>{player.lastHitCount}</b>
                  <span>最后一击</span>
                </div>
                <div className="result-stat">
                  <b>{Math.round(player.buildingDamage)}</b>
                  <span>建筑伤害</span>
                </div>
              </div>
              <div className="start-row">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => {
                    stateRef.current = null;
                    setGameState(null);
                    setScreen("menu");
                  }}
                >
                  返回选人
                </button>
                <button
                  type="button"
                  className="primary-button"
                  data-testid="restart-game"
                  onClick={() => startMatch(player.heroClass)}
                >
                  再来一局
                </button>
              </div>
            </section>
          </div>
        )}
      </section>
    </main>
  );
}
