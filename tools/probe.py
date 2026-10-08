"""参考图像素采样 & 区域裁剪（坐标均为 1x 页面坐标）
用法:
  python probe.py px x,y x,y ...            采样点颜色
  python probe.py row x0,y0,dx,n            沿 x 方向采样
  python probe.py col x0,y0,dy,n
"""
import os
import sys

from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REF = os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")
PAGE_W = 1920.0
IM = Image.open(REF).convert("RGB")
# 参考图实际缩放系数（Figma 对大画板会自动降采样，不能假定 2x）
S = IM.width / PAGE_W


def s(x, y):
    px = min(IM.width - 1, max(0, int(round(x * S))))
    py = min(IM.height - 1, max(0, int(round(y * S))))
    return IM.getpixel((px, py))


def hx(p):
    return "#%02X%02X%02X" % p


def main():
    a = sys.argv[1:]
    if a[0] == "px":
        for t in a[1:]:
            x, y = (float(v) for v in t.split(","))
            print(f"({x:.0f},{y:.0f}) = {hx(s(x,y))}")
    elif a[0] == "row":
        x0, y0, dx, n = a[1].split(",")
        x0, y0, dx, n = float(x0), float(y0), float(dx), int(n)
        print(" ".join(f"{x0+i*dx:.0f}:{hx(s(x0+i*dx,y0))}" for i in range(n)))
    elif a[0] == "col":
        x0, y0, dy, n = a[1].split(",")
        x0, y0, dy, n = float(x0), float(y0), float(dy), int(n)
        print(" ".join(f"{y0+i*dy:.0f}:{hx(s(x0,y0+i*dy))}" for i in range(n)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
