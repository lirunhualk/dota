// Windows play.cmd and Linux verification use this same dependency-free launcher.
import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const HOST = "127.0.0.1";
const DEFAULT_PORT = 3000;
const MAX_PORT_ATTEMPTS = 12;
const STARTUP_TIMEOUT = 120_000;

// Never open another process's existing web server. Try a nearby free loopback port.
export async function findFreePort(first = DEFAULT_PORT, attempts = MAX_PORT_ATTEMPTS) {
  for (let port = first; port < first + attempts && port <= 65535; port++) {
    const available = await new Promise((resolve, reject) => {
      const probe = createServer();
      probe.once("error", error => {
        if (error.code === "EADDRINUSE" || error.code === "EACCES") resolve(false);
        else reject(error);
      });
      probe.listen({host: HOST, port, exclusive: true}, () => probe.close(() => resolve(true)));
    });
    if (available) return port;
  }
  throw new Error("No available local game port; close an unused server and retry.");
}

export function isGamePage(html) {
  return html.includes('data-testid="main-menu"') && html.includes('data-testid="start-game"');
}

// The newly started Next process must report readiness before probing its page.
// A TCP listener or an unrelated HTTP 200 is not proof that the game can load.
export async function waitForGamePage(url, isRunning, timeout = STARTUP_TIMEOUT) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    if (!isRunning()) throw new Error("Game server exited before its page was ready.");
    try {
      const response = await fetch(url, {
        redirect: "error",
        signal: AbortSignal.timeout(Math.min(10_000, Math.max(1, deadline - Date.now()))),
      });
      if (response.ok && response.headers.get("content-type")?.includes("text/html")) {
        const html = await response.text();
        if (isRunning() && isGamePage(html)) return;
      } else {
        await response.body?.cancel();
      }
    } catch {
      // First request may trigger compilation. Retry until the deadline.
    }
    await sleep(Math.min(250, Math.max(0, deadline - Date.now())));
  }
  throw new Error("Game page did not become ready within the startup timeout.");
}

function openWindowsBrowser(url) {
  // URL is generated from loopback and a validated numeric port, not user input.
  return new Promise((resolve, reject) => {
    const browser = spawn("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", `Start-Process -FilePath '${url}'`],
      {stdio:"ignore", windowsHide:true});
    browser.once("error", reject);
    browser.once("exit", code => code === 0 ? resolve() : reject(new Error("Browser launch failed.")));
  });
}

async function launch(args) {
  const noBrowser = args.includes("--no-browser");
  const portArg = args.find(arg => arg.startsWith("--port="));
  const first = portArg ? Number(portArg.slice(7)) : DEFAULT_PORT;
  if (!Number.isInteger(first) || first < 1024 || first > 65535 ||
      args.some(arg => arg !== "--no-browser" && arg !== portArg)) {
    throw new Error("Usage: node scripts/launch-game.mjs [--port=3000] [--no-browser]");
  }
  const port = await findFreePort(first);
  const url = `http://${HOST}:${port}/`;
  if (port !== first) console.log(`Port ${first} is busy; using ${port} instead.`);
  console.log("Starting Ancient Guardians. Waiting for the game page to load...");
  const nextBin = fileURLToPath(new URL("../node_modules/next/dist/bin/next",import.meta.url));
  const root = fileURLToPath(new URL("../",import.meta.url));
  const child = spawn(process.execPath,[nextBin,"dev","--hostname",HOST,"--port",String(port)],{
    cwd:root,stdio:["inherit","pipe","pipe"],
  });
  let running = true;
  let ready = false;
  let requestedPortReported = false;
  let stdoutTail = "";
  let launchError;
  const exited = new Promise(resolve => {
    child.once("error", error => {launchError=error;running=false;resolve(1);});
    child.once("exit", (code, signal) => {running=false;resolve(code ?? (signal==="SIGINT"?130:1));});
  });
  child.stdout.on("data", chunk => {
    process.stdout.write(chunk);
    stdoutTail = (stdoutTail + String(chunk)).slice(-2048);
    if (stdoutTail.includes(url.slice(0,-1))) requestedPortReported = true;
    if (stdoutTail.includes("Ready in") && requestedPortReported) ready = true;
  });
  child.stderr.on("data", chunk => process.stderr.write(chunk));
  let stopping = false;
  const stop = () => {
    stopping = true;
    if (running) child.kill("SIGTERM");
  };
  process.once("SIGINT",stop);
  process.once("SIGTERM",stop);
  try {
    const deadline=Date.now()+STARTUP_TIMEOUT;
    while (running && !ready && Date.now()<deadline) await sleep(100);
    if (!running) throw launchError ?? new Error("Game server exited before startup.");
    if (!ready) throw new Error("Game server did not become ready within the startup timeout.");
    await waitForGamePage(url,()=>running,Math.max(1,deadline-Date.now()));
    console.log(`Game ready: ${url}`);
    console.log("Keep this window open while playing. Press Ctrl+C to stop.");
    if (!noBrowser && process.platform==="win32") {
      try { await openWindowsBrowser(url); }
      catch { console.log(`Could not open your browser automatically. Open ${url} manually.`); }
    }
    // Only this launcher opens a browser, once, after its own page was verified.
    const code=await exited;
    return stopping ? 0 : code;
  } catch (error) {
    if (running) child.kill("SIGTERM");
    await exited;
    if (stopping) return 0;
    throw error;
  } finally {
    process.removeListener("SIGINT",stop);
    process.removeListener("SIGTERM",stop);
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  launch(process.argv.slice(2)).then(code => {process.exitCode=code;}).catch(error => {
    console.error("[ERROR] " + error.message);
    process.exitCode=1;
  });
}
