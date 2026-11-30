// Records the FINline demo: the lender console in headless Chrome (every frame, with a mouse pointer drawn in the page)
// and the borrower app in the real iPhone 17 Simulator (xcrun simctl io recordVideo), driven step by step.
// node record3.mjs [--dry]    the 0.23 storyboard; writes frames/, phone.mov and marks.json next to this file.
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url)), DRY = process.argv.includes("--dry");
const BASE = "http://127.0.0.1:8040", PORT = 9341, sleep = ms => new Promise(r => setTimeout(r, ms));
const FRAMES = join(HERE, "frames"); rmSync(FRAMES, { recursive: true, force: true }); mkdirSync(FRAMES, { recursive: true });
const marks = []; const mark = (focus, n, title, sub, o = {}) => { marks.push({ t: Date.now() / 1000, focus, n, title, sub, phone: o.phone || "iphone", url: o.url || "/console" }); console.log(`[${n}] ${title}`); };

// ---------- the console: headless Chrome over the DevTools protocol ----------
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "rec-"))}`, "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
let tgt; for (let i = 0; i < 60 && !tgt; i++) { try { tgt = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" })).json(); } catch { await sleep(200); } }
const ws = new WebSocket(tgt.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let seq = 0; const pending = new Map(); let nframes = 0;
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); return; }
  if (m.method === "Page.screencastFrame") {
    const ts = m.params.metadata.timestamp;
    writeFileSync(join(FRAMES, `${ts.toFixed(3)}.jpg`), Buffer.from(m.params.data, "base64")); nframes++;
    send("Page.screencastFrameAck", { sessionId: m.params.sessionId });
  }
};
const send = (method, params = {}) => new Promise(r => { const id = ++seq; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const js = async expr => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 400)); return r.result?.result?.value; };
await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1.25, mobile: false });
await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }] });
await send("Page.navigate", { url: BASE + "/console" }); await sleep(1500);
const HELPER = `window.__d || (window.__d = (() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const cur = document.createElement("div");
  cur.innerHTML = '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M5 3l14 12.5-6.2.6 3.7 7.4-3 1.4-3.6-7.5L5 22z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  cur.style.cssText = "position:fixed;z-index:99999;left:720px;top:560px;pointer-events:none;transition:left .7s cubic-bezier(.4,.1,.2,1),top .7s cubic-bezier(.4,.1,.2,1);filter:drop-shadow(0 2px 3px rgba(0,0,0,.25))";
  const ring = document.createElement("div");
  ring.style.cssText = "position:fixed;z-index:99998;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;pointer-events:none;background:rgba(20,50,90,.18);border:2px solid rgba(20,50,90,.45);opacity:0;transform:scale(.5);transition:opacity .18s,transform .18s";
  document.body.append(ring, cur);
  const find = (sel, text) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).find(e => !text || (e.innerText || e.value || "").toLowerCase().includes(text.toLowerCase()));
  async function move(sel, text) {
    const el = find(sel, text); if (!el) throw new Error("not found " + sel);
    let r = el.getBoundingClientRect();
    if (r.top < 70 || r.bottom > innerHeight - 30) { el.scrollIntoView({ behavior: "smooth", block: "center" }); await sleep(700); r = el.getBoundingClientRect(); }
    cur.style.left = (r.left + Math.min(r.width / 2, 60)) + "px"; cur.style.top = (r.top + r.height / 2) + "px"; await sleep(760); return el;
  }
  async function click(sel, text) {
    const el = await move(sel, text), r = el.getBoundingClientRect();
    ring.style.left = (r.left + Math.min(r.width / 2, 60) + 4) + "px"; ring.style.top = (r.top + r.height / 2 + 6) + "px";
    ring.style.opacity = "1"; ring.style.transform = "scale(1)"; await sleep(160); el.click(); await sleep(140); ring.style.opacity = "0"; ring.style.transform = "scale(1.4)";
  }
  async function type(sel, text, cps = 11) {
    const el = await move(sel); el.focus(); el.value = "";
    for (const ch of text) { el.value += ch; el.dispatchEvent(new Event("input", { bubbles: true })); await sleep(1000 / cps); }
  }
  async function scroll(y) { window.scrollTo({ top: y, behavior: "smooth" }); await sleep(900); }
  async function scrollTo(sel) { const el = find(sel); el.scrollIntoView({ behavior: "smooth", block: "start" }); await sleep(900); }
  const visible = (sel, text) => !!find(sel, text);
  return { move, click, type, scroll, scrollTo, visible };
})()); true`;
const C = {
  click: async (sel, text) => { await js(HELPER); await js(`__d.click(${JSON.stringify(sel)}, ${JSON.stringify(text || "")})`); },
  type: async (sel, text, cps) => { await js(HELPER); await js(`__d.type(${JSON.stringify(sel)}, ${JSON.stringify(text)}, ${cps || 11})`); },
  move: async (sel, text) => { await js(HELPER); await js(`__d.move(${JSON.stringify(sel)}, ${JSON.stringify(text || "")})`); },
  scroll: async y => { await js(HELPER); await js(`__d.scroll(${y})`); },
  scrollTo: async sel => { await js(HELPER); await js(`__d.scrollTo(${JSON.stringify(sel)})`); },
  waitfor: async (sel, text, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { await js(HELPER); if (await js(`__d.visible(${JSON.stringify(sel)}, ${JSON.stringify(text || "")})`)) return; await sleep(200); } throw new Error("console timeout " + sel); },
};

// ---------- the phone: the real iPhone 17 Simulator, driven through the relay ----------
let pid = 0; const RUN = Date.now().toString(36);
async function P(op, args = {}) {
  const id = "c" + RUN + "-" + (++pid);
  await fetch(BASE + "/tour/push", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id, op, ...args }) });
  for (let i = 0; i < 400; i++) {
    const r = await (await fetch(BASE + "/tour/result/" + id)).json();
    if (r) { if (!r.ok) throw new Error(`phone ${op} ${args.sel || ""}: ${r.error}`); return r.value; }
    await sleep(100);
  }
  throw new Error("phone timeout " + op);
}
const sim = (...a) => { try { return execFileSync("xcrun", ["simctl", ...a], { encoding: "utf8" }); } catch (e) { return ""; } };

// ---------- the basic phone: its own headless Chrome, so both pages keep drawing ----------
const PORTB = 9342, FRAMESB = join(HERE, "frames_b"); rmSync(FRAMESB, { recursive: true, force: true }); mkdirSync(FRAMESB, { recursive: true });
const chromeB = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", `--remote-debugging-port=${PORTB}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "recb-"))}`, "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
let tgtB; for (let i = 0; i < 60 && !tgtB; i++) { try { tgtB = await (await fetch(`http://127.0.0.1:${PORTB}/json/new?about:blank`, { method: "PUT" })).json(); } catch { await sleep(200); } }
const wsB = new WebSocket(tgtB.webSocketDebuggerUrl); await new Promise(r => wsB.onopen = r);
let seqB = 0, nB = 0; const pendB = new Map();
wsB.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pendB.has(m.id)) { pendB.get(m.id)(m); pendB.delete(m.id); return; }
  if (m.method === "Page.screencastFrame") { writeFileSync(join(FRAMESB, `${m.params.metadata.timestamp.toFixed(3)}.jpg`), Buffer.from(m.params.data, "base64")); nB++;
    sendB("Page.screencastFrameAck", { sessionId: m.params.sessionId }); }
};
const sendB = (method, params = {}) => new Promise(r => { const id = ++seqB; pendB.set(id, r); wsB.send(JSON.stringify({ id, method, params })); });
const jsB = async expr => { const r = await sendB("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); return r.result?.result?.value; };
await sendB("Page.enable"); await sendB("Runtime.enable");
await sendB("Emulation.setDeviceMetricsOverride", { width: 440, height: 900, deviceScaleFactor: 2, mobile: false });
await sendB("Page.navigate", { url: BASE + "/basic.html" }); await sleep(1200);
const press = async keys => { for (const k of keys) { await jsB(`bp.press(${JSON.stringify(k)})`); await sleep(230); } };
const menu = async path => { await jsB('bp.press("ok")'); await sleep(150); const r = await jsB(`bp.ussd(${JSON.stringify(path)})`); console.log("   menu:", String(r).slice(0, 60).replace(/\n/g, " | ")); return r; };
const WRAP = `(() => { if (window.__wrapped) return true; window.__wrapped = 1; const of = window.fetch;
  window.fetch = async (...a) => { const r = await of(...a); try { if (String(a[0]).endsWith("/v1/consents") && a[1] && a[1].method === "POST") r.clone().json().then(d => window.__last = d); } catch {} return r; }; return true; })()`;
async function lastRequest() { for (let i = 0; i < 40; i++) { const d = await js("window.__last || null"); if (d && d.demo_code) return d; await sleep(150); } throw new Error("no request captured"); }
async function clearType(sel, text, cps = 12) { await js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); e.value = ""; return true; })()`); await C.type(sel, text, cps); }
async function signIn(user, pass) {
  await C.click("#signOut"); await C.waitfor("#loginForm"); await sleep(700);
  await C.type("#u", user, 15); await C.type("#p", pass, 20); await sleep(300);
  await C.click("#loginForm button[type=submit]"); await C.waitfor('a.nav-i[data-view="new"]'); await sleep(700);
}
async function newCheck(fin, purpose) {
  await C.click('a.nav-i[data-view="new"]'); await C.waitfor("#ask"); await js(WRAP); await js("window.__last = null"); await sleep(600);
  await C.type("#fin", fin, 9); await sleep(300);
  if (purpose) { await clearType("#why", purpose, 8); await sleep(300); }
  await C.click("#ask button[type=submit]"); await C.waitfor(".wait-c"); return await lastRequest();
}
async function basicAgree(fin, phone, session, sms, code, readSms = 5200) {
  await jsB(`bp.start(${JSON.stringify(fin)}, ${JSON.stringify(phone)}, ${JSON.stringify(session)})`);
  if (sms) { await jsB(`bp.sms(${JSON.stringify(sms)})`); await sleep(readSms); }
  await jsB("bp.idle()"); await sleep(500); await press(["call"]); await sleep(300);
  await menu(""); await sleep(1700);                 // which language?
  await press(["1"]); await menu("1"); await sleep(3200);          // the request, in Amharic
  await press(["1"]); await menu("1*1"); await sleep(1600);        // agree: enter the code
  await press([...code]); await sleep(300); await menu("1*1*" + code); await sleep(3000);   // agreed
}

// ---------- go ----------
await send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: 1800, maxHeight: 1125, everyNthFrame: 1 });
await sendB("Page.startScreencast", { format: "jpeg", quality: 90, maxWidth: 880, maxHeight: 1800, everyNthFrame: 1 });
sim("terminate", "booted", "host.exp.Exponent"); sim("terminate", "booted", "com.apple.mobilesafari");
sim("status_bar", "booted", "override", "--time", "9:41", "--batteryState", "charged", "--batteryLevel", "100", "--cellularMode", "active", "--cellularBars", "4", "--wifiBars", "3", "--dataNetwork", "wifi");
let rec = null, recStart = null;
if (!DRY) {
  rec = spawn("xcrun", ["simctl", "io", "booted", "recordVideo", "--codec=h264", "--force", join(HERE, "phone.mov")]);
  rec.stderr.on("data", d => { if (!recStart && /Recording started/i.test(String(d))) recStart = Date.now() / 1000; });
  for (let i = 0; i < 50 && !recStart; i++) await sleep(100);
  if (!recStart) recStart = Date.now() / 1000;
}
await send("Page.navigate", { url: BASE + "/connect" }); await sleep(1800);
// ---------- 0.23 additions ----------
import { createHmac } from "node:crypto";
const TOTP_SECRET = readFileSync(join(HERE, "totp.txt"), "utf8").trim();
function totp(secret) {
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"; let bits = "";
  for (const ch of secret.toUpperCase()) bits += A.indexOf(ch).toString(2).padStart(5, "0");
  const key = Buffer.from(bits.match(/.{8}/g).map(b => parseInt(b, 2)));
  const ctr = Buffer.alloc(8); ctr.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 1000 / 30)));
  const mac = createHmac("sha1", key).update(ctr).digest(), o = mac[19] & 15;
  return String((mac.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, "0");
}
C.select = async (sel, value) => { await C.move(sel); await js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); e.value = ${JSON.stringify(value)}; e.dispatchEvent(new Event("change", { bubbles: true })); return true; })()`); await sleep(500); };
async function managerSignIn() {
  if (await js(`!!document.querySelector("#appView:not([hidden])")`)) { await C.click("#signOut"); }
  await C.waitfor("#loginForm"); await sleep(600);
  await C.type("#u", "manager@bankb", 15); await C.type("#p", "demo-manager-pass", 22); await sleep(250);
  await C.click("#loginForm button[type=submit]"); await C.waitfor("#otp"); await sleep(900);
  await C.type("#otp", totp(TOTP_SECRET), 6); await sleep(300);
  await C.click("#loginForm button[type=submit]"); await C.waitfor('a.nav-i[data-view="new"]'); await sleep(800);
}
async function operatorSignIn(view) {
  await send("Page.navigate", { url: BASE + "/operator" }); await sleep(1400);
  await C.click("#useDemo"); await sleep(400); await C.click("#loginForm button[type=submit]");
  await C.waitfor('a.nav-i[data-view="live"]'); await sleep(600);
  if (view) { await C.click(`a.nav-i[data-view="${view}"]`); await sleep(1200); }
}

try {
  // 1 · a lender joins by itself
  mark("console", 1, "A microfinance institution joins by itself", "Documents, a check of its own loan file, then its live link: each checked at once. No meetings.", { url: "/connect" });
  await sleep(1200);
  await clearType("#name", "Abay Microfinance (made up)", 14); await sleep(300);
  await C.click("#start"); await C.waitfor("#docs"); await sleep(900);
  await C.click("#docs"); await C.waitfor("#check"); await sleep(800);
  await C.click("#check"); await sleep(1600); await C.scrollTo("#m3"); await sleep(2200);
  await C.click("#live"); await C.waitfor("#m4 .msg.ok", "", 30000); await C.scrollTo("#m5"); await sleep(2600);
  mark("console", 2, "A person at FINline checks its licence and switches it on", "Only after a staff member confirms the licence with its issuer. The lender then collects its own key, once.", { url: "/operator" });
  await operatorSignIn("waiting"); await C.waitfor("button[data-on]"); await sleep(1500);
  await C.click('input[id^="ck-"]'); await sleep(300); await C.type('input[id^="note-"]', "Checked with the National Bank's list", 18);
  await C.click("button[data-on]"); await sleep(1500); await C.click('a.nav-i[data-view="members"]'); await sleep(2600);

  // 2 · a loan check, start to finish
  await send("Page.navigate", { url: BASE + "/console" }); await sleep(1500);
  mark("console", 3, "Bank B's manager signs in with two steps", "A password, then a code from an authenticator app. Then a new check: Dawit asks for 5,000 birr.");
  await managerSignIn(); await js(WRAP); await js("window.__last = null");
  await C.type("#fin", "100000000002", 9); await sleep(400); await C.move("#amt"); await sleep(700);
  await C.click("#ask button[type=submit]"); await C.waitfor(".wait-c"); await sleep(1800);
  mark("phone", 4, "On Dawit's iPhone: the request, and he is told it is a pilot", "He sees who asks, for what, how far back and how many checks; then agrees with the code Fayda sends him.");
  sim("openurl", "booted", BASE + "/app");
  for (let i = 0; i < 60; i++) { try { await P("ping"); break; } catch { await sleep(300); } }
  await P("waitfor", { sel: "#fin" }); await sleep(1600);
  await P("tap", { sel: ".lang-btn" }); await sleep(900);
  await P("type", { sel: "#fin", text: "100000000002", cps: 10 }); await sleep(300);
  await P("tap", { sel: "#sendCode" }); await P("waitfor", { sel: "#demoCode" }); await sleep(900);
  await P("tap", { sel: "#demoCode" }); await sleep(600);
  await P("tap", { sel: "#codeForm button[type=submit]" }); await P("waitfor", { sel: "#waitingCard" }); await sleep(1500);
  await P("tap", { sel: "#waitingCard" }); await P("waitfor", { sel: "[data-agree]" }); await sleep(2600);
  await P("scroll", { sel: "[data-fill]", block: "center", ms: 900 }); await sleep(900);
  await P("tap", { sel: "[data-fill]" }); await sleep(700); await P("tap", { sel: "[data-agree]" }); await sleep(1800);
  mark("console", 5, "Every lender that holds his loans answers; Bank B decides", "Score with reasons, loans open elsewhere, 'your policy suggests'. The bank records its own National Bank bureau check, then approves.");
  await C.waitfor("#fill"); await sleep(700); await C.click("#fill"); await C.waitfor(".vform"); await sleep(1100);
  await C.click("#run"); await C.waitfor("#approve"); await sleep(400); await C.scrollTo("#result"); await sleep(1600);
  await C.move(".kpis .kpi", "Lenders answered"); await sleep(1300); await C.move(".policy-c"); await sleep(1500);
  await C.select("#bur", "no_record"); await sleep(600); await C.click("#approve"); await sleep(1600);
  await C.scrollTo(".card-head .ico.gold"); await sleep(2200);

  // a basic phone, and loan stacking
  mark("console", 6, "Meseret applies with only a basic phone", "The request comes as a text, in Amharic; she agrees on the phone menu. No internet needed.", { phone: "basic" });
  const req3 = await newCheck("100000000003", "የብድር ማመልከቻ"); await sleep(900);
  await basicAgree("100000000003", "+251911000003", "s-0003-" + Date.now(), req3.demo_message?.am || "", req3.demo_code, 4200);
  mark("console", 7, "The check catches loan stacking", "Three new loans in 90 days, at lenders that could not see each other. Bank B declines; the notice goes to her in Amharic.", { phone: "basic" });
  await C.waitfor("#run", "", 20000); await sleep(500); await C.click("#run"); await C.waitfor("#decline"); await sleep(400);
  await C.scrollTo("#result"); await sleep(1200); await C.move(".msg.warn", "Check before lending"); await sleep(2200);
  await C.select("#bur", "has_record"); await C.click("#decline"); await sleep(900); await C.scrollTo("#decideOut"); await sleep(2600);

  // 3 · what the person can do
  mark("phone", 8, "Dawit's own credit report: free, any time", "Every loan as each lender reports it, who looked, every consent, his rights, how long FINline keeps things, and a delete button.");
  await P("tap", { sel: 'a[data-tab="more"]' }); await sleep(1300);
  await P("tap", { sel: 'a[href="#report"]' }); await P("waitfor", { sel: "#erase" }); await sleep(1800);
  await P("scroll", { y: 900, ms: 1600 }); await sleep(1400); await P("scroll", { sel: "#erase", block: "end", ms: 2000 }); await sleep(2600);
  mark("phone", 9, "He reports a mistake", "A payment at Microfinance C was on time. The lender must answer within 5 working days; until then that loan counts in no score.");
  await P("tap", { sel: 'a[data-tab="loans"]' }); await sleep(1600);
  await P("eval", { js: `(() => { const b = [...document.querySelectorAll("button[data-dispute]")].find(x => (x.closest("li")?.innerText || "").includes("Microfinance C")); b.scrollIntoView({ block: "center", behavior: "smooth" }); setTimeout(() => b.click(), 900); return "ok"; })()` });
  await sleep(1800);
  await P("select", { sel: 'select[id^="dr-"]', value: "paid_on_time" }); await sleep(400);
  await P("type", { sel: 'textarea[id^="dn-"]', text: "I paid this instalment on time at the branch.", cps: 18 }); await sleep(300);
  await P("tap", { sel: "[data-dispute-send]" }); await sleep(2200);
  mark("console", 10, "Microfinance C answers on the National Bank's clock", "Its officer finds the receipt and corrects the record. Every lender that checked Dawit in the past year is told.");
  await signIn("officer@mfic", "demo-mfic-pass");
  await C.click('a.nav-i[data-view="disputes"]'); await C.waitfor("input[data-ans]"); await sleep(1200);
  await C.type("input[data-ans]", "Branch receipt found: paid on time. Our file was wrong.", 20); await sleep(400);
  await C.click('button[data-out="corrected"]'); await sleep(2000);
  mark("phone", 11, "The answer reaches Dawit's messages", "Disputes, complaints and refusals are answered in writing, in the person's own language.");
  await P("tap", { sel: 'a[data-tab="more"]' }); await sleep(1200); await P("tap", { sel: 'a[href="#messages"]' }); await sleep(3600);

  // 4 · the lender's tools
  mark("console", 12, "Bank B is told of the correction", "So it can correct any copy it keeps and look again at a decision that rested on it (Data Protection Proclamation Art. 27).");
  await managerSignIn(); await C.click('a.nav-i[data-view="disputes"]'); await sleep(1200); await C.scrollTo("#cn"); await sleep(2800);
  mark("console", 13, "Before the pilot: test the score on its own past loans", "Each past loan scored as of the day it was opened, against what happened. Choose a cut-off. Nothing is kept.");
  await C.click('a.nav-i[data-view="test"]'); await C.waitfor("#tsample"); await sleep(900); await C.click("#tsample");
  await C.waitfor("#tres .kpi", "", 30000); await sleep(1500); await C.scroll(520); await sleep(2000); await C.scroll(1100); await sleep(2400);
  mark("console", 14, "The pilot: a random FINline group against a control group", "The split cannot be chosen. FINline records consent, check and decision by itself; the bank adds first instalments.");
  await C.click('a.nav-i[data-view="pilot"]'); await sleep(3200);
  await C.click('a.nav-i[data-view="billing"]'); await sleep(3000);

  // 5 · running the pilot
  mark("console", 15, "FINline's staff watch the pilot live", "Answer rates per lender, and where people stop before agreeing. No person is named.", { url: "/operator" });
  await operatorSignIn("live"); await sleep(2600); await C.scroll(500); await sleep(1800);
  mark("console", 16, "The plan, signed off item by item", "Week 1's requirements and Week 4's go/no-go list, exactly as submitted, each with an owner and a sign-off.", { url: "/operator" });
  await C.click('a.nav-i[data-view="plan"]'); await sleep(2600); await C.scroll(700); await sleep(1800);
  mark("console", 17, "An incident drill: the 24-hour clock", "FINline drafts the report to the National Bank; a person checks and sends it.", { url: "/operator" });
  await C.click('a.nav-i[data-view="incidents"]'); await C.waitfor("#isum"); await sleep(800);
  await C.type("#isum", "Drill: a lender's link did not answer for 3 hours.", 22); await C.click("#iopen"); await C.waitfor("button[data-draft]"); await sleep(800);
  await C.click("button[data-draft]"); await sleep(800); await C.scrollTo("#draft"); await sleep(2600);
  mark("console", 18, "Week 3: testing with people, against the pass marks", "Sessions recorded by code, never by name: 8 in 10 must agree unaided and explain what they agreed to.", { url: "/operator" });
  await C.click('a.nav-i[data-view="study"]'); await sleep(3400);
  mark("console", 19, "The result: FINline against control", "The weekly report, the core measure and its guardrail, and how many people the pilot needs.", { url: "/operator" });
  await C.click('a.nav-i[data-view="reports"]'); await C.waitfor("#calc"); await sleep(1200); await C.click("#calc"); await sleep(3200);
  mark("end", 20, "", "");
  await sleep(400);
} catch (e) { console.error("STOPPED:", e.message); }
await send("Page.stopScreencast"); await sendB("Page.stopScreencast");
if (rec) { rec.kill("SIGINT"); await new Promise(r => rec.on("exit", r)); }
writeFileSync(join(HERE, "marks.json"), JSON.stringify({ recStart, marks }, null, 1));
console.log("frames", nframes, "basic frames", nB, "recStart", recStart);
ws.close(); wsB.close(); chrome.kill(); chromeB.kill();
process.exit(0);
