#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""盘點「整站打包成自包含单文件 HTML」的體積賬。

背景：站點是 hash 路由 SPA，零 fetch/XHR（頁面數據走 <script src> 注入），
所以單文件化 = 把 css / js / pages / fonts / 圖片全部內聯。圖片是唯一大頭。
站點源圖是 **2× 超採樣**（顯示寬 ÷ 源像素寬 中位數 0.50×），所以「降到 1×」
是一條很自然的省體積路線，但要先知道它換來多少 MB。

本腳本量：
  * 真正被引用的素材集（pages/index/css/js 全部掃一遍）—— 沒被引用的不算進包
  * 各方案的合計體積，以及 base64 內聯後的膨脹（×4/3）

  python tools/bundle_size_probe.py            # 全量（並行，約 2~4 分鐘）
  python tools/bundle_size_probe.py --jobs 8
"""
import argparse
import io
import os
import re
import sys
from collections import defaultdict
from multiprocessing import Pool

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

RE_REF = re.compile(r"assets/(?:fig|img|gif|fonts)/[A-Za-z0-9._\-]+")
IMG_RE = re.compile(r"<img[^>]*>")
SRC_RE = re.compile(r'src="(assets/(?:fig|img|gif)/[^"]+)"')
W_RE = re.compile(r"width:(\d+(?:\.\d+)?)px")

# 量測檔位：(標籤, 縮放, 編碼參數)
MODES = [
    ("2x 無損", 1.0, dict(lossless=True, method=6, exact=True)),
    ("2x q95", 1.0, dict(quality=95, method=6)),
    ("2x q90", 1.0, dict(quality=90, method=6)),
    ("1x 無損", 0.5, dict(lossless=True, method=6, exact=True)),
    ("1x q95", 0.5, dict(quality=95, method=6)),
    ("1x q90", 0.5, dict(quality=90, method=6)),
]


def collect_refs():
    """掃全站，返回 (被引用的相對路徑集合, {rel: 最大顯示寬}）。"""
    refs = set()
    disp = {}

    def eat(text, unescape=False):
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
                cur = disp.get(sm.group(1), 0.0)
                disp[sm.group(1)] = max(cur, float(wm.group(1)))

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
        key = os.path.relpath(p, SITE).replace(os.sep, "/")
        eat(s, unescape=key.startswith("assets/pages/"))
    return refs, disp


def measure_one(args):
    rel, factor = args
    p = os.path.join(SITE, rel)
    try:
        im = Image.open(p)
    except Exception as e:
        return rel, None, str(e)
    mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
    src = im.convert(mode)
    orig = os.path.getsize(p)
    out = {"rel": rel, "orig": orig, "size": src.size, "mode": mode}
    for label, sc, kw in MODES:
        if sc == 1.0:
            work = src
        else:
            w = max(1, int(round(src.width * sc)))
            h = max(1, int(round(src.height * sc)))
            work = src.resize((w, h), Image.LANCZOS)
        b = io.BytesIO()
        try:
            work.save(b, "WEBP", **kw)
        except Exception:
            out[label] = None
            continue
        out[label] = b.tell()
    return rel, out, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()

    refs, disp = collect_refs()
    print(f"掃到被引用的素材路徑 {len(refs)} 條（含字體等非圖片）\n")

    imgs = sorted(r for r in refs
                  if r.lower().endswith((".png", ".jpg", ".jpeg")))
    others = sorted(r for r in refs if r not in set(imgs))
    others_bytes = sum(os.path.getsize(os.path.join(SITE, r))
                       for r in others if os.path.exists(os.path.join(SITE, r)))

    # 站上實際存在、但完全沒被引用的圖（可從包裡剔掉）
    on_disk = set()
    for sub in ("assets/fig", "assets/img", "assets/gif"):
        d = os.path.join(SITE, sub)
        if os.path.isdir(d):
            on_disk |= {f"assets/{sub.split('/')[-1]}/{f}"
                        for f in os.listdir(d)
                        if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))}
    unused = sorted(on_disk - refs)
    unused_bytes = sum(os.path.getsize(os.path.join(SITE, r)) for r in unused)

    print(f"圖片：被引用 {len(imgs)} 張；其他素材（字體/gif）{len(others)} 個 "
          f"{others_bytes / 1024 / 1024:.2f} MB")
    print(f"未被引用（可剔除）{len(unused)} 張 {unused_bytes / 1024 / 1024:.2f} MB")
    if unused:
        for r in unused[:10]:
            print(f"    - {r}")
        if len(unused) > 10:
            print(f"    … 另 {len(unused) - 10} 張")

    # 顯示寬覆蓋率
    known = [r for r in imgs if r in disp and disp[r] > 0]
    print(f"\n有量到顯示寬的圖片：{len(known)}/{len(imgs)}")

    print(f"\n量測中（{len(imgs)} 張 × {len(MODES)} 檔位，jobs={a.jobs}）…")
    tasks = [(r, 1.0) for r in imgs]
    agg = defaultdict(int)
    orig_total = 0
    rows = []
    with Pool(a.jobs) as pool:
        for rel, out, err in pool.imap_unordered(measure_one, tasks, chunksize=4):
            if out is None:
                print(f"  ! {rel}: {err}")
                continue
            orig_total += out["orig"]
            for label, _, _ in MODES:
                if out.get(label):
                    agg[label] += out[label]
            rows.append(out)

    print(f"\n{'=' * 78}")
    print(f"圖片原檔（PNG/JPG）合計        {orig_total / 1024 / 1024:8.1f} MB")
    print(f"{'=' * 78}")
    print(f"{'方案':<12}{'WebP 體積':>12}{'base64 後':>13}{'佔原檔':>9}{'整包估算*':>12}")
    for label, _, _ in MODES:
        sz = agg[label]
        b64 = sz * 4 / 3
        whole = b64 + others_bytes + 2.0 * 1024 * 1024  # 代碼+字體約 2MB
        print(f"{label:<12}{sz / 1024 / 1024:9.1f} MB{b64 / 1024 / 1024:10.1f} MB"
              f"{100.0 * sz / orig_total:8.1f}%{whole / 1024 / 1024:9.1f} MB")
    print("\n* 整包估算 = base64(圖片) + 其他素材 + 約 2 MB（html/css/js/pages 內聯）")
    print("  注意 fonts 是要 base64 進 CSS 的，實際再加約 1.2 MB × 4/3")

    # 最肥的几张
    rows.sort(key=lambda r: -r.get("2x 無損", 0))
    print(f"\n=== 最肥的 12 張（2x 無損 → 1x 無損）===")
    for r in rows[:12]:
        sub = next((k for k in ("assets/fig/", "assets/img/", "assets/gif/")
                    if k in r["rel"]), "")
        nm = r["rel"].replace(sub, "")
        print(f"  {nm:<26}{str(r['size']):>13}  "
              f"{r['2x 無損'] / 1024:8.0f}K → {r['1x 無損'] / 1024:7.0f}K")
    return 0


if __name__ == "__main__":
    sys.exit(main())
