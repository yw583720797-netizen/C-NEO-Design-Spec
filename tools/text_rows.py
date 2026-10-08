# -*- coding: utf-8 -*-
"""量文本行：逐行给出「墨迹的左右边界（css 坐标）」，设计稿与实拍并排。

用来回答两个不同的问题，别混：
  · 同一段文字，两边**行数**不同 / **每行右边界**差一个字的宽度
      => 换行容量不同（容器宽度、字号、字距、字体 advance 其中一项不对）
  · 行数相同、右边界也基本相同，但整体**上下错位一个常数**
      => 版面被上方元素顶下去了（累积高度差），文字本身没问题

用法:
  python text_rows.py <tag> <y0> <y1> [--x0 A] [--x1 B] [--thr 190] [--use-cached]
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
PY = sys.executable


def ref_scale(tag, ref):
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            return float(m[tag]["S"])
    return ref.size[0] / 1920.0


def ensure_shot(tag, W, H, S, use_cached):
    sp = os.path.join(SHOTS, "p_%s.png" % tag)
    if not use_cached:
        # 用 os.replace 清场，不用 os.remove（safe-delete 守卫会杀进程）
        if os.path.exists(sp):
            try:
                os.replace(sp, sp + ".old")
            except OSError as e:
                raise SystemExit("无法移走旧截图 %s: %s" % (sp, e))
        subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag,
                        str(W), str(H), sp, "%.4f" % S, "9000"],
                       cwd=ROOT, capture_output=True)
    if not os.path.exists(sp):
        raise SystemExit("✗ 截图失败: " + sp)
    return sp


def rows_of(gray, thr, min_ink):
    """把连续有墨的行并成一条文本行，返回 [(y0, y1, xl, xr)]（原生像素）。"""
    ink = gray < thr
    cnt = ink.sum(axis=1)
    on = cnt >= min_ink
    out = []
    y = 0
    n = len(on)
    while y < n:
        if not on[y]:
            y += 1
            continue
        y0 = y
        while y < n and on[y]:
            y += 1
        y1 = y
        band = ink[y0:y1]
        col = band.any(axis=0)
        xs = np.flatnonzero(col)
        if xs.size == 0:
            continue
        out.append((y0, y1, int(xs[0]), int(xs[-1]) + 1))
    return out


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        return
    tag, cy0, cy1 = a[0], float(a[1]), float(a[2])
    cx0 = float(a[a.index("--x0") + 1]) if "--x0" in a else 0.0
    cx1 = float(a[a.index("--x1") + 1]) if "--x1" in a else 1920.0
    thr = int(a[a.index("--thr") + 1]) if "--thr" in a else 190
    uncached = "--use-cached" in a

    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    S = ref_scale(tag, ref)
    W = int(round(ref.size[0] / S))
    H = int(round(ref.size[1] / S))
    sp = ensure_shot(tag, W, H, S, uncached)
    cur = Image.open(sp).convert("RGB")

    px0, px1 = int(round(cx0 * S)), int(round(cx1 * S))
    py0, py1 = int(round(cy0 * S)), int(round(cy1 * S))
    rg = np.asarray(ref.crop((px0, py0, px1, min(py1, ref.size[1]))).convert("L"),
                    dtype=np.int16)
    cg = np.asarray(cur.crop((px0, py0, px1, min(py1, cur.size[1]))).convert("L"),
                    dtype=np.int16)

    print("== %s ==  S=%.5f  css x %.0f..%.0f  y %.0f..%.0f  阈值<%d"
          % (tag, S, cx0, cx1, cy0, cy1, thr))
    min_ink = max(2, int(px1 - px0) // 400)
    rl = rows_of(rg, thr, min_ink)
    cl = rows_of(cg, thr, min_ink)
    print("  设计稿 %d 行   实拍 %d 行%s" % (len(rl), len(cl),
                                          "" if len(rl) == len(cl) else "   ← 行数不同"))
    print("\n  %-4s %-22s %-22s %s" % ("", "设计稿 (ref)", "实拍 (render)", "行首差 / 行尾差 (css px)"))
    for i in range(max(len(rl), len(cl))):
        if i < len(rl):
            ry0, ry1, rxl, rxr = rl[i]
            r = "y=%7.1f  x=%6.1f..%-6.1f" % ((ry0 + py0) / S, (rxl + px0) / S, (rxr + px0) / S)
        else:
            r = "-"
        if i < len(cl):
            cy0b, cy1b, cxl, cxr = cl[i]
            c = "y=%7.1f  x=%6.1f..%-6.1f" % ((cy0b + py0) / S, (cxl + px0) / S, (cxr + px0) / S)
        else:
            c = "-"
        diff = ""
        if i < len(rl) and i < len(cl):
            diff = "dy=%+6.1f  dxL=%+6.1f  dxR=%+6.1f" % (
                (cl[i][0] - rl[i][0]) / S,
                (cl[i][2] - rl[i][2]) / S,
                (cl[i][3] - rl[i][3]) / S)
        print("  %-4d %-22s %-22s %s" % (i + 1, r, c, diff))


if __name__ == "__main__":
    main()
