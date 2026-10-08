# -*- coding: utf-8 -*-
"""圓角探針：量「設計稿的圓角」與「產物圓角」在同一角落的**次像素邊緣輪廓差**。

動機：Figma 的 `cornerSmoothing>0` 是 iOS 式超橢圓（squircle），CSS 的
`border-radius` 是正圓。半徑越大、差得越明顯。本工具不解釋，只量：
對每個帶圓角的節點，取左上角那個 r×r 方塊，逐行找形狀的左邊界（次像素），
把「設計稿邊界」與「實拍邊界」逐行相減，報最大/平均偏差與方向。

用法:
  python corner_probe.py <tag> [--rmin 8] [--top 12] [--sheet out.png]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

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


def left_edge(L, y0, y1, x0, x1):
    """在每一行里用「强度跨越 50% 阈值」的线性插值找形状左边界（次像素）。"""
    band = L[y0:y1, x0:x1]
    if band.size == 0:
        return None
    lo, hi = float(np.percentile(band, 3)), float(np.percentile(band, 97))
    if hi - lo < 2.0:
        return None                       # 对比度太低，量不准
    mid = (lo + hi) / 2.0
    out = []
    for i in range(band.shape[0]):
        row = band[i]
        # 形状是「亮」的一侧（多數卡片/胶囊是白底或浅色底）
        idx = np.nonzero(row >= mid)[0]
        if len(idx) == 0 or idx[0] == 0:
            out.append(np.nan)
            continue
        j = idx[0]
        a, b = row[j - 1], row[j]
        t = (mid - a) / (b - a) if b != a else 0.0
        out.append(j - 1 + t)
    return np.array(out, dtype=float)


def probe(tag, rmin=8.0, smin=0.5, top=12, sheet=None):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    shot = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
    H = min(ref.shape[0], shot.shape[0]); W = min(ref.shape[1], shot.shape[1])
    Lr, Ls = lum(ref[:H, :W]), lum(shot[:H, :W])

    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []
    walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0

    rows = []
    for n in nodes:
        if n.get("visible") is False:
            continue
        sm = n.get("cornerSmoothing") or 0
        r = n.get("cornerRadius")
        if not r or sm < smin or r < rmin:
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb or bb["width"] < r * 2 + 4 or bb["height"] < r * 2 + 4:
            continue
        if not (n.get("fills") or []):
            continue
        x0 = int(round((bb["x"] - ox) * S)); y0 = int(round((bb["y"] - oy) * S))
        x1 = int(round((bb["x"] - ox + bb["width"]) * S))
        y1 = int(round((bb["y"] - oy + bb["height"]) * S))
        if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H):
            continue
        # 左上角 r×r 方块，留 3px 外扩给边界搜索
        rr = int(round(r * S))
        bx0, by0 = max(0, x0 - 3), max(0, y0 - 3)
        bx1, by1 = min(W, x0 + rr + 2), min(H, y0 + rr + 2)
        # 逐行取「形状内部向外的第一段」：只取上行 10%~95% 的行（避開端點奇異）
        a0 = by0 + int((by1 - by0) * 0.08)
        a1 = by0 + int((by1 - by0) * 0.96)
        if a1 - a0 < 4:
            continue
        er = left_edge(Lr, a0, a1, bx0, bx1)
        es = left_edge(Ls, a0, a1, bx0, bx1)
        if er is None or es is None:
            continue
        good = ~(np.isnan(er) | np.isnan(es))
        if good.sum() < 4:
            continue
        dd = es[good] - er[good]                 # >0 = 產物邊界更靠右（形狀更小/更方）
        rows.append({
            "name": n.get("name"), "r": r, "smooth": sm,
            "type": n.get("type"),
            "redge_max": float(dd.max()), "redge_mean": float(dd.mean()),
            "redge_abs": float(np.abs(dd).mean()),
            "mae": float(np.abs(Lr[a0:a1, bx0:bx1] - Ls[a0:a1, bx0:bx1]).mean()),
            "box": [x0, y0, x1 - x0, y1 - y0],
        })
    rows.sort(key=lambda r: -r["redge_abs"])
    print("=" * 92)
    print("%s  帶圓角且 smoothing≥%.1f 的節點 %d 個  (S=%.3f)" % (tag, smin, len(rows), S))
    print("  邊界偏差以 ref 像素計（÷%.2f = CSS px）；>0 表示產物邊界更靠內（形狀偏小）" % S)
    print("%-14s %6s %6s %9s %9s %8s" % ("節點", "r", "smooth", "最大偏差", "平均絕對", "區域MAE"))
    for r in rows[:top]:
        print("%-14s %6.1f %6.2f %9.2f %9.2f %8.2f"
              % (str(r["name"])[:14], r["r"], r["smooth"], r["redge_max"],
                 r["redge_abs"], r["mae"]))
    if rows:
        v = np.array([[r["redge_abs"], r["redge_max"]] for r in rows])
        print("  —— 全部 %d 個：平均絕對偏差 %.2f ref px (%.2f CSS px)，最大 %.2f ref px"
              % (len(rows), v[:, 0].mean(), v[:, 0].mean() / S, v[:, 1].max()))

    if sheet and rows:
        Z = 8
        tiles = []
        for r in rows[:6]:
            x, y, w, h = r["box"]
            rr = int(round(r["r"] * S))
            box = (x - 2, y - 2, x + rr + 4, y + rr + 4)
            tiles.append((r, Image.open(os.path.join(REFS, tag + ".png")).convert("RGB").crop(box),
                          Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB").crop(box)))
        tw = max(t[1].width for t in tiles) * Z
        th = max(t[1].height for t in tiles) * Z
        im = Image.new("RGB", (tw * 2 + 30, (th + 20) * len(tiles)), (250, 250, 252))
        dr = ImageDraw.Draw(im)
        yy = 0
        for r, a, b in tiles:
            aa = a.resize((a.width * Z, a.height * Z), Image.NEAREST)
            bb2 = b.resize((b.width * Z, b.height * Z), Image.NEAREST)
            im.paste(aa, (10, yy + 18)); im.paste(bb2, (tw + 20, yy + 18))
            dr.text((10, yy + 3), "%s r=%.1f smooth=%.2f  平均偏差 %.2fref px (%.2fcss)"
                    % (str(r["name"])[:18], r["r"], r["smooth"], r["redge_abs"],
                       r["redge_abs"] / S), fill=(20, 20, 20))
            yy += th + 20
        im.save(sheet)
        print("→ %s  (左=設計稿 右=實拍，左上角 %d× 放大)" % (sheet, Z))
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    tag = a[0]
    rmin = 8.0
    if "--rmin" in a:
        rmin = float(a[a.index("--rmin") + 1])
    top = 12
    if "--top" in a:
        top = int(a[a.index("--top") + 1])
    sh = None
    if "--sheet" in a:
        sh = a[a.index("--sheet") + 1]
    probe(tag, rmin=rmin, top=top, sheet=sh)
