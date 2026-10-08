"""文本包围盒对比：在指定区域内分别求 ref / cur 的深色像素行带与每带 x 起止
用法: python textbbox.py <x0> <y0> <w> <h> [thresh] [mingap]
输出每个行带的 y0..y1 与 x0..x1，便于精确对齐文本位置。
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGE_W, PAGE_H = 1920, 6860


def load(mode):
    if mode == "ref":
        im = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
        im = im.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    else:
        im = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
    return np.asarray(im, dtype=np.int16)


def bands(mask, mingap):
    out = []
    cur = None
    for y in range(mask.shape[0]):
        if mask[y].sum() > 2:
            if cur is None:
                cur = [y, y]
            else:
                cur[1] = y
        else:
            if cur and (y - cur[1]) > mingap:
                out.append(tuple(cur))
                cur = None
    if cur:
        out.append(tuple(cur))
    return out


def main():
    x0, y0, w, h = (int(float(v)) for v in sys.argv[1:5])
    th = int(sys.argv[5]) if len(sys.argv) > 5 else 140
    mingap = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    print(f"region x={x0}..{x0+w-1} y={y0}..{y0+h-1}  thresh<{th}")
    for mode in ("ref", "cur"):
        a = load(mode)[y0:y0 + h, x0:x0 + w]
        lum = a.mean(axis=2)
        m = lum < th
        print(f"--- {mode} ---")
        for (b0, b1) in bands(m, mingap):
            seg = m[b0:b1 + 1]
            cols = np.where(seg.any(axis=0))[0]
            print(f"  y {y0+b0:>5} .. {y0+b1:>5} (h={b1-b0+1:>3})   x {x0+cols.min():>5} .. {x0+cols.max():>5}")


if __name__ == "__main__":
    main()
