// banner 換頁「視覺中間態」探針 v2 —— 專門抓「不该出现的画面」。
//
// 懷疑點（按可能性排序）：
//   ① 切到有影片動效層的頁時，`has-motion` 一掛上就把 `.banner__bg` 設 display:none，
//      而 `<video>` 這時還沒 readyState≥2 → `.banner` 露出自己的白底 → **閃白**。
//   ② 標題是同步換的、底圖/圖標要等解碼 → 出現「新標題 + 舊底圖/舊圖標」的混雜窗口。
//
// 本檔把窗口放大再量：`--slow` 開禁緩存 + 限速（影片 93KB 會拖到 ~1s），
// 這樣 DOM 采樣與逐幀截圖都抓得到。
//
// Chrome 由外部啟動。用法:
//   node banner_glitch.mjs <siteBaseUrl> <outDir> [port] [--slow] [--shots]
import { writeFileSync, mkdirSync } from "node:fs";

const argv = process.argv.slice(2);
const positional = argv.filter((a) => !a.startsWith("--"));
const flags = new Set(argv.filter((a) => a.startsWith("--")));
const [siteUrl, outDir, portArg] = positional;
const PORT = portArg || "9344";
const SLOW = flags.has("--slow");
const SHOTS = flags.has("--shots");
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

// 逐幀採樣。重點欄位：motion（has-motion）、bgDisp（底圖 display）、
// vidDisp、vidRS（readyState）、vidVis（是否有畫面）。
const SAMPLER = `(function(){
  window.__s = []; window.__t0 = performance.now();
  window.__th = null;
  if (window.__tm) clearInterval(window.__tm);
  window.addEventListener('hashchange', function(){ window.__th = performance.now(); });
  function nm(u){ return String(u||'').split('/').pop(); }
  window.__tm = setInterval(function(){
    var bn=document.querySelector('#banner');
    var bg=document.querySelector('#bannerBg');
    var mi=document.querySelector('#bannerMotionImg');
    var vd=document.querySelector('#bannerMotion');
    var ti=document.querySelector('.banner__title');
    var c=document.querySelector('#content');
    var now=performance.now();
    window.__s.push({
      t:+(now-window.__t0).toFixed(1),
      fromHash: window.__th ? +(now-window.__th).toFixed(1) : null,
      title: ti?ti.textContent:null,
      motion: bn?bn.classList.contains('has-motion'):null,
      swap: bn?bn.classList.contains('is-swap'):null,
      bgDisp: bg?getComputedStyle(bg).display:null,
      bgOk: bg?!!(bg.complete&&bg.naturalWidth>0):null,
      bg: nm(bg&&bg.src),
      miDisp: mi?getComputedStyle(mi).display:null,
      vidDisp: vd?getComputedStyle(vd).display:null,
      vidRS: vd?vd.readyState:null,
      vidHasFrame: vd?(vd.readyState>=2&&vd.videoWidth>0):null,
      vid: vd?nm(vd.currentSrc||vd.src):null,
      loading: !!(c&&c.querySelector('.page-loading')),
      ready: !!(c&&c.querySelector('.page'))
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
  // 真實用戶口徑：允許動效（不設 reduce-motion），否則 useVideo 永遠是 false，測不到視頻路徑
  await c.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });

  if (SLOW) {
    await c.send("Network.setCacheDisabled", { cacheDisabled: true });
    await c.send("Network.emulateNetworkConditions", {
      offline: false, latency: 300,
      downloadThroughput: 256 * 1024, uploadThroughput: 256 * 1024, connectionType: "cellular3g",
    });
  }

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };

  const nav = async (hash) => {
    await c.send("Page.navigate", { url: "about:blank" });
    await sleep(300);
    await c.send("Page.navigate", { url: siteUrl + "#/" + hash });
  };
  const waitPage = async (ms) => {
    for (let i = 0; i < 400; i++) { if (await ev("!!document.querySelector('#content .page')")) return true; await sleep(50); }
    await sleep(ms || 1200); return false;
  };

  // 逐幀截 banner 區域（縮 0.4）—— 只在 --shots 時開，往返會拖慢純 DOM 採樣
  const shots = [];
  const shootLoop = async (dir, ms) => {
    const t0 = Date.now();
    let i = 0;
    while (Date.now() - t0 < ms) {
      const t = Date.now() - t0;
      const r = await c.send("Page.captureScreenshot", {
        format: "jpeg", quality: 70, clip: { x: 0, y: 0, width: 1920, height: 620, scale: 0.4 },
      }, 15000).catch(() => null);
      if (r && r.result && r.result.data) {
        writeFileSync(`${dir}/s${String(i).padStart(3, "0")}_${String(t).padStart(5, "0")}ms.jpg`,
          Buffer.from(r.result.data, "base64"));
        i++;
      }
    }
    return i;
  };

  const analyse = (label, S, extra) => {
    P("");
    P("== " + label);
    let prev = null; const seen = [];
    for (const s of S) {
      const k = [s.title, s.motion, s.bgDisp, s.bgOk, s.miDisp, s.vidDisp, s.vidRS, s.loading, s.swap].join("|");
      if (k !== prev) { seen.push(s); prev = k; }
    }
    P("   DOM 樣本 " + S.length + " 條，變化點 " + seen.length + " 個");
    for (const s of seen.slice(0, 22)) {
      P("     " + (s.fromHash != null ? ("+" + String(s.fromHash).padStart(6) + "ms") : ("t=" + String(s.t).padStart(7))) +
        "  «" + String(s.title).slice(0, 14) + "»  has-motion=" + (s.motion ? "Y" : "n") +
        "  底圖=" + s.bgDisp + (s.bgOk ? "" : "(未解碼)") +
        "  motionImg=" + (s.miDisp || "-") + "  影片=" + s.vidDisp + " rs=" + s.vidRS +
        "  swap=" + (s.swap ? "Y" : "n") +
        (s.vidHasFrame ? "✓" : "·") + "  載入中=" + (s.loading ? "Y" : "n"));
    }
    // 診斷：has-motion 開著、但影片還沒有畫面 → 這期間底圖是 none ⇒ 露白
    const blank = S.filter((s) => s.motion && !s.vidHasFrame);
    const bgGone = S.filter((s) => s.motion && s.bgDisp === "none");
    P("   ⇒ has-motion 開著但影片無畫面（露白窗口）: " + blank.length + " 條" +
      (blank.length ? "，時長約 " + (blank[blank.length - 1].t - blank[0].t).toFixed(0) + "ms（樣本）" : ""));
    P("   ⇒ has-motion 開著且底圖 display:none : " + bgGone.length + " 條");
    if (extra) P("   " + extra);
    return { label, changes: seen.length, blank: blank.length, samples: S.length };
  };

  const out = [];
  P("站點 " + siteUrl + (SLOW ? "   [禁緩存 + 300ms/256KB/s 限速]" : "   [無節流]"));

  // --- 場景 1：切到有影片層的頁（冷啟動進入）---
  // 必須在導航**前**注入採樣器，才抓得到 boot 階段（banner-early 套用 → app.js init → applyBanner）
  {
    const inj = await c.send("Page.addScriptToEvaluateOnNewDocument", { source: SAMPLER });
    const injId = inj.result && inj.result.identifier;
    await nav("1083-354");
    await waitPage(2000);
    await sleep(800);
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    out.push(analyse("1 冷啟動直接進入「圖標」頁（有影片動效層）", S));
    if (injId) await c.send("Page.removeScriptToEvaluateOnNewDocument", { identifier: injId }).catch(() => {});
  }
  // --- 場景 2：從無影片頁切到有影片頁 ---
  {
    await nav("2597-9011");
    await waitPage(1500); await sleep(400);
    await ev(SAMPLER);
    const dir = outDir + "/shot_swap_to_video";
    mkdirSync(dir, { recursive: true });
    let n = 0;
    if (SHOTS) {
      const p = shootLoop(dir, 2500);
      await sleep(120);
      await ev("location.hash = '#/1083-354'");
      n = await p;
    } else {
      await sleep(120);
      await ev("location.hash = '#/1083-354'");
      await sleep(2500);
    }
    await ev("(function(){clearInterval(window.__tm);return 1;})()");
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    out.push(analyse("2 總覽（無影片）→ 圖標（有影片）", S, SHOTS ? "截圖 " + n + " 張 -> " + dir : ""));
  }
  // --- 場景 3：從有影片頁切回無影片頁 ---
  {
    await nav("1083-354");
    await waitPage(1500); await sleep(600);
    await ev(SAMPLER);
    await sleep(120);
    await ev("location.hash = '#/2597-9011'");
    await sleep(2000);
    await ev("(function(){clearInterval(window.__tm);return 1;})()");
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    out.push(analyse("3 圖標（有影片）→ 總覽（無影片）", S));
  }

  writeFileSync(outDir + "/banner_glitch.json", JSON.stringify(out, null, 1));
  P("");
  P("-> " + outDir + "/banner_glitch.json");
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
