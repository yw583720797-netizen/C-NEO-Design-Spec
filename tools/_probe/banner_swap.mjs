// banner 換頁時序探針。
//
// 症狀：切頁時先看到「上一頁的 banner」，內容區卻已經顯示「正在載入…」。
//
// 「banner 正確」不是一個瞬間，而是**四個可見元素全部到位**：
//   .banner__title / .banner__sub   （換文字，同步）
//   #bannerBg                       （換圖，要 fetch + decode；Chrome 會把舊圖一直畫到新圖解碼完）
//   .banner__icon                   （換圖，同上）
//   #bannerMotion                   （有視頻動效層的頁要換片並解到 readyState≥2）
// 所以這裡量的是「從改 hash 到最後一個元素就緒」的窗口 —— 用戶看到的錯 banner 就是這個長度。
//
// 注意：全站 34 頁只共用 4 張 banner 底圖（i50e9… / idac2e… / i4e9c3… / ia4a7…），
// 所以「換頁」未必換底圖；要挑**底圖不同**的組合才測得出圖片那一段。
//
// 同一個 document 內改 hash（模擬點左側導航）。首屏硬加載另見 banner_firstpaint.mjs。
// Chrome 由外部啟動。用法: node banner_swap.mjs <siteBaseUrl> <outDir> [port]
import { writeFileSync, mkdirSync } from "node:fs";

const [, , siteUrl, outDir, portArg] = process.argv;
const PORT = portArg || "9344";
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

const SAMPLER = `(function(){
  window.__s = []; window.__t0 = performance.now();
  if (window.__tm) clearInterval(window.__tm);
  function name(u){ return String(u||'').split('/').pop(); }
  window.__tm = setInterval(function(){
    var ti = document.querySelector('.banner__title');
    var bg = document.querySelector('#bannerBg');
    var ic = document.querySelector('.banner__icon');
    var vd = document.querySelector('#bannerMotion');
    var c  = document.querySelector('#content');
    var bn = document.querySelector('#banner');
    window.__s.push({
      t: +(performance.now() - window.__t0).toFixed(1),
      title: ti ? ti.textContent : null,
      bg: name(bg && bg.src),
      bgOk: bg ? !!(bg.complete && bg.naturalWidth > 0) : null,
      ic: name(ic && ic.src),
      icOk: ic ? !!(ic.complete && ic.naturalWidth > 0) : null,
      vid: vd ? name(vd.currentSrc || vd.src) : null,
      vidOk: vd ? (vd.readyState >= 2) : null,
      vidVis: vd ? getComputedStyle(vd).display : null,
      motion: bn ? bn.classList.contains('has-motion') : null,
      loading: !!(c && c.querySelector('.page-loading')),
      readyPage: !!(c && c.querySelector('.page'))
    });
  }, 8);
  return 'ok';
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

  // 硬加載 settle（每次都先離站，避免同文檔導航不重載）
  const settle = async (hash, ms) => {
    await c.send("Page.navigate", { url: "about:blank" });
    await sleep(350);
    await c.send("Page.navigate", { url: siteUrl + "#/" + hash });
    for (let i = 0; i < 240; i++) { if (await ev("!!document.querySelector('#content .page')")) break; await sleep(50); }
    await sleep(ms || 1400);
  };
  const bannerState = () => ev(
    "JSON.stringify({title:document.querySelector('.banner__title').textContent," +
    "bg:String(document.querySelector('#bannerBg').src||'').split('/').pop()," +
    "ic:String(document.querySelector('.banner__icon').src||'').split('/').pop()})");

  // 先探一次目標頁，拿到它「穩定後」的 banner 三要素當作期望值
  const probeTarget = async (hash) => {
    await settle(hash, 1600);
    return JSON.parse(await bannerState());
  };

  const measure = async (label, fromHash, toHash, expect, opts) => {
    opts = opts || {};
    await c.send("Network.setCacheDisabled", { cacheDisabled: !!opts.cacheDisabled });
    await c.send("Network.emulateNetworkConditions", opts.latency
      ? { offline: false, latency: opts.latency,
          downloadThroughput: Math.round((opts.kbps || 900) * 1024),
          uploadThroughput: Math.round((opts.kbps || 900) * 1024), connectionType: "cellular3g" }
      : { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1, connectionType: "none" });

    await settle(fromHash, 1500);
    const before = JSON.parse(await bannerState());
    await ev(SAMPLER);

    await ev("location.hash = '#/" + toHash + "'");
    if (opts.midShot) { await sleep(opts.midShotAt || 150); await shot(opts.midShot, { x: 0, y: 0, width: 1920, height: 620 }); }
    await sleep(opts.observe || 2800);
    await ev("(function(){clearInterval(window.__tm);return 1;})()");
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));

    // 四個可見元素全部正確的第一個樣本
    const ok = (s) => s.title === expect.title && s.bg === expect.bg && s.bgOk &&
                      (expect.ic === "banner-icon.png" || (s.ic === expect.ic && s.icOk));
    const firstOk = S.find(ok);
    const lastBad = S.filter((s) => !ok(s)).slice(-1)[0] || null;
    // 逐元素就緒時刻
    const tOf = (f) => { const s = S.find(f); return s ? s.t : null; };
    const marks = {
      title:  tOf((s) => s.title === expect.title),
      bg:     tOf((s) => s.bg === expect.bg && s.bgOk),
      icon:   tOf((s) => s.ic === expect.ic && s.icOk),
      vid:    expect.vid ? tOf((s) => s.vidOk && s.vid === expect.vid) : null,
      page:   tOf((s) => s.readyPage),
      loadingOff: tOf((s) => !s.loading && s.readyPage),
    };

    P("");
    P("== " + label);
    P("   " + fromHash + " «" + before.title + "»  →  " + toHash + " «" + expect.title + "»" +
      (opts.latency ? "   [節流 latency=" + opts.latency + "ms" + (opts.kbps ? " / " + opts.kbps + "KB/s" : "") + "]" : "   [無節流]"));
    P("   底圖 " + before.bg + " → " + expect.bg + (before.bg === expect.bg ? "（同圖，不換）" : "（要換圖）") +
      "   圖標 " + before.ic + " → " + expect.ic);
    P("   逐元素就緒時刻(ms): 標題 " + fmt(marks.title) + " | 底圖 " + fmt(marks.bg) +
      " | 圖標 " + fmt(marks.icon) + (expect.vid ? " | 視頻 " + fmt(marks.vid) : "") +
      " | 內容 .page " + fmt(marks.page));
    P("   ⇒ banner 完全正確於 t=" + (firstOk ? firstOk.t.toFixed(0) + " ms" : ">觀察窗") +
      "；觀察窗內「尚未完全正確」樣本 " + S.filter((s) => !ok(s)).length + " 條" +
      (lastBad ? "（最後一條 t=" + lastBad.t.toFixed(0) + "ms）" : "（＝一次到位，無中間態）"));
    // 時間線（只列變化點）
    let last = null; const seen = [];
    for (const s of S) {
      const k = [s.title, s.bg, s.bgOk, s.ic, s.icOk, s.loading, s.motion, s.vidVis].join("|");
      if (k !== last) { seen.push(s); last = k; }
    }
    for (const s of seen.slice(0, 12)) {
      P("     t=" + String(s.t).padStart(7) + "  «" + s.title + "»  bg=" + s.bg + (s.bgOk ? "" : "✗") +
        "  icon=" + s.ic + (s.icOk ? "" : "✗") + "  影片=" + (s.vidVis || "-") + (s.vidOk ? "✓" : "✗") +
        "  載入中=" + s.loading);
    }
    return { label, fromHash, toHash, before, expect, marks,
             windowMs: firstOk ? firstOk.t : null, timeline: seen };
  };
  const fmt = (v) => v == null ? "—" : v.toFixed(0);

  P("站點 " + siteUrl);
  const out = [];

  // 期望值（各頁穩定態）
  const E_248 = await probeTarget("248-84");      // C-NEO UX設計准則：底圖 ia4a7…、圖標 i10b8…
  const E_1083 = await probeTarget("1083-354");   // 圖標：底圖 i4e9c3…、圖標 i319817…、有視頻層
  const E_2597 = await probeTarget("2597-9011");  // 總覽：底圖 i50e9…、圖標 ic1884…
  // 視頻檔名從頁面拿
  const vidName = await (async () => {
    await settle("1083-354", 1600);
    return await ev("(function(){var v=document.querySelector('#bannerMotion');return v?String(v.currentSrc||v.src||'').split('/').pop():null;})()");
  })();
  E_1083.vid = vidName;

  out.push(await measure("1 總覽 → C-NEO UX設計准則（換底圖＋換圖標）", "2597-9011", "248-84", E_248,
    { midShot: "swap_bg_change_mid.png", midShotAt: 170 }));
  out.push(await measure("2 同上，節流 400ms/120KB/s（模擬線上）", "2597-9011", "248-84", E_248,
    { latency: 400, kbps: 120, observe: 4000, midShot: "swap_bg_change_throttled_mid.png", midShotAt: 260 }));
  out.push(await measure("3 總覽 → 圖標（切到有視頻動效層的頁）", "2597-9011", "1083-354", E_1083,
    { midShot: "swap_to_video_mid.png", midShotAt: 170 }));
  out.push(await measure("4 圖標 → 總覽（從有視頻切回無視頻）", "1083-354", "2597-9011", E_2597,
    { midShot: "swap_from_video_mid.png", midShotAt: 170 }));
  out.push(await measure("5 熱切換：總覽 → 圖標（都已緩存）", "2597-9011", "1083-354", E_1083, { observe: 1600 }));

  writeFileSync(outDir + "/banner_swap.json", JSON.stringify(out, null, 1));
  P("");
  P("-> " + outDir + "/banner_swap.json");
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
