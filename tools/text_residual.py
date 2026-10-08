# -*- coding: utf-8 -*-
"""文字残差解剖：把「文字区误差」再拆成两类——
  ① 可修的：位置偏了（亚像素位移）/ 字重不对（墨量差）
  ② 不可修的：同一位置同一字重的栅格化差异（抗锯齿噪声底座）

对每个 TEXT 节点裁一个窗口，在 ±R 像素内搜索让差异最小的位移：
  - 最佳位移 ≠ 0 且残差显著下降 → 位置偏差（可修）
  - 对齐后墨量比 ≠ 1 → 字重/字号偏差（可修）
  - 对齐、墨量对了，仍有残差 → 栅格化噪声（天花板）

用法:
  python text_residual.py <tag> [<tag> …] [--R 2] [--top 8] [--sheet out.png]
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
    return (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])


def analyze(tag, R=2):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta.get(tag, {}).get("S") or 2.0)
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    shot = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
    H = min(ref.shape[0], shot.shape[0])
    W = min(ref.shape[1], shot.shape[1])
    ref, shot = ref[:H, :W], shot[:H, :W]
    Lref, Lshot = lum(ref), lum(shot)

    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []
    walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0

    rows = []
    for n in nodes:
        if n.get("visible") is False or n.get("type") != "TEXT":
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb or not (n.get("characters") or "").strip():
            continue
        x0 = int(round((bb["x"] - ox) * S))
        y0 = int(round((bb["y"] - oy) * S))
        x1 = int(round((bb["x"] - ox + bb["width"]) * S))
        y1 = int(round((bb["y"] - oy + bb["height"]) * S))
        pad = R + 2
        X0, Y0 = max(0, x0 - pad), max(0, y0 - pad)
        X1, Y1 = min(W, x1 + pad), min(H, y1 + pad)
        if X1 - X0 < 4 or Y1 - Y0 < 4:
            continue
        a = Lref[Y0:Y1, X0:X1]
        b = Lshot[Y0:Y1, X0:X1]
        h, w = a.shape
        best = None
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                sy0, sy1 = max(0, dy), min(h, h + dy)
                ty0, ty1 = max(0, -dy), min(h, h - dy)
                sx0, sx1 = max(0, dx), min(w, w + dx)
                tx0, tx1 = max(0, -dx), min(w, w - dx)
                aa = a[ty0:ty1, tx0:tx1]
                bbb = b[sy0:sy1, sx0:sx1]
                m = float(np.abs(aa - bbb).mean())
                if best is None or m < best[0]:
                    best = (m, dx, dy, aa, bbb)
        m0 = float(np.abs(a - b).mean())
        mbest, dx, dy, aa, bb2 = best
        ink_r = float((255.0 - aa).sum())
        ink_s = float((255.0 - bb2).sum())
        rows.append({
            "name": n.get("name"), "box": [x0, y0, x1 - x0, y1 - y0],
            "mae0": round(m0, 2), "mae_best": round(mbest, 2),
            "gain": round(m0 - mbest, 2), "dx": dx, "dy": dy,
            "ink_ratio": round(ink_s / ink_r, 4) if ink_r > 1 else None,
            "chars": (n.get("characters") or "")[:24].replace("\n", "⏎"),
            "fs": (n.get("style") or {}).get("fontSize"),
            "fw": (n.get("style") or {}).get("fontWeight"),
        })
    return {"tag": tag, "S": S, "rows": rows}


def summarize(res, top=8, verbose=True):
    rows = res["rows"]
    if not rows:
        return
    arr = np.array([[r["mae0"], r["mae_best"], r["dx"], r["dy"],
                     r["ink_ratio"] if r["ink_ratio"] else 1.0] for r in rows])
    m0, mb, dxs, dys, ink = arr.T
    n = len(rows)
    moved = int(((dxs != 0) | (dys != 0)).sum())
    print("=" * 88)
    print("%s   TEXT 节点 %d 个" % (res["tag"], n))
    print("  平均 MAE  %.2f  →  取最佳位移后 %.2f   （位移可解释 %.0f%%）"
          % (m0.mean(), mb.mean(), (1 - mb.mean() / max(m0.mean(), 1e-6)) * 100))
    print("  最佳位移分布: %s" % {})
    from collections import Counter
    print("    (dx,dy)  %s" % dict(Counter(zip(dxs.astype(int), dys.astype(int))).most_common(6)))
    print("    位移≠0 的占 %d/%d = %.0f%%" % (moved, n, moved / n * 100))
    print("  墨量比 中位 %.4f  均值 %.4f   （1.0=字重一致；>1 偏粗）"
          % (float(np.median(ink)), float(ink.mean())))
    print("  亚像素: |dx|>0 且 <1 无法在本尺度表达 → 看 below")
    bad = sorted(rows, key=lambda r: -r["mae_best"])[:top]
    print("  ── 最难对齐的 %d 条 ──" % len(bad))
    for r in bad:
        print("    mae %5.2f→%5.2f  d=(%d,%d) ink=%-6s %-4s/%s  %-14s %s"
              % (r["mae0"], r["mae_best"], r["dx"], r["dy"], r["ink_ratio"],
                 r["fs"], r["fw"], str(r["name"])[:14], r["chars"]))
    return bad


def sheet(pages, out, top=6):
    """每个页面取最差的 top 条，出「设计稿 / 实拍 / 差分」三联放大图。"""
    tiles = []
    for tag in pages:
        res = analyze(tag) if tag not in CACHE else CACHE[tag]
        rows = sorted(res["rows"], key=lambda r: -r["mae_best"])[:top]
        meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
        S = float(meta[tag]["S"])
        ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
        shot = Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB")
        for r in rows:
            x, y, w, h = r["box"]
            pad = 6
            box = (max(0, x - pad), max(0, y - pad), x + w + pad, y + h + pad)
            tiles.append((tag, r, ref.crop(box), shot.crop(box), S))
    if not tiles:
        return
    Z = 4
    maxw = max(t[2].width for t in tiles)
    rowh = max(t[2].height for t in tiles) * Z + 22
    W = maxw * Z * 3 + 30
    Hh = rowh * len(tiles)
    out_im = Image.new("RGB", (W, Hh), (250, 250, 252))
    dr = ImageDraw.Draw(out_im)
    y = 0
    for tag, r, a, b, S in tiles:
        z = Z
        if a.width * z > maxw * Z:
            z = maxw * Z / a.width
        aa = a.resize((int(a.width * z), int(a.height * z)), Image.NEAREST)
        bb = b.resize((int(b.width * z), int(b.height * z)), Image.NEAREST)
        dd = Image.fromarray(
            (np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16))
             .max(axis=2) * 3).clip(0, 255).astype(np.uint8)).convert("RGB")
        dd = dd.resize(aa.size, Image.NEAREST)
        out_im.paste(aa, (10, y + 20))
        out_im.paste(bb, (20 + aa.width, y + 20))
        out_im.paste(dd, (30 + aa.width * 2, y + 20))
        dr.text((10, y + 4), "%s  mae=%s→%s  d=(%d,%d) ink=%s  fs=%s/%s  %s"
                % (tag, r["mae0"], r["mae_best"], r["dx"], r["dy"],
                   r["ink_ratio"], r["fs"], r["fw"], r["chars"][:36]),
                fill=(20, 20, 20))
        y += rowh
    out_im.save(out)
    print("\n→ %s  (%d 条，左=設計稿 中=實拍 右=差分×3)" % (out, len(tiles)))


CACHE = {}

if __name__ == "__main__":
    a = sys.argv[1:]
    R = 2
    if "--R" in a:
        i = a.index("--R")
        R = int(a[i + 1])
        del a[i:i + 2]
    sheet_out = None
    if "--sheet" in a:
        i = a.index("--sheet")
        sheet_out = a[i + 1]
        del a[i:i + 2]
    top = 8
    if "--top" in a:
        i = a.index("--top")
        top = int(a[i + 1])
        del a[i:i + 2]
    pages = a or ["2597-9011", "942-251"]
    for t in pages:
        CACHE[t] = analyze(t, R)
        summarize(CACHE[t], top=top)
    if sheet_out:
        sheet(pages, sheet_out, top=min(top, 6))
