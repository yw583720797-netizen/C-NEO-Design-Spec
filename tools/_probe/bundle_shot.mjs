// 單文件產物的肉眼取證：對指定路由各截一張 1920×1080 視口圖。
//
// 為什麼不直接複用 tools/cshot.py：那支是為「站點 + assets/ 目錄」設計的，
// 會把站點裝進精確 W×H 的 iframe（見 CONVENTIONS 17）。單文件產物本身就是一個檔，
// 直接用 CDP 截視口即可，不需要那層。
//
// 用法: node bundle_shot.mjs <bundleUrl> <outDir> <port> <route> [route...]
import { writeFileSync, mkdirSync } from "node:fs";

const [, , siteUrl, outDir, portArg, ...routes] = process.argv;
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
  send(method, params = {}, ms = 180000) {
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
  await c.send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  // 動畫會讓截圖不確定 → 全程凍結（與 QA 口徑一致，見 CONVENTIONS 6）
  await c.send("Emulation.setEmulatedMedia",
    { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    return r.result && r.result.result ? r.result.result.value : undefined;
  };
  const shot = async (name) => {
    const r = await c.send("Page.captureScreenshot", { format: "png" });
    const p = `${outDir}/${name}.png`;
    writeFileSync(p, Buffer.from(r.result.data, "base64"));
    P("    → " + p);
  };
  // file:// → 打包產物；否則視為站點基線。同一套截圖參數才好逐像素比對。
  const STEM = siteUrl.startsWith("file:") ? "bundle_" : "site_";

  await c.send("Page.navigate", { url: siteUrl });
  for (let i = 0; i < 240; i++) {
    if ((await ev("document.readyState")) === "complete") break;
    await sleep(500);
  }
  await sleep(1500);

  for (const r of routes) {
    P("  截 " + r);
    await ev("location.hash = '#/" + r + "'");
    await sleep(1200);
    await ev("window.scrollTo(0,0)");
    await sleep(300);
    await shot(STEM + r);
  }
  process.exit(0);
};

main().catch((e) => { P("取證失敗: " + e.message); process.exit(2); });
