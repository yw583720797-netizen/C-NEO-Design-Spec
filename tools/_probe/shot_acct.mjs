// 帳號界面的交互截圖：設好視口 → 開頁 → 點開面板 → 截圖（含帳號頁）。
// Chrome 由外部（同一條 bash 命令內）啟動，這裡只連 CDP —— 沙箱裡 Node 的
// child_process.spawn 會 EBUSY，所以不在腳本裡自己起瀏覽器。
// 用法: node shot_acct.mjs <siteFileUrl> <outDir> [port]
import { writeFileSync } from "node:fs";

const [, , siteUrl, outDir, portArg] = process.argv;
const PORT = portArg || "9333";
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P = (s) => process.stdout.write(s + "\n");

async function waitPort() {
  for (let i = 0; i < 60; i++) {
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
  send(method, params = {}, ms = 20000) {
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
  // 精確 1920 內寬 → applyFit() 得 fit=1 → 不縮放（與 cshot 同一口徑）
  await c.send("Emulation.setDeviceMetricsOverride", {
    width: 1920, height: 1200, deviceScaleFactor: 1, mobile: false,
  });

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    if (r.result && r.result.exceptionDetails) throw new Error("page: " + JSON.stringify(r.result.exceptionDetails));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };
  const shot = async (name, clip) => {
    const p = { format: "png" };
    if (clip) p.clip = { ...clip, scale: 1 };
    const r = await c.send("Page.captureScreenshot", p, 30000);
    if (!r.result || !r.result.data) throw new Error("captureScreenshot 失敗: " + JSON.stringify(r.error));
    const buf = Buffer.from(r.result.data, "base64");
    writeFileSync(outDir + "/" + name, buf);
    P("  saved " + name + "  " + buf.readUInt32BE(16) + "x" + buf.readUInt32BE(20));
  };

  P("== 帳號面板（color 頁） ==");
  await c.send("Page.navigate", { url: siteUrl + "#/color" });
  await sleep(4000);
  P("  視口 " + (await ev("innerWidth + 'x' + innerHeight")) + "  --fit=" + (await ev("getComputedStyle(document.documentElement).getPropertyValue('--fit') || '(none)'")));
  P("  面板存在: " + (await ev("!!document.querySelector('#acctPop')")) +
    "  默認展開: " + (await ev("document.querySelector('#acctPop').classList.contains('is-open')")));

  // 頂欄用戶區局部（默認態）
  await shot("acct_closed_bar.png", { x: 1400, y: 10, width: 420, height: 100 });

  // 點開面板
  await ev("document.querySelector('#hdrUser').click()");
  await sleep(500);
  P("  展開後: " + (await ev("document.querySelector('#acctPop').classList.contains('is-open')")) +
    "  aria-expanded=" + (await ev("document.querySelector('#hdrUser').getAttribute('aria-expanded')")));
  P("  面板 rect: " + (await ev("(function(){var r=document.querySelector('#acctPop').getBoundingClientRect();return JSON.stringify({x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)});})()")));
  await shot("acct_open_panel.png", { x: 1160, y: 0, width: 700, height: 700 });

  // 切換帳號 → 看頂欄與面板
  await ev("document.querySelector('.acct__row[data-acct=\"zhaoqm\"]').click()");
  await sleep(600);
  P("  切換後頂欄名字: " + (await ev("document.querySelector('#hdrUser .who span').textContent")) +
    "  角色: " + (await ev("document.querySelector('#hdrUser .who small').textContent")));
  await ev("document.querySelector('#hdrUser').click()");
  await sleep(500);
  await shot("acct_open_switched.png", { x: 1160, y: 0, width: 700, height: 700 });

  // 面板開著時點左側導航（直接改 hash）→ 面板必須自動收起
  // （上一步剛點開過面板，這裡不再點，免得把它關掉）
  const openBefore = await ev("document.querySelector('#acctPop').classList.contains('is-open')");
  await ev("location.hash = '#/type'");
  await sleep(900);
  P("  開著面板 → 換路由：面板先前 " + openBefore +
    " → 現在 " + (await ev("document.querySelector('#acctPop').classList.contains('is-open')")) +
    "（期望 true → false）");
  await c.send("Page.navigate", { url: siteUrl + "#/color" });
  await sleep(2500);

  P("== 帳號獨立頁 ==");
  await c.send("Page.navigate", { url: siteUrl + "#/account" });
  await sleep(3500);
  P("  路由: " + (await ev("location.hash")) + "  標題: " + (await ev("document.title")));
  P("  內容類: " + (await ev("document.querySelector('#content').className")));
  P("  banner: " + (await ev("getComputedStyle(document.querySelector('#banner')).display")));
  P("  頁高: " + (await ev("document.documentElement.scrollHeight")));
  await shot("acct_page.png", { x: 0, y: 0, width: 1920, height: 1200 });

  // 真正重載（不是換 hash）：驗證 localStorage 記得住切換結果
  P("== 重載持久化 ==");
  await c.send("Page.reload", { ignoreCache: true });
  await sleep(3500);
  P("  重載後路由 " + (await ev("location.hash")) +
    "  頂欄名字: " + (await ev("document.querySelector('#hdrUser .who span').textContent")) +
    "  當前帳號卡: " + (await ev("(function(){var e=document.querySelector('.acctpg__meta b');return e?e.textContent:'(無)';})()")));
  P("  localStorage: " + (await ev("(function(){try{return localStorage.getItem('cneo.account');}catch(e){return '不可用';}})()")));

  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
