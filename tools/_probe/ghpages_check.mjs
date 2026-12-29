// GitHub Pages 線上站煙測：開頁 → 等畫面 → 數圖/報錯 → 換一條有圖標的路由再看。
//
// Chrome 由外部啟動。用法:
//   node ghpages_check.mjs <pageUrl> <cdpPort>
import { writeFileSync } from "node:fs";

const [pageUrl, portArg] = process.argv.slice(2);
const PORT = portArg || "9390";
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P = (s) => process.stdout.write(s + "\n");

async function waitPort() {
  for (let i = 0; i < 80; i++) {
    try { const r = await fetch(base + "/json/version"); if (r.ok) return true; } catch (e) {}
    await sleep(250);
  }
  throw new Error("CDP port not ready");
}

class Cdp {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pend = new Map(); this.on = new Map();
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && this.pend.has(m.id)) { this.pend.get(m.id)(m); this.pend.delete(m.id); return; }
      if (m.method && this.on.has(m.method)) this.on.get(m.method)(m.params);
    };
  }
  send(method, params = {}, ms = 30000) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      const to = setTimeout(() => { this.pend.delete(id); rej(new Error(method + " timeout")); }, ms);
      this.pend.set(id, (m) => { clearTimeout(to); res(m); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  on_(ev, fn) { this.on.set(ev, fn); }
}

const SNAP = `(function(){
  var imgs = Array.prototype.slice.call(document.querySelectorAll('img'));
  var broken = imgs.filter(function(i){ return i.complete && i.naturalWidth === 0; });
  var c = document.querySelector('#content');
  return JSON.stringify({
    title: document.title,
    banner: (document.querySelector('.banner__title')||{}).textContent || null,
    hasPage: !!(c && c.querySelector('.page')),
    imgs: imgs.length,
    loaded: imgs.filter(function(i){ return i.naturalWidth > 0; }).length,
    broken: broken.length,
    brokenSrc: broken.slice(0,3).map(function(i){ return (i.currentSrc||i.src).split('/').pop(); }),
    imgMapScript: !!document.querySelector('script[src*="img-map"]'),
    hash: location.hash
  });
})()`;

const main = async () => {
  await waitPort();
  const t = await (await fetch(`${base}/json/new?${encodeURIComponent("about:blank")}`, { method: "PUT" })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const c = new Cdp(ws);
  await c.send("Page.enable");
  await c.send("Runtime.enable");
  await c.send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });

  const errs = [];
  c.on_("Runtime.exceptionThrown", (p) => errs.push(String(p.exceptionDetails.text || p.exceptionDetails.exception?.description || "").slice(0, 160)));
  c.on_("Runtime.consoleAPICalled", (p) => {
    if (p.type === "error") errs.push("console.error: " + (p.args || []).map((a) => a.value || "").join(" ").slice(0, 120));
  });

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };

  await c.send("Page.navigate", { url: pageUrl });
  for (let i = 0; i < 60; i++) { if (await ev("!!document.querySelector('#content .page')")) break; await sleep(500); }
  await sleep(2500);

  const out = { url: pageUrl, default: JSON.parse(await ev(SNAP)) };
  P("預設入口 : " + JSON.stringify(out.default));

  // 換到「圖表可視化」（有 567KB banner 圖標 + 影片層），看圖是否都能載入
  await ev("location.hash = '#/1102-445'");
  await sleep(3500);
  out.chart = JSON.parse(await ev(SNAP));
  P("圖表可視化: " + JSON.stringify(out.chart));
  out.errors = errs;
  P("報錯數   : " + errs.length);
  for (const e of errs.slice(0, 6)) P("   ! " + e);

  writeFileSync(process.env.GHPAGES_OUT || "ghpages_check.json", JSON.stringify(out, null, 1));
  await c.send("Browser.close").catch(() => {});
  process.exit(errs.length ? 2 : 0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
