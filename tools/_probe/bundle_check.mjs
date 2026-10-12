// 單文件打包產物的**無頭回歸**：逐條路由檢查「頁面渲染 + 配圖全內聯 + 零報錯」。
//
// 與 banner_firstpaint.mjs / banner_swap.mjs 同一套 CDP 腳手架。
// 用 CDP（而不是 --dump-dom）是因為要抓 console / exception，且 122 MB 的產物
// dump-dom 會把整個 script 池吐出來。
//
// Chrome 由外部啟動。用法:
//   node bundle_check.mjs <bundleUrl> <outDir> [port]
import { writeFileSync, mkdirSync } from "node:fs";

const [, , siteUrl, outDir, portArg] = process.argv;
const PORT = portArg || "9360";
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P = (s) => process.stdout.write(s + "\n");
mkdirSync(outDir, { recursive: true });

async function waitPort() {
  for (let i = 0; i < 120; i++) {
    try { const r = await fetch(base + "/json/version"); if (r.ok) return true; } catch (e) {}
    await sleep(250);
  }
  throw new Error("CDP port not ready");
}

class Cdp {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pend = new Map();
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && this.pend.has(m.id)) { this.pend.get(m.id)(m); this.pend.delete(m.id); }
    };
  }
  send(method, params = {}, ms = 120000) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      const to = setTimeout(() => { this.pend.delete(id); rej(new Error(method + " timeout")); }, ms);
      this.pend.set(id, (m) => { clearTimeout(to); res(m); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
}

const SNAP = `(function(){
  function q(s){ return document.querySelector(s); }
  var c = q('#content'), ti = q('.banner__title'), v = q('#bannerMotion');
  var imgs = [].slice.call(document.querySelectorAll('img'));
  var bad = imgs.filter(function(i){ var s = i.getAttribute('src')||''; return s && s.indexOf('data:') !== 0; });
  var empty = imgs.filter(function(i){ return !i.getAttribute('src'); });
  return {
    banner: ti ? ti.textContent : null,
    loading: !!(c && c.querySelector('.page-loading')),
    contentLen: c ? c.innerHTML.length : 0,
    imgs: imgs.length,
    notInlined: bad.length,
    notInlinedSample: bad.slice(0, 3).map(function(i){ return i.getAttribute('src'); }),
    emptySrc: empty.length,
    pages: Object.keys(window.CNEO_PAGES || {}).length,
    pool: (window.CNEO_BUNDLE_POOL_SIZE|0),
    videoSrc: v ? String(v.getAttribute('src')||'') : null,
    hasMotion: !!(q('#banner') && q('#banner').className.indexOf('has-motion') >= 0),
    overlayShown: (function(){ var o = q('#bannerOverlay'); return o ? (o.style.display !== 'none' && !!o.style.cssText) : null; })(),
    docTitle: document.title
  };
})()`;

const main = async () => {
  await waitPort();
  const t = await (await fetch(`${base}/json/new?${encodeURIComponent("about:blank")}`, { method: "PUT" })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const c = new Cdp(ws);
  await c.send("Page.enable");
  await c.send("Runtime.enable");
  await c.send("Log.enable");
  await c.send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });

  const errs = [];
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails || {};
      errs.push("EXC:" + (d.exception && d.exception.description || d.text || "?").slice(0, 160));
    }
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") {
      errs.push("LOG:" + String(m.params.entry.text || "").slice(0, 120)
        + "  @" + String(m.params.entry.url || "").slice(-70));
    }
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      errs.push("CON:" + (m.params.args || []).map((a) => String(a.value || a.description || "")).join(" ").slice(0, 160));
    }
  });

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };

  P("產物 " + siteUrl);
  const t0 = Date.now();
  await c.send("Page.navigate", { url: siteUrl });
  // 122 MB 的產物：等 load 事件，別用固定 sleep
  for (let i = 0; i < 240; i++) {
    const st = await ev("document.readyState");
    if (st === "complete") break;
    await sleep(500);
  }
  await sleep(1200);
  P("  首屏 readyState=complete，耗時 " + ((Date.now() - t0) / 1000).toFixed(1) + " s");

  // 路由以 _nav.js 為準，不是 CNEO_PAGES 的鍵 ——
  // 「颜色系统」那一頁的資料鍵是 `1023-374`，但路由是 `color`，拿鍵當路由會測到不存在的頁。
  // 另外兩條 `away`（1377-1762 / 2433-9043）本來就沒有 banner 資料，會沿用上一頁的，
  // 所以它們與 `account` 不做 banner 斷言。
  const nav = await ev(`(function(){
    var out = [], n = window.CNEO_NAV || { tabs: [] };
    (n.tabs || []).forEach(function (t) {
      (t.items || []).forEach(function (i) { out.push([i.page || i.id, i.title || '']); });
    });
    (n.away || []).forEach(function (a) { out.push([a, '']); });
    out.push(['account', '']);
    return out;
  })()`);
  const all = nav.map((x) => x[0]);
  const expect = Object.fromEntries(nav);
  P("  路由 " + all.length + " 條（_nav 的 " + (all.length - 3) + " 項 + away 2 + account 1）");

  const rows = [];
  const before = errs.length;
  for (const r of all) {
    const e0 = errs.length;
    await ev("location.hash = '#/" + r + "'");
    // 等內容區不再是「正在載入…」
    for (let i = 0; i < 40; i++) {
      const s = await ev(SNAP);
      if (!s.loading && s.contentLen > 0) break;
      await sleep(150);
    }
    await sleep(200);
    const s = await ev(SNAP);
    const exp = expect[r] || "";
    const okBanner = !exp || (s.banner || "").indexOf(exp) >= 0;
    rows.push({ route: r, ...s, expect: exp, okBanner, errN: errs.length - e0 });
  }
  const newErrs = errs.slice(before);

  // 預設入口（空 hash）
  await c.send("Page.navigate", { url: siteUrl.split("#")[0] });
  await sleep(2500);
  const dflt = await ev(SNAP);

  P("");
  P("路由".padEnd(14) + "banner".padEnd(14) + "內容字元".padStart(10)
    + "img".padStart(6) + "非內聯".padStart(8) + "空src".padStart(7)
    + "err".padStart(5) + "  verdict");
  let bad = 0;
  for (const r of rows) {
    const ok = r.okBanner && !r.loading && r.contentLen > 1000 && r.notInlined === 0
      && r.errN === 0;
    if (!ok) bad++;
    P(r.route.padEnd(14) + String(r.banner).slice(0, 12).padEnd(14)
      + String(r.contentLen).padStart(10) + String(r.imgs).padStart(6)
      + String(r.notInlined).padStart(8) + String(r.emptySrc).padStart(7)
      + String(r.errN).padStart(5)
      + "  " + (ok ? "OK" : "FAIL" + (r.okBanner ? "" : " banner≠" + r.expect)
        + (r.notInlined ? " 非內聯:" + JSON.stringify(r.notInlinedSample) : "")
        + (r.errN ? " 報錯" + r.errN + "條" : "")));
  }
  P("");
  P("  預設入口（空 hash）→ banner=«" + dflt.banner + "»  pages=" + dflt.pages);

  P("");
  P("== 彙總 ==");
  P("  路由 " + rows.length + " 條，FAIL " + bad + " 條");
  P("  載入期錯誤 " + before + " 條；逐路由階段新增 " + newErrs.length + " 條");
  const uniq = [...new Set(newErrs)];
  uniq.slice(0, 12).forEach((e) => P("    - " + e));
  if (uniq.length > 12) P("    … 另 " + (uniq.length - 12) + " 條（去重後 " + uniq.length + "）");

  writeFileSync(outDir + "/bundle_check.json",
    JSON.stringify({ url: siteUrl, rows, defaultRoute: dflt, errs: [...new Set(errs)] }, null, 2), "utf8");
  P("");
  P("  JSON → " + outDir + "/bundle_check.json");
  process.exit(bad === 0 && uniq.length === 0 ? 0 : 1);
};

main().catch((e) => { P("探針失敗: " + e.message); process.exit(2); });
