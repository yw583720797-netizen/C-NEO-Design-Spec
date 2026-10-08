# -*- coding: utf-8 -*-
"""横向条带比对：把参考图与当前截图在同一个 CSS 坐标区间裁出来，上下拼接。

用法:
  python band_cmp.py <tag> <css_y> <css_h> <out.png> [zoom]
      --x0 --x1 可限定横向区间（CSS px）
      --shot 指定截图文件（默认 .figma/shots/p_<tag>.png）

输出：上半=Fig 参考，中间红线，下半=当前渲染。zoom 默认 1（原生像素）。
"""
import json
import os
import sys

from PIL import Image, ImageDraw

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")


def main():
    a = sys.argv[1:]
    tag = a[0]
    y = float(a[1])
    h = float(a[2])
    out = a[3]
    zoom = float(a[4]) if len(a) > 4 and not a[4].startswith("--") else 1.0
    x0 = 0.0
    x1 = 1920.0
    if "--x0" in a:
        x0 = float(a[a.index("--x0") + 1])
    if "--x1" in a:
        x1 = float(a[a.index("--x1") + 1])
    shot = None
    if "--shot" in a:
        shot = a[a.index("--shot") + 1]

    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta.get(tag, {}).get("S") or 2.0)

    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    sp = shot or os.path.join(SHOTS, "p_%s.png" % tag)
    cur = Image.open(sp).convert("RGB")

    def crop(im):
        box = (int(x0 * S), int(y * S), int(x1 * S), int((y + h) * S))
        box = (max(0, box[0]), max(0, box[1]),
               min(im.width, box[2]), min(im.height, box[3]))
        return im.crop(box)

    cr, cc = crop(ref), crop(cur)
    w = max(cr.width, cc.width)
    gap = 6
    canvas = Image.new("RGB", (w, cr.height + gap + cc.height), (255, 0, 0))
    canvas.paste(cr, (0, 0))
    canvas.paste(cc, (0, cr.height + gap))
    if zoom != 1.0:
        canvas = canvas.resize((int(canvas.width * zoom), int(canvas.height * zoom)),
                               Image.LANCZOS)
    d = ImageDraw.Draw(canvas)
    d.text((4, 4), "REF", fill=(255, 0, 0))
    d.text((4, cr.height * zoom + gap + 4), "CUR", fill=(0, 90, 255))
    op = out if os.path.isabs(out) else os.path.join(ROOT, out)
    canvas.save(op)
    print("saved %s  %s  (S=%.5f  y=%.0f..%.0f css)" % (op, canvas.size, S, y, y + h))


if __name__ == "__main__":
    main()
