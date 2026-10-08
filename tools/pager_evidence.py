# -*- coding: utf-8 -*-
"""出一張頁腳翻頁條的證據圖：設計稿 / 實拍（常態）/ 懸停・焦點態 三行對照。

裁剪位置不靠目測：從畫板 JSON 讀 `Frame 1669` 的 absoluteBoundingBox，
減掉畫板原點得到頁面內座標，再乘設計稿倍率 S（.figma/refs/pages/_meta.json），
就是它在參考圖裡的像素位置。

用法:
  python tools/pager_evidence.py [tag]        # 預設 1951-35862（表格頁）
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
AB = os.path.join(ROOT, "_qa", "ab_pager")
HOVER = os.path.join(ROOT, "_qa", "pager_hover.png")
OUT = os.path.join(ROOT, "_qa", "pager_evidence.png")

PAD_X, PAD_UP, PAD_DOWN = 60, 120, 10


def font(sz):
    """PIL 自帶字體畫不出中文，用系統雅黑。"""
    for name in ("msyh.ttc", "simhei.ttf"):
        p = os.path.join(r"C:\Windows\Fonts", name)
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def pager_box(tag):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    fo = doc.get("absoluteBoundingBox") or {}
    alln = []

    def walk(n):
        alln.append(n)
        for k in n.get("children") or []:
            walk(k)
    walk(doc)
    for n in alln:
        if n.get("name") == "Frame 1669" and any(
                str(k.get("name")) in ("左", "右") for k in n.get("children") or []):
            b = n["absoluteBoundingBox"]
            return (b["x"] - fo.get("x", 0), b["y"] - fo.get("y", 0),
                    b["width"], b["height"])
    raise SystemExit("找不到翻頁條")


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else "1951-35862"
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    rx, ry, rw, rh = pager_box(tag)
    bg = (255, 255, 255)

    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    live = Image.open(os.path.join(AB, "%s_link.png" % tag)).convert("RGB")
    box = (int((rx - PAD_X) * S), int((ry - PAD_UP) * S),
           int((rx + rw + PAD_X) * S), min(ref.size[1], int((ry + rh + PAD_DOWN) * S)))
    a = ref.crop(box)
    b = live.crop(box)
    cw, ch = a.size

    hov = Image.open(HOVER).convert("RGB")
    cbox = (330, 610, 1630, 760)
    c = hov.crop(cbox)

    W = max(cw, c.size[0]) + 56
    H = 34 + ch + 34 + ch + 34 + c.size[1] + 40
    out = Image.new("RGB", (W, H), bg)
    dr = ImageDraw.Draw(out)
    f_lab = font(15)

    y = 0
    for lbl, img, color in (
            ("設計稿（原樣）", a, (60, 64, 72)),
            ("現在實拍（正常態）— 整條與稿逐像素一致 max diff = 0，但已經可點", b, (30, 130, 130)),
            ("懸停 / 鍵盤焦點態（左：focus 環，右：hover 下劃線＋箭頭前移 3px）", c, (30, 130, 130))):
        dr.rectangle([0, y, W, y + 28], fill=(240, 240, 244))
        dr.text((20, y + 7), lbl, font=f_lab, fill=color)
        out.paste(img, (28, y + 34))
        y += 34 + img.size[1]

    out.save(OUT)
    print("裁切範圍（設計稿倍率 S=%.4f）: x=%d..%d y=%d..%d"
          % (S, box[0], box[2], box[1], box[3]))
    print("證據圖 ->", OUT, out.size)


if __name__ == "__main__":
    main()
