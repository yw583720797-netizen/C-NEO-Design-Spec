# -*- coding: utf-8 -*-
"""滾動聯動證據圖：把「小節標題壓在分界線上」與「側欄選中項」放進同一張圖。

為什麼要這張圖：滾動聯動這種交互，光看代碼或看一句「全部符合」說服力不夠。
這裡用同一頁的三個不同滾動位置各截一條，每條都同時包含
  - 頁面內容區（能看到那條紅虛線，也就是判定用的分界線 y=140）
  - 左側二級菜單（膠囊落在哪一項）
  - 右側自動填寫的「線上標題 / 選中項」文字
三者必須互相對上；再配一條設計稿側欄 1:1 裁切做視覺基準。

所有位置都從真實 DOM 現算（走 _nav.js 的 anchors 表），不寫死座標。

用法: python tools/spy_evidence.py [tag]
輸出: _qa/spy_evidence.png + _qa/spy_evidence.json
"""
import html as _html
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PROBE = os.path.join(ROOT, "_qa", "probe_spy_ev.html")
OUT = os.path.join(ROOT, "_qa", "spy_evidence.png")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

TAG = "1162-749"
# 三個滾動位置：挑間距拉得開的三節，好看出側欄在高亮不同項。
# 這一頁是「模式」頁籤的第 2 個一級項、12 個子項 —— 它的子項排在側欄靠上的位置，
# 三個選中項（側欄 viewport y ≈ 272 / 360 / 492）都能落進同一張裁切裡，
# 不必為了同框去壓縮側欄高度。
PICK = ["通用原則", "Message", "上傳進度"]
ANCHOR_GAP = 140          # 與 app.js 的 ANCHOR_GAP 一致
SHOT_W, SHOT_H = 1010, 560

TMPL = r"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>spy evidence</title>
<style>
  html, body { margin: 0; background: #F9F9FB; }
  body { padding: 18px 22px 26px; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; }
  h1 { margin: 0 0 4px; font-size: 17px; color: #16211F; }
  .sub { margin: 0 0 16px; font-size: 12.5px; color: #6B7773; }
  .row { display: flex; align-items: flex-start; gap: 14px; margin-bottom: 14px; }
  .cap { flex: 0 0 116px; padding-top: 6px; font-size: 12.5px; line-height: 1.5; color: #1B8C8B; }
  .cap b { display: block; font-size: 13px; color: #16211F; }
  .shot { position: relative; width: /*W*/px; height: /*H*/px; overflow: hidden;
          border: 1px solid #DDE3E1; border-radius: 10px; background: #fff; flex: 0 0 auto; }
  .shot iframe { position: absolute; left: 0; top: 0; width: 1940px; height: 1000px; border: 0; }
  .shot img { position: absolute; left: 0; display: block; }
  .line { position: absolute; left: 0; right: 0; top: /*G*/px; border-top: 2px dashed #E5484D; }
  .line span { position: absolute; right: 6px; top: -15px; font: 11px/1 Consolas, monospace;
               color: #E5484D; background: rgba(255,255,255,.92); padding: 2px 5px; border-radius: 4px; }
  .note { flex: 1 1 auto; padding-top: 6px; font: 12px/1.7 Consolas, monospace; color: #2A3330; }
  .note em { font-style: normal; color: #1B8C8B; font-weight: 700; }
  .note s { color: #B0413E; text-decoration: none; }
  /* 規格示意那一格：按 Figma 組件的實測幾何 1:1 重繪，不是設計稿截圖 */
  .spec { position: absolute; left: 20px; top: 26px; }
  .sp-row { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; }
  .sp-lb { flex: 0 0 52px; text-align: right; font: 12px/1 Consolas, monospace; color: #6B7773; }
  .m { position: relative; flex: 0 0 196px; width: 196px; height: 44px; }
  .m .tree { position: absolute; left: 26.9px; top: 0; width: 15.4px; height: 22px;
             border-left: 1px solid #E0E1E6; border-bottom: 1px solid #E0E1E6;
             border-bottom-left-radius: 6px; }
  .m .cap { position: absolute; left: 43px; top: 4px; width: 149px; height: 36px;
            border-radius: 11.4px; background: #D4F4F4; }
  .m .cap.glow { box-shadow: 0 0 4px rgba(139, 204, 193, .38),
                             0 0 16px rgba(139, 204, 193, .16); }
  .m .txt { position: absolute; left: 55px; top: 0; height: 44px; display: flex;
            align-items: center; font-size: 13px; font-weight: 500;
            font-family: "Segoe UI", "Microsoft YaHei", sans-serif; white-space: nowrap; }
  .sp-an { font: 11.5px/1.5 Consolas, monospace; color: #6B7773; }
  .sp-dim { margin: 6px 0 0 62px; font: 11.5px/1.6 Consolas, monospace; color: #B0413E; }
</style></head>
<body>
<h1>側欄二級菜單 · 滾動聯動證據</h1>
<p class="sub">同一頁三個滾動位置。紅色虛線就是判定用的分界線（小節標題落到線上即算進入該節）。
右側文字由頁面實測 DOM 現算：線上標題 與 側欄選中項 必須一致。</p>
/*ROWS*/
<script>
var TAG = "/*TAG*/";
var PICKS = /*PICKS*/;
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function itemOf(W, route) {
  var r = null;
  (W.CNEO_NAV || {tabs: []}).tabs.forEach(function (t) {
    t.items.forEach(function (i) { if (i.page === route) r = i; });
  });
  return r;
}
function anchorEl(D, item, label) {
  var a = ((item && item.anchors) || {})[label] || null;
  if (a && a.sel) return D.querySelector(a.sel);
  var nodes = D.querySelectorAll("#content .t");
  var want = ((a && a.t) || label).replace(/\s+/g, "");
  var hits = [];
  Array.prototype.forEach.call(nodes, function (n) {
    if ((n.textContent || "").replace(/\s+/g, "") === want) hits.push(n);
  });
  return hits.length ? hits[Math.min((a && a.n) || 0, hits.length - 1)] : null;
}
function note(i, txt) { document.getElementById("note" + i).innerHTML = txt; }

(async function () {
  var res = [];
  for (var i = 0; i < PICKS.length; i++) {
    var f = document.getElementById("f" + i);
    var W = f.contentWindow, D = function () { return f.contentDocument; };
    for (var t = 0; t < 120; t++) {
      if (W.CNEO_NAV && W.CNEO_NAV.tabs && D().querySelector("#navScroll .nav-item")) break;
      await sleep(100);
    }
    W.location.hash = "#/" + TAG;
    await sleep(900);
    var item = itemOf(W, TAG);
    var el = anchorEl(D(), item, PICKS[i]);
    if (!el) { note(i, "<s>找不到小節節點</s>"); res.push({pick: PICKS[i], err: "no anchor"}); continue; }
    var docTop = el.getBoundingClientRect().top + W.pageYOffset;
    var y = Math.max(0, docTop - /*G*/);
    W.scrollTo(0, y);
    /* 無頭環境不一定派發 scroll（見 tools/spy_probe.py 的說明），這裡手動補 */
    W.dispatchEvent(new W.Event("scroll"));
    await sleep(90); W.dispatchEvent(new W.Event("scroll"));
    await sleep(160);

    /* 實測：分界線上（含一點餘量）最高的那個 .t，就是「當前小節」 */
    var line = /*G*/ + 4, onTitle = null, best = -1e9;
    Array.prototype.forEach.call(D().querySelectorAll("#content .t"), function (n) {
      var tp = n.getBoundingClientRect().top;
      if (tp <= line && tp > best) { best = tp; onTitle = n; }
    });
    var grp = null;
    Array.prototype.forEach.call(D().querySelectorAll("#navScroll .nav-group"), function (g) {
      if (g.dataset.page === TAG) grp = g;
    });
    var on = [].filter.call(grp.querySelectorAll(".nav-sub__item"), function (a) {
      return a.classList.contains("is-current");
    }).map(function (a) { return a.dataset.sub; });
    var hit = grp.querySelector(".nav-sub__item.is-current");
    var sc = D().querySelector("#navScroll");
    var visible = false;
    if (hit) {
      var sr = sc.getBoundingClientRect(), hr = hit.getBoundingClientRect();
      visible = hr.top >= sr.top - 1 && hr.bottom <= sr.bottom + 1;
    }
    var okTitle = onTitle ? (onTitle.textContent || "").replace(/\s+/g, "") : "(無)";
    var capTxt = "";
    if (hit) {
      /* 偽元素也能讀計算樣式 —— 把膠囊的實測幾何報出來，和上面的組件規格對帳。
         （display:contents 的坑在這裡不適用：.nav-sub__item 是真盒子。） */
      var cp = W.getComputedStyle(hit, "::after");
      capTxt = "膠囊實測 ::after = " + cp.width + " × " + cp.height +
               " r" + cp.borderTopLeftRadius + " left " + cp.left + " top " + cp.top +
               " 底色 " + cp.backgroundColor + "<br>";
    }
    note(i,
      "滾動位置 y = " + Math.round(y) + "<br>" +
      "線上小節標題 = <em>" + okTitle + "</em><br>" +
      "側欄選中項 = <em>" + (on.join(" / ") || "(無)") + "</em>（共 " + on.length + " 項）<br>" +
      capTxt +
      "選中項在側欄可視區內 = " + (visible ? "是" : "<s>否</s>") + "<br>" +
      "側欄自身 scrollTop = " + Math.round(sc.scrollTop));
    res.push({pick: PICKS[i], y: Math.round(y), onTitle: okTitle, on: on, visible: visible});
  }
  window.__res = JSON.stringify(res);
  document.title = "done";
})();
</script></body></html>
"""


def nav_item(tag):
    raw = open(os.path.join(ROOT, "site", "assets", "pages", "_nav.js"), encoding="utf-8").read()
    nav = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    for tab in nav["tabs"]:
        for it in tab["items"]:
            if it["page"] == tag:
                return it
    return None


def spec_panel():
    """按 Figma「菜單」組件 級別=二级 的三個變體 1:1 重繪。
    幾何不是估的 —— .figma/dumps/_menu.log 裡該組件節點寫得很清楚：
      INSTANCE 菜单      196×44
        VECTOR Vector    15.4×20.8 @x+26.9  stroke #E0E1E6     ← 樹線
        FRAME  List      150×36    @(+43, +4)                  ← 膠囊所在
    站點 CSS 的 .nav-sub__item::before / ::after 就是這兩組數。"""
    def row(state, color, cap, note):
        return ('<div class="sp-row"><span class="sp-lb">%s</span>'
                '<div class="m"><i class="tree"></i>%s'
                '<span class="txt" style="color:%s">通用原則</span></div>'
                '<span class="sp-an">%s</span></div>'
                % (state, cap, color, note))
    return ('<div class="spec">'
            + row("Default", "#8D8D8D", "",
                  "無膠囊（稿中 03 的 fill visible=false）· 文字 #8D8D8D")
            + row("hover", "#646464", '<i class="cap"></i>',
                  "膠囊 #D4F4F4 · 文字 #646464")
            + row("Active", "#1B8C8B", '<i class="cap glow"></i>',
                  "膠囊 + 柔光（--nav-glow）· 文字 #1B8C8B")
            + '<div class="sp-dim">項 196 × 44 &nbsp;·&nbsp; 樹線 15.4 × 22 @x26.9 stroke #E0E1E6 '
              '&nbsp;·&nbsp; 膠囊 149 × 36 r11.4 @(left 43, top 4)</div>'
            '</div>')


def build():
    item = nav_item(TAG)
    kids = item["children"]
    picks = [k for k in PICK if k in kids]
    rows = []
    # 第一條：規格示意（組件變體幾何）+ 說明，做視覺基準
    rows.append(
        '<div class="row"><div class="cap"><b>組件規格</b>二級菜單<br>（1:1 重繪）</div>'
        '<div class="shot">' + spec_panel() + '</div>'
        '<div class="note">Figma「菜單」組件（組件集 1523:927）的 級別=二级 變體。<br>'
        '選中／懸停才出現那枚 149×36 的 #D4F4F4 膠囊，<br>'
        'Default 沒有 —— 所以本站不做整行鋪底。<br>'
        '右邊三條實拍的側欄就是按這個規格渲染的。</div></div>')
    for i, p in enumerate(picks):
        rows.append(
            '<div class="row"><div class="cap"><b>實拍 %d</b>@ %s</div>'
            '<div class="shot"><iframe id="f%d" src="../site/index.html"></iframe>'
            '<div class="line"><span>分界線 y=%d</span></div></div>'
            '<div class="note" id="note%d">…</div></div>'
            % (i + 1, p, i, ANCHOR_GAP, i))
    tpl = (TMPL.replace("/*ROWS*/", "\n".join(rows))
               .replace("/*TAG*/", TAG)
               .replace("/*PICKS*/", json.dumps(picks, ensure_ascii=False))
               .replace("/*W*/", str(SHOT_W))
               .replace("/*H*/", str(SHOT_H))
               .replace("/*G*/", str(ANCHOR_GAP)))
    open(PROBE, "w", encoding="utf-8").write(tpl)
    return picks


def main():
    picks = build()
    if not picks:
        print("!! 沒有可用的分節")
        return 1
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    args = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--force-prefers-reduced-motion", "--disk-cache-size=1", "--media-cache-size=1",
            "--disable-application-cache", "--disable-gpu-shader-disk-cache",
            "--disable-component-update", "--user-data-dir=%s" % persist,
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--virtual-time-budget=60000", "--window-size=2000,1400",
            "--screenshot=%s" % OUT, "file:///" + PROBE.replace("\\", "/")]
    subprocess.run(args, capture_output=True, timeout=300)
    # 同一組視窗參數再跑一次 dump-dom 取回實測數據
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                          "--hide-scrollbars", "--force-device-scale-factor=1",
                          "--allow-file-access-from-files", "--force-prefers-reduced-motion",
                          "--disable-extensions", "--user-data-dir=%s" % persist,
                          "--virtual-time-budget=60000", "--window-size=2000,1400",
                          "--dump-dom", "file:///" + PROBE.replace("\\", "/")],
                         capture_output=True, timeout=300)
    txt = dom.stdout.decode("utf-8", "replace")
    json.dump({"tag": TAG, "picks": picks, "dom": txt[:200]},
              open(os.path.join(ROOT, "_qa", "spy_evidence.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for i, p in enumerate(picks):
        k = txt.find('id="note%d"' % i)
        seg = _html.unescape(txt[k:txt.find("</div>", k)]) if k >= 0 else "(沒讀到)"
        print("--- %s ---" % p)
        print(seg.replace('<div class="note" id="note%d">' % i, "").replace("<br>", "\n"))
    ok = os.path.exists(OUT) and os.path.getsize(OUT) > 0
    print("%-28s ok=%s" % (os.path.relpath(OUT, ROOT),
                           ("%d KB" % (os.path.getsize(OUT) // 1024)) if ok else "-"))
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1:
        TAG = sys.argv[1]
    sys.exit(main())
