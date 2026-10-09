# -*- coding: utf-8 -*-
"""cshot.py —— 可復現的 1:1 截圖器（取代直接 `--window-size` 截站點）。

## 為什麼需要它（本輪查出的根因）

`shot.py` 用 `--window-size=1920,7105` 直接截 `site/index.html`。但 `--headless=new`
的 `--window-size` 是**外框**尺寸，實測：

    --window-size=1920,7105  ->  innerWidth=1906  innerHeight=7012  outerWidth=1922

而站點的 `applyFit()` 讀 `documentElement.clientWidth` 算 `--fit`（`zoom` 整頁）：

    fit = min(1, 1906/1920) = 0.99271   ->  整頁被縮到 99.271%

於是**只要視窗不是精確的 1920 寬，全站就以非 1 倍率渲染**：每個字形落在半像素上，
逐像素比對的讀數整體漂移。更糟的是視窗內寬本身不穩定（外框/虛擬顯示裁切/滾動條
都會影響），實測同一頁同一站點，畫布出現過 **2966 / 3009 / 3010 / 3011** 四種寬，
`>32` 也就跟著在 2.5% 與 10.3% 之間跳 —— 這就是「每輪讀數不可復現」的真兇。

順帶一提：`Page.captureScreenshot` 這條路在本機的 11000px 超高頁面上會**掛死不返回**
（`cdp_size.mjs`、`shoot.mjs` 都實測超時），所以不走 CDP 截圖。

## 做法

造一個 wrapper 頁，把站點放進**精確 W×H 的 iframe**：

  * iframe 內 `documentElement.clientWidth` 恰好 = 1920 → `applyFit()` 得到 fit=1
    → `--fit` 被移除 → **不縮放**（這是關鍵）
  * wrapper 自身的內容尺寸恆為 W×H（與視窗無關），故 `--window-size`
    故意給得很小：內容尺寸 = max(視口, 內容)，視口小就由內容決定 → **恆為 W×H**
  * wrapper 的實體尺寸不隨機器狀態變化，所以截圖可復現

用法:
  python tools/cshot.py <tag> <W> <H> <out.png> [scale] [budget_ms]
"""
import os
import subprocess
import sys
import time
from urllib.parse import quote

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
FRAMES = os.path.join(ROOT, "_qa", "_frame")
CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]

# 影子站點：設 CNEO_SITE=... 就改裝那一份站點進 iframe，真實 site/ 一個位元組都不會動。
SITE = os.environ.get("CNEO_SITE") or "site/index.html"

# 本次進程的短標識：wrapper 檔名用它做區分，保證不會撞到上一輪留下的同一檔名。
RUN_ID = time.strftime("%H%M%S")

TMPL = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>cshot %(tag)s</title>
<style>
  html,body{margin:0;padding:0;background:#F9F9FB}
  iframe{display:block;border:0;margin:0;padding:0}
</style></head>
<body>
<!-- 尺寸寫死在此：wrapper 的內容尺寸就恆等於這個 iframe，與視窗大小無關。
     絕不能用 100%% 或 clientHeight —— 那會把視窗的不穩定性重新引進來。 -->
<iframe src="%(src)s" width="%(w)d" height="%(h)d" scrolling="no"></iframe>
</body></html>
"""


def chrome():
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p):
            return p
    raise RuntimeError("找不到 Chrome：%s" % CHROME_CANDIDATES)


_IDX_CACHE = {}


def _route_of(tag):
    """畫板 id → 前台路由。多數是 1:1，例外是顏色系統（1023-374 → color，
    因為該頁維持手寫版），故以 `_index.json` 的 route 欄位為準。

    這裡自己讀一份而不是 import shot —— 免得 `shot.py`（委託本模組）與本模組
    互相 import 造成 `__main__` / `cshot` 兩份實例。
    """
    if not _IDX_CACHE:
        site_abs = SITE if os.path.isabs(SITE) else os.path.join(ROOT, SITE)
        idx = os.path.join(os.path.dirname(site_abs), "assets", "pages", "_index.json")
        try:
            import json
            for x in json.load(open(idx, encoding="utf-8")):
                _IDX_CACHE[x.get("id")] = x
        except (OSError, ValueError):
            pass
    return ((_IDX_CACHE.get(tag) or {}).get("route")) or tag


def frame_url(tag, w, h, route=None):
    """寫出 wrapper 頁並回傳它的 file:// URL。

    路由**必須寫進 iframe 的 `src`**：wrapper 自己的 `location.hash` 不會繼承給 iframe。
    這一條漏掉時，iframe 一直停在預設路由（總覽 `2597-9011`），而截圖尺寸完全正確
    —— 於是「拿總覽去比內頁的設計稿」，MAE 從 2.49 漲到 16.42，
    連位移搜索都救不回來（最佳偏移 MAE 31.6）。極易誤判成「版面壞了」。
    """
    site_abs = SITE if os.path.isabs(SITE) else os.path.join(ROOT, SITE)
    if not os.path.exists(site_abs):
        raise RuntimeError("CNEO_SITE 指向的站點不存在: " + site_abs)
    os.makedirs(FRAMES, exist_ok=True)
    # wrapper 用**唯一檔名**，絕不覆寫舊檔。原因：若某個殘留的 Chrome 進程還開著
    # 上一輪的 `<tag>.html`，這裡的 `open(fp,"w")` 會直接 `PermissionError`，
    # 而 qa_all 是「跑到一半掛掉 → 整輪結果全丟」（唯一檔名的截圖產物早就是這個約定）。
    # 檔名只影響 wrapper 自己，iframe 的 src 相對路徑不受影響（同目錄）。
    fp = os.path.join(FRAMES, "%s.%d-%s.html" % (tag, os.getpid(), RUN_ID))
    rel = os.path.relpath(site_abs, FRAMES).replace("\\", "/")
    if route:
        rel += "#/" + route
    html = TMPL % {"tag": tag, "src": rel, "w": w, "h": h}
    with open(fp, "w", encoding="utf-8") as f:
        f.write(html)
    return "file:///" + quote(fp.replace("\\", "/"))


def cshot(tag, w, h, out, scale=1.0, budget=12000, extra="", timeout=180, route=None):
    o = out if os.path.isabs(out) else os.path.join(ROOT, out)
    # 路由**必須**帶上：wrapper 的 iframe 只拿到 `site/index.html`，
    # 不帶 hash 就只會載預設路由（總覽 2597-9011），內容跟目標頁毫無關係
    # —— 這一條漏掉時截圖尺寸完全正確、MAE 卻是 16.4（舊法 2.49），
    # 而且位移搜索也救不回來（最佳偏移 MAE 31.6），極易誤判成「版面壞了」。
    if route is None:
        route = _route_of(tag)
    d = os.path.dirname(o)
    if d and not os.path.exists(d):
        os.makedirs(d)
    if os.path.exists(o):
        # 清掉舊圖，確保「檔案存在」等於「這次真的截出來了」。
        # 沙箱下 os.remove 走系統回收站、偶爾整個失敗，故逐級降級。
        try:
            os.remove(o)
        except OSError:
            try:
                os.replace(o, o + ".stale")
            except OSError:
                pass

    url = frame_url(tag, w, h, route)
    url += "?t=%d" % int(time.time() * 1000)

    # 專用隔離 profile。**不能省**：不給 `--user-data-dir` 時 Chrome 走預設 profile，
    # 一旦上一個被殺掉的 Chrome 留下 `SingletonLock`，新實例會把 URL 轉交給那個
    # 「已存在的」瀏覽器後**立即 exit 0**——不寫檔案、不留錯誤，
    # 簽名就是「1.x 秒、exit=0、ok=False size=-」，看起來像隨機失敗（實測 `2597-9011` 中招一次）。
    # 路徑必須是 **Windows 原生形式**（`C:\...`）：Git Bash 的 `/c/...` 會被 Chrome 當成
    # 相對路徑，行為不一致（實測同一指令換路徑形式結果不同）。
    prof = os.path.join(ROOT, "_qa", "chromeprof_cshot")
    os.makedirs(prof, exist_ok=True)

    # 視窗必須給到設計尺寸：headless `--screenshot` 實際只截「視口 ∪ 內容」，
    # 而 `--window-size` 又是外框（真實 innerWidth 會少 14px），所以它**不能**用來
    # 決定畫布 —— 畫布由 wrapper 的 iframe 釘死。這裡只是把視窗開得夠大，
    # 讓截圖覆蓋得住那一塊內容；實測 window=(1920,7105) 得到的正是 1920×S × 7105×S。
    a = [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
         "--force-device-scale-factor=%s" % scale, "--allow-file-access-from-files",
         "--user-data-dir=%s" % prof,
         # 關掉動畫（banner 漂浮等），保證截圖穩定、可與設計稿做 1:1 靜態比對
         "--force-prefers-reduced-motion",
         "--disk-cache-size=1", "--media-cache-size=1",
         "--disable-application-cache", "--disable-gpu-shader-disk-cache",
         "--disable-component-update", "--disable-domain-reliability",
         "--disable-client-side-phishing-detection", "--no-pings",
         "--no-first-run", "--no-default-browser-check", "--disable-extensions",
         "--disable-background-networking", "--disable-sync",
         "--virtual-time-budget=%d" % budget,
         "--window-size=%d,%d" % (w, h),
         "--screenshot=%s" % o, url]
    if extra:
        a += extra.split()
    # 失敗就重試一次：上面那種「轉交後立即退出」是環境態競態，重試一次即可恢復。
    rc, timed_out = None, False
    for attempt in (1, 2):
        try:
            p = subprocess.run(a, capture_output=True, timeout=timeout)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = None
        if os.path.exists(o):
            break
        if attempt == 1:
            print("tag=%-12s 第 1 次未出檔案（exit=%s），重試…" % (tag, rc), flush=True)
            time.sleep(1.5)
    if timed_out and not os.path.exists(o):
        print("tag=%-12s 截圖超時(%ds)" % (tag, timeout), flush=True)
        return None
    ok = os.path.exists(o)
    print("tag=%-12s iframe=%dx%d scale=%s -> %s  ok=%s size=%s exit=%s"
          % (tag, w, h, scale, os.path.relpath(o, ROOT), ok,
             ("%d KB" % (os.path.getsize(o) // 1024)) if ok else "-", rc),
          flush=True)
    return o if ok else None


def cshot_tag(tag, out, scale=None, budget=12000, extra="", site=None):
    """從 meta 取 S、從 refscale 取設計尺寸，直接截一頁。這是給 QA 用的入口。

    參考圖是 `ceil(設計×S)`（34 頁裡 20 頁某一軸各溢出 1px），所以截圖目標是
    `round(設計×S)`；比對時按最小公共區域裁切，多的那 1px 自然被忽略。
    """
    import refscale
    refpath = os.path.join(ROOT, ".figma", "refs", "pages", tag + ".png")
    from PIL import Image
    ref = Image.open(refpath)
    s = float(scale if scale is not None else refscale.ref_scale(tag, ref))
    w, h = refscale.css_size(tag, ref, s)
    return cshot(tag, w, h, out, "%.4f" % s, budget, extra)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(0)
    # 兩用：cshot.py <tag> <out> [scale] [budget]        —— 從 meta 自動取尺寸
    #       cshot.py <tag> <W> <H> <out> [scale] [budget] —— 明確指定
    if len(a) >= 2 and (not a[1].isdigit()):
        tag, out = a[0], a[1]
        sc = float(a[2]) if len(a) > 2 else None
        bg = int(a[3]) if len(a) > 3 else 12000
        cshot_tag(tag, out, sc, bg)
    else:
        tag = a[0]
        w = int(a[1]) if len(a) > 1 else 1920
        h = int(a[2]) if len(a) > 2 else 6860
        out = a[3] if len(a) > 3 else "_qa/cshot.png"
        scale = float(a[4]) if len(a) > 4 else 1.0
        budget = int(a[5]) if len(a) > 5 else 12000
        cshot(tag, w, h, out, "%.4f" % scale, budget)
