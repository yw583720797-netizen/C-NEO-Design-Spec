// 用 CDP 直問 Chrome：文檔尺寸 / 視口 / 截圖尺寸到底是什麼。
// 逐步打印，任何一步拿不到就單獨報錯，不讓整塊 JSON 組裝吞掉錯誤。
// 用法: node cdp_size.mjs <fileUrl> <W> <H> <scale> [port]
const [, , url, W, H, scale, portArg] = process.argv;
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
  send(method, params = {}, ms = 15000) {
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
  if (process.env.CDP_OVERRIDE === "1") {
    await c.send("Emulation.setDeviceMetricsOverride", {
      width: Number(W), height: Number(H), deviceScaleFactor: Number(scale), mobile: false,
    });
  }
  await c.send("Page.navigate", { url });
  await sleep(3500);

  const ev = async (expr) => {
    const r = await c.send("Runtime.evaluate", { expression: expr, returnByValue: true });
    if (r.error) throw new Error("evaluate: " + JSON.stringify(r.error));
    return r.result && r.result.result ? r.result.result.value : undefined;
  };

  P("== 請求 --window-size=" + W + "x" + H + " scale=" + scale + " ==");
  const lm = await c.send("Page.getLayoutMetrics");
  const L = lm.result || {};
  P("layoutMetrics.cssLayoutViewport = " + JSON.stringify(L.cssLayoutViewport));
  P("layoutMetrics.layoutViewport    = " + JSON.stringify(L.layoutViewport));
  P("layoutMetrics.cssContentSize    = " + JSON.stringify(L.cssContentSize));
  P("layoutMetrics.contentSize       = " + JSON.stringify(L.contentSize));

  const keys = ["innerWidth", "innerHeight", "outerWidth", "outerHeight", "devicePixelRatio",
                "document.documentElement.scrollWidth", "document.documentElement.scrollHeight",
                "document.body.getBoundingClientRect().width", "document.body.getBoundingClientRect().height"];
  for (const k of keys) P("page." + k + " = " + await ev(k));
  P("page..stage = " + await ev("(function(){var s=document.querySelector('.stage');if(!s)return 'null';var r=s.getBoundingClientRect();return JSON.stringify({x:r.x,y:r.y,w:r.width,h:r.height});})()"));
  P("page.cssvars = " + await ev("(function(){var cs=getComputedStyle(document.documentElement);return JSON.stringify({fit:cs.getPropertyValue('--fit'),pageW:cs.getPropertyValue('--page-w'),pageH:cs.getPropertyValue('--page-h'),zoom:cs.zoom});})()"));
  P("page.localStorage = " + await ev("JSON.stringify(Object.keys(localStorage).map(function(k){return k+'='+localStorage.getItem(k);}))"));

  const shot = await c.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true }, 30000);
  if (shot.result && shot.result.data) {
    const buf = Buffer.from(shot.result.data, "base64");
    P("captureScreenshot PNG = " + buf.readUInt32BE(16) + "x" + buf.readUInt32BE(20));
  } else {
    P("captureScreenshot err = " + JSON.stringify(shot.error));
  }
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
