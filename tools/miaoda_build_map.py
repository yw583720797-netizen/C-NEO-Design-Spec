# -*- coding: utf-8 -*-
"""由 `_miaoda/upload/_urls.tsv`（key<TAB>download_url）生成
`site/assets/js/img-map.js` —— 站點側的運行時素材替換器。

  python tools/miaoda_build_map.py

為什麼要這層替換，而不是把遠端 URL 直接寫進頁面：
  站點有 500+ 張圖，全部硬編會讓本地開發版和線上版變成兩份代碼。
  這裡保持「頁面照舊寫 assets/fig/xxx.png」，由本檔案在**運行時**換成遠端地址；
  環境閘門（file:// / localhost / 127.0.0.1 / [::1] / 0.0.0.0）命中時**不換**，
  所以本地那套 1:1 像素校驗完全不受影響。

字體另外處理：tokens.css 裡所有 @font-face 指向的本地字型檔也在應用存儲上，
這裡**直接從 CSS 推導**出對應的一組 @font-face（不改字族／字重，只把 src 換成遠端），
在 <head> 裡同步注入 —— 比 tokens.css 裡那些指向本地字型檔的宣告更靠後，故生效。

（原本這張清單是**硬編碼**的，換字體時就會變成「CSS 改了、這裡沒改」，
線上悄悄回退系統字。改成從 CSS 推導後，加/換字體只要動 CSS。）
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSV = os.path.join(ROOT, "_miaoda", "upload", "_urls.tsv")
OUT_JS = os.path.join(ROOT, "site", "assets", "js", "img-map.js")
CSS = os.path.join(ROOT, "site", "assets", "css", "tokens.css")

FACE_RE = re.compile(r"@font-face\s*\{(.*?)\}", re.S)
FAM_RE = re.compile(r"font-family\s*:\s*[\"']([^\"']+)[\"']")
W_RE = re.compile(r"font-weight\s*:\s*(\d+)")
# url("../fonts/x.woff2") format("woff2")
SRC_RE = re.compile(r"url\(\s*[\"']([^\"']+)[\"']\s*\)\s*format\(\s*[\"']([^\"']+)[\"']\s*\)")
CMT_RE = re.compile(r"/\*.*?\*/", re.S)


def parse_font_faces(css_path):
    """回傳 [(family, weight, 站內相對路徑, format), ...]，順序同 CSS。

    路徑以 tokens.css 所在目錄（assets/css/）為基準解析：`../fonts/x` → `assets/fonts/x`。
    鍵與 _urls.tsv 的鍵同構（都是站內相對路徑），才查得到遠端地址。
    """
    if not os.path.exists(css_path):
        return []
    raw = CMT_RE.sub("", io.open(css_path, encoding="utf-8").read())
    faces = []
    seen = set()
    for body in FACE_RE.findall(raw):
        mf, mw, ms = FAM_RE.search(body), W_RE.search(body), SRC_RE.search(body)
        if not (mf and ms):
            continue
        rel = os.path.normpath(os.path.join("assets/css", ms.group(1))).replace("\\", "/")
        w = int(mw.group(1)) if mw else 400
        key = (mf.group(1), w, rel)
        if key in seen:
            continue
        seen.add(key)
        faces.append((mf.group(1), w, rel, ms.group(2)))
    return faces

TEMPLATE = r'''/* 自動生成，勿手改 —— 由 tools/miaoda_build_map.py 產出。
 *
 * 妙搭應用存儲的素材映射。站點裡照舊寫 assets/fig/xxx.png，
 * 由下面的替換器在**運行時**換成遠端地址；本地開發（file:// 與 localhost）
 * 不替換，繼續走本地 PNG，所以本地那套 1:1 像素校驗不受影響。
 *
 * 換素材後重跑：
 *   python tools/prep_miaoda_assets.py
 *   bash   tools/miaoda_upload.sh --app-id <app_id>
 *   python tools/miaoda_build_map.py
 */
(function () {
  "use strict";
  var EXACT = __EXACT__;
  var STEM = __STEM__;
  var FONT_CSS = __FONT_CSS__;

  // 本地開發不替換
  var h = location.hostname;
  if (location.protocol === "file:" || h === "localhost" || h === "127.0.0.1" ||
      h === "[::1]" || h === "0.0.0.0" || h === "") return;

  // 字體：在 head 裡同步注入，搶在任何文字渲染之前
  if (FONT_CSS) {
    var st = document.createElement("style");
    st.setAttribute("data-miaoda", "fonts");
    st.textContent = FONT_CSS;
    (document.head || document.documentElement).appendChild(st);
  }

  function lookup(v) {
    if (!v) return null;
    v = String(v);
    // 歸一化：'./assets/...'、'http://host/assets/...'、'file:///C:/…/assets/...'
    // 都收斂成 'assets/...'（鍵就是站內相對路徑）
    var i = v.indexOf("assets/");
    if (i > 0) v = v.slice(i); else v = v.replace(/^\.\//, "");
    if (EXACT[v]) return EXACT[v];
    var p = v.lastIndexOf("/"), dir = p > -1 ? v.slice(0, p) : "";
    var base = (p > -1 ? v.slice(p + 1) : v).replace(/\.[^.]+$/, "");
    return STEM[dir + "/" + base] || null;
  }

  // 狀態放 data-miaoda-swap：
  //   未設 / "1" → 正常（當前值是不是遠端位址，交給 lookup 判斷就行 ——
  //                  遠端位址查不到映射，自然不會被重複處理，也天然允許
  //                  app.js 之後把 src 改成另一個本地素材時再換一次）
  //   "failed"    → 遠端失敗、已回退本地，**不要再動它**
  // 少了 "failed" 這一態就會死循環：遠端失敗 → error → 回退本地（清了標記）
  //   → MutationObserver 看到 src 變了又換回遠端 → 再失敗……（實測把瀏覽器卡死）
  function swap(el, attr) {
    var cur = el.getAttribute(attr);
    if (!cur) return;
    if (el.dataset.miaodaSwap === "failed" && cur === el.dataset.miaodaLocal) return;
    var url = lookup(cur);
    if (!url) return;
    el.dataset.miaodaLocal = cur;      // 記住本地路徑，失敗時回退
    el.dataset.miaodaSwap = "1";
    el.setAttribute(attr, url);
  }

  // 行內 style 裡的 url(...)：稿裡有 1 處背景圖走的是
  // style="background-image:url('assets/fig/p942266.png')" 這種寫法，
  // 不會出現在 <img src> 上，必須單獨處理。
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
    if (!changed) return;               // 已是遠端／不含本站素材 → 不動（也就自帶防重入）
    el.dataset.miaodaStyleLocal = raw;
    el.setAttribute("style", out);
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

  // 加載失敗 → 換回本地相對路徑（**只回退一次**，之後再也不碰這個元素）
  document.addEventListener("error", function (e) {
    var el = e.target;
    if (!el || !el.dataset || el.dataset.miaodaSwap !== "1") return;
    var local = el.dataset.miaodaLocal;
    if (!local) return;
    el.dataset.miaodaSwap = "failed";   // 關鍵：標記成終態，否則會和觀察者互相觸發
    el.removeAttribute("data-miaoda-local");
    el.setAttribute("src", local);
  }, true);

  // 觀察者立刻註冊（本檔案在 head 裡）：解析階段插入的 <img> 也會被 MutationObserver
  // 以微任務捕獲，通常早於網路回應到達 → 不等瀏覽器去請求那個不存在的本地路徑。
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
    // 補一遍兜底：內容區是 JS 模板渲染的，插入時若已錯過觀察者也在這裡撈回來
    sweep(document.querySelectorAll("img, video, source, [style]"));
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else { boot(); }
})();
'''


def jstr(o):
    """輸出可嵌入 JS 的 JSON（ensure_ascii=False，並轉義 </ 以免提早結束 script）"""
    import json
    s = json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/")


def main():
    if not os.path.exists(TSV):
        print("缺少 %s —— 先跑 tools/miaoda_upload.sh" % TSV)
        return 2

    urls = {}
    with io.open(TSV, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            k, _, u = line.partition("\t")
            if k and u:
                urls[k] = u
    print("讀到映射 %d 條" % len(urls))

    exact, stem = {}, {}
    for k, u in urls.items():
        exact[k] = u
        d = k.rsplit("/", 1)
        if len(d) == 2:
            base = d[1].rsplit(".", 1)[0]
            stem[d[0] + "/" + base] = u

    faces = parse_font_faces(CSS)
    font_css = []
    for fam, w, path, fmt in faces:
        u = urls.get(path)
        if not u:
            print("  ! 字體沒傳上去：%s" % path)
            continue
        font_css.append(
            '@font-face{font-family:"%s";src:url("%s") format("%s");'
            'font-weight:%d;font-style:normal;font-display:block}' % (fam, u, fmt, w))
    print("字體覆寫 %d/%d 條" % (len(font_css), len(faces)))

    js = (TEMPLATE
          .replace("__EXACT__", jstr(exact))
          .replace("__STEM__", jstr(stem))
          .replace("__FONT_CSS__", jstr("".join(font_css))))

    with io.open(OUT_JS, "w", encoding="utf-8", newline="\n") as f:
        f.write(js)

    print("映射 exact %d / stem %d" % (len(exact), len(stem)))
    print("輸出 -> %s（%.1f KB）" % (OUT_JS, os.path.getsize(OUT_JS) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
