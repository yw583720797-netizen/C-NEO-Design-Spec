// banner 素材「就绪延遲」探針 —— 專門量使用者說的「這種圖片出來會慢半拍」。
//
// 背景：外殼 banner 的圖標是**每頁各一張**（35 個唯一 URL / 33 條目），
// 而站點裡沒有任何預取 —— `applyBanner()` 在切頁那一刻才寫 `icon.src`，
// 於是「標題已經是新頁的、圖標還是舊頁那張」的窗口 = 下載 + 解碼時間。
//
// 本探針量三個時刻：
//   hash 變更 → icon.src 被換掉 → icon 真的可繪（complete && naturalWidth>0）
// 第三個減第一個就是使用者感知到的「慢半拍」。
//
// Chrome 由外部啟動。用法:
//   node banner_asset_latency.mjs <siteBaseUrl> <outDir> [port] [--cpu=N] [--cache]
//   --cpu=N   CPU 節流倍率（放大解碼耗時，模擬低端機）；預設 1
//   --cache   允許快取（預設禁快取，量「首次訪問該頁」的最壞情況）
import { writeFileSync, mkdirSync } from "node:fs";

const argv = process.argv.slice(2);
const positional = argv.filter((a) => !a.startsWith("--"));
const flags = argv.filter((a) => a.startsWith("--"));
const [siteUrl, outDir, portArg] = positional;
const PORT = portArg || "9344";
const CPU = Number((flags.find((f) => f.startsWith("--cpu=")) || "--cpu=1").split("=")[1]) || 1;
const KEEP_CACHE = flags.includes("--cache");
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

/* 逐 8ms 採樣。只關心 banner 的兩張圖：
   bg = #bannerBg（3840×1128 底圖）、ic = .banner__icon（1200×1000 圖標，即紅箭頭那張）。 */
const SAMPLER = `(function(){
  window.__s = []; window.__t0 = performance.now(); window.__th = null;
  if (window.__tm) clearInterval(window.__tm);
  window.addEventListener('hashchange', function(){ window.__th = performance.now(); });
  function nm(u){ return String(u||'').split('/').pop(); }
  window.__tm = setInterval(function(){
    var ic=document.querySelector('.banner__icon');
    var bg=document.querySelector('#bannerBg');
    var ti=document.querySelector('.banner__title');
    var now=performance.now();
    function st(el){
      if(!el) return 'null';
      return nm(el.currentSrc||el.src)+'|'+(el.complete&&el.naturalWidth>0?'ok':'wait')+'|'+el.naturalWidth+'x'+el.naturalHeight;
    }
    window.__s.push({
      t:+(now-window.__t0).toFixed(1),
      h: window.__th ? +(now-window.__th).toFixed(1) : null,
      title: ti?ti.textContent:null,
      ic: st(ic), bg: st(bg)
    });
  }, 8);
  return 'ok';
})()`;

/* 把採樣串成「變化點」，並算出每個資源的就緒延遲。
   關鍵：`h` 是相對 hashchange 的毫秒，所以第 3 個欄位出現 'ok' 的那條樣本
   就是「圖終於能畫了」的時刻。 */
function analyse(label, S, target) {
  const seen = [];
  let prev = null;
  for (const s of S) {
    if (s.ic !== prev) { seen.push(s); prev = s.ic; }
  }
  // 只看 hashchange 之後的樣本
  const after = S.filter((s) => s.h != null);
  const firstSwap = after.find((s) => s.ic.split("|")[0] === target.ic);
  const firstOk = after.find((s) => {
    const p = s.ic.split("|");
    return p[0] === target.ic && p[1] === "ok";
  });
  const bgOk = after.find((s) => s.bg.split("|")[1] === "ok");
  const res = {
    label,
    samples: S.length,
    changes: seen.length,
    icon: target.ic,
    swapAtMs: firstSwap ? firstSwap.h : null,
    readyAtMs: firstOk ? firstOk.h : null,
    stallMs: firstSwap && firstOk ? +(firstOk.h - firstSwap.h).toFixed(1) : null,
    hashToReadyMs: firstOk ? firstOk.h : null,
    bgReadyAtMs: bgOk ? bgOk.h : null,
  };
  P("");
  P("== " + label);
  P("   目標圖標 : " + target.ic);
  P("   DOM 樣本 " + S.length + " 條 / 圖標狀態變化 " + seen.length + " 個");
  for (const s of seen.slice(0, 14)) {
    P("     " + (s.h != null ? "+" + String(s.h).padStart(7) + "ms" : "t=" + String(s.t).padStart(8)) +
      "  «" + String(s.title || "").slice(0, 12) + "»  icon=" + s.ic +
      "   bg=" + s.bg.split("|")[0] + "(" + s.bg.split("|")[1] + ")");
  }
  P("   ⇒ icon.src 換掉      : " + (res.swapAtMs == null ? "未觀測到" : res.swapAtMs + "ms") + "（相對 hash 變更）");
  P("   ⇒ icon 真正可繪       : " + (res.readyAtMs == null ? "未觀測到" : res.readyAtMs + "ms"));
  P("   ⇒ **慢半拍窗口**      : " + (res.stallMs == null ? "n/a" : res.stallMs + "ms") +
    (res.stallMs > 0 ? "  ← 這段畫面停在舊圖標" : ""));
  P("   ⇒ 底圖可繪            : " + (res.bgReadyAtMs == null ? "未觀測到" : res.bgReadyAtMs + "ms"));
  return res;
}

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
  await c.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });
  if (!KEEP_CACHE) await c.send("Network.setCacheDisabled", { cacheDisabled: true });
  if (CPU > 1) await c.send("Emulation.setCPUThrottlingRate", { rate: CPU });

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
  const waitPage = async () => {
    for (let i = 0; i < 400; i++) { if (await ev("!!document.querySelector('#content .page')")) return true; await sleep(50); }
    return false;
  };
  const resources = async () => JSON.parse(await ev(`JSON.stringify(
    performance.getEntriesByType('resource')
      .filter(function(e){ return /assets\\/(fig|img)\\//.test(e.name); })
      .map(function(e){ return { n: e.name.split('/').pop(), dur: +e.duration.toFixed(1),
        size: e.transferSize || e.decodedBodySize || 0 }; }))`));

  const out = [];
  P("站點 " + siteUrl + "   [" + (KEEP_CACHE ? "允許快取" : "禁快取") + " / CPU 節流 " + CPU + "×]");

  // --- 場景 1：冷啟動直接開「圖表可視化」（首屏 banner 由 banner-early 同步套用）---
  {
    const inj = await c.send("Page.addScriptToEvaluateOnNewDocument", { source: SAMPLER });
    const injId = inj.result && inj.result.identifier;
    await nav("1102-445");
    await waitPage();
    await sleep(2500);
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    // 從採樣裡挖出目標檔名（切換後的那張）
    const last = S[S.length - 1];
    const target = { ic: last.ic.split("|")[0] };
    const r = analyse("1 冷啟動直開「圖表可視化」（#/1102-445）", S, target);
    r.resources = await resources();
    out.push(r);
    if (injId) await c.send("Page.removeScriptToEvaluateOnNewDocument", { identifier: injId }).catch(() => {});
  }

  // --- 場景 2：會話內從別的頁切過去（禁快取時 = 又下載一次，最壞情況）---
  {
    await nav("2597-9011");
    await waitPage(); await sleep(600);
    await ev(SAMPLER);
    await sleep(200);
    await ev("location.hash = '#/1102-445'");
    await sleep(2500);
    await ev("(function(){clearInterval(window.__tm);return 1;})()");
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    const last = S[S.length - 1];
    const r = analyse("2 會話內「總覽」→「圖表可視化」", S, { ic: last.ic.split("|")[0] });
    r.resources = await resources();
    out.push(r);
  }

  // --- 場景 3：同頁重複進入（src 不變，應為 0 延遲 —— 對照組）---
  {
    await nav("1871-6048");
    await waitPage(); await sleep(600);
    await ev(SAMPLER);
    await sleep(200);
    await ev("location.hash = '#/1102-445'");
    await sleep(400);
    await ev("location.hash = '#/1871-6048'");
    await sleep(400);
    await ev("location.hash = '#/1102-445'");
    await sleep(2000);
    await ev("(function(){clearInterval(window.__tm);return 1;})()");
    const S = JSON.parse(await ev("JSON.stringify(window.__s)"));
    const last = S[S.length - 1];
    const r = analyse("3 反覆往返後回到「圖表可視化」（快取命中對照）", S, { ic: last.ic.split("|")[0] });
    out.push(r);
  }

  writeFileSync(outDir + "/banner_asset_latency.json", JSON.stringify(out, null, 1));
  P("");
  P("-> " + outDir + "/banner_asset_latency.json");
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
