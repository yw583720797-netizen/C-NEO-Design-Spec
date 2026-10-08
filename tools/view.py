"""查看参考图/渲染图的指定区域
用法: python view.py <ref|cur> <x> <y> <w> <h> <out> [scale]
"""
import os
import sys

from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
OUT = os.path.join(ROOT, ".figma", "crops")
os.makedirs(OUT, exist_ok=True)
PAGE_W, PAGE_H = 1920, 6860


def main():
    mode, x, y, w, h, out = sys.argv[1], *(float(v) for v in sys.argv[2:6]), sys.argv[6]
    sc = float(sys.argv[7]) if len(sys.argv) > 7 else 1.0
    if mode == "ref":
        im = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
        s = im.width / PAGE_W
        box = (int(x * s), int(y * s), int((x + w) * s), int((y + h) * s))
    else:
        im = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
        box = (int(x), int(y), int(x + w), int(y + h))
        box = (box[0], box[1], min(box[2], im.width), min(box[3], im.height))
    c = im.crop(box)
    if sc != 1.0:
        c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.LANCZOS)
    p = os.path.join(OUT, out + ".png")
    c.save(p)
    print("saved", p, c.size)


if __name__ == "__main__":
    main()
