"""高分辨率像素比对：渲染图 (3064 宽) vs Figma 原生导出 (3064 宽)
用法:
  python diff_hi.py              # 总体差异 + 热点列条
  python diff_hi.py <y0> <y1>    # 只看某纵向区段
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REF = os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")
CUR = os.path.join(ROOT, ".figma", "shots", "render@hi.png")
OUTDIR = os.path.join(ROOT, ".figma", "diff")
os.makedirs(OUTDIR, exist_ok=True)


def load():
    ref = Image.open(REF).convert("RGB")
    cur = Image.open(CUR).convert("RGB")
    if cur.size != ref.size:
        print(f"! 尺寸不一致 ref={ref.size} cur={cur.size} → 以 ref 为准重采样渲染图")
        cur = cur.resize(ref.size, Image.LANCZOS)
    return np.asarray(ref, dtype=np.int16), np.asarray(cur, dtype=np.int16), ref.size


def main():
    ref, cur, (W, H) = load()
    d = np.abs(ref - cur).max(axis=2)
    total = d.size
    print(f"画布 {W}x{H} (scale = {W/1920:.5f})")
    print(f"平均绝对差 : {d.mean():.2f}")
    for t in (8, 16, 32, 48):
        print(f"  >{t:>2} 的像素: {100.0*(d>t).sum()/total:6.2f}%   ({int((d>t).sum())} px)")

    y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else H
    sub = d[y0:y1]
    print(f"\n区段 y={y0}..{y1}  平均差 {sub.mean():.2f}  >32 比例 {100.0*(sub>32).mean():.2f}%")

    band = 64
    print(f"\n逐 {band}px 行的平均差（只列 >6 的，按 1x 坐标换算显示）:")
    rows = []
    for y in range(y0, y1, band):
        seg = d[y:y + band]
        if seg.size:
            m = seg.mean()
            if m > 6:
                rows.append((m, y))
    rows.sort(reverse=True)
    for m, y in rows[:40]:
        print(f"   y1x={y/ (W/1920):>7.0f}  (px {y:>6})  {m:7.2f}   >32:{100.0*(d[y:y+band]>32).mean():5.1f}%")

    heat = np.zeros((H, W, 3), dtype=np.uint8)
    heat[..., 0] = np.clip(d * 3, 0, 255)
    Image.fromarray(heat).resize((W // 4, H // 4), Image.LANCZOS).save(os.path.join(OUTDIR, "heatmap_hi.png"))
    print("\n热区图:", os.path.join(OUTDIR, "heatmap_hi.png"))


if __name__ == "__main__":
    main()
