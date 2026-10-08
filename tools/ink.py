"""文本墨量对比：给定区域，输出 ref/cur 的暗像素计数与平均亮度，判断是字重差还是位移差
用法: python ink.py <x0> <y0> <w> <h> [thresh]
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
    x0, y0, w, h = (int(float(v)) for v in sys.argv[1:5])
    th = int(sys.argv[5]) if len(sys.argv) > 5 else 160
    print(f"region x={x0}..{x0+w-1} y={y0}..{y0+h-1} thresh<{th}")
    res = {}
    for mode in ("ref", "cur"):
        a = load(mode)[y0:y0 + h, x0:x0 + w]
        lum = a.mean(axis=2)
        dark = lum < th
        res[mode] = dark
        print(f"  {mode}: 暗像素 {dark.sum():>7}  平均亮度 {lum.mean():6.2f}  最暗 {lum.min():5.1f}")
    inter = (res["ref"] & res["cur"]).sum()
    union = (res["ref"] | res["cur"]).sum()
    print(f"  暗像素 IoU = {inter/union:.3f}  (only-ref {(res['ref'] & ~res['cur']).sum()}, only-cur {(res['cur'] & ~res['ref']).sum()})")


if __name__ == "__main__":
    main()
