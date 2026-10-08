"""列色剖面：给出某 x(可多个) 处沿 y 方向的颜色分段，用于精确定位区块边界
用法: python colprof.py <ref|cur> x1[,x2,...] [y0] [y1] [tol]
"""
import os
import sys

from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGE_W, PAGE_H = 1920, 6860


def load(mode):
    if mode == "ref":
        im = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
        return im.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    return Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")


def key(p, tol):
    r, g, b = p
    return (r // tol * tol, g // tol * tol, b // tol * tol)


def main():
    mode = sys.argv[1]
    xs = [int(v) for v in sys.argv[2].split(",")]
    y0 = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    y1 = int(sys.argv[4]) if len(sys.argv) > 4 else PAGE_H
    tol = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    im = load(mode)
    px = im.load()
    for x in xs:
        print(f"--- {mode} x={x}  tol={tol} ---")
        prev = None
        start = y0
        for y in range(y0, y1):
            k = key(px[x, y], tol)
            if prev is None:
                prev, start = k, y
            elif k != prev:
                if y - start >= 2:
                    print(f"  y {start:>5}..{y-1:>5} ({y-start:>4})  #{prev[0]:02X}{prev[1]:02X}{prev[2]:02X}")
                prev, start = k, y
        print(f"  y {start:>5}..{y1-1:>5} ({y1-start:>4})  #{prev[0]:02X}{prev[1]:02X}{prev[2]:02X}")


if __name__ == "__main__":
    main()
