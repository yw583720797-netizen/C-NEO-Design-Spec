// 截「視口頂部」用於像素回歸比對（默認態頂欄是否被改動）。
// 用法: node shot_top.mjs <siteFileUrl> <outPng> [w] [h] [port]
import { writeFileSync } from "node:fs";

const [, , siteUrl, out, wArg, hArg, portArg] = process.argv;
const W = Number(wArg || 1920), H = Number(hArg || 220), PORT = portArg || "9333";
const base = `http://127.0.0.1:${PORT}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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
  await c.send("Emulation.setDeviceMetricsOverride", {
    width: W, height: H, deviceScaleFactor: 1, mobile: false,
  });
  await c.send("Page.navigate", { url: siteUrl + "#/color" });
  await sleep(4500);
  const r = await c.send("Page.captureScreenshot", {
    format: "png", clip: { x: 0, y: 0, width: W, height: H, scale: 1 },
  }, 30000);
  if (!r.result || !r.result.data) throw new Error("shot 失敗 " + JSON.stringify(r.error));
  const buf = Buffer.from(r.result.data, "base64");
  writeFileSync(out, buf);
  process.stdout.write(`${out}  ${buf.readUInt32BE(16)}x${buf.readUInt32BE(20)}\n`);
  await c.send("Browser.close").catch(() => {});
  process.exit(0);
};
main().catch((e) => { console.error("ERR " + e.message); process.exit(1); });
