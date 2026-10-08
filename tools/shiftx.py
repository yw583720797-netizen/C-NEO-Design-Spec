"""局部水平偏移检测：在给定文本行上分窗口找出 ref 与 cur 的最佳水平位移
用法: python shiftx.py <x0> <x1> <y0> <y1> [win] [maxdx]
若位移随 x 线性增长 => 字距/字宽不一致；若恒定 => 整体位移。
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
    return np.asarray(im, dtype=np.float32).mean(axis=2)


def main():
    x0, x1, y0, y1 = (int(float(v)) for v in sys.argv[1:5])
    win = int(sys.argv[5]) if len(sys.argv) > 5 else 80
    maxdx = int(sys.argv[6]) if len(sys.argv) > 6 else 6
    ref = load("ref")[y0:y1]
    cur = load("cur")[y0:y1]
    print(f"x={x0}..{x1} y={y0}..{y1} win={win} maxdx={maxdx}")
    print("  窗口起点   最佳dx   最小平均差")
    for xs in range(x0, x1, win):
        r = ref[:, xs:xs + win]
        best = None
        for dx in range(-maxdx, maxdx + 1):
            c = cur[:, max(0, xs + dx):xs + win + dx]
            if c.shape[1] != win:
                continue
            v = np.abs(r - c).mean()
            if best is None or v < best[1]:
                best = (dx, v)
        if best:
            print(f"  x={xs:>5}    {best[0]:+3d}     {best[1]:6.2f}")


if __name__ == "__main__":
    main()
