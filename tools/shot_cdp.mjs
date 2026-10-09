// shot_cdp.mjs —— 【已廢棄 · 勿再使用】單頁版 CDP 釘視口截圖器（第一版嘗試）。
//
// 保留原因：它示範了「用 Emulation.setDeviceMetricsOverride 把佈局視口釘死」
// 這條正確思路。**但它不能用**：收尾的 `Page.captureScreenshot` 在本機 11000px
// 級頁面上**不返回**（`captureBeyondViewport` 有無都一樣，實測超時）。
// 批量版同病 → 見 `shoot.mjs`（同樣未接入主鏈）。**正式截圖一律走 `cshot.py`。**
//
// 原說明如下。
//
// 用 CDP 把**佈局視口釘死**在設計尺寸上再截圖。
//
// 為什麼一定要這樣：`--headless=new` 的 `--window-size` 是**外框**尺寸，
// 真實 `innerWidth` 會少掉框/被虛擬顯示裁切；而站點的 `applyFit()` 讀
// `documentElement.clientWidth` 去算 `--fit`（`zoom` 整頁）。兩者一飄，
// 頁面就在 0.985~1.0 的非 1 倍率上渲染 —— 全頁落在半像素上，
// 逐像素比對的讀數會整體漂移（實測同一頁同一站，畫布 2966/3009/3010/3011 四種）。
//
// `Emulation.setDeviceMetricsOverride` 把佈局視口與物理視窗**解耦**：
// innerWidth 恰好 = 設計寬 → `applyFit` 得到 fit=1 → 不縮放 → 亞像素歸零。
//
// 用法: node shot_cdp.mjs <url> <W> <H> <scale> <out.png> [port] [budgetMs]
import { writeFileSync } from "node:fs";

const [, , url, Ws, Hs, scales, out, portArg, budgetArg] = process.argv;
const W = Number(Ws), H = Number(Hs), scale = Number(scales);
const PORT = portArg || "9344";
const BUDGET = Number(budgetArg || 12000);
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitPort() {
  for (let i = 0; i < 80; i++) {
    try { const r = await fetch(base + "/json/version"); if (r.ok) return true; } catch {}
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
  send(method, params = {}, ms = 60000) {
    const id = ++this.id;
    return new Promise((res, rej) => {
      const to = setTimeout(() => { this.pend.delete(id); rej(new Error(method + " timeout")); }, ms);
      this.pend.set(id, (m) => { clearTimeout(to); res(m); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
}

const main = async () => {
  await waitPort();
  const t = await (await fetch(`${base}/json/new?${encodeURIComponent("about:blank")}`, { method: "PUT" })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const c = new Cdp(ws);
  await c.send("Page.enable");
  await c.send("Runtime.enable");

  // 關鍵一步：佈局視口 = 設計尺寸，dpr = 參考圖倍率
  await c.send("Emulation.setDeviceMetricsOverride", {
    width: W, height: H, deviceScaleFactor: scale, mobile: false,
  });
  await c.send("Page.navigate", { url });

  // 等「文檔就緒 + 字體就緒 + 所有圖片解碼完成」，而不是靠虛擬時間預算。
  // 虛擬時間只推進定時器，不等解碼 —— 機器一忙就會截到「圖沒畫完」的一幀。
  const waitExpr = `(async () => {
    if (document.readyState !== 'complete') {
      await new Promise(r => window.addEventListener('load', r, {once:true}));
    }
    if (document.fonts && document.fonts.ready) { try { await document.fonts.ready; } catch(e){} }
    const imgs = Array.from(document.images);
    await Promise.all(imgs.map(im => im.complete ? Promise.resolve()
      : new Promise(r => { im.addEventListener('load', r, {once:true});
                           im.addEventListener('error', r, {once:true}); })));
    await new Promise(r => setTimeout(r, 350));
    const cs = getComputedStyle(document.documentElement);
    return JSON.stringify({
      fit: cs.getPropertyValue('--fit').trim(),
      innerW: innerWidth, innerH: innerHeight, dpr: devicePixelRatio,
      cw: document.documentElement.clientWidth,
      sh: document.documentElement.scrollHeight,
      imgs: imgs.length, pending: imgs.filter(i => !i.complete).length
    });
  })()`;
  const r = await c.send("Runtime.evaluate", { expression: waitExpr, awaitPromise: true, returnByValue: true }, BUDGET + 30000);
  const info = r.result && r.result.result ? r.result.result.value : JSON.stringify(r.error);

  // 視口已等於整頁，故不需 captureBeyondViewport（它在超高頁面上會卡住）
  const shot = await c.send("Page.captureScreenshot", { format: "png", optimizeForSpeed: false }, 90000);
  if (!shot.result || !shot.result.data) throw new Error("captureScreenshot: " + JSON.stringify(shot.error));
  const buf = Buffer.from(shot.result.data, "base64");
  writeFileSync(out, buf);
  console.log(JSON.stringify({
    out,
    png: [buf.readUInt32BE(16), buf.readUInt32BE(20)],
    expect: [Math.round(W * scale), Math.round(H * scale)],
    page: info,
  }));
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
