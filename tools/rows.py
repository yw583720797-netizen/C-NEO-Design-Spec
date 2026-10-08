"""行剖面：定位内容列中各文本/元素的 y 区段
用法: python rows.py <ref|cur> [x0] [x1] [thresh]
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


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "cur"
    x0 = int(sys.argv[2]) if len(sys.argv) > 2 else 360
    x1 = int(sys.argv[3]) if len(sys.argv) > 3 else 1560
    th = int(sys.argv[4]) if len(sys.argv) > 4 else 120
    a = load(mode)[:, x0:x1]
    lum = a.mean(axis=2)
    dark = (lum < th).sum(axis=1)
    bands = []
    cur = None
    for y in range(PAGE_H):
        if dark[y] > 2:
            if cur is None:
                cur = [y, y]
            else:
                cur[1] = y
        else:
            if cur and (y - cur[1]) > 6:
                bands.append(tuple(cur))
                cur = None
    if cur:
        bands.append(tuple(cur))
    print(f"mode={mode} x={x0}..{x1} thresh<{th}  共 {len(bands)} 個帶")
    for b in bands:
        print(f"  y {b[0]:>5} .. {b[1]:>5}   h={b[1]-b[0]+1}")


if __name__ == "__main__":
    main()
