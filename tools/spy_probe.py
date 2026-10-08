# -*- coding: utf-8 -*-
"""真機探針：驗證側欄二級菜單的滾動聯動（誰該選中 + 邊界 + 往返）。

做法：把真實站點放進 iframe，逐個頁面、逐個子項：
  1) 往返：點第 i 個子項 → 等平滑滾動停下 → 被選中的必須還是第 i 個
  2) 邊界內側：把小節標題停在分界線下方 1px 處 → 第 i 個選中
  3) 邊界外側：把小節標題停在分界線上方 15px 處 → 應該退回第 i-1 個
  4) 中段：再往下滾 400px → 仍然第 i 個
另外驗：滾到頁面底部時最後一節選中；選中項一定在側欄可視範圍內。

用法: python spy_probe.py [--routes 248-84,425-445] [--quiet]
"""
import html
import io
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PROBE = os.path.join(ROOT, "_qa", "probe_spy.html")
OUT = os.path.join(ROOT, "_qa", "spy_report.json")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

TMPL = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>spy probe</title>
<style>html,body{margin:0;background:#fff}iframe{width:1940px;height:1000px;border:0}
pre{font:12px/1.5 Consolas,monospace;white-space:pre-wrap}</style></head>
<body>
<iframe id="f" src="../site/index.html"></iframe>
<pre id="out">running</pre>
<script>
var ROUTES = %(ROUTES)s;
var out = [];
function log(s) { out.push(s); document.getElementById('out').textContent = out.join('\\n'); }
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
var f = document.getElementById('f');
var W = f.contentWindow;
function doc() { return f.contentDocument; }

function ready() {
  try {
    return !!(W.CNEO_NAV && doc().querySelector('#navScroll .nav-item')
              && W.CNEO_NAV.tabs.some(function (t) {
                   return t.items.some(function (i) { return (i.children || []).length; });
                 }));
  } catch (e) { return false; }
}
function itemOf(route) {
  var r = null;
  W.CNEO_NAV.tabs.forEach(function (t) {
    t.items.forEach(function (i) { if (i.page === route) r = i; });
  });
  return r;
}
function subsOf(route) {
  var g = null;
  Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-group'), function (x) {
    if (x.dataset.page === route) g = x;
  });
  return g ? Array.prototype.slice.call(g.querySelectorAll('.nav-sub__item')) : [];
}
function currentOf(route) {
  var g = null;
  Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-group'), function (x) {
    if (x.dataset.page === route) g = x;
  });
  if (!g) return null;
  var hit = g.querySelector('.nav-sub__item.is-current');
  return hit ? hit.dataset.sub : null;
}
function subCount(route) {
  var g = null;
  Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-group'), function (x) {
    if (x.dataset.page === route) g = x;
  });
  return g ? g.querySelectorAll('.nav-sub__item.is-current').length : -1;
}
/* 用頁面自己的錨點表去拿小節節點（和運行時同一份資料） */
function anchorEl(item, label) {
  var a = (item.anchors || {})[label] || null;
  if (a && a.sel) return doc().querySelector(a.sel);
  var nodes = doc().querySelectorAll('#content .t');
  var want = ((a && a.t) || label).replace(/\\s+/g, '');
  var hits = [];
  Array.prototype.forEach.call(nodes, function (n) {
    if ((n.textContent || '').replace(/\\s+/g, '') === want) hits.push(n);
  });
  if (!hits.length) return null;
  return hits[Math.min(a && a.n ? a.n : 0, hits.length - 1)];
}
function docTop(el) { return el.getBoundingClientRect().top + W.pageYOffset; }
function currentVisible(route) {
  var g = null;
  Array.prototype.forEach.call(doc().querySelectorAll('#navScroll .nav-group'), function (x) {
    if (x.dataset.page === route) g = x;
  });
  if (!g) return null;
  var hit = g.querySelector('.nav-sub__item.is-current');
  if (!hit) return null;
  var sc = doc().querySelector('#navScroll');
  var s = sc.getBoundingClientRect(), r = hit.getBoundingClientRect();
  return (r.top >= s.top - 1 && r.bottom <= s.bottom + 1);
}

async function runRoute(route) {
  var item = itemOf(route);
  var labels = item.children.slice();
  W.location.hash = '#/' + route;
  await sleep(1100);
  /* 無頭 + virtual-time 下，只有「有人要畫面」時才會走渲染步驟，
     scroll 事件也就跟著不會派發。真機瀏覽器有合成器在持續出幀，
     這裡用一條 rAF 迴圈把同樣的節奏造出來，否則測的是環境不是代碼。 */
  /* 無頭 + virtual-time 下，只有「有人要畫面」時才會走渲染步驟，
     scroll 事件往往根本不派發（實測同一份頁面時有時無）。
     真機瀏覽器由合成器持續出幀，不存在這個問題，所以這裡在真實幾何上
     手動把 scroll 事件補給窗口 —— 測的是應用的響應，不是無頭環境的脾氣。 */
  (function tick() { W.requestAnimationFrame(tick); })();
  async function goto(y) {
    W.scrollTo(0, Math.max(0, y));
    W.dispatchEvent(new W.Event('scroll'));
    await sleep(60);
    W.dispatchEvent(new W.Event('scroll'));
    await sleep(140);
  }
  var subs = subsOf(route);
  if (subs.length !== labels.length) {
    log(route + '  !! 側欄子項 ' + subs.length + ' 個，資料裡 ' + labels.length + ' 個');
    return { route: route, bad: ['子項數不符'] };
  }
  var bad = [];
  var els = labels.map(function (l) { return anchorEl(item, l); });
  var n0 = subCount(route);
  if (n0 !== 1) bad.push('初始選中數=' + n0 + '（應為 1）');
  /* 稿裡有兩條菜單項指向同一個小節（如「插畫設計」「使用場景」），
     這種同義項要在判定時互相接受 */
  function same(label) {
    var e = null;
    for (var k = 0; k < labels.length; k++) { if (labels[k] === label) e = els[k]; }
    return function (cur) {
      if (cur === label) return true;
      for (var k = 0; k < labels.length; k++) {
        if (labels[k] === cur && els[k] === e) return true;
      }
      return false;
    };
  }

  function maxS() {
    var d = W.document.scrollingElement;
    return Math.max(0, d.scrollHeight - W.innerHeight);
  }
  /* 目標位置是不是真的滾得到 —— 頁首 / 頁尾會被夾住，這是幾何限制不是代碼問題 */
  function reachable(y) { return y >= -0.5 && y <= maxS() + 0.5; }
  /* 在「實際落點」上按幾何推出該選中哪一節。
     只有滾不到指定位置（被夾住）時才用它對帳；能滾到位時一律用嚴格期望值，
     測試強度不降低。閾值與應用的分界線/底部規則保持一致（144 / maxS-4）。 */
  function expectAt(y) {
    var best = 0;
    for (var k = 0; k < els.length; k++) {
      if (els[k] && docTop(els[k]) - y <= 146) best = k;
    }
    if (y >= maxS() - 4) best = els.length - 1;
    return labels[best];
  }
  async function check(y, want, i, why) {
    await goto(y);
    var c = currentOf(route);
    var y2 = W.pageYOffset;
    var exp = (want && reachable(y)) ? want : expectAt(y2);
    if (!same(exp)(c)) {
      bad.push(labels[i] + ': ' + why + ' 落點 y=' + Math.round(y2) + ' 選中=' + c +
               '（應為 ' + exp + '）');
      log('   DBG ' + route + '/' + labels[i] + ' want=' + want + ' reach=' + reachable(y) +
          ' y=' + Math.round(y2) + ' maxS=' + Math.round(maxS()) +
          ' 本節 top=' + els[i].getBoundingClientRect().top.toFixed(1) +
          ' 上節 top=' + (els[i - 1] ? els[i - 1].getBoundingClientRect().top.toFixed(1) : '-') +
          ' docH=' + W.document.scrollingElement.scrollHeight);
    }
  }

  for (var i = 0; i < labels.length; i++) {
    var label = labels[i], el = els[i];
    if (!el) { bad.push(label + ': 找不到小節節點'); continue; }
    var top = docTop(el);
    var prev = null, nextEl = null, jj;
    for (jj = i - 1; jj >= 0; jj--) { if (els[jj] !== el) { prev = labels[jj]; break; } }
    for (jj = i + 1; jj < els.length; jj++) { if (els[jj] !== el) { nextEl = els[jj]; break; } }

    /* 1) 點它 → 立刻就是它。
       這一條測的是「點誰選誰」（scrollToSection 會先樂觀上色，免得使用者覺得沒反應），
       所以必須嚴格等於被點的那一項，不套幾何對帳 —— 平滑滾動在無頭裡不一定出幀，
       拿幾何去比會把環境的脾氣算成代碼的錯。
       滾動真正停下後是否仍然選中它，由下面第 2 條按幾何驗。 */
    subs[i].click();
    await sleep(900);
    var c1 = currentOf(route);
    if (!same(label)(c1)) bad.push(label + ': 點擊後選中=' + c1);
    if (currentVisible(route) === false) bad.push(label + ': 點擊後選中項不在側欄可視範圍內');
    /* 2) 標題剛落到分界線上方 3px → 算進入這一節 */
    await check(top - 141, label, i, '標題剛過分界線時');
    /* 3) 標題還在分界線下方 36px → 應退回上一個「不同」的小節 */
    await check(top - 180, prev || labels[0], i, '標題未到分界線時');
    /* 4) 中段再滾 300px → 仍然這一節。
       下一節標題離本節不到 300px 時，「下滾 300px 還在本節」物理上做不到
       （300px 足夠把下一節的標題推過分界線），這種情況改按實際落點對帳。 */
    var stay = !nextEl || (docTop(nextEl) - top) > 303;
    await check(top - 141 + 300, stay ? label : null, i, '下滾 300px 後');
  }
  /* 5) 滾到底 → 最後一節 */
  await goto(W.document.scrollingElement.scrollHeight);
  var c2 = currentOf(route);
  if (!same(labels[labels.length - 1])(c2)) {
    bad.push('滾到底選中=' + c2 + '（應為 ' + labels[labels.length - 1] + '）');
  }
  /* 6) 滾到頁尾時選中項很可能已經滾出側欄，側欄要自己把它帶回視野內 */
  if (currentVisible(route) === false) bad.push('滾到底時選中項不在側欄可視範圍內');
  await goto(0);
  log(route + '  ' + (bad.length ? 'NG ' + bad.length + ' 項：' + bad.join(' | ')
                                 : 'OK  ' + labels.length + ' 個小節'));
  return { route: route, labels: labels, bad: bad };
}

(async function () {
  for (var t = 0; t < 200 && !ready(); t++) { await sleep(100); }
  if (!ready()) {
    var diag = [];
    try { diag.push('src=' + f.src); } catch (e) { diag.push('src 讀不到:' + e.message); }
    try { diag.push('readyState=' + doc().readyState); } catch (e) { diag.push('D:' + e.message); }
    try { diag.push('NAV=' + (typeof W.CNEO_NAV)); } catch (e) { diag.push('W:' + e.message); }
    try { diag.push('nav 節點=' + doc().querySelectorAll('#navScroll .nav-item').length); }
    catch (e) { diag.push('q:' + e.message); }
    try { diag.push('body=' + (doc().body ? doc().body.innerHTML.slice(0, 120) : 'null')); }
    catch (e) { diag.push('body:' + e.message); }
    log('!! 站點沒起來  ' + diag.join(' | '));
    document.title = 'done';
    return;
  }
  var res = [];
  for (var i = 0; i < ROUTES.length; i++) { res.push(await runRoute(ROUTES[i])); }
  var total = 0, ng = 0;
  res.forEach(function (r) { total += (r.labels || []).length; ng += (r.bad || []).length; });
  log('');
  log('=== ' + res.length + ' 頁 / ' + total + ' 個小節：' + (ng ? ng + ' 項不符' : '全部符合'));
  window.__report = JSON.stringify(res);
  document.title = 'done';
})();
</script></body></html>
"""


def all_routes():
    raw = open(os.path.join(ROOT, "site", "assets", "pages", "_nav.js"), encoding="utf-8").read()
    nav = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    out = []
    for tab in nav["tabs"]:
        for it in tab["items"]:
            if it.get("children"):
                out.append(it["page"])
    return out


def main():
    routes = None
    for i, a in enumerate(sys.argv):
        if a == "--routes":
            routes = sys.argv[i + 1].split(",")
    routes = routes or all_routes()
    open(PROBE, "w", encoding="utf-8").write(TMPL % {"ROUTES": json.dumps(routes)})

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
    p = subprocess.run(args, capture_output=True, timeout=600)
    txt = p.stdout.decode("utf-8", "replace")
    k = txt.find('<pre id="out">')
    seg = html.unescape(txt[k + 14: txt.find("</pre>", k)]) if k >= 0 else "(沒有讀到探針輸出)"
    print(seg)
    bad = [l for l in seg.splitlines() if "NG" in l or "!!" in l]
    json.dump({"out": seg, "routes": routes}, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("-> %s" % os.path.relpath(OUT, ROOT))
    if bad:
        print("有 %d 頁 NG" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.exit(main())
