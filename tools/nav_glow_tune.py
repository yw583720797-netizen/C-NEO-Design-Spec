# -*- coding: utf-8 -*-
"""二級菜單選中態「柔光」調參圖：同一頁真實側欄，幾種投影強度並排 2× 放大比。

為什麼要這張圖：Figma 的 `Lights` 是一層 RADIAL 漸層 + LAYER_BLUR，
拿它直接翻成 CSS `box-shadow: 0 0 40px α.5` 會得到一圈**又大又實**的光暈
—— 膠囊邊緣就是 50% 不透明度，讀起來像「發光」而不是「柔光」。

這個工具做兩件事：
  1. 把候選值逐個注入真實站點（覆寫 `--nav-glow`），同截一份、2× 放大並排；
  2. 以「無投影」那格為基準做逐像素差，量出**光暈外擴多少 px**、
     平均亮度差多少 —— 「投影太大」就有了可比的數，不靠感覺。

用法: python tools/nav_glow_tune.py [tag]
輸出: _qa/nav_glow_compare.png + _qa/nav_glow_compare.json
"""
import html as _html
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PROBE = os.path.join(ROOT, "_qa", "probe_glow.html")
OUT = os.path.join(ROOT, "_qa", "nav_glow_compare.png")
JSON_OUT = os.path.join(ROOT, "_qa", "nav_glow_compare.json")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

TAG = "1162-749"          # 這一頁的第一個一級項，子項排在側欄靠上，裁得進來
SUB = "通用原則"          # 要打上選中態的子項

# 候選值：(標籤, --nav-glow 的值)
CANDS = [
    ("現狀 40px α.50", "0 0 40px rgba(139, 204, 193, 0.50)"),
    ("24px α.36", "0 0 24px rgba(139, 204, 193, 0.36)"),
    ("14px α.40", "0 0 14px rgba(139, 204, 193, 0.40)"),
    ("4+16px 雙層", "0 0 4px rgba(139, 204, 193, 0.38), 0 0 16px rgba(139, 204, 193, 0.16)"),
    ("無投影", "0 0 0 rgba(0, 0, 0, 0)"),
]

# 版面常數：像素分析要靠它把 DOM 座標換算成截圖座標，所以寫死並在 CSS 裡鏡像
PAD_X, PAD_Y = 22, 18
HEAD_H = 66               # 標題區高度
CAP_W, GAP = 150, 14
BOX_W, BOX_H = 500, 300   # 內容區裁切框（內容裁 250×150 再放大 2×）
ROW_GAP = 14
ROW_H = BOX_H
ZOOM = 2
CROP_W, CROP_H = BOX_W // ZOOM, BOX_H // ZOOM      # 250 × 150

TMPL = r"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>nav glow</title>
<style>
  * { box-sizing: border-box; }
  html, body { margin: 0; background: #F9F9FB; }
  body { padding: /*PADY*/px /*PADX*/px; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; }
  .head { height: /*HEADH*/px; }
  h1 { margin: 0 0 4px; font-size: 17px; color: #16211F; }
  .sub { margin: 0; font-size: 12.5px; line-height: 1.6; color: #6B7773; }
  .row { display: flex; align-items: flex-start; gap: /*GAP*/px;
         height: /*ROWH*/px; margin-bottom: /*ROWGAP*/px; }
  .cap { flex: 0 0 /*CAPW*/px; padding-top: 8px; font-size: 12.5px; line-height: 1.5; }
  .cap b { display: block; font-size: 13px; color: #16211F; }
  .cap code { display: block; margin-top: 4px; font: 11px/1.5 Consolas, monospace; color: #1B8C8B; }
  .box { position: relative; flex: 0 0 auto; width: /*BOXW*/px; height: /*BOXH*/px;
         overflow: hidden; border: 1px solid #DDE3E1; border-radius: 10px; background: #fff; }
  .box iframe { position: absolute; left: 0; width: 1940px; height: 1000px; border: 0;
                transform: scale(/*ZOOM*/); transform-origin: 0 0; }
  /* 膠囊邊界：按實測 DOM 座標畫，用來判「光暈往外跑了多少」。
     線是從同一組幾何現算的，所以圖能自證 —— 若紅框沒套住膠囊，就是這張圖錯了。 */
  .grid b { position: absolute; border: 1px solid rgba(229, 72, 77, .85);
            border-radius: 22.8px; pointer-events: none; }
  .grid s { position: absolute; left: 0; right: 0; border-top: 1px dashed rgba(229, 72, 77, .28); }
  .note { flex: 1 1 auto; padding-top: 8px; font: 11.5px/1.7 Consolas, monospace; color: #2A3330; }
  .note em { font-style: normal; color: #1B8C8B; font-weight: 700; }
</style></head>
<body>
<div class="head">
  <h1>側欄二級菜單 · 選中態柔光（投影）對照</h1>
  <p class="sub">同一頁同一項，只換 <code style="font:11px Consolas,monospace;color:#1B8C8B">--nav-glow</code>。
  2× 放大，裁切範圍固定（250×150 px 內容），所以幾格之間可以直接比外擴。
  紅色細線是膠囊（149×36）的邊界 —— 看光暈往外跑了多少格。</p>
</div>
/*ROWS*/
<pre id="out">run</pre>
<script>
var TAG = "/*TAG*/", SUB = "/*SUB*/", ZOOM = /*ZOOM*/, CROP_H = /*CROPH*/;
var CANDS = /*CANDS*/, STATS = /*STATS*/;
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
(async function () {
  var info = [];
  for (var i = 0; i < CANDS.length; i++) {
    var f = document.getElementById("f" + i);
    var W = f.contentWindow, D = function () { return f.contentDocument; };
    for (var t = 0; t < 120; t++) {
      if (W.CNEO_NAV && D().querySelector("#navScroll .nav-item")) break;
      await sleep(100);
    }
    W.location.hash = "#/" + TAG;
    await sleep(800);
    /* 覆寫柔光值（用同一個變數，才是真的在比「同一個東西的兩種取值」） */
    var st = D().createElement("style");
    st.textContent = ":root{--nav-glow:" + CANDS[i][1] + ";}";
    D().head.appendChild(st);
    /* 打開目標分組，把 SUB 打成選中態（等於滾動聯動判到它的樣子） */
    var grp = null;
    Array.prototype.forEach.call(D().querySelectorAll("#navScroll .nav-group"), function (g) {
      if (g.dataset.page === TAG) grp = g;
    });
    if (!grp) { info.push({ i: i, err: "no group" }); continue; }
    grp.classList.add("is-open");
    var hit = null;
    Array.prototype.forEach.call(grp.querySelectorAll(".nav-sub__item"), function (a) {
      var on = a.dataset.sub === SUB;
      a.classList.toggle("is-current", on);
      if (on) hit = a;
    });
    if (!hit) { info.push({ i: i, err: "no sub" }); continue; }
    await sleep(120);
    /* 裁切：讓膠囊豎直居中。iframe 內部座標 (x,y) → 盒子座標 (2x, 2y + top) */
    var r = hit.getBoundingClientRect();
    var top = -ZOOM * (r.top + r.height / 2 - CROP_H / 2);
    f.style.top = top + "px";
    /* 按同一組幾何把膠囊框畫出來 */
    var g = document.getElementById("g" + i);
    var bl = "" ;
    bl += '<b style="left:' + ZOOM * (r.left + 43) + 'px;top:' + (ZOOM * (r.top + 4) + top)
        + 'px;width:' + ZOOM * 149 + 'px;height:' + ZOOM * 36 + 'px"></b>';
    /* 再畫幾條等距參考線，方便讀「外擴幾個 px」 */
    for (var d = 20; d <= 60; d += 20) {
      bl += '<s style="top:' + (ZOOM * (r.top + 4) + top - ZOOM * d) + 'px"></s>';
      bl += '<s style="top:' + (ZOOM * (r.top + 4 + 36) + top + ZOOM * d) + 'px"></s>';
    }
    g.innerHTML = bl;
    var cap = W.getComputedStyle(hit, "::after");
    var cs = W.getComputedStyle(hit);
    info.push({ i: i, label: CANDS[i][0], css: CANDS[i][1],
                capTop: Math.round(r.top + 4), capLeft: Math.round(r.left + 43),
                after: { box: cap.boxShadow.slice(0, 90), op: cap.opacity } });
    document.getElementById("n" + i).innerHTML =
      "膠囊 " + cap.width + " × " + cap.height + " r" + cap.borderTopLeftRadius + "<br>" +
      "left " + cap.left + " / top " + cap.top + "<br>" +
      "box-shadow =<br>" + CANDS[i][1].replace(/,\s*/g, "<br>") + "<br>" +
      "文字色 " + cs.color + "<br>" + (STATS[i] || "");
  }
  document.getElementById("out").textContent = JSON.stringify(info);
  document.title = "done";
})();
</script></body></html>
"""


def build(cands, stats=None):
    rows = []
    for i, (label, css) in enumerate(cands):
        rows.append(
            '<div class="row"><div class="cap"><b>%s</b>'
            '<code>%s</code></div>'
            '<div class="box" id="b%d"><iframe id="f%d" src="../site/index.html"></iframe>'
            '<div class="grid" id="g%d"></div></div>'
            '<div class="note" id="n%d">…</div></div>'
            % (_html.escape(label), _html.escape(css), i, i, i, i))
    tpl = (TMPL.replace("/*ROWS*/", "\n".join(rows))
               .replace("/*TAG*/", TAG).replace("/*SUB*/", SUB)
               .replace("/*CANDS*/", json.dumps(cands, ensure_ascii=False))
               .replace("/*STATS*/", json.dumps(stats or [], ensure_ascii=False))
               .replace("/*ZOOM*/", str(ZOOM)).replace("/*CROPH*/", str(CROP_H))
               .replace("/*PADX*/", str(PAD_X)).replace("/*PADY*/", str(PAD_Y))
               .replace("/*HEADH*/", str(HEAD_H)).replace("/*CAPW*/", str(CAP_W))
               .replace("/*GAP*/", str(GAP)).replace("/*BOXW*/", str(BOX_W))
               .replace("/*BOXH*/", str(BOX_H)).replace("/*ROWH*/", str(ROW_H))
               .replace("/*ROWGAP*/", str(ROW_GAP)))
    open(PROBE, "w", encoding="utf-8").write(tpl)


def chrome(extra):
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    return [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--force-prefers-reduced-motion", "--disable-extensions",
            "--user-data-dir=%s" % persist, "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=60000", "--window-size=1100,1900"] + extra


def analyse(info):
    """拿「無投影」那格當基準，量每格的光暈外擴與平均亮度差。"""
    try:
        from PIL import Image
    except ImportError:
        print("!! 沒有 PIL，跳過量化（用裝了 PIL 的解釋器跑會有數）")
        return []
    im = Image.open(OUT).convert("RGB")
    idx = {c["i"]: c for c in info if "capTop" in c}
    base_i = len(CANDS) - 1                       # 「無投影」那格
    if base_i not in idx:
        return []

    def box_xy(i):
        return (PAD_X + CAP_W + GAP,                       # 盒子左邊界
                PAD_Y + HEAD_H + i * (ROW_H + ROW_GAP))    # 盒子頂邊界

    bx, by = box_xy(base_i)
    base = im.crop((bx, by, bx + BOX_W, by + BOX_H))
    out = []
    # 膠囊在裁切框裡的像素位置：裁切以膠囊豎直居中，故 top = (150-36)/2 = 57（內容 px）
    cap_y0 = ZOOM * ((CROP_H - 36) // 2)
    cap_y1 = cap_y0 + ZOOM * 36
    for c in sorted(info, key=lambda x: x["i"]):
        name = c.get("label") or ("#%d" % c["i"])
        if "capTop" not in c:
            out.append({"i": c["i"], "label": name, "err": c.get("err")})
            continue
        x, y = box_xy(c["i"])
        cur = im.crop((x, y, x + BOX_W, y + BOX_H))
        pb, pc = base.load(), cur.load()
        # 逐列、逐像素比；只算膠囊「外面」的行 —— 膠囊本身兩格都一樣
        rows_hit, tot, n = 0, 0, 0
        cap_y0, cap_y1 = 2 * 18, 2 * 18 + 2 * 36        # 膠囊在裁切框內的位置（top 4 + 高 36，2×）
        for yy in range(BOX_H):
            for xx in range(BOX_W):
                d = sum(abs(pb[xx, yy][k] - pc[xx, yy][k]) for k in range(3))
                if d > 6:
                    tot += d
                    n += 1
                    if yy < cap_y0 or yy > cap_y1:
                        rows_hit += 1
        out.append({"i": c["i"], "label": name, "css": c["css"],
                    "after": c.get("after", {}).get("box"),
                    "diff_px": n, "mean_delta": round(tot / n / 3, 2) if n else 0,
                    "outside_capsule_px": rows_hit})
    print("%-16s %-46s %8s %8s %8s" % ("候選", "box-shadow", "差異像素", "均差/通道", "膠囊外行数"))
    for r in out:
        if r.get("err"):
            print("%-16s %s" % (r["label"], r["err"])); continue
        print("%-16s %-46s %8d %8.2f %8d"
              % (r["label"], (r.get("after") or "")[:46], r["diff_px"],
                 r["mean_delta"], r["outside_capsule_px"]))
    return out


def run(extra):
    return subprocess.run(chrome(extra), capture_output=True, timeout=300)


def probe_info():
    dom = run(["--dump-dom", "file:///" + PROBE.replace("\\", "/")])
    txt = dom.stdout.decode("utf-8", "replace")
    k = txt.find('<pre id="out">')
    if k < 0:
        return []
    try:
        return json.loads(_html.unescape(txt[k + 14:txt.find("</pre>", k)]))
    except ValueError as e:
        print("!! 讀不回實測資料:", e)
        return []


def main():
    # 第一趟：先出圖、量出「光暈外擴 / 平均亮度差」
    build(CANDS)
    shot = os.path.join(ROOT, "_qa", "_glow_shot.png")
    run(["--screenshot=%s" % shot, "file:///" + PROBE.replace("\\", "/")])
    if os.path.exists(shot):
        os.replace(shot, OUT)
    info = probe_info()
    for c in info:
        if "err" not in c:
            print("  %-16s ::after %s" % (c["label"], c.get("after", {}).get("box", "")))
    stats = analyse(info) if info else []

    # 第二趟：把量到的數字回填進圖（版位是固定的，回填不會挪動盒子）
    by_i = {s["i"]: s for s in stats if "i" in s}
    note = []
    for i in range(len(CANDS)):
        s = by_i.get(i)
        note.append("" if not s else
                    "光暈像素 <em>%d</em>（膠囊外 <em>%d</em>）<br>平均亮度差 %.1f / 255"
                    % (s.get("diff_px", 0), s.get("outside_capsule_px", 0), s.get("mean_delta", 0)))
    build(CANDS, note)
    run(["--screenshot=%s" % shot, "file:///" + PROBE.replace("\\", "/")])
    if os.path.exists(shot):
        os.replace(shot, OUT)
    json.dump({"tag": TAG, "sub": SUB, "cands": CANDS, "info": info, "stats": stats},
              open(JSON_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = os.path.exists(OUT) and os.path.getsize(OUT) > 0
    print("%-30s %s" % (os.path.relpath(OUT, ROOT),
                        ("%d KB" % (os.path.getsize(OUT) // 1024)) if ok else "失敗"))
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1:
        TAG = sys.argv[1]
    sys.exit(main())
