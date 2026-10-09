# -*- coding: utf-8 -*-
"""用 Chrome headless 给任意路由截图。

**本輪（重要）**：`shot()` 默認**委託給 `cshot.py`** —— 把站點裝進精確 W×H 的
iframe 再截，畫布恆等於 `round(設計×S)`。原因見 `cshot.py` 檔頭：
`--headless=new` 的 `--window-size` 是**外框**尺寸（實測 1920 給出 innerWidth=1906），
而站點的 `applyFit()` 讀 `clientWidth` 算 `--fit`（`zoom` 整頁）→ 頁面在 0.985~1.0
的**非 1 倍率**上渲染，逐像素讀數整體漂移；同一頁同一站點畫布出現過
2966/3009/3010/3011 四種寬，`>32` 在 2.5% 與 10.3% 之間跳。

要回到舊行為（做前後對照）設 `CNEO_SHOT_DIRECT=1`。

用法: python shot.py <route> <W> <H> <out.png> [scale] [budget_ms]
      python shot.py color 1920 6860 .figma/shots/c.png
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"

# 影子站點：設 CNEO_SITE=_qa/site_before/index.html 就改截那一份站點，
# 用來做「修復前 vs 修復後」的同圖對比——真實 site/ 一個字節都不會被動到。
# （先前是把舊產物覆蓋進 site/assets/pages 再截，結果沙箱把 425-445.js 寫成了
# 一整片 NUL 字節。影子站點沒有這個風險。）
SITE = os.environ.get("CNEO_SITE") or "site/index.html"
_SITE_ABS = SITE if os.path.isabs(SITE) else os.path.join(ROOT, SITE)
if not os.path.exists(_SITE_ABS):
    raise RuntimeError("CNEO_SITE 指向的站點不存在: " + _SITE_ABS)
IDX = os.path.join(os.path.dirname(_SITE_ABS), "assets", "pages", "_index.json")
_INDEX_CACHE = {}
_ROUTE_CACHE = {}

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def chrome():
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p):
            return p
    raise RuntimeError("找不到 Chrome：%s" % CHROME_CANDIDATES)


def _index():
    if not _INDEX_CACHE:
        try:
            for x in json.load(open(IDX, encoding="utf-8")):
                _INDEX_CACHE[x.get("id")] = x
        except (OSError, ValueError):
            pass
    return _INDEX_CACHE


def route_of(tag):
    """畫板 id → 前台路由。多數是 1:1，例外是顏色系統（1023-374 → color，
    因為該頁維持手寫版），故以 _index.json 的 route 欄位為準。"""
    if tag not in _ROUTE_CACHE:
        info = _index().get(tag) or {}
        _ROUTE_CACHE[tag] = info.get("route") or tag
    return _ROUTE_CACHE[tag]


def shot(tag, w, h, out, scale=1.0, budget=6000, extra="", timeout=180):
    """截圖（默認：釘死佈局視口的 wrapper 路徑，可復現）。

    `CNEO_SHOT_DIRECT=1` 回到舊的「直接 `--window-size` 截站點」路徑，
    僅用於做「舊口徑 vs 新口徑」的前後對照；不要用來出正式讀數。
    """
    if os.environ.get("CNEO_SHOT_DIRECT"):
        return shot_direct(tag, w, h, out, scale, budget, extra, timeout)
    import cshot
    return cshot.cshot(tag, w, h, out, scale, budget, extra, timeout)


def shot_direct(tag, w, h, out, scale=1.0, budget=6000, extra="", timeout=180):
    """【舊路徑 · 勿用於正式讀數】直接 `--window-size` 截 `site/index.html`。

    畫布由 Chrome 的視窗外框決定，而 `applyFit()` 又會據 `clientWidth` 縮放整頁
    —— 兩者皆不可控，讀數不可復現。保留只為了跟新口徑做對照。
    """
    route = route_of(tag)
    o = out if os.path.isabs(out) else os.path.join(ROOT, out)
    d = os.path.dirname(o)
    if d and not os.path.exists(d):
        os.makedirs(d)
    if os.path.exists(o):
        # 清掉舊圖，確保等下「檔案存在」等於「這次真的截出來了」。
        # 沙箱下 os.remove 會走系統回收站、偶爾整個失敗，故逐級降級而不是直接拋錯。
        try:
            os.remove(o)
        except OSError:
            try:
                os.replace(o, o + ".stale")
            except OSError:
                pass
    ts = int(time.time() * 1000)
    from urllib.parse import quote
    url = "file:///" + quote(_SITE_ABS.replace("\\", "/")) + "?t=%d" % ts
    # 必須帶 hash：預設路由是 2597-9011，不帶就只會截到「總覽」
    if route:
        url += "#/" + route

    def run_once(profile):
        a = [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--force-device-scale-factor=%s" % scale, "--allow-file-access-from-files",
             # 关闭动画（banner 漂浮等），保证截图稳定、可与设计稿做 1:1 静态比对
             "--force-prefers-reduced-motion",
             # 这台机器装了三层企业安全文件过滤驱动（见下方 profile 注释），
             # 把 Chrome 的各类磁盘缓存全部关掉，减少每次启动要经过过滤栈的写操作数量。
             "--disk-cache-size=1", "--media-cache-size=1",
             "--disable-application-cache", "--disable-gpu-shader-disk-cache",
             "--disable-component-update", "--disable-domain-reliability",
             "--disable-client-side-phishing-detection", "--no-pings",
             "--user-data-dir=%s" % profile,
             "--no-first-run", "--no-default-browser-check", "--disable-extensions",
             "--disable-background-networking", "--disable-sync",
             "--virtual-time-budget=%d" % budget, "--window-size=%d,%d" % (w, h),
             "--screenshot=%s" % o, url]
        if extra:
            a += extra.split()
        # 一定要有 timeout：Chrome 偶爾會卡住不退出（共用 profile 被鎖、超大頁面等），
        # 沒有 timeout 的話這裡會永久等待，整個 QA 看起來就像「卡死不返回」。
        try:
            return subprocess.run(a, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            print("tag=%-12s 截圖超時(%ds)，已終止 Chrome 並以獨立 profile 重試一次"
                  % (tag, timeout), flush=True)
            try:
                e.process.kill()
                e.process.wait(timeout=10)
            except Exception:            # noqa: BLE001  已經在異常路徑上，盡力而為
                pass
            return None

    # 关键改进：复用同一个 profile 目录，而不是每次启动都新建临时 profile。
    # 本机装了腾讯终端安全套件，C: 盘文件系统栈上挂了三层过滤驱动且都不支持 bypass IO：
    #   TFsFlt(389700) / TxProcessMon(370065) / ZtsmSysMonX64(327125.99)，另有 DLPDrv64。
    # 每次新建 profile 会产生上千个文件创建操作，全部要穿过这三层过滤栈；
    # 34 页 QA 就等于几十万次受过滤的 IO —— 这是本机被拖到死机的主要来源。
    # 复用后每次启动几乎不再产生新文件。
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    try:
        os.makedirs(persist, exist_ok=True)
    except OSError:
        persist = tempfile.mkdtemp(prefix="cshot-")
    p = run_once(persist)
    if p is None:
        # 兜底：profile 可能被占用或损坏，换一次性临时 profile 再试一次
        tmp2 = tempfile.mkdtemp(prefix="cshot-")
        try:
            p = run_once(tmp2)
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
    if p is None:
        print("tag=%-12s route=%-12s %dx%d scale=%s -> %s  ok=False 兩次截圖皆超時"
              % (tag, route, w, h, scale, os.path.relpath(o, ROOT)), flush=True)
        return None

    ok = os.path.exists(o)
    print("tag=%-12s route=%-12s %dx%d scale=%s -> %s  ok=%s size=%s exit=%d"
          % (tag, route, w, h, scale, os.path.relpath(o, ROOT), ok,
             ("%d KB" % (os.path.getsize(o) // 1024)) if ok else "-", p.returncode))
    return o if ok else None


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(0)
    route = a[0]
    w = int(a[1]) if len(a) > 1 else 1920
    h = int(a[2]) if len(a) > 2 else 6860
    out = a[3] if len(a) > 3 else "_qa/shot.png"
    scale = float(a[4]) if len(a) > 4 else 1.0
    budget = int(a[5]) if len(a) > 5 else 6000
    shot(route, w, h, out, scale, budget)
