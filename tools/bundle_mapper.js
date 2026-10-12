/* 打包產物的素材映射器 —— 把站點裡寫的 `assets/fig/xxx.png` 換成內聯的 data: URI。
 *
 * 這是**建置輸入**（不是站點運行時檔），由 tools/build_bundle.py 填入下面三張表
 * （data URI 池 + 完整路徑→下標 + 去副檔名→下標），再內聯進產物 HTML 的 <head>。
 *
 * ⚠ 三張表刻意分成「池 + 兩張下標表」：一開始寫成兩張**各存一份 data URI** 的表，
 *   同一張圖的 base64 就存了兩份，19.4 MB 的表直接變 38.8 MB（正式檔會到 220 MB）。
 *   下標表只有幾 KB，池裡每張圖只出現一次。
 * ⚠ 本檔裡「要被替換的占位符」只允許各出現**一次**（就在下面那三行 var 上）。
 *   註解裡若也寫出占位符字面量，替換會連註解一起灌滿 base64（實測 4 份、77 MB）。
 *   build_bundle.py 有斷言兜底。
 *
 * 邏輯與 site/assets/js/img-map.js 同源（同一套 lookup / swap / MutationObserver），
 * 差別只有三點：
 *   1) 映射目標是 data: URI；本地就是唯一來源，所以不需要「遠端失敗回退」那一態
 *      （也就沒有 img-map 裡 data-miaoda-swap="failed" 的防死循環狀態機）。
 *   2) 不做 file:// / localhost 早退 —— 打包產物本來就只在本地打開。
 *   3) 對外暴露 window.CNEO_ASSET()，讓 app.js 裡「同步就要拿到地址」的路徑
 *      （目前只有 banner 的 <video src>：設完 src 立刻 play()，等不到觀察者）
 *      能在賦值當下就拿到 data: URI。
 */
(function () {
  "use strict";

  var A = __URIS__;          // 去重後的 data: URI 池
  var EXACT = __EXACT__;     // 'assets/fig/x.png' → A 的下標
  var STEM = __STEM__;       // 'assets/fig/x'     → A 的下標

  /* 站內相對路徑 → data: URI。認這幾種寫法：
       'assets/fig/x.png' / './assets/…' / 'http://host/assets/…' / 'file:///C:/…/assets/…' */
  function lookup(v) {
    if (!v) return null;
    v = String(v);
    if (v.indexOf("data:") === 0) return null;      // 已內聯，別重複處理
    var i = v.indexOf("assets/");
    if (i > 0) { v = v.slice(i); } else { v = v.replace(/^\.\//, ""); }
    var k = EXACT[v];
    if (k !== undefined) return A[k];
    var p = v.lastIndexOf("/");
    var dir = p > -1 ? v.slice(0, p) : "";
    var base = (p > -1 ? v.slice(p + 1) : v).replace(/\.[^.]+$/, "");
    k = STEM[dir + "/" + base];
    return k === undefined ? null : A[k];
  }

  window.CNEO_ASSET = lookup;                        // 給同步路徑用（見上方第 3 點）

  function swap(el, attr) {
    var cur = el.getAttribute(attr);
    if (!cur) return;
    var url = lookup(cur);
    if (!url) return;
    el.setAttribute(attr, url);                      // 已是 data: → lookup 回 null，天然防重入
  }

  /* 行內 style 的 url(...)：稿裡有背景圖走 style="background-image:url('assets/fig/…')"，
     不出現在 <img src> 上，必須單獨處理。 */
  var URL_RE = /url\(\s*(['"]?)([^)'"]+)\1\s*\)/g;
  function swapInline(el) {
    if (!el.hasAttribute || !el.hasAttribute("style")) return;
    var raw = el.getAttribute("style");
    if (!raw || raw.indexOf("url(") < 0) return;
    var changed = false;
    var out = raw.replace(URL_RE, function (whole, q, target) {
      var u = lookup(target);
      if (!u) return whole;
      changed = true;
      return 'url("' + u + '")';
    });
    if (changed) el.setAttribute("style", out);
  }

  function sweep(list) {
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      var t = el.tagName;
      if (t === "IMG" || t === "VIDEO" || t === "SOURCE") {
        swap(el, "src");
        if (el.hasAttribute("poster")) swap(el, "poster");
      }
      swapInline(el);
    }
  }

  /* 觀察者立刻註冊（本檔在 head 內聯）：頁面內容是 JS 模板 innerHTML 塞進來的，
     新版面插入時以微任務被這裡撈到，通常早於瀏覽器去請求那個不存在的相對路徑。 */
  new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      var m = muts[i];
      if (m.type === "attributes") {
        if (m.attributeName === "style") swapInline(m.target);
        else swap(m.target, m.attributeName);
        continue;
      }
      for (var j = 0; j < m.addedNodes.length; j++) {
        var n = m.addedNodes[j];
        if (n.nodeType !== 1) continue;
        if (/^(IMG|VIDEO|SOURCE)$/.test(n.tagName)) sweep([n]);
        if (n.querySelectorAll) sweep(n.querySelectorAll("img, video, source, [style]"));
      }
    }
  }).observe(document.documentElement, {
    childList: true, subtree: true,
    attributes: true, attributeFilter: ["src", "poster", "style"]
  });

  function boot() {
    /* 兜底補一遍：head 那份靜態標記（banner 底圖/圖標）已經在 HTML 裡換過了，
       但若解析階段漏了什麼，這裡撈回來。 */
    sweep(document.querySelectorAll("img, video, source, [style]"));
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else { boot(); }
})();
