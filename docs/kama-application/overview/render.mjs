// Renders FINline-system-overview.html to an A4 PDF, and each page to a PNG for review, with headless Chrome over
// the DevTools protocol (no extra packages).
//   node render.mjs <out.pdf> [pngDir]
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const [, , outPdf = join(here, "..", "FINline-system-overview.pdf"), pngDir] = process.argv;
const PORT = 9341;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "render-"))}`,
  "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--allow-file-access-from-files", "about:blank"], { stdio: "ignore" });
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
  let id = 0; const waiting = new Map(); const logs = [];
  ws.addEventListener("message", m => {
    const d = JSON.parse(m.data);
    if (d.id && waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); }
    else if (d.method === "Runtime.consoleAPICalled") logs.push(d.params.args.map(a => a.value).join(" "));
    else if (d.method === "Runtime.exceptionThrown") logs.push("ERROR " + (d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text));
  });
  const send = (method, params = {}) => new Promise(r => { const n = ++id; waiting.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  await send("Page.enable"); await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 794, height: 1123, deviceScaleFactor: 2, mobile: false });
  await send("Emulation.setEmulatedMedia", { media: "print" });
  await send("Page.navigate", { url: "file://" + resolve(here, "FINline-system-overview.html") });
  for (let i = 0; i < 150; i++) {
    const r = await send("Runtime.evaluate", { expression: "window.__done === true", returnByValue: true });
    if (r.result?.result?.value) break;
    await sleep(200);
  }
  await sleep(500);
  if (logs.length) console.log(logs.join("\n"));
  const pdf = await send("Page.printToPDF", { printBackground: true, preferCSSPageSize: true, paperWidth: 8.27, paperHeight: 11.69,
    marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0, displayHeaderFooter: false });
  writeFileSync(outPdf, Buffer.from(pdf.result.data, "base64"));
  console.log("pdf", outPdf);
  if (pngDir) {
    mkdirSync(pngDir, { recursive: true });
    await send("Emulation.setEmulatedMedia", { media: "screen" });
    const r = await send("Runtime.evaluate", { expression: "JSON.stringify([...document.querySelectorAll('.page')].map(p => { const b = p.getBoundingClientRect(); return [b.left + scrollX, b.top + scrollY, b.width, b.height]; }))", returnByValue: true });
    const boxes = JSON.parse(r.result.result.value);
    for (let i = 0; i < boxes.length; i++) {
      const [x, y, w, h] = boxes[i];
      const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x, y, width: w, height: h, scale: 1 } });
      const f = join(pngDir, `page-${String(i + 1).padStart(2, "0")}.png`);
      writeFileSync(f, Buffer.from(shot.result.data, "base64"));
      console.log("png", f);
    }
  }
  ws.close();
} finally {
  chrome.kill();
}
