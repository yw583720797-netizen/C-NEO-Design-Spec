# -*- coding: utf-8 -*-
"""subpix_reg.py —— 用「行的墨量投影互相關 + 拋物線細化」量出文字帶的**亞像素**垂直偏移。

為什麼不能用 `transform` 探：Chrome 對圖層位移會**量化到整數設備像素**
（實測 S=2.0 時 +0.25 與 +0.5 同效、+0.75 與 +1.0 同效；S=1.7039 時
+0.29 無效、+0.59 全效、+0.88 同 +0.59 —— 即有效位移 = round(Δcss × S) 設備像素）。
所以真正的偏移是亞設備像素的連續量，只能從圖上直接量。

做法：
  1. 取該節點的墨跡垂直投影（每列「背景−亮度」之和）作為 1D 訊號；
  2. 對 ref/shot 兩條訊號做互相關，取峰值；
  3. 拋物線擬合峰值 ± 1 求亞像素極值 → 位移（native px）；
  4. 除以 S 得 CSS px。

用法: python tools/subpix_reg.py <tag> [<tag> …] [--fs 16 --fw 400] [--minh 10]
"""
import json
import os
import sys
from collections import defaultdict

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def profile(L):
    bg = np.percentile(L, 92)
    return np.maximum(bg - L, 0).sum(axis=1)


def shift_of(pr, ps, rng=4):
    """回傳 ref 訊號相對 shot 訊號的位移（native px）；即把 shot 移動 +d 才對齊 ref。"""
    n = len(pr)
    best = None
    vals = {}
    for d in range(-rng, rng + 1):
        if d >= 0:
            a, b = pr[d:], ps[:n - d]
        else:
            a, b = pr[:n + d], ps[-d:]
        if len(a) < 8:
            continue
        a = a - a.mean(); b = b - b.mean()
        den = (np.linalg.norm(a) * np.linalg.norm(b))
        c = float((a * b).sum() / den) if den else -1
        vals[d] = c
        if best is None or c > best[1]:
            best = (d, c)
    d0, c0 = best
    if d0 - 1 in vals and d0 + 1 in vals:
        ym, y0, yp = vals[d0 - 1], c0, vals[d0 + 1]
        den = (ym - 2 * y0 + yp)
        if abs(den) > 1e-12:
            frac = 0.5 * (ym - yp) / den
            if abs(frac) <= 1:
                return d0 + frac, c0
    return float(d0), c0


def main():
    a = sys.argv[1:]
    tags = [x for x in a if not x.startswith("--")]
    fs = float(a[a.index("--fs") + 1]) if "--fs" in a else None
    fw = int(float(a[a.index("--fw") + 1])) if "--fw" in a else None
    minh = int(a[a.index("--minh") + 1]) if "--minh" in a else 10
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))

    for tag in tags:
        S = float(meta[tag]["S"])
        ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
        sh = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
        H = min(ref.shape[0], sh.shape[0]); W = min(ref.shape[1], sh.shape[1])
        Lr, Ls = lum(ref[:H, :W]), lum(sh[:H, :W])
        d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        nodes = []; walk(doc, nodes)
        rb = doc.get("absoluteBoundingBox") or {}
        ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0
        rows = []
        for n in nodes:
            if n.get("visible") is False or n.get("type") != "TEXT":
                continue
            bb = n.get("absoluteBoundingBox"); ch = (n.get("characters") or "")
            if not bb or not ch.strip():
                continue
            st = n.get("style") or {}
            if fs is not None and st.get("fontSize") != fs:
                continue
            if fw is not None and st.get("fontWeight") != fw:
                continue
            x0 = max(0, int(round((bb["x"] - ox) * S))); y0 = max(0, int(round((bb["y"] - oy) * S)))
            x1 = min(W, int(round((bb["x"] - ox + bb["width"]) * S)))
            y1 = min(H, int(round((bb["y"] - oy + bb["height"]) * S)))
            if x1 - x0 < 20 or y1 - y0 < minh:
                continue
            pr = profile(Lr[y0:y1, x0:x1]); ps = profile(Ls[y0:y1, x0:x1])
            if pr.max() <= 1 or ps.max() <= 1:
                continue
            sh_px, c = shift_of(pr, ps)
            rows.append((sh_px / S, sh_px, c, st.get("fontSize"), st.get("fontWeight"),
                         round(float(st.get("lineHeightPx") or 0), 1)))
        if not rows:
            print("%s  無符合樣本" % tag)
            continue
        v = np.array([r[0] for r in rows], float)
        print("%-12s S=%.4f  n=%3d  Δy 中位=%+.3f 均值=%+.3f σ=%.3f CSS px  (=1 設備像素 %.4f)"
              % (tag, S, len(rows), np.median(v), v.mean(), v.std(), 1.0 / S))
        g = defaultdict(list)
        for r in rows:
            g[(r[3], r[4], r[5])].append(r[0])
        for k in sorted(g, key=lambda k: -len(g[k]))[:5]:
            vv = np.array(g[k], float)
            print("      fs=%-5g fw=%-4s lh=%-6g n=%3d  Δy 中位=%+.3f"
                  % (k[0], k[1], k[2], len(vv), np.median(vv)))


if __name__ == "__main__":
    main()
