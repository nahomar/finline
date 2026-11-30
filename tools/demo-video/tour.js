// Recording helper, loaded only through the local relay (never part of FINline). It takes commands from the relay,
// shows a touch marker where it taps, types like a person, and reports back.
(() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const dot = document.createElement("div");
  dot.style.cssText = "position:fixed;z-index:99999;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;pointer-events:none;" +
    "background:rgba(140,140,150,.42);border:2px solid rgba(255,255,255,.85);box-shadow:0 2px 10px rgba(0,0,0,.25);opacity:0;transform:scale(.6);" +
    "transition:opacity .16s, transform .16s;";
  document.body.appendChild(dot);
  function find(sel, text) {
    const all = [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null || e.getClientRects().length);
    return text ? all.find(e => (e.innerText || e.value || "").toLowerCase().includes(text.toLowerCase())) : all[0];
  }
  async function into(el) {
    const r = el.getBoundingClientRect(), vh = window.innerHeight;
    if (r.top < 70 || r.bottom > vh - 110) { el.scrollIntoView({ behavior: "smooth", block: "center" }); await sleep(650); }
  }
  async function touch(el) {
    await into(el);
    const r = el.getBoundingClientRect();
    dot.style.left = (r.left + r.width / 2) + "px"; dot.style.top = (r.top + r.height / 2) + "px";
    dot.style.opacity = "1"; dot.style.transform = "scale(1)"; await sleep(230);
    dot.style.opacity = "0"; dot.style.transform = "scale(1.25)";
  }
  const ops = {
    async ping() { return location.href; },
    async tap(c) { const el = find(c.sel, c.text); if (!el) throw new Error("not found: " + c.sel); await touch(el); el.click(); return true; },
    async type(c) {
      const el = find(c.sel); if (!el) throw new Error("not found: " + c.sel); await touch(el);
      el.value = ""; for (const ch of c.text) { el.value += ch; el.dispatchEvent(new Event("input", { bubbles: true })); await sleep(1000 / (c.cps || 9)); }
      el.dispatchEvent(new Event("change", { bubbles: true })); return true;
    },
    async select(c) { const el = find(c.sel); await touch(el); el.value = c.value; el.dispatchEvent(new Event("change", { bubbles: true })); return true; },
    async submit(c) { const el = find(c.sel); el.requestSubmit(); return true; },
    async hash(c) { location.hash = c.value; return true; },
    async scroll(c) {
      if (c.sel) { const el = find(c.sel, c.text); el.scrollIntoView({ behavior: "smooth", block: c.block || "start" }); }
      else window.scrollTo({ top: c.y, behavior: "smooth" });
      await sleep(c.ms || 700); return true;
    },
    async waitfor(c) { const t0 = Date.now(); while (Date.now() - t0 < (c.timeout || 15000)) { if (find(c.sel, c.text)) return true; await sleep(150); } throw new Error("timeout: " + c.sel); },
    async eval(c) { return await (0, eval)(c.js); },
  };
  (async function loop() {
    for (;;) {
      let cmd = null;
      try { cmd = await (await fetch("/tour/next", { cache: "no-store" })).json(); } catch { await sleep(400); continue; }
      if (!cmd) { await sleep(120); continue; }
      let out;
      try { out = { id: cmd.id, ok: true, value: await ops[cmd.op](cmd) }; } catch (e) { out = { id: cmd.id, ok: false, error: String(e && e.message || e) }; }
      try { out.value = JSON.parse(JSON.stringify(out.value ?? null)); } catch { out.value = String(out.value); }
      await fetch("/tour/done", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(out) }).catch(() => {});
    }
  })();
})();
