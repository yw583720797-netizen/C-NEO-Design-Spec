"""参考图切片工具
用法:
  python crop_zoom.py info                       # 输出参考图尺寸
  python crop_zoom.py crop <y> <h> <out> [scale] # 按 1x 坐标裁剪（参考图为 2x）
  python crop_zoom.py region <x> <y> <w> <h> <out> [scale]
"""
import os
import sys

from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REF = os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")
OUT = os.path.join(ROOT, ".figma", "crops")
os.makedirs(OUT, exist_ok=True)
PAGE_W = 1920.0
S = Image.open(REF).width / PAGE_W  # 实际缩放系数


def main():
    a = sys.argv[1:]
    im = Image.open(REF)
    if not a or a[0] == "info":
        print("ref size:", im.size, " (2x)")
        return
    if a[0] == "crop":
        y, h = int(float(a[1])), int(float(a[2]))
        out = a[3]
        sc = float(a[4]) if len(a) > 4 else 1.0
        box = (0, int(y * S), im.width, min(im.height, int((y + h) * S)))
        c = im.crop(box)
        if sc != 1.0:
            c = c.resize((int(c.width * sc), int(c.height * sc)), Image.LANCZOS)
        p = os.path.join(OUT, out)
        c.save(p)
        print("saved", p, c.size)
        return
    if a[0] == "region":
        x, y, w, h = (int(float(v)) for v in a[1:5])
        out = a[5]
        sc = float(a[6]) if len(a) > 6 else 1.0
        box = (int(x * S), int(y * S), int((x + w) * S), min(im.height, int((y + h) * S)))
        c = im.crop(box)
        if sc != 1.0:
            c = c.resize((int(c.width * sc), int(c.height * sc)), Image.LANCZOS)
        p = os.path.join(OUT, out)
        c.save(p)
        print("saved", p, c.size)
        return
    print(__doc__)


if __name__ == "__main__":
    main()
