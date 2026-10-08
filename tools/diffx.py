"""指定纵向区段内，按 x 分列统计差异热点
用法: python diffx.py <y0> <y1> [band] [topn]
输出：把 1920 宽切成 band 宽的列条，列出差异最大的若干个列条及其 y 子区间
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGE_W, PAGE_H = 1920, 6860


def load():
    ref = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
    ref = ref.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    cur = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
    return np.asarray(ref, dtype=np.int16), np.asarray(cur, dtype=np.int16)


def main():
    y0 = int(sys.argv[1])
    y1 = int(sys.argv[2])
    band = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    topn = int(sys.argv[4]) if len(sys.argv) > 4 else 25
    ref, cur = load()
    d = np.abs(ref - cur).max(axis=2)[y0:y1]
    print(f"区段 y={y0}..{y1}  平均 {d.mean():.2f}")
    cols = []
    for x in range(0, PAGE_W, band):
        seg = d[:, x:x + band]
        if seg.size:
            cols.append((seg.mean(), x))
    cols.sort(reverse=True)
    print(f"差异最大的 {topn} 个 {band}px 列条:")
    for m, x in cols[:topn]:
        seg = d[:, x:x + band]
        rows = [(seg[i:i + 10].mean(), y0 + i) for i in range(0, seg.shape[0], 10)]
        rows.sort(reverse=True)
        hot = " ".join(f"y{y}({v:.0f})" for v, y in rows[:3])
        print(f"  x={x:>5}  mean={m:7.2f}   热点 {hot}")


if __name__ == "__main__":
    main()
