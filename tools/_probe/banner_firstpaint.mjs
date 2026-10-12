// 首屏 banner 探針：量「硬加載某一頁」時，banner 從第 0 毫秒起顯示的是哪一頁。
//
// 動機：index.html 把 banner 寫死成「颜色系统」（bg / icon / title / sub 全是首頁那份），
// app.js 要等目標頁的 JS 抓回來才 applyBanner() 換掉。所以每次刷新/直開鏈接都會
// 先看到首頁 banner —— 與頁面緩存無關，這是「總會」的那一半。
//
// 做法：Page.addScriptToEvaluateOnNewDocument 在**任何頁面腳本之前**注入採樣器，
// 所以能捉到 HTML 靜態那份的第一幀。
//
// Chrome 由外部啟動。用法: node banner_firstpaint.mjs <siteBaseUrl> <outDir> [port]
import { writeFileSync, mkdirSync } from "node:fs";

const [, , siteUrl, outDir, portArg] = process.argv;
const PORT = portArg || "9345";
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P = (s) => process.stdout.write(s + "\n");
mkdirSync(outDir, { recursive: true });

async function waitPort() {
  for (let i = 0; i < 80; i++) {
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
  send(method, params = {}, ms = 30000) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      const to = setTimeout(() => { this.pend.delete(id); rej(new Error(method + " timeout")); }, ms);
      this.pend.set(id, (m) => { clearTimeout(to); res(m); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
}

// 注入得極早：連 documentElement 都可能還沒建好，所以每一步都要防護。
const EARLY = `(function(){
  window.__s = []; window.__t0 = performance.now();
  /* 打包產物把素材換成 data: URI，檔名已無意義；顯示成 data:<長度> 才看得出「換了沒有」。 */
  function tag(v){
    if(!v) return null;
    v = String(v);
    if (v.indexOf('data:') === 0) return 'data#' + v.length;
    return v.split('/').pop();
  }
  function snap(){
    try{
      var ti  = document.querySelector('.banner__title');
      var ic  = document.querySelector('.banner__icon');
      var bg  = document.querySelector('#bannerBg');
      var c   = document.querySelector('#content');
      var veil= document.querySelector('.banner__veil');
      if(!ti) return;
      window.__s.push({
        t: +(performance.now() - window.__t0).toFixed(1),
        title: ti.textContent,
        icon: tag(ic && ic.src),
        bg: tag(bg && bg.src),
        veil: veil ? (veil.style.cssText || '').length : 0,
        loading: !!(c && c.querySelector('.page-loading')),
        ready: document.readyState
      });
    }catch(e){}
  }
  var n=0;
  var tm = setInterval(function(){ snap(); if(++n>1500) clearInterval(tm); }, 4);
  document.addEventListener('readystatechange', snap);
  window.__stop = function(){ clearInterval(tm); return window.__s.length; };
  return 1;
})()`;

const main = async () => {
  await waitPort();
  const t = await (await fetch(`${base}/json/new?${encodeURIComponent("about:blank")}`, { method: "PUT" })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const c = new Cdp(ws);
  await c.send("Page.enable");
  await c.send("Runtime.enable");
  await c.send("Network.enable");
  await c.send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };
  const shot = async (name, clip) => {
    const r = await c.send("Page.captureScreenshot", { format: "png", clip: { ...clip, scale: 1 } }, 30000);
    if (!r.result || !r.result.data) throw new Error("captureScreenshot 失敗");
    writeFileSync(outDir + "/" + name, Buffer.from(r.result.data, "base64"));
    P("    saved " + name);
  };

  await c.send("Page.addScriptToEvaluateOnNewDocument", { source: EARLY });

  const run = async (label, hash, opts) => {
    opts = opts || {};
    await c.send("Network.setCacheDisabled", { cacheDisabled: !!opts.cacheDisabled });
    await c.send("Network.emulateNetworkConditions", opts.latency
      ? { offline: false, latency: opts.latency,
          downloadThroughput: Math.round((opts.kbps || 900) * 1024),
          uploadThroughput: Math.round((opts.kbps || 900) * 1024), connectionType: "cellular3g" }
      : { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1, connectionType: "none" });

    // 必須先離開本站：同一個 URL 只改 hash 是「同文檔導航」，不會重新加載，
    // 注入的首屏採樣器也就不會重跑（踩過：三輪拿到的是同一份 851 樣本）。
    await c.send("Page.navigate", { url: "about:blank" });
    await sleep(400);
    /* hash 為空 ＝ 用戶直接打開站點根網址（#/ 反而會被判成非法路由，見 currentRoute）。 */
    await c.send("Page.navigate", { url: hash ? siteUrl + "#/" + hash : siteUrl });
    if (opts.midShot) { await sleep(opts.midShotAt || 250); await shot(opts.midShot, { x: 0, y: 0, width: 1920, height: 620 }); }
    await sleep(opts.observe || 3500);
    await ev("window.__stop && window.__stop()");
    const samples = JSON.parse(await ev("JSON.stringify(window.__s || [])"));

    // 只列狀態變化點
    const seen = []; let last = null;
    for (const s of samples) {
      const k = s.title + "|" + s.icon + "|" + s.bg + "|" + s.loading;
      if (k !== last) { seen.push(s); last = k; }
    }
    const wrong = seen.filter((s) => s.title !== opts.expect);
    const lastWrong = wrong.length ? wrong[wrong.length - 1] : null;
    const firstRight = seen.find((s) => s.title === opts.expect);

    P("");
    P("== " + label);
    P("   直接打開 #/" + hash + "（期望 banner=«" + opts.expect + "»）" +
      (opts.latency ? "   [節流 latency=" + opts.latency + "ms]" : "   [無節流]"));
    P("   首幀 banner: «" + (samples[0] ? samples[0].title : "?") + "»  icon=" + (samples[0] ? samples[0].icon : "?"));
    P("   錯 banner 從 " + (wrong.length ? wrong[0].t.toFixed(0) : "-") + "ms 持續到 " +
      (lastWrong ? lastWrong.t.toFixed(0) : "-") + "ms  → 可見窗口 " +
      (firstRight && wrong.length ? (firstRight.t - wrong[0].t).toFixed(0) + " ms" : "0 ms") +
      "   （共 " + samples.length + " 樣本）");
    P("   時間線:");
    for (const s of seen.slice(0, 10)) {
      P("     t=" + String(s.t).padStart(7) + "ms  «" + s.title + "»  icon=" + s.icon +
        "  loading=" + s.loading + "  " + s.ready);
    }
    return { label, hash, expect: opts.expect, firstTitle: samples[0] && samples[0].title,
             windowMs: (firstRight && wrong.length) ? firstRight.t - wrong[0].t : 0, timeline: seen };
  };

  P("站點 " + siteUrl);
  const out = [];
  const bannerState2 = () => ev(
    "(function(){function tag(v){if(!v)return null;v=String(v);" +
    "return v.indexOf('data:')===0?('data#'+v.length):v.split('/').pop();}" +
    "return JSON.stringify({title:document.querySelector('.banner__title').textContent," +
    "bg:tag(document.querySelector('#bannerBg').src)," +
    "ic:tag(document.querySelector('.banner__icon').src)});})()");

  // D 靜態首幀：關掉 JS 就沒有競態 —— 看到的就是 index.html 寫死的那一份 banner。
  const staticPair = async (hash, expect) => {
    await c.send("Network.setCacheDisabled", { cacheDisabled: false });
    await c.send("Network.emulateNetworkConditions", {
      offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1, connectionType: "none" });
    await c.send("Emulation.setScriptExecutionDisabled", { value: true });
    await c.send("Page.navigate", { url: "about:blank" });
    await sleep(300);
    await c.send("Page.navigate", { url: siteUrl + "#/" + hash });
    await sleep(2500);
    const nojs = JSON.parse(await bannerState2());
    await shot("static_firstpaint_nojs.png", { x: 0, y: 0, width: 1920, height: 620 });

    await c.send("Emulation.setScriptExecutionDisabled", { value: false });
    await c.send("Page.navigate", { url: "about:blank" });
    await sleep(300);
    await c.send("Page.navigate", { url: siteUrl + "#/" + hash });
    await sleep(3200);
    const withjs = JSON.parse(await bannerState2());
    await shot("static_firstpaint_js.png", { x: 0, y: 0, width: 1920, height: 620 });

    P("");
    P("== D 靜態首幀對照（開 " + hash + "，期望 «" + expect + "»）");
    P("   禁用 JS（＝ index.html 寫死那份，僅作「JS 掛了」的兜底）: «" + nojs.title + "»  icon=" + nojs.ic + "  bg=" + nojs.bg);
    P("   啟用 JS（＝ 內聯 boot 之後）                          : «" + withjs.title + "»  icon=" + withjs.ic + "  bg=" + withjs.bg);
    P("   ⇒ 啟用 JS 時第一眼就是 «" + withjs.title + "»；«" + nojs.title + "» 只在禁用 JS 時可見");
    return { label: "D 靜態首幀對照", hash, expect, nojs, withjs };
  };

  out.push(await run("A 直接打開「框架」頁（無節流）", "722-813", { expect: "框架" }));
  out.push(await run("C 直接打開「圖標」頁（有動效視頻）", "1083-354", { expect: "图标" }));
  out.push(await run("E 冷緩存＋節流 400ms/120KB/s 直開「框架」頁（模擬線上首開）", "722-813",
    { expect: "框架", cacheDisabled: true, latency: 400, kbps: 120, observe: 20000 }));
  out.push(await run("F 空 hash（＝預設路由 2597-9011 總覽）", "", { expect: "总览" }));
  out.push(await run("G 直開「顏色系統」（手寫分支，banner 走靜態）", "color", { expect: "颜色系统" }));
  out.push(await staticPair("722-813", "框架"));

  writeFileSync(outDir + "/banner_firstpaint.json", JSON.stringify(out, null, 1));
  P("");
  P("-> " + outDir + "/banner_firstpaint.json");
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
