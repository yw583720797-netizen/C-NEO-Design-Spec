# -*- coding: utf-8 -*-
"""整页并排对比（左=参考，右=当前截图），按比例缩小便于查看。

用法: python page_sbs.py <tag> [scale]     # scale 默认 0.22
"""
import json
import os
import sys

from PIL import Image, ImageDraw

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")


def main():
    tag = sys.argv[1]
    sc = float(sys.argv[2]) if len(sys.argv) > 2 else 0.22
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta.get(tag, {}).get("S") or 2.0)
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    cur = Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB")
    cw = min(ref.width, cur.width)
    chh = min(ref.height, cur.height)
    ref = ref.crop((0, 0, cw, chh))
    cur = cur.crop((0, 0, cw, chh))
    W = int(cw / S * sc)
    H = int(chh / S * sc)
    a = ref.resize((W, H), Image.LANCZOS)
    b = cur.resize((W, H), Image.LANCZOS)
    gap = 12
    out = Image.new("RGB", (W * 2 + gap, H + 28), (255, 255, 255))
    out.paste(a, (0, 28))
    out.paste(b, (W + gap, 28))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width, 26], fill=(32, 32, 32))
    d.text((8, 7), "REF (Fig)", fill=(255, 255, 255))
    d.text((W + gap + 8, 7), "CUR (HTML)", fill=(0, 220, 255))
    p = os.path.join(ROOT, "_qa", "sbs_%s.png" % tag)
    out.save(p)
    print("saved %s %s  (S=%.4f, 比对 %dx%d device)" % (p, out.size, S, cw, chh))


if __name__ == "__main__":
    main()
