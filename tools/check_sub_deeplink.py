# -*- coding: utf-8 -*-
"""跨頁子項深連結探針：側欄子項 →（換頁）→ 滾到對應小節 + 側欄選中它。

為什麼單獨驗：這條鏈路和「當前頁點擊」不是同一段代碼 ——
它要先把目標子項渲染出來（分組默認是折疊的，只有當前頁那組是展開的），
所以得先用搜索框把目標分組展開，再點；點完走 `goToSub`（記 pendingSub + 改 hash），
由 `renderCompiled` 的異步回調補滾。任何一環斷了，表現都是「hash 變了但沒滾」。

用法: python tools/check_sub_deeplink.py [--routes a,b] [--deep]
      默認每頁抽 1 條（最後一個子項，順便驗深處的小節）；--deep 每頁抽首尾兩條。
"""
import html
import io
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PROBE = os.path.join(ROOT, "_qa", "probe_sub_deeplink_run.html")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
START = "2597-9011"          # 一個沒有子項的頁面，保證起點是「非目標頁」

TMPL = r"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>sub deeplink</title>
<style>html,body{margin:0}iframe{width:1940px;height:1000px;border:0}
pre{font:12px/1.6 Consolas,monospace;white-space:pre-wrap}</style></head>
<body>
<iframe id="f" src="../site/index.html"></iframe>
<pre id="out">running</pre>
<script>
var CASES = /*CASES*/;
var START = "/*START*/";
var out = [];
function log(s) { out.push(s); document.getElementById('out').textContent = out.join('\n'); }
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
var f = document.getElementById('f');
var W = f.contentWindow;
function doc() { return f.contentDocument; }

function itemOf(route) {
  var r = null;
  (W.CNEO_NAV || {tabs: []}).tabs.forEach(function (t) {
    t.items.forEach(function (i) { if (i.page === route) r = i; });
  });
  return r;
}
/* 和運行時同一份錨點表：標籤 → 小節節點 */
function anchorOf(item, label) {
  var a = ((item && item.anchors) || {})[label] || null;
  if (a && a.sel) return doc().querySelector(a.sel);
  var want = ((a && a.t) || label).replace(/\s+/g, '');
  var hits = [];
  Array.prototype.forEach.call(doc().querySelectorAll('#content .t'), function (n) {
    if ((n.textContent || '').replace(/\s+/g, '') === want) hits.push(n);
  });
  return hits.length ? hits[Math.min((a && a.n) || 0, hits.length - 1)] : null;
}
function currentLabel(page) {
  var g = null;
  Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-group'), function (x) {
    if (x.dataset.page === page) g = x;
  });
  if (!g) return '(無分組)';
  var hit = g.querySelector('.nav-sub__item.is-current');
  return hit ? hit.dataset.sub : '(無)';
}

(async function () {
  for (var t = 0; t < 120; t++) {
    if (W.CNEO_NAV && doc().querySelector('#navScroll .nav-item')) break;
    await sleep(100);
  }
  if (!doc().querySelector('#navScroll .nav-item')) { log('!! 站點沒起來'); document.title = 'done'; return; }
  var ng = 0, total = 0;
  for (var i = 0; i < CASES.length; i++) {
    var c = CASES[i];
    total++;
    W.location.hash = '#/' + (c.from || START);
    await sleep(650);
    var box = doc().querySelector('#navSearch');
    box.value = c.sub;
    box.dispatchEvent(new W.Event('input', { bubbles: true }));
    await sleep(400);
    var hit = null;
    Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-sub__item'), function (a) {
      if (!hit && a.dataset.sub === c.sub && a.dataset.page === c.page) hit = a;
    });
    if (!hit) { log('NG  ' + c.page.padEnd(11) + ' 搜索沒展開目標分組，找不到子項「' + c.sub + '」'); ng++; continue; }
    hit.click();
    await sleep(1300);
    var item = itemOf(c.page);
    var hash = W.location.hash;
    var want = anchorOf(item, c.sub);                 /* 被點子項該去的小節節點 */
    /* 分界線上的小節：取「top ≤ 144 且最靠下」的那個 .t */
    var line = 144, onEl = null, best = -1e9;
    Array.prototype.forEach.call(doc().querySelectorAll('#content .t'), function (n) {
      var tp = n.getBoundingClientRect().top;
      if (tp <= line && tp > best) { best = tp; onEl = n; }
    });
    var cur = currentLabel(c.page);
    var curEl = anchorOf(item, cur);
    var okHash = hash === '#/' + c.page;
    var okScrolled = W.pageYOffset > 0 || !want || want.getBoundingClientRect().top < 400;
    /* 選中項必須指向同一個小節（稿裡兩條菜單項共用一個標題時互相接受） */
    var okSel = !!want && curEl === want;
    var ok = okHash && okSel && okScrolled;
    if (!ok) ng++;
    log((ok ? 'OK  ' : 'NG  ') + c.page.padEnd(11) + '→ #/' + c.page.padEnd(11)
        + ' 點「' + c.sub + '」  落地選中=' + cur
        + '  線上文本=' + (onEl ? (onEl.textContent || '').slice(0, 14) : '(無)')
        + '  y=' + Math.round(W.pageYOffset)
        + (ok ? '' : '   [' + (okHash ? '' : 'hash 不對 ')
               + (okSel ? '' : '選中項指向別的小節 ') + (okScrolled ? '' : '完全沒滾動') + ']'));
  }
  log('');
  log('=== ' + total + ' 條跨頁子項深連結：' + (ng ? ng + ' 條不符' : '全部符合'));
  document.title = 'done';
})();
</script></body></html>
"""


def nav():
    raw = open(os.path.join(ROOT, "site", "assets", "pages", "_nav.js"), encoding="utf-8").read()
    return json.loads(raw[raw.index("{"):raw.rindex("}") + 1])


def cases(deep=False):
    """每頁抽一條（最後一個子項）。`from` 是「同一個頁籤裡沒有子項的那一頁」——
    側欄一次只畫當前頁籤的項目，從別的頁籤出發搜索根本搜不到目標分組，
    所以起點必須和目標同頁籤（這也是真人的操作路徑：先切頁籤再點）。"""
    out = []
    for tab in nav()["tabs"]:
        homes = [x["page"] for x in tab["items"] if not (x.get("children") or [])]
        home = homes[0] if homes else None
        for it in tab["items"]:
            kids = it.get("children") or []
            if not kids or it["page"] == home:
                continue
            out.append({"page": it["page"], "sub": kids[-1], "from": home})
            if deep:
                out.append({"page": it["page"], "sub": kids[0], "from": home})
    return out


def main():
    a = sys.argv[1:]
    cs = cases("--deep" in a)
    for i, x in enumerate(a):
        if x == "--routes":
            want = set(a[i + 1].split(","))
            cs = [c for c in cs if c["page"] in want]
    open(PROBE, "w", encoding="utf-8").write(
        TMPL.replace("/*CASES*/", json.dumps(cs, ensure_ascii=False)).replace("/*START*/", START))
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    args = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--force-prefers-reduced-motion", "--disk-cache-size=1", "--media-cache-size=1",
            "--disable-application-cache", "--disable-gpu-shader-disk-cache",
            "--disable-component-update", "--user-data-dir=%s" % persist,
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--virtual-time-budget=900000", "--window-size=2000,1100",
            "--dump-dom", "file:///" + PROBE.replace("\\", "/")]
    p = subprocess.run(args, capture_output=True, timeout=900)
    txt = p.stdout.decode("utf-8", "replace")
    k = txt.find('<pre id="out">')
    seg = html.unescape(txt[k + 14: txt.find("</pre>", k)]) if k >= 0 else "(沒有讀到探針輸出)"
    print(seg)
    json.dump({"out": seg, "cases": cs},
              open(os.path.join(ROOT, "_qa", "sub_deeplink_report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 1 if ("NG" in seg or "!!" in seg) else 0


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.exit(main())
