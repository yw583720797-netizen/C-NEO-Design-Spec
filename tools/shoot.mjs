// shoot.mjs —— 由本進程自己 spawn Chrome，用 CDP 釘死佈局視口後批量截圖。
//
// 為什麼不由 bash 起 Chrome：Windows + Git Bash 的 job control 會把 kill 信號
// 打回工具自身的進程組（實測整條命令被 SIGTERM）。全部收在一個 Node 進程樹裡最穩。
//
// 為什麼一個實例跑一批：Chrome 啟動一次要 1~2s，34 頁就是一分鐘純啟動開銷；
// 更要緊的是「同時多開 Chrome」正是把機器壓到「圖沒解碼完就截」的元兇。
//
// 用法: node shoot.mjs --spec jobs.json [--chrome <exe>] [--port 9344]
//   jobs.json = [{ "url": "...", "w":1920, "h":7105, "scale":1.567, "out":"..." , "budget":12000 }]
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync, appendFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname } from "node:path";

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const SPEC = arg("--spec");
const PORT = Number(arg("--port", "9344"));
const CHROME = arg("--chrome", "C://Program Files//Google//Chrome//Application//chrome.exe");
const PROFILE = arg("--profile", "");
const VERBOSE = argv.includes("--verbose");
if (!SPEC) { console.error("需要 --spec <jobs.json>"); process.exit(2); }

const jobs = JSON.parse(readFileSync(SPEC, "utf8"));
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// stdout 走管道時是**異步**的：進程若被信號帶走，緩衝裡的紀錄會整批丟掉，
// 現場只剩「跑到哪一步」都看不出來。同步寫檔才留得住現場。
const LOGF = arg("--log", "");
const log = (o) => {
  const line = JSON.stringify(o);
  process.stdout.write(line + "\n");
  if (LOGF) { try { appendFileSync(LOGF, line + "\n"); } catch {} }
};

async function waitPort(ms = 40000) {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    try { const r = await fetch(base + "/json/version"); if (r.ok) return await r.json(); } catch {}
    await sleep(200);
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

const args = [
  "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
  "--allow-file-access-from-files",
  // 關掉動畫（banner 漂浮等），保證截圖穩定、可與設計稿做 1:1 靜態比對
  "--force-prefers-reduced-motion",
  "--disk-cache-size=1", "--media-cache-size=1", "--disable-application-cache",
  "--disable-gpu-shader-disk-cache", "--disable-component-update",
  "--disable-domain-reliability", "--disable-client-side-phishing-detection", "--no-pings",
  "--disable-extensions", "--disable-background-networking", "--disable-sync",
  "--no-first-run", "--no-default-browser-check",
  `--remote-debugging-port=${PORT}`,
];
if (PROFILE) { mkdirSync(PROFILE, { recursive: true }); args.push(`--user-data-dir=${PROFILE}`); }

const chrome = spawn(CHROME, args, { stdio: VERBOSE ? "inherit" : "ignore", windowsHide: true });
chrome.unref();
let closing = false;
// 收尾**只能用 CDP 的 `Browser.close`**，一行 kill 都不能有。
// Chrome 與本進程共用同一個 msys 控制台；在 Git Bash 下 `kill` 掉這個子進程，
// 控制台關閉事件會把**整條命令**一起送走（實測：bash 與 node 同時 SIGTERM，
// 連 `echo $?` 都來不及跑，現場只剩一個空日誌檔）。`Browser.close` 是瀏覽器
// 自己走正常退出流程，父進程毫髮無傷。
const bye = async () => {
  if (closing) return;
  closing = true;
  try {
    const v = await (await fetch(base + "/json/version")).json();
    if (v.webSocketDebuggerUrl) {
      const bws = new WebSocket(v.webSocketDebuggerUrl);
      await new Promise((r) => { bws.onopen = r; setTimeout(r, 1500); });
      try { bws.send(JSON.stringify({ id: 1, method: "Browser.close" })); } catch {}
      await sleep(900);
    }
  } catch {}
  process.exit(0);
};
process.on("SIGINT", () => { bye(); });

const main = async () => {
  const ver = await waitPort();
  log({ ok: true, chrome: ver.Browser, jobs: jobs.length });
  let n = 0;
  for (const j of jobs) {
    n++;
    const t0 = Date.now();
    let rec = { i: n, out: j.out, ok: false };
    let ws = null;
    try {
      const tgt = await (await fetch(`${base}/json/new?${encodeURIComponent("about:blank")}`, { method: "PUT" })).json();
      ws = new WebSocket(tgt.webSocketDebuggerUrl);
      await new Promise((r) => { ws.onopen = r; });
      const c = new Cdp(ws);
      await c.send("Page.enable");
      await c.send("Runtime.enable");
      // 釘死佈局視口 = 設計尺寸；`--fit` 於是恆為 1，頁面不再被 zoom 縮放
      await c.send("Emulation.setDeviceMetricsOverride", {
        width: j.w, height: j.h, deviceScaleFactor: Number(j.scale), mobile: false,
      });
      await c.send("Page.navigate", { url: j.url });
      // 等「文檔 + 字體 + 全部圖片解碼」就緒，而不是靠虛擬時間預算（它只推定時器）
      const wait = `(async () => {
        if (document.readyState !== 'complete') await new Promise(r => window.addEventListener('load', r, {once:true}));
        if (document.fonts && document.fonts.ready) { try { await document.fonts.ready; } catch(e){} }
        const imgs = Array.from(document.images);
        await Promise.all(imgs.map(im => im.complete ? 0 : new Promise(r => {
          im.addEventListener('load', r, {once:true}); im.addEventListener('error', r, {once:true});
        })));
        await new Promise(r => setTimeout(r, 300));
        const cs = getComputedStyle(document.documentElement);
        return JSON.stringify({ fit: cs.getPropertyValue('--fit').trim(),
          iw: innerWidth, ih: innerHeight, dpr: devicePixelRatio,
          sh: document.documentElement.scrollHeight,
          imgs: imgs.length, pending: imgs.filter(i => !i.complete).length });
      })()`;
      const r = await c.send("Runtime.evaluate",
        { expression: wait, awaitPromise: true, returnByValue: true }, (j.budget || 12000) + 30000);
      rec.page = r.result && r.result.result ? JSON.parse(r.result.result.value) : null;
      const shot = await c.send("Page.captureScreenshot", { format: "png" }, 120000);
      if (!shot.result || !shot.result.data) throw new Error("captureScreenshot " + JSON.stringify(shot.error));
      const buf = Buffer.from(shot.result.data, "base64");
      const meta = { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
      const d = dirname(j.out);
      if (d && !existsSync(d)) mkdirSync(d, { recursive: true });
      writeFileSync(j.out, buf);
      rec.ok = true; rec.png = [meta.w, meta.h];
      rec.expect = [Math.round(j.w * j.scale), Math.round(j.h * j.scale)];
      rec.sizeOk = meta.w === rec.expect[0] && meta.h === rec.expect[1];
    } catch (e) {
      rec.err = e.message;
    } finally {
      try { if (ws) ws.close(); } catch {}
      try { await fetch(`${base}/json/close/${(rec._t || "")}`, { method: "PUT" }); } catch {}
    }
    rec.secs = Number(((Date.now() - t0) / 1000).toFixed(1));
    log(rec);
  }
  bye();
};
main().catch((e) => { console.error("ERR " + e.message); bye(); });
