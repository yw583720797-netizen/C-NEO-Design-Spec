# -*- coding: utf-8 -*-
"""corner_view.py —— 圓角形狀的目視對照（找到「看得見」的那些角）。

`corner_smoothing_sheet.png` 之所以看不出東西，是因為挑中的是白色卡片疊白底，
對比度不足。本工具改用「兩個變體之間的差異圖」來定位：
  diff = |round − squircle|
差異最大的地方，就是形狀差別最明顯的角 —— 那些才值得看。

輸出四聯圖：設計稿 / round / squircle / superellipse(3)，同一位置 ×Z 放大。

用法:
  python tools/corner_view.py 2597-9011 [--n 6] [--zoom 5] [--box 170]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
AB = os.path.join(ROOT, "_qa", "corner_ab")


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def font(sz):
    for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
              r"C:\Windows\Fonts\simsun.ttc"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except OSError:
                pass
    return ImageFont.load_default()


def find_spots(d, box, n):
    """在差異圖上找 n 個互不重疊的熱點（視窗和最大）。"""
    im = Image.fromarray(np.clip(d, 0, 255).astype(np.uint8))
    sc = im.filter(ImageFilter.BoxBlur(box // 2))
    a = np.asarray(sc, np.float32).copy()
    W, H = im.size
    spots = []
    for _ in range(n):
        i = int(np.argmax(a))
        y, x = divmod(i, W)
        if a[y, x] <= 1.0:
            break
        spots.append((x, y, float(a[y, x])))
        y0 = max(0, y - box); y1 = min(H, y + box)
        x0 = max(0, x - box); x1 = min(W, x + box)
        a[y0:y1, x0:x1] = 0
    return spots


def main():
    a = sys.argv[1:]
    tag = a[0] if a and not a[0].startswith("--") else "2597-9011"
    n = int(a[a.index("--n") + 1]) if "--n" in a else 6
    Z = int(a[a.index("--zoom") + 1]) if "--zoom" in a else 5
    box = int(a[a.index("--box") + 1]) if "--box" in a else 170
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(
        ROOT, "_qa", "corner_view_%s.png" % tag)

    names = ["round", "squircle", "superellipse3", "superellipse2p5"]
    imgs = {}
    for nm in names:
        p = os.path.join(AB, "%s_%s.png" % (tag, nm))
        if os.path.exists(p):
            imgs[nm] = np.asarray(Image.open(p).convert("RGB"), np.float32)
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    if "round" not in imgs or "squircle" not in imgs:
        print("缺 round / squircle 截圖，先跑 corner_ab.py")
        return
    H = min([ref.shape[0]] + [v.shape[0] for v in imgs.values()])
    W = min([ref.shape[1]] + [v.shape[1] for v in imgs.values()])
    d = np.abs(lum(imgs["round"][:H, :W]) - lum(imgs["squircle"][:H, :W]))

    spots = find_spots(d, box, n)
    cols = ["ref"] + [k for k in names if k in imgs]
    cw = box * Z
    pad, head = 14, 34
    im = Image.new("RGB", (len(cols) * cw + (len(cols) + 1) * pad,
                           len(spots) * (cw + head + pad) + 60), (250, 250, 252))
    dr = ImageDraw.Draw(im)
    f = font(15)
    dr.text((pad, 10), "%s —— 圓角形狀四聯（每一列是同一個角，%d× 放大）"
            % (tag, Z), fill=(20, 20, 20), font=font(19))
    y = 44
    for (cx, cy, score) in spots:
        x0, y0 = max(0, cx - box // 2), max(0, cy - box // 2)
        for ci, key in enumerate(cols):
            src = ref if key == "ref" else imgs[key]
            crop = Image.fromarray(np.clip(src[y0:y0 + box, x0:x0 + box], 0, 255).astype(np.uint8))
            if crop.size[0] < 4:
                continue
            big = crop.resize((crop.width * Z, crop.height * Z), Image.NEAREST)
            px = pad + ci * (cw + pad)
            im.paste(big, (px, y))
            dr.rectangle([px - 1, y - 1, px + big.width, y + big.height], outline=(205, 205, 210))
            dr.text((px, y - 20), key, fill=(30, 30, 30), font=f)
        dr.text((pad, y - 20), "熱點(%d,%d) 差異強度%.1f" % (cx, cy, score),
                fill=(160, 70, 50), font=f)
        y += cw + head + pad
    im.save(out)
    print("→", out, im.size)
    for s in spots:
        print("   熱點 x=%d y=%d 強度 %.1f" % s)


if __name__ == "__main__":
    main()
