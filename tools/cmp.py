"""并排对比：上=参考图，下=渲染图
用法: python cmp.py <x> <y> <w> <h> <out> [scale] [mode]
  mode: vstack(默认) | hstack | overlay
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
OUT = os.path.join(ROOT, ".figma", "crops")
os.makedirs(OUT, exist_ok=True)
PAGE_W, PAGE_H = 1920, 6860


def pair():
    ref = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
    ref = ref.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    cur = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
    return ref, cur


def main():
    a = sys.argv[1:]
    x, y, w, h = (int(float(v)) for v in a[:4])
    out = a[4]
    sc = float(a[5]) if len(a) > 5 else 1.0
    mode = a[6] if len(a) > 6 else "vstack"
    ref, cur = pair()
    box = (x, y, x + w, y + h)
    r = ref.crop(box)
    c = cur.crop(box)
    if mode == "overlay":
        im = Image.blend(r, c, 0.5)
    elif mode == "hstack":
        im = Image.new("RGB", (w * 2 + 8, h), (255, 0, 255))
        im.paste(r, (0, 0))
        im.paste(c, (w + 8, 0))
    else:
        im = Image.new("RGB", (w, h * 2 + 8), (255, 0, 255))
        im.paste(r, (0, 0))
        im.paste(c, (0, h + 8))
    if sc != 1.0:
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    p = os.path.join(OUT, out + ".png")
    im.save(p)
    d = np.abs(np.asarray(r, dtype=np.int16) - np.asarray(c, dtype=np.int16)).max(axis=2)
    print(f"saved {p} {im.size}  meanDiff={d.mean():.2f}")


if __name__ == "__main__":
    main()
