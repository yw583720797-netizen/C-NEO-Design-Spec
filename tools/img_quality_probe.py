#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""量測「PNG → WebP 各檔位」的體積與保真度，並盤點全站圖片的顯示倍率。

背景：線上妙搭版由 tools/prep_miaoda_assets.py 把 PNG 轉成 WebP q82，
154MB → 22.4MB（13%）。2026-10-12 用戶回報「圖片壓得太厲害、有點糊」。

要點（踩過的坑）：
  * **PSNR 必須只算可見像素**（alpha > 0）。RGBA 圖裡 alpha=0 的隱藏 RGB
    在 WebP 編碼時可能被清零，混進 PSNR 會把無損算成「34dB」——
    假象：q82 的透明區剛好更接近原圖，於是 q82 反而「比無損好」。
  * WebP 無損要傳 `exact=True` 才連隱藏 RGB 一起保留。
  * `method=6` 最慢最小；`method=4` 快約 3 倍、體積差 1~3%。

  python tools/img_quality_probe.py            # 抽樣量測 + 顯示倍率盤點
  python tools/img_quality_probe.py --full     # 全量（慢，估 10 分鐘）
"""
import argparse
import io
import os
import re
import statistics
import sys
from collections import defaultdict

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

MODES = [
    ("q82 現狀", dict(quality=82, method=6)),
    ("q90", dict(quality=90, method=6)),
    ("q95", dict(quality=95, method=6)),
    ("q98", dict(quality=98, method=6)),
    ("無損", dict(lossless=True, method=6, exact=True)),
]

# 抽樣：挑「壓得最狠」與「文字密集」的兩類
SAMPLE = [
    "i5623bb020bb0.png",  # 3371K → 5.9%
    "if021e863dcdb.png",  # 3188K → 5.5%
    "i571e29e41c53.png",  # 2255K → 10.9%
    "i86eab7daa938.png",  # 1578K → 19.0%
    "ia7dfa00eff18.png",  #  670K → 46.4%
    "if6339419793f.png",  #  251K → 114%（壓完反而變大，舊腳本沒回退）
]


def encode(src, kw):
    b = io.BytesIO()
    src.save(b, "WEBP", **kw)
    return b.getvalue()


def psnr_visible(ref, arr):
    """只比可見像素。ref/arr 皆為 HxWx{3,4} uint8。"""
    if ref.shape[2] == 4:
        m = ref[:, :, 3] > 0
        if not m.any():
            return float("inf")
        a = ref[:, :, :3][m].astype(np.float64)
        b = arr[:, :, :3][m].astype(np.float64)
    else:
        a = ref.astype(np.float64)
        b = arr.astype(np.float64)
    d = a - b
    mse = (d * d).mean()
    return float("inf") if mse == 0 else 10 * np.log10(255.0 ** 2 / mse)


def maxdiff(ref, arr):
    """可見像素的最大單通道差（0 = 逐像素相同）。"""
    if ref.shape[2] == 4:
        m = ref[:, :, 3] > 0
        if not m.any():
            return 0
        a = ref[:, :, :3][m].astype(np.int16)
        b = arr[:, :, :3][m].astype(np.int16)
    else:
        a = ref.astype(np.int16)
        b = arr.astype(np.int16)
    return int(np.abs(a - b).max())


def load(path):
    im = Image.open(path)
    mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
    return im.convert(mode), mode


def measure(names, quiet=False):
    print(f"{'檔案':<22}{'PNG':>8}", end="")
    for nm, _ in MODES:
        print(f"{nm:>12}", end="")
    print()
    print("-" * (22 + 8 + 12 * len(MODES)))
    agg = {nm: [0, 0] for nm, _ in MODES}
    for name in names:
        p = os.path.join(SITE, "assets", "fig", name) if not os.path.isabs(name) \
            else name
        if not os.path.exists(p):
            print("  ! 缺檔", name)
            continue
        src, mode = load(p)
        ref = np.array(src)
        png_sz = os.path.getsize(p)
        line = f"{os.path.basename(name):<22}{png_sz / 1024:7.0f}K"
        for nm, kw in MODES:
            data = encode(src, kw)
            got = Image.open(io.BytesIO(data)).convert(mode)
            arr = np.array(got)
            md = maxdiff(ref, arr)
            ps = psnr_visible(ref, arr)
            agg[nm][0] += png_sz
            agg[nm][1] += len(data)
            tagp = " 無損" if ps == float("inf") else f"{ps:4.1f}"
            line += f"{len(data) / 1024:6.0f}K{tagp}"
            if not quiet and md == 0:
                pass
        print(line)
    print()
    print(f"{'合計':<22}{agg[MODES[0][0]][0] / 1024:7.0f}K", end="")
    for nm, _ in MODES:
        print(f"{agg[nm][1] / 1024:11.0f}K", end="")
    print()
    print(f"{'佔原 PNG':<22}{'100%':>8}", end="")
    for nm, _ in MODES:
        print(f"{100.0 * agg[nm][1] / agg[MODES[0][0]][0]:11.1f}%", end="")
    print()
    return agg


# --------------------------------------------------------------------------
# 顯示倍率盤點：編譯後的頁面 JS 裡，每張 <img> 的 style 都帶 width，
# 和源圖像素寬一比，就知道它在屏幕上有沒有被放大。
# --------------------------------------------------------------------------
IMG_RE = re.compile(r"<img[^>]*>")
SRC_RE = re.compile(r'src="(assets/(?:fig|img|gif)/[^"]+)"')
W_RE = re.compile(r"width:(\d+(?:\.\d+)?)px")


def scan_usage():
    """→ {page_tag: {rel_path: css_width}}"""
    pages = {}
    pdir = os.path.join(SITE, "assets", "pages")
    esc = chr(92)          # 反斜槓；不要用字面量，heredoc 會吃掉
    for fn in sorted(os.listdir(pdir)):
        if not fn.endswith(".js") or fn.startswith("_"):
            continue
        s = open(os.path.join(pdir, fn), encoding="utf-8").read()
        # 編譯產物把 HTML 存成 JS 字串，標籤是轉義的：\u003cimg … \"…\"
        s = (s.replace(esc + "u003c", "<").replace(esc + "u003e", ">")
               .replace(esc + '"', '"'))
        d = {}
        for m in IMG_RE.finditer(s):
            tag = m.group(0)
            sm = SRC_RE.search(tag)
            if not sm:
                continue
            wm = W_RE.search(tag)
            d[sm.group(1)] = float(wm.group(1)) if wm else 0.0
        if d:
            pages[fn[:-3]] = d
    return pages


def report_usage():
    pages = scan_usage()
    if not pages:
        print("!! 沒解析到任何 <img>，檢查頁面 JS 的轉義形式是否變了")
        return
    byimg = defaultdict(list)
    for tag, d in pages.items():
        for src, w in d.items():
            byimg[src].append((tag, w))
    print(f"頁面 {len(pages)} 個；被引用圖片 {len(byimg)} 張")
    rows = []
    for src, uses in byimg.items():
        p = os.path.join(SITE, src)
        if not os.path.exists(p):
            continue
        sw, sh = Image.open(p).size
        disp = max([u[1] for u in uses] or [0])
        rows.append((src, sw, sh, disp, os.path.getsize(p), len(uses)))
    # 顯示寬 ÷ 源像素寬：>1 表示源不夠、被瀏覽器拉大（真糊）；
    # <1 表示源比顯示更精細（超採樣，縮小後反而更銳）。
    ratios = [r[3] / r[1] for r in rows if r[1] and r[3]]
    if not ratios:
        return
    b = defaultdict(int)
    for x in ratios:
        key = ("≥2.0× 被拉大" if x >= 2 else "1.05~2.0× 被拉大" if x >= 1.05 else
               "0.95~1.05× 約 1:1" if x >= 0.95 else
               "0.5~0.95× 超採樣 <2×" if x >= 0.5 else "<0.5× 超採樣 ≥2×")
        b[key] += 1
    print("\n=== 顯示寬 ÷ 源像素寬 ===")
    for k in ["≥2.0× 被拉大", "1.05~2.0× 被拉大", "0.95~1.05× 約 1:1",
              "0.5~0.95× 超採樣 <2×", "<0.5× 超採樣 ≥2×"]:
        if b[k]:
            print(f"  {k:<22}{b[k]:5d} 張")
    print(f"  中位 {statistics.median(ratios):.2f}×   最大 {max(ratios):.2f}×")
    up = [(r, r[3] / r[1]) for r in rows if r[1] and r[3] / r[1] > 1.05]
    if up:
        print("\n=== 顯示尺寸 > 源像素（最容易被看出糊的一類）===")
        for (src, sw, sh, disp, sz, c), r in sorted(up, key=lambda x: -x[1])[:15]:
            print(f"  {os.path.basename(src):<24} 源 {sw}×{sh}  顯示 {disp:.0f}px"
                  f"  {r:.2f}×  {sz / 1024:.0f}K")
    else:
        print("\n  ✓ 沒有任何圖被拉大：源像素全部 ≥ 顯示尺寸")
    loads = []
    for tag, d in pages.items():
        tot = sum(os.path.getsize(os.path.join(SITE, s)) for s in d
                  if os.path.exists(os.path.join(SITE, s)))
        loads.append((tag, len(d), tot))
    loads.sort(key=lambda x: -x[2])
    print("\n=== 每頁圖片負載（PNG 原始）===")
    for tag, c, tot in loads[:10]:
        print(f"  {tag:<14}{c:4d} 張  {tot / 1024 / 1024:6.2f} MB")
    ta = sum(l[2] for l in loads)
    print(f"  共 {len(loads)} 頁，合計 {ta / 1024 / 1024:.1f} MB；"
          f"頁均 {ta / len(loads) / 1024 / 1024:.2f} MB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="全量而非抽樣")
    ap.add_argument("--usage", action="store_true", help="只做顯示倍率盤點")
    a = ap.parse_args()

    if a.usage:
        report_usage()
        return 0

    names = SAMPLE
    if a.full:
        names = sorted(f for f in os.listdir(os.path.join(SITE, "assets", "fig"))
                       if f.endswith(".png"))
        print(f"全量 {len(names)} 張（method=6 會慢，請耐心）\n")
    measure(names)
    if not a.full:
        report_usage()
    return 0


if __name__ == "__main__":
    sys.exit(main())
