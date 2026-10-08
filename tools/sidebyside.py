"""生成整页并排对比图（左=参考，右=渲染），按比例缩小便于查看
用法: python sidebyside.py [scale]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGE_W, PAGE_H = 1920, 6860


def main():
    sc = float(sys.argv[1]) if len(sys.argv) > 1 else 0.25
    ref = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
    ref = ref.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    cur = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
    w, h = int(PAGE_W * sc), int(PAGE_H * sc)
    a = ref.resize((w, h), Image.LANCZOS)
    b = cur.resize((w, h), Image.LANCZOS)
    gap = 10
    out = Image.new("RGB", (w * 2 + gap, h + 26), (255, 255, 255))
    out.paste(a, (0, 26))
    out.paste(b, (w + gap, 26))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width, 25], fill=(32, 32, 32))
    d.text((8, 7), "REFERENCE  (Figma export)", fill=(255, 255, 255))
    d.text((w + gap + 8, 7), "RENDER  (HTML / Chrome)", fill=(255, 255, 255))
    p = os.path.join(ROOT, ".figma", "diff", "side_by_side.png")
    out.save(p)
    print("saved", p, out.size)


if __name__ == "__main__":
    main()
