#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""修復前/後對照圖（同一裁切盒、原生解析度）。

用法：
  python tools/ba_figure.py <tag> <css_x> <css_y> <css_w> <css_h> <before.png> <after.png> [out.png]

輸出五行：設計稿 / 修復前 / 修復後 / 前-稿差分×N / 後-稿差分×N。
裁切盒用 **css 座標**（跟 node_at.py 一致），內部乘 `_meta.json` 的 S。
紅虛線 ＝ 該頁正文節點左緣（`--left-css` 可改），用來肉眼判斷縮進是否還原。

為什麼要按 S 裁而不是縮放：設計稿基準圖就是原生解析度，任何縮放都會引入
重採樣噪聲，把「15px 的版面差」淹掉。
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, ".figma", "refs", "pages", "_meta.json")
FONT = os.path.join(ROOT, "_backup", "fonts-src", "DingTalkJinBuTi-Regular.ttf")
GLOBAL_S = None


def scale_of(tag):
    meta = json.load(io.open(META, encoding="utf-8"))
    v = meta.get(tag)
    if isinstance(v, dict):
        return float(v.get("S") or v.get("scale") or 1.0)
    if isinstance(v, (int, float)):
        return float(v)
    # 舊格式：頂層 S 是 {tag: s} 或純量
    s = meta.get("S")
    if isinstance(s, dict):
        return float(s.get(tag, 1.0))
    if isinstance(s, (int, float)):
        return float(s)
    if GLOBAL_S:
        return GLOBAL_S
    raise SystemExit("找不到 %s 的倍率" % tag)


def load_crop(path, box, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.size != size:
        # 只允許 1px 級別的差（截圖高度捨入），裁到公共區
        w = min(im.size[0], size[0])
        h = min(im.size[1], size[1])
        im = im.crop((0, 0, w, h))
    x0, y0, x1, y1 = box
    x1 = min(x1, im.size[0])
    y1 = min(y1, im.size[1])
    return im.crop((max(0, x0), max(0, y0), x1, y1))


def diff_img(a, b, gain=6):
    d = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).max(axis=2)
    return Image.fromarray(np.clip(d * gain, 0, 255).astype(np.uint8)).convert("RGB")


def _f(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except Exception:
        return ImageFont.load_default()


def label(im, text, h=34, bg=(24, 24, 28), fg=(255, 255, 255)):
    c = Image.new("RGB", (im.size[0], im.size[1] + h), bg)
    c.paste(im, (0, h))
    ImageDraw.Draw(c).text((12, 7), text, font=_f(20), fill=fg)
    return c


def main():
    a = sys.argv[1:]
    if len(a) < 7:
        raise SystemExit(__doc__)
    tag = a[0]
    cx, cy, cw, ch = (float(v) for v in a[1:5])
    before_png, after_png = a[5], a[6]
    out = a[7] if len(a) > 7 else os.path.join(ROOT, "_qa", "ba_%s.png" % tag)
    left_css = float(os.environ.get("CNEO_LEFT_CSS", "0") or 0)

    S = scale_of(tag)
    box = (int(round(cx * S)), int(round(cy * S)),
           int(round((cx + cw) * S)), int(round((cy + ch) * S)))

    ref_p = os.path.join(ROOT, ".figma", "refs", "pages", "%s.png" % tag)
    ref = load_crop(ref_p, box)
    bef = load_crop(os.path.join(ROOT, before_png), box, ref.size and Image.open(ref_p).size)
    aft = load_crop(os.path.join(ROOT, after_png), box, Image.open(ref_p).size)

    rows = [
        label(ref, "REF  Figma 設計稿（%s  S=%.4f）  裁切 css(%g,%g %gx%g)" % (tag, S, cx, cy, cw, ch)),
        label(bef, "BEFORE  %s" % os.path.basename(before_png)),
        label(aft, "AFTER   %s" % os.path.basename(after_png)),
        label(diff_img(ref, bef), "DIFF  BEFORE vs REF（×6）"),
        label(diff_img(ref, aft), "DIFF  AFTER vs REF（×6）"),
    ]

    W = max(r.size[0] for r in rows)
    H = sum(r.size[1] for r in rows) + 4 * 6
    canvas = Image.new("RGB", (W, H), (12, 12, 14))
    y = 0
    for r in rows:
        canvas.paste(r, (0, y))
        y += r.size[1] + 6

    # 全高分界線（紅虛線）＝ 正文左緣：五行的左邊界若都貼著它，就是縮進還原了
    if left_css:
        gx = int(round((left_css - cx) * S))
        if 0 <= gx < W:
            d = ImageDraw.Draw(canvas)
            for yy in range(0, H, 10):
                d.line([(gx, yy), (gx, min(yy + 5, H))], fill=(255, 60, 60), width=2)
            d.text((gx + 6, 4), "正文左緣 css x=%g" % left_css, font=_f(18), fill=(255, 90, 90))

    canvas.save(out)
    ma = float(np.abs(np.asarray(ref, np.int16) - np.asarray(bef, np.int16)).mean())
    mb = float(np.abs(np.asarray(ref, np.int16) - np.asarray(aft, np.int16)).mean())
    print("裁切 %s  原生盒 %s" % (tag, box))
    print("MAE  修復前 %.3f  ->  修復後 %.3f  (%+.3f)" % (ma, mb, mb - ma))
    print("輸出 -> %s" % out)


if __name__ == "__main__":
    main()
