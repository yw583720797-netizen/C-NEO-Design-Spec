#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 site/ 打包成一個**自包含的單文件 HTML**（離線分發用）。

動機：線上妙搭版需要登錄態（可見範圍改不了，CLI 回 40002），而使用者要的是
「發給別人、對方雙擊就能看」。本站是 hash 路由 SPA 且**零 fetch/XHR**
（頁面數據走 <script src> 注入），所以單文件化＝把 css / js / pages / fonts /
圖片 / 影片全部內聯，不需要改一行運行時邏輯。

圖片佔絕對大頭（被引用 520 張、原檔 145.9 MB），所以 --scale / --quality 是主開關。
實測（tools/bundle_size_probe.py）：

    2x 無損   83.8 MB → 單文件約 116 MB
    2x q95    35.8 MB → 單文件約  52 MB
    1x 無損   37.2 MB → 單文件約  54 MB
    1x q95    15.5 MB → 單文件約  25 MB

產物：dist/C-NEO-Design-Spec.html（**由腳本生成，改動請改 site/ 源檔後重跑**）

  python tools/build_bundle.py                      # 預設 2x 無損
  python tools/build_bundle.py --scale 0.5 --quality q95 --jobs 8
  python tools/build_bundle.py --no-video           # 不帶 banner 影片（靜態動效層回退）
"""
import argparse
import base64
import io
import json
import os
import re
import sys
import time
from multiprocessing import Pool

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
OUT_DEFAULT = os.path.join(ROOT, "dist", "C-NEO-Design-Spec.html")
MAPPER_SRC = os.path.join(ROOT, "tools", "bundle_mapper.js")

# --- 掃描用 -----------------------------------------------------------------
RE_REF = re.compile(r"assets/(?:fig|img|gif|fonts)/[A-Za-z0-9._\-]+")
IMG_RE = re.compile(r"<img[^>]*>")
SRC_RE = re.compile(r'src="(assets/(?:fig|img|gif)/[^"]+)"')
W_RE = re.compile(r"width:(\d+(?:\.\d+)?)px")
URL_RE = re.compile(r"""url\(\s*(['"]?)([^)'"]+)\1\s*\)""")

# 影片：頁面資料只寫 base（assets/img/banner-motion），副檔名由 app.js 的
# pickVideoSrc() 依 canPlayType 決定，所以兩種都要能查到。
VIDEO_EXTS = (".webm", ".mp4")
FONT_EXTS = (".woff2", ".woff", ".ttf", ".otf")
IMG_EXTS = (".png", ".jpg", ".jpeg", ".gif")


def b64(data, mime):
    return "data:%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii"))


# --- 1. 掃出被引用的素材 -----------------------------------------------------
def collect_refs():
    """→ (被引用的相對路徑集合, {rel: 該圖在頁面上最大的 CSS 顯示寬})"""
    refs, disp = set(), {}

    def eat(text, unescape=False):
        # 編譯產物把 HTML 存成 JS 字串，標籤是轉義的：\u003cimg … \"…\"
        if unescape:
            esc = chr(92)
            text = (text.replace(esc + "u003c", "<").replace(esc + "u003e", ">")
                        .replace(esc + '"', '"'))
        for m in RE_REF.finditer(text):
            refs.add(m.group(0))
        for m in IMG_RE.finditer(text):
            tag = m.group(0)
            sm = SRC_RE.search(tag)
            if not sm:
                continue
            wm = W_RE.search(tag)
            if wm:
                disp[sm.group(1)] = max(disp.get(sm.group(1), 0.0), float(wm.group(1)))

    cands = [os.path.join(SITE, "index.html")]
    for sub in ("assets/css", "assets/js", "assets/pages"):
        d = os.path.join(SITE, sub)
        if os.path.isdir(d):
            cands += [os.path.join(d, f) for f in sorted(os.listdir(d))
                      if f.endswith((".css", ".js"))]
    for p in cands:
        if not os.path.exists(p):
            continue
        try:
            s = open(p, encoding="utf-8").read()
        except Exception:
            continue
        rel = os.path.relpath(p, SITE).replace(os.sep, "/")
        eat(s, unescape=rel.startswith("assets/pages/"))
    return refs, disp


# --- 2. 編碼（Pool worker，參數全走 tuple：Windows 是 spawn，模組級全域不共享）--
def enc_image(job):
    rel, tw, quality = job
    p = os.path.join(SITE, rel)
    try:
        raw = open(p, "rb").read()
    except Exception as e:
        return rel, None, 0, 0, str(e), None
    ext = os.path.splitext(rel)[1].lower()

    # GIF（動圖）與 jpg 照片：動畫 WebP 轉換有風險，照片無損會暴漲 → 原樣內聯
    if ext == ".gif":
        return rel, b64(raw, "image/gif"), len(raw), len(raw), None, "gif 原樣"
    if quality == "keep" or (ext in (".jpg", ".jpeg") and quality == "keep"):
        return rel, b64(raw, "image/jpeg"), len(raw), len(raw), None, "jpeg 原樣"
    try:
        im = Image.open(io.BytesIO(raw))
    except Exception as e:
        return rel, None, len(raw), 0, str(e), None
    mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
    src = im.convert(mode)
    note = None
    if tw and tw < src.width:
        th = max(1, int(round(src.height * tw / src.width)))
        src = src.resize((tw, th), Image.LANCZOS)
        note = "%d→%d" % (im.width, tw)
    b = io.BytesIO()
    if quality == "lossless":
        src.save(b, "WEBP", lossless=True, method=6, exact=True)
    else:
        q = quality[1:] if quality.startswith("q") else quality   # 'q90' → 90
        src.save(b, "WEBP", quality=int(q), method=6)
    data = b.getvalue()

    # 無損有時比原檔大（照片類）→ 那就留原檔，別為了「統一格式」把它撐大
    if quality == "lossless" and len(data) >= len(raw) and ext in (".jpg", ".jpeg"):
        return rel, b64(raw, "image/jpeg"), len(raw), len(raw), None, "jpeg 原樣（webp 更大）"
    return rel, b64(data, "image/webp"), len(raw), len(data), None, note


def enc_raw(job):
    """字體 / 影片 / 其他：原樣 base64。"""
    rel, mime = job
    p = os.path.join(SITE, rel)
    try:
        raw = open(p, "rb").read()
    except Exception as e:
        return rel, None, 0, 0, str(e), None
    return rel, b64(raw, mime), len(raw), len(raw), None, None


def mime_of(rel):
    ext = os.path.splitext(rel)[1].lower()
    return {
        ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf",
        ".otf": "font/otf", ".webm": "video/webm", ".mp4": "video/mp4",
        ".gif": "image/gif", ".png": "image/png", ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
    }.get(ext, "application/octet-stream")


def enc_any(job):
    """Pool 的入口 —— 必須是模組級函式：Windows 走 spawn，
    傳給 Pool 的 callable 會被 pickle，lambda 不行。"""
    if len(job) == 3:
        return enc_image(job)
    return enc_raw(job)


# --- 3. 主流程 ---------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=1.0,
                    help="圖片縮放係數；1.0 = 源像素（2× 超採樣）")
    ap.add_argument("--quality", default="lossless",
                    help="lossless | q95 | q90 | ...（數字＝ WebP 有損質量）")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--no-video", action="store_true", help="不內聯 banner 影片")
    a = ap.parse_args()

    t0 = time.time()
    refs, disp = collect_refs()
    print("掃到被引用素材 %d 條（含字體/影片）" % len(refs))

    # 影片的 base 沒帶副檔名，兩種候選都補進來
    for ext in VIDEO_EXTS:
        cand = "assets/img/banner-motion" + ext
        if os.path.exists(os.path.join(SITE, cand)):
            refs.add(cand)
    refs.discard("assets/fig/xxx.png")          # 頁面裡的占位字串，不是真檔案

    imgs = sorted(r for r in refs if r.lower().endswith(IMG_EXTS))
    fonts = sorted(r for r in refs if r.lower().endswith(FONT_EXTS))
    videos = sorted(r for r in refs if r.lower().endswith(VIDEO_EXTS))
    if a.no_video:
        videos = []
    fonts_dir = os.path.join(SITE, "assets", "fonts")
    if os.path.isdir(fonts_dir):                # CSS 用 ../fonts/x.woff2 引用，掃描抓不到
        for f in sorted(os.listdir(fonts_dir)):
            if f.lower().endswith(FONT_EXTS):
                rel = "assets/fonts/" + f
                if rel not in fonts:
                    fonts.append(rel)
    # 只對「真有素材副檔名」的引用報缺檔：img-map.js 的 STEM 鍵（assets/fig/i047bd183eb0c）
    # 與 CSS 註解裡的示例路徑本來就沒副檔名，報出來全是噪音。
    known_ext = IMG_EXTS + FONT_EXTS + VIDEO_EXTS
    missing = [r for r in refs
               if r.lower().endswith(known_ext) and not os.path.exists(os.path.join(SITE, r))]
    for r in missing:
        print("  ! 引用但不存在：%s" % r)

    print("  圖片 %d 張 / 字體 %d 個 / 影片 %d 個（scale=%s quality=%s）"
          % (len(imgs), len(fonts), len(videos), a.scale, a.quality))

    jobs = []
    for r in imgs:
        tw = None
        if a.scale < 1.0:
            sw = Image.open(os.path.join(SITE, r)).width
            # 有量到顯示寬就貼齊顯示寬（源圖本就是 2× 超採樣，這一步最準）
            tw = min(sw, int(round(disp.get(r, 0) or sw * a.scale)))
            if tw >= sw or tw < 8:
                tw = None
        jobs.append((r, tw, a.quality))
    jobs += [(r, mime_of(r)) for r in fonts + videos]

    ASSET = {}
    raw_total = out_total = 0
    scaled = 0
    t_enc = time.time()
    with Pool(a.jobs) as pool:
        it = pool.imap_unordered(enc_any, jobs, chunksize=4)
        for n, (rel, uri, raw, size, err, note) in enumerate(it, 1):
            if uri is None:
                print("  ! %s: %s" % (rel, err))
                continue
            ASSET[rel] = uri
            raw_total += raw
            out_total += size
            if note and "→" in note:
                scaled += 1
            if n % 100 == 0:
                print("    編碼 %d/%d …" % (n, len(jobs)))
    print("  編碼完成：%d 條，原檔 %.1f MB → 內聯 %.1f MB（%.2f MB base64），"
          "縮放 %d 張，耗時 %.0fs"
          % (len(ASSET), raw_total / 1e6, out_total / 1e6,
             out_total * 4 / 3 / 1e6, scaled, time.time() - t_enc))

    # 表結構＝「URI 池 + 兩張下標表」：同一張圖的 base64 只存一次。
    # 直接把 data URI 填進兩張映射表會讓它翻倍（實測 19.4 MB → 38.8 MB）。
    URIS = []
    URI_IDX = {}
    EXACT, STEM = {}, {}
    conflicts = []
    for rel in sorted(ASSET, key=lambda r: (os.path.splitext(r)[0],
                                           0 if r.endswith(".webm") else 1)):
        uri = ASSET[rel]
        if uri not in URI_IDX:
            URI_IDX[uri] = len(URIS)
            URIS.append(uri)
        idx = URI_IDX[uri]
        EXACT[rel] = idx
        d, f = os.path.split(rel)
        stem = os.path.splitext(f)[0]
        key = (d + "/" + stem) if d else stem
        if key in STEM and STEM[key] != idx:
            conflicts.append(key)
        STEM.setdefault(key, idx)
    if conflicts:
        print("  · STEM 同鍵不同圖（已保留先到者）：%s" % "、".join(sorted(set(conflicts))))
    print("  URI 池 %d 條（映射 %d 個鍵，共用同一個池）" % (len(URIS), len(EXACT)))

    # --- 映射器 ---
    mapper = open(MAPPER_SRC, encoding="utf-8").read()
    for ph, payload in (("__URIS__", json_dump(URIS)),
                        ("__EXACT__", json_dump(EXACT)),
                        ("__STEM__", json_dump(STEM))):
        if mapper.count(ph) != 1:
            sys.exit("!! tools/bundle_mapper.js 裡 %s 出現 %d 次，必須恰好 1 次"
                     "（多數是註解裡也寫了字面量，會把 base64 灌多份）"
                     % (ph, mapper.count(ph)))
        mapper = mapper.replace(ph, payload)

    # --- 組裝 HTML ---
    html = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()

    # (1) CSS → <style>
    def rep_css(m):
        rel = m.group(1)
        p = os.path.join(SITE, rel)
        css = open(p, encoding="utf-8").read()
        css_dir = os.path.dirname(p)

        def rep_url(mm):
            q, target = mm.group(1), mm.group(2)
            if target.startswith(("data:", "http:", "https:", "//", "#")):
                return mm.group(0)
            cand = os.path.normpath(os.path.join(css_dir, target))
            key = os.path.relpath(cand, SITE).replace(os.sep, "/")
            uri = ASSET.get(key)
            if not uri:
                print("  ! CSS 引用未準備的素材：%s" % key)
                return mm.group(0)
            return 'url("%s")' % uri
        css = URL_RE.sub(rep_url, css)
        css = css.replace("</style", "<\\/style")
        return "<style data-src=\"%s\">\n%s\n</style>" % (rel, css)

    html, n_css = re.subn(r'<link[^>]*href="(assets/css/[^"]+)"[^>]*>', rep_css, html)
    print("  內聯 CSS：%d 個 <link>" % n_css)

    # (2) 靜態標記裡的素材（banner 底圖/圖標、video 的 poster）——**必須在建 script 之前**，
    #     否則會誤傷頁面 JS 字串裡那些要在運行時才解析的 src（那會讓同一張圖複製 N 份）。
    def rep_attr(m):
        attr, rel = m.group(1), m.group(2)
        uri = ASSET.get(rel)
        return '%s="%s"' % (attr, uri) if uri else m.group(0)

    html, n_static = re.subn(r'(src|poster)="(assets/(?:fig|img|gif)/[^"]+)"',
                             rep_attr, html)
    print("  內聯靜態標記素材：%d 處" % n_static)

    # (3) <script> → 內聯
    #
    # 行內 style 的 url(...) 要在**建置期**就地換掉，不能只靠運行時觀察者：
    # style="background-image:url('assets/fig/p942266.png')" 這種是「解析即取」，
    # 瀏覽器在 MutationObserver 跑到之前就已經發出請求了 —— 實測產物裡唯一一條
    # console 報錯（net::ERR_FILE_NOT_FOUND @ …/assets/fig/p942266.png）就是它。
    # 全站只有 1 處，就地換掉沒有重複膨脹的代價。
    JS_URL_RE = re.compile(
        r"url\(\s*(['\"]?)([^)'\"]*assets/(?:fig|img|gif)/[^)'\"]+)\1\s*\)")

    def subst_js_urls(text, where):
        n = [0]

        def rep(m):
            target = m.group(2)
            key = target[target.find("assets/"):]
            uri = ASSET.get(key)
            if not uri:
                print("  ! %s: url(%s) 找不到素材，原樣保留" % (where, key))
                return m.group(0)
            n[0] += 1
            # ⚠ 引號必須沿用原文的：這段文字住在頁面 JS 的**字串字面量**裡，
            #   HTML 是 \" 轉義存的。這裡若改用雙引號，就會在字串中間插進一個
            #   未轉義的 " → 整個 <script> 語法錯誤（34 頁 + 導航全部靜默失效，
            #   而外殼照樣渲染，極難察覺）。曾實測踩到。
            q = m.group(1)
            return "url(%s%s%s)" % (q, uri, q)

        return JS_URL_RE.sub(rep, text), n[0]

    def inline_js(rel):
        s = open(os.path.join(SITE, rel), encoding="utf-8").read()
        s, n = subst_js_urls(s, rel)
        if n:
            print("  · %s：就地內聯 %d 處行內 style 的 url()" % (rel, n))
        return s.replace("</script", "<\\/script")

    JS_BLOCKS = []          # [(標籤, JS 文字)]，產物寫出後逐段做 node --check

    def block(label, js):
        JS_BLOCKS.append((label, js))
        return "<script>\n%s\n</script>" % js

    def rep_script(m):
        rel = m.group(1)
        if rel == "assets/js/img-map.js":
            return block("素材映射器", mapper)
        if rel == "assets/js/app.js":
            app = inline_js(rel)
            # 影片是唯一「同步就要地址」的路徑：設完 src 立刻 load()+play()，
            # 等不到 MutationObserver（play() 的 promise 會先被拒 → 退回靜態層）。
            for ext in VIDEO_EXTS:
                old = "return base + '%s';" % ext
                new = ("return (window.CNEO_ASSET && window.CNEO_ASSET(base + '%s'))"
                       " || base + '%s';" % (ext, ext))
                if app.count(old) != 1:
                    sys.exit("!! app.js pickVideoSrc 的 %s 分支不是預期的 1 處，"
                             "請同步更新 build_bundle.py" % ext)
                app = app.replace(old, new)
            return block("app.js", app)
        if rel == "assets/pages/_nav.js":
            parts = [inline_js(rel)]
            pdir = os.path.join(SITE, "assets", "pages")
            tags = sorted(f for f in os.listdir(pdir)
                          if f.endswith(".js") and not f.startswith("_"))
            for f in tags:
                parts.append(inline_js("assets/pages/" + f))
            print("  內聯頁面資料：%d 頁（loadPage 會同步命中，不再發請求）" % len(tags))
            return block("導航 + %d 頁資料" % len(tags), "\n".join(parts))
        return block(rel, inline_js(rel))

    html, n_js = re.subn(r'<script src="(assets/js/[^"]+|assets/pages/_nav\.js)">'
                         r'</script>', rep_script, html)
    print("  內聯 JS：%d 個 <script src>" % n_js)

    # 產物頭
    stamp = time.strftime("%Y-%m-%d %H:%M")
    banner = (
        "<!--\n"
        "  C-NEO Design 設計規范 · 離線單文件版\n"
        "  由 tools/build_bundle.py 生成（%s），**請勿手改本檔**；\n"
        "  改動請改 site/ 源檔後重跑：\n"
        "      python tools/build_bundle.py\n"
        "  打包參數：scale=%s quality=%s video=%s\n"
        "  零外部依賴：所有 css / js / 頁面資料 / 字體 / 圖片 / 影片皆已內聯。\n"
        "-->\n" % (stamp, a.scale, a.quality, "off" if a.no_video else "on"))
    html = html.replace("<!DOCTYPE html>", "<!DOCTYPE html>\n" + banner, 1)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)

    ok = check_js_blocks(JS_BLOCKS)

    size = os.path.getsize(a.out)
    print("\n產物 %s" % a.out)
    print("  %.1f MB（%.0fs）" % (size / 1e6, time.time() - t0))
    print("  其中素材內聯 %.1f MB（%.0f%%）"
          % (out_total * 4 / 3 / 1e6, 100.0 * out_total * 4 / 3 / size))
    return 0 if ok else 1


NODE_CANDS = [
    os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "node",
                 "versions", "22.22.2-6", "node.exe"),
    r"C:\Program Files\nodejs\node.exe",
]


def check_js_blocks(blocks, limit=8 * 1024 * 1024):
    """產物自檢：內聯進去的每一段 JS 都要能被 Node 解析。

    這道檢查不是形式主義 —— 建置期的字串替換很容易在 JS 字串字面量裡塞進未轉義的
    引號，而**一個語法錯誤會讓整個 <script> 靜默失效**：外殼照樣渲染、banner 照樣對，
    只是 CNEO_PAGES 全空、導航沒有、頁面內容全是空的。肉眼極難察覺，探針才能抓到。

    刻意檢查「我們生成的 JS 文字」而不是「從產物裡回切 <script> 區塊」：
    index.html 的註解裡出現過字面量 `<script src>`，用正則回切會切錯位置。
    """
    import shutil
    import subprocess
    import tempfile

    node = next((p for p in NODE_CANDS if os.path.exists(p)), None) or shutil.which("node")
    if not node:
        print("  · 找不到 node，跳過 JS 語法自檢（建議補上）")
        return True

    print("\n  JS 語法自檢（node --check，%d 段）" % len(blocks))
    ok = True
    tmp = tempfile.mkdtemp(prefix="cneo_bundle_")
    for i, (label, b) in enumerate(blocks):
        if len(b) > limit:
            print("    #%d %-18s %8.1f MB  跳過（生成物，超過 %d MB 上限）"
                  % (i, label, len(b) / 1e6, limit // 1024 // 1024))
            continue
        p = os.path.join(tmp, "blk%d.js" % i)
        with open(p, "w", encoding="utf-8") as f:
            f.write(b)
        r = subprocess.run([node, "--check", p], capture_output=True, text=True)
        if r.returncode == 0:
            print("    #%d %-18s %8.1f KB  OK" % (i, label, len(b) / 1024))
        else:
            ok = False
            print("    #%d %-18s %8.1f KB  語法錯誤：" % (i, label, len(b) / 1024))
            for line in (r.stderr or "").strip().splitlines()[:5]:
                print("        " + line)
    return ok


def json_dump(obj):
    """JSON，但把 `</` 轉義掉（避免 JS 字串裡出現 </script 把標籤閉合）。"""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return s.replace("</", "<\\/")


if __name__ == "__main__":
    sys.exit(main())
