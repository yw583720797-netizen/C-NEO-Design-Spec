# -*- coding: utf-8 -*-
"""修復前 / 修復後 同頁像素對比（各自與設計稿算 MAE）。

不像以前那樣把舊產物覆蓋進 site/（沙箱會把檔案寫成一片 NUL），
這裡改用影子站點：CNEO_SITE 指向 _qa/site_before/index.html 截「修復前」，
默認站點截「修復後」。真實 site/ 全程只讀。

用法:
  python tools/ab_pages.py 2597-9011 942-251 ...
  python tools/ab_pages.py --all        # 全部 34 頁（很慢）
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

import refscale          # 同目錄；倍率與 css 尺寸的唯一來源（見 refscale.py 檔頭）

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PY = sys.executable
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
AB = os.path.join(ROOT, "_qa", "ab")
SHADOW = os.path.join(ROOT, "_qa", "site_before", "index.html")


def ref_info(tag):
    mp = os.path.join(REFS, "_meta.json")
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    S = None
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            S = float(m[tag]["S"])
    if not S:
        S = ref.size[0] / 1920.0
    W, H = refscale.css_size(tag, ref, S)
    return ref, S, W, H


def shoot(tag, w, h, S, out, shadow=False):
    if os.path.exists(out):
        os.replace(out, out + ".old")
    env = dict(os.environ)
    if shadow:
        env["CNEO_SITE"] = SHADOW
    else:
        env.pop("CNEO_SITE", None)
    subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"),
                    tag, str(w), str(h), out, "%.4f" % S, "9000"],
                   cwd=ROOT, env=env, capture_output=True, timeout=300)
    return os.path.exists(out) and os.path.getsize(out) > 0


def mae(ref, path):
    cur = Image.open(path).convert("RGB")
    cw = min(cur.size[0], ref.size[0])
    ch = min(cur.size[1], ref.size[1])
    a = np.asarray(ref.crop((0, 0, cw, ch)), dtype=np.int16)
    b = np.asarray(cur.crop((0, 0, cw, ch)), dtype=np.int16)
    return float(np.abs(a - b).max(axis=2).mean())


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    if args[0] == "--all":
        tags = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, ".figma", "raw", "frames"))
                      if f.endswith(".json"))
    else:
        tags = args
    os.makedirs(AB, exist_ok=True)
    rows = []
    for tag in tags:
        try:
            ref, S, W, H = ref_info(tag)
        except OSError:
            print("跳過（缺參考圖）:", tag)
            continue
        pb = os.path.join(AB, "%s_before.png" % tag)
        pa = os.path.join(AB, "%s_after.png" % tag)
        okb = shoot(tag, W, H, S, pb, shadow=True)
        oka = shoot(tag, W, H, S, pa, shadow=False)
        if not (okb and oka):
            print("%-12s 截圖失敗 before=%s after=%s" % (tag, okb, oka))
            continue
        mb, ma = mae(ref, pb), mae(ref, pa)
        rows.append((tag, mb, ma, mb - ma))
        print("%-12s 修復前 MAE=%7.3f   修復後 MAE=%7.3f   變化=%+.3f   %s"
              % (tag, mb, ma, mb - ma, "變準" if ma < mb else ("不變" if ma == mb else "變差")))
    if rows:
        print()
        print("=" * 74)
        print("共 %d 頁   修復前均值 %.3f → 修復後均值 %.3f   平均改善 %+.3f"
              % (len(rows), sum(r[1] for r in rows) / len(rows),
                 sum(r[2] for r in rows) / len(rows),
                 sum(r[3] for r in rows) / len(rows)))
        better = sum(1 for r in rows if r[2] < r[1])
        worse = sum(1 for r in rows if r[2] > r[1])
        print("變準 %d 頁 / 不變 %d 頁 / 變差 %d 頁" % (better, len(rows) - better - worse, worse))
        json.dump([{"tag": t, "before": b, "after": a} for t, b, a, _ in rows],
                  open(os.path.join(AB, "ab_result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
