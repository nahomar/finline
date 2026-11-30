// Screenshots of local pages with headless Chrome over the DevTools protocol (no extra packages).
// node shoot.mjs plan.json outdir     plan: [{name, url, width, height, mobile, steps: ["js", ...], full}]
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [, , planFile, outDir] = process.argv;
const plan = JSON.parse(readFileSync(planFile, "utf8"));
mkdirSync(outDir, { recursive: true });
const PORT = 9339;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "shoot-"))}`,
  "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function target() {
  for (let i = 0; i < 50; i++) {
    try { return await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" })).json(); }
    catch { await sleep(200); }
  }
  throw new Error("Chrome did not start");
}

try {
  const t = await target();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise(r => ws.addEventListener("open", r));
  let id = 0; const waiting = new Map(); const events = [];
  ws.addEventListener("message", m => {
    const d = JSON.parse(m.data);
    if (d.id && waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); } else events.push(d);
  });
  const send = (method, params = {}) => new Promise(r => { const n = ++id; waiting.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  await send("Page.enable"); await send("Runtime.enable");
  for (const s of plan) {
    await send("Emulation.setDeviceMetricsOverride", { width: s.width || 1280, height: s.height || 900, deviceScaleFactor: s.scale || 1, mobile: !!s.mobile });
    if (s.dark !== undefined) await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: s.dark ? "dark" : "light" }] });
    events.length = 0;
    await send("Page.navigate", { url: s.url });
    for (let i = 0; i < 100 && !events.some(e => e.method === "Page.loadEventFired"); i++) await sleep(100);
    await sleep(s.settle || 800);
    for (const js of s.steps || []) {
      const r = await send("Runtime.evaluate", { expression: `(async () => { ${js} })()`, awaitPromise: true, returnByValue: true });
      if (r.result?.exceptionDetails) console.log(s.name, "step error:", r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text);
      await sleep(s.pause || 700);
    }
    const errs = events.filter(e => e.method === "Runtime.exceptionThrown").map(e => e.params.exceptionDetails.exception?.description || e.params.exceptionDetails.text);
    if (errs.length) console.log(s.name, "page errors:", errs.join(" | ").slice(0, 500));
    let clip;
    if (s.full) {
      const m = await send("Page.getLayoutMetrics");
      const c = m.result.cssContentSize || m.result.contentSize;
      clip = { x: 0, y: 0, width: s.width || 1280, height: Math.min(c.height, s.maxHeight || 4000), scale: 1 };
    }
    const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: !!s.full, ...(clip ? { clip } : {}) });
    writeFileSync(join(outDir, `${s.name}.png`), Buffer.from(shot.result.data, "base64"));
    console.log("saved", s.name);
  }
  ws.close();
} finally {
  chrome.kill();
}
