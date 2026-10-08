"""像素比对：渲染截图 vs Figma 参考图
用法:
  python diff.py                 # 输出总体差异 + 热区清单
  python diff.py <y0> <y1>       # 只看某纵向区段
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REF = os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")
CUR = os.path.join(ROOT, ".figma", "shots", "render.png")
OUTDIR = os.path.join(ROOT, ".figma", "diff")
PAGE_W, PAGE_H = 1920, 6860
os.makedirs(OUTDIR, exist_ok=True)


def load():
    ref = Image.open(REF).convert("RGB").resize((PAGE_W, PAGE_H), Image.LANCZOS)
    cur = Image.open(CUR).convert("RGB")
    if cur.size != (PAGE_W, PAGE_H):
        print("!! 渲染尺寸", cur.size, "≠ 目標", (PAGE_W, PAGE_H))
        canvas = Image.new("RGB", (PAGE_W, PAGE_H), (249, 249, 251))
        canvas.paste(cur, (0, 0))
        cur = canvas
    return np.asarray(ref, dtype=np.int16), np.asarray(cur, dtype=np.int16)


def main():
    ref, cur = load()
    d = np.abs(ref - cur).max(axis=2)
    total = d.size
    print(f"平均絕對差 : {d.mean():.2f}")
    for t in (8, 16, 32, 48):
        print(f"  >{t:>2} 的像素: {100.0*(d>t).sum()/total:6.2f}%   ({int((d>t).sum())} px)")

    y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    y1 = int(sys.argv[2]) if len(sys.argv) > 2 else PAGE_H
    sub = d[y0:y1]
    print(f"\n區段 y={y0}..{y1}  平均差 {sub.mean():.2f}  >32 比例 {100.0*(sub>32).mean():.2f}%")

    # 每 40px 一行的差异，定位问题区
    print("\n逐 40px 行的平均差（只列 >6 的）:")
    rows = []
    for y in range(y0, y1, 40):
        seg = d[y:y + 40]
        if seg.size:
            m = seg.mean()
            if m > 6:
                rows.append((m, y))
    rows.sort(reverse=True)
    for m, y in rows[:40]:
        print(f"   y={y:>5}  {m:7.2f}   >32:{100.0*(d[y:y+40]>32).mean():5.1f}%")

    # 输出叠加对比图（按区段）
    diff_img = np.zeros((PAGE_H, PAGE_W, 3), dtype=np.uint8)
    diff_img[..., 0] = np.clip(d * 3, 0, 255)
    Image.fromarray(diff_img).resize((PAGE_W // 2, PAGE_H // 2), Image.LANCZOS).save(os.path.join(OUTDIR, "heatmap.png"))
    print("\n熱區圖:", os.path.join(OUTDIR, "heatmap.png"))


if __name__ == "__main__":
    main()
