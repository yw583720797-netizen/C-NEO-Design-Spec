// probe_linebox.mjs —— 問瀏覽器：指定選擇器的行盒（Range.getClientRects）與元素盒
// 到底落在哪個 CSS px / 設備 px 上，用來分辨「行盒放錯」還是「基線柵格化差」。
//
// 用法: node probe_linebox.mjs <fileUrl> <W> <H> <scale> [port]
// 輸出每個 .t 的：元素 rect.top、第一行行的 rect.top（CSS px 與 設備 px，含小數）
import { writeFileSync } from "node:fs";

const [, , url, Ws, Hs, scales, portArg] = process.argv;
const W = Number(Ws), H = Number(Hs), scale = Number(scales);
const PORT = portArg || "9355";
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
  const t = await (await fetch(`${base}/json/new?about:blank`, { method: "PUT" })).json();
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  const c = new Cdp(ws);
  await c.send("Page.enable");
  await c.send("Runtime.enable");
  await c.send("Emulation.setDeviceMetricsOverride",
    { width: W, height: H, deviceScaleFactor: scale, mobile: false });
  await c.send("Page.navigate", { url });
  await new Promise((r) => setTimeout(r, 4000));
  const expr = `(() => {
    const out = [];
    const els = [...document.querySelectorAll('.t')].slice(0, 40);
    for (const el of els) {
      const r = el.getBoundingClientRect();
      let lineTop = null, lineH = null;
      // 第一行的行盒：用 Range 量首行的 client rects
      const tn = [...el.childNodes].find(n => n.nodeType === 3 && n.nodeValue.trim());
      if (tn) {
        const rg = document.createRange();
        const txt = tn.nodeValue;
        rg.setStart(tn, 0); rg.setEnd(tn, Math.min(4, txt.length));
        const rects = rg.getClientRects();
        if (rects.length) { lineTop = rects[0].top; lineH = rects[0].height; }
      }
      const cs = getComputedStyle(el);
      out.push({
        text: (el.textContent || '').slice(0, 14),
        top: +r.top.toFixed(3), h: +r.height.toFixed(3),
        lineTop: lineTop === null ? null : +lineTop.toFixed(3),
        lineH: lineH === null ? null : +lineH.toFixed(3),
        lh: cs.lineHeight, fs: cs.fontSize, fw: cs.fontWeight, ff: cs.fontFamily.split(',')[0],
      });
    }
    return JSON.stringify({ dpr: devicePixelRatio, scale: ${scale}, items: out });
  })()`;
  const r = await c.send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }, 30000);
  const val = r.result && r.result.result ? r.result.result.value : JSON.stringify(r.error);
  const j = JSON.parse(val);
  const S = j.scale;
  console.log("dpr=" + j.dpr + "  scale=" + S);
  console.log("text".padEnd(16) + "top(css)".padStart(10) + "top(dev)".padStart(11) +
              "lineTop(css)".padStart(14) + "lineTop(dev)".padStart(14) + "   lh/fs");
  for (const it of j.items) {
    if (it.lineTop === null) continue;
    console.log(String(it.text).padEnd(16) +
      String(it.top).padStart(10) + (it.top * S).toFixed(3).padStart(11) +
      String(it.lineTop).padStart(14) + (it.lineTop * S).toFixed(3).padStart(14) +
      "   " + it.lh + "/" + it.fs);
  }
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
