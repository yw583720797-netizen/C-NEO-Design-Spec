# -*- coding: utf-8 -*-
"""卡片 hover / focus 態預覽（給人眼看效果，不改站點）。

做法：把 app.css 裡「總覽頁卡片鏈接」那一節抽出來，機器具換
    :hover         -> .is-hover
    :focus-visible -> .is-focus
注入到真實站點的 iframe 裡，再給第一排三張卡分別打上狀態類。
這樣預覽用的樣式永遠是從 app.css 派生的，不會和正式樣式跑偏。

用法: python tools/hover_preview.py <out.png> [tag] [W] [H]
"""
import json
import os
import subprocess
import sys
import time

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
APP_CSS = os.path.join(ROOT, "site", "assets", "css", "app.css")
PROBE = os.path.join(ROOT, "_qa", "probe_hover.html")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# 預設預覽「總覽頁卡片鏈接」那一節。要預覽別的區塊（例如頁腳翻頁條）
# 就用環境變數覆寫，不必複製一份腳本：
#   CNEO_SECTION_START=九、頁腳翻頁條鏈接  CNEO_SECTION_END=十、未還原章節佔位
#   CNEO_LINK_SEL='a.pager-link'
START_MARK = os.environ.get("CNEO_SECTION_START") or "八、總覽頁卡片鏈接"
END_MARK = os.environ.get("CNEO_SECTION_END") or "九、頁腳翻頁條鏈接"
LINK_SEL = os.environ.get("CNEO_LINK_SEL") or "a.card-link"


def card_section_css(cssfile=None):
    """抽出「卡片鏈接」那一節，並把偽類換成可外部控制的狀態類。

    cssfile 給了就直接用該文件的內容（用來載入舊版樣式做對照圖），
    否則從當前的 app.css 抽。
    """
    if cssfile:
        sec = open(cssfile, encoding="utf-8").read()
    else:
        s = open(APP_CSS, encoding="utf-8").read()
        i = s.index(START_MARK)
        i = s.rindex("/*", 0, i)                 # 退回到該節的註釋開頭
        j = s.index(END_MARK)
        j = s.rindex("/*", 0, j)                 # 停在下一節的註釋開頭
        sec = s[i:j]
    sec = sec.replace(":hover", ".is-hover").replace(":focus-visible", ".is-focus")
    return sec


PROBE_TMPL = """<!DOCTYPE html><html><head><meta charset="UTF-8"><title>hover preview</title>
<style>
  html, body { margin: 0; padding: 0; background: #F9F9FB; overflow: hidden; }
  iframe { display: block; border: 0; width: %(W)dpx; height: %(H)dpx; }
  #out { position: fixed; left: 0; bottom: 0; margin: 0; padding: 4px 8px;
         font: 12px/18px Consolas, monospace; background: rgba(255,255,255,.9);
         color: #202020; white-space: pre; }
</style></head>
<body>
<iframe id="f" src="../site/index.html?t=1#/%(TAG)s"></iframe>
<pre id="out">PENDING</pre>
<script>
var DERIVED = %(CSS)s;
var f = document.getElementById('f');
f.addEventListener('load', function () {
  var w = f.contentWindow, d = f.contentDocument;
  var st = d.createElement('style');
  st.textContent = DERIVED;
  d.head.appendChild(st);

  setTimeout(function () {
    var cards = d.querySelectorAll('#content %(SEL)s');
    var msg = ['元素數=' + cards.length];
    if (!cards.length) { document.getElementById('out').textContent = msg.join('\\n'); return; }

    // 把第一排卡片捲到畫面中上部。
    // 刻意留出 250px 上邊距：頂部那層漸進模糊遮罩（.veil）會把貼近視窗頂端的
    // 內容洗白，焦點環的頂邊被洗掉就量不準了。
    // 注意：<a class="card-link"> 是 display:contents，自身盒子恆為 0，
    //       量位置必須量它的內層 .g（真正的 384×510 卡片盒）。
    var r0 = cards[0].querySelector('.g').getBoundingClientRect();
    w.scrollTo(0, w.scrollY + r0.top - %(TOP)d);
    setTimeout(function () {
      var r = cards[0].querySelector('.g').getBoundingClientRect();
      msg.push('首卡 viewport rect: x=' + r.x.toFixed(1) + ' y=' + r.y.toFixed(1)
               + ' w=' + r.width.toFixed(1) + ' h=' + r.height.toFixed(1));
      // 第一排：0=hover 1=focus 2=原樣（頁腳翻頁條一頁只有 1~2 個，要判空）
      if (cards[0]) { cards[0].classList.add('is-hover'); }
      if (cards[1]) { cards[1].classList.add('is-focus'); }
      setTimeout(function () {
        var cs = function (n) { return w.getComputedStyle(n); };
        var txt = function (n) {
          var t = n.querySelector('.t');
          return t ? cs(t).textDecorationLine + ' / ' + cs(t).color : '(無 .t)';
        };
        var g0 = cards[0].querySelector('.g');
        msg.push('hover .g transform = ' + cs(g0).transform);
        msg.push('hover .t 下劃線 = ' + txt(cards[0]));
        var sg = cards[0].querySelector('svg.v');
        if (sg) { msg.push('hover svg transform = ' + cs(sg).transform); }
        if (cards[1]) {
          var g1 = cards[1].querySelector('.g');
          msg.push('focus .g transform = ' + cs(g1).transform);
          var f0 = cards[0].querySelector('.g > .s'),
              f1 = cards[1].querySelector('.g > .s');
          if (f0) { msg.push('hover 卡面 box-shadow = ' + cs(f0).boxShadow); }
          if (f1) { msg.push('focus 卡面 box-shadow = ' + cs(f1).boxShadow); }
          // 機器可讀：焦點項打完狀態類之後的真實盒模型。
          // 註：<a> 是 display:contents 沒有盒子，必須報內層 .g。
          var r1 = g1.getBoundingClientRect();
          msg.push('RECT=' + [r1.x, r1.y, r1.width, r1.height].map(function (v) {
            return v.toFixed(2);
          }).join(','));
        }
        document.getElementById('out').textContent = msg.join('\\n');
      }, 900);
    }, 900);
  }, 1500);
});
</script></body></html>
"""


def build_probe(tag, w, h, top=250, cssfile=None):
    tpl = PROBE_TMPL % {"W": w, "H": h, "TAG": tag, "TOP": top, "SEL": LINK_SEL,
                        "CSS": json.dumps(card_section_css(cssfile), ensure_ascii=False)}
    os.makedirs(os.path.dirname(PROBE), exist_ok=True)
    open(PROBE, "w", encoding="utf-8").write(tpl)


def shoot(out, tag="2597-9011", w=1920, h=780, top=250, cssfile=None):
    build_probe(tag, w, h, top, cssfile)
    o = out if os.path.isabs(out) else os.path.join(ROOT, out)
    os.makedirs(os.path.dirname(o), exist_ok=True)
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    args = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--force-prefers-reduced-motion", "--disk-cache-size=1", "--media-cache-size=1",
            "--disable-application-cache", "--disable-gpu-shader-disk-cache",
            "--disable-component-update", "--user-data-dir=%s" % persist,
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--virtual-time-budget=20000", "--window-size=%d,%d" % (w, h),
            "--screenshot=%s" % o, "file:///" + PROBE.replace("\\", "/")]
    p = subprocess.run(args, capture_output=True, timeout=180)
    ok = os.path.exists(o) and os.path.getsize(o) > 0
    print("%-28s ok=%s size=%s" % (os.path.relpath(o, ROOT), ok,
                                   ("%d KB" % (os.path.getsize(o) // 1024)) if ok else "-"))
    # 順便把探針自報的狀態打出來。
    # 這一步必須和截圖那一步帶同一組視窗參數：有沒有 --hide-scrollbars 會決定
    # iframe 的 innerWidth（1940 vs 1925），而 .stage 是 margin:auto 居中，
    # 版面會整體平移 7.5px —— 兩次不一致的話，用瀏覽器座標去比對截圖像素就會對不上。
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                          "--hide-scrollbars", "--force-device-scale-factor=1",
                          "--allow-file-access-from-files", "--disable-extensions",
                          "--force-prefers-reduced-motion",
                          "--user-data-dir=%s" % persist, "--virtual-time-budget=20000",
                          "--window-size=%d,%d" % (w, h),
                          "--dump-dom", "file:///" + PROBE.replace("\\", "/")],
                         capture_output=True, timeout=180)
    txt = dom.stdout.decode("utf-8", "replace")
    k = txt.find('<pre id="out">')
    if k >= 0:
        import html as _h
        seg = _h.unescape(txt[k + 14: txt.find("</pre>", k)])
        print("---- 探針自報 ----")
        print(seg)
        # 把焦點卡的真實盒模型另存成 json，給 ring_metric.py 做像素比對的基準
        for line in seg.splitlines():
            if line.startswith("RECT="):
                x, y, cw, ch = (float(v) for v in line[5:].split(","))
                json.dump({"x": x, "y": y, "w": cw, "h": ch},
                          open(o + ".rect.json", "w", encoding="utf-8"))
                print("---- 焦點卡 .g 盒模型 -> %s ----"
                      % os.path.relpath(o + ".rect.json", ROOT))
    return o if ok else None


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[0] if a else "_qa/hover_state.png"
    tag = a[1] if len(a) > 1 else "2597-9011"
    w = int(a[2]) if len(a) > 2 else 1940
    h = int(a[3]) if len(a) > 3 else 800
    top = int(a[4]) if len(a) > 4 else 250
    css = a[5] if len(a) > 5 else None
    shoot(out, tag, w, h, top, css)
