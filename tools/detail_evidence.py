# -*- coding: utf-8 -*-
"""出「細節差距」證據圖：設計稿 / 修復前 / 修復後 三聯，含圓角超橢圓對照。

用法: python detail_evidence.py
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REF = os.path.join(ROOT, ".figma", "refs", "pages", "1080-282.png")
NOW = os.path.join(ROOT, ".figma", "shots", "p_1080-282.png")
OLD = os.path.join(ROOT, "_qa", "before_fix_1080.png")
OUT = os.path.join(ROOT, "_qa", "detail_gaps_evidence.png")
CORNER_REF = os.path.join(ROOT, ".figma", "refs", "pages", "942-251.png")
CORNER_NOW = os.path.join(ROOT, ".figma", "shots", "p_942-251.png")

S = 2.0
Z = 4


def font(sz):
    for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def crop(path, x, y, w, h, zoom):
    im = Image.open(path).convert("RGB")
    box = (int(x * S), int(y * S), int((x + w) * S), int((y + h) * S))
    c = im.crop(box)
    return c.resize((int(c.width * zoom), int(c.height * zoom)), Image.NEAREST)


def main():
    rows = []
    # ① 頁面 H1（帶文字描邊）—— 稿中節點 x=360 y=164 97×56
    rows.append(("① 48px 頁面標題 —— 稿中自帶 OUTSIDE 0.4px #333333 文字描邊",
                 (350, 156, 150, 72), 5, "墨量比 0.847 → 0.998  ✅ 已修"))
    # ② 搜索佔位符 —— 稿中節點 x=639 y=41
    rows.append(("② 搜索框佔位符 —— 稿裡「文本輸入框」那一層 opacity 0.8",
                 (592, 28, 250, 48), 5, "墨色 141 → 161（稿面 164）  ✅ 已修"))
    # ③ 側欄一級項 —— 稿中節點 x=52 y=248 / y=302
    rows.append(("③ 側欄導航項 —— 文字整體比稿面低 1.5px、墨量少 7%",
                 (44, 240, 180, 92), 4, "Δcy +1.53px  ink 0.928   ⏳ 待修"))
    # ④ 頂欄用戶名 —— 稿中節點 x=1568 y=36（10px/700）
    rows.append(("④ 頂欄用戶名 —— 文字比稿面低 3px、墨量少 12%",
                 (1552, 24, 150, 38), 5, "Δcy +3.00px  ink 0.876   ⏳ 待修"))

    tiles = []
    for title, (x, y, w, h), z, note in rows:
        tiles.append((title, note,
                      crop(REF, x, y, w, h, z),
                      crop(OLD, x, y, w, h, z),
                      crop(NOW, x, y, w, h, z)))

    # ④ 圓角超橢圓 —— 直接用 corner_probe.py 出的對照圖，避免這裡重算座標
    corner = os.path.join(ROOT, "_qa", "corner_smoothing_sheet.png")
    cim = Image.open(corner).convert("RGB") if os.path.exists(corner) else None
    ct = "④ 圓角 —— 稿是 iOS 超橢圓(squircle)，產物是正圓"
    cnote = "cornerSmoothing=1.0 全站 3425 節點；平均偏差 1.39 CSS px（詳見 corner_smoothing_sheet.png）"

    pad, head = 16, 46
    tw = max(t[2].width for t in tiles)
    body = sum(max(t[2].height, t[3].height, t[4].height) + head for t in tiles)
    cim_h = min(cim.height, 900) if cim else 0
    cim_w = int(cim.width * cim_h / cim.height) if cim else 0
    W = max(3 * tw + 4 * pad, cim_w + 2 * pad)
    H = head + body + head + cim_h + 40
    im = Image.new("RGB", (W, H), (250, 250, 252))
    dr = ImageDraw.Draw(im)
    f_t = font(21)
    f_s = font(17)

    y = 0
    for title, note, ri, oi, ni in tiles:
        y += 12
        dr.text((pad, y), title, fill=(20, 20, 20), font=f_t)
        y += 26
        dr.text((pad, y), "設計稿    |    修復前    |    修復後        " + note,
                fill=(150, 60, 40), font=f_s)
        y += 20
        im.paste(ri, (pad, y))
        im.paste(oi, (pad * 2 + tw, y))
        im.paste(ni, (pad * 3 + tw * 2, y))
        dr.rectangle([pad - 1, y - 1, pad + ri.width, y + ri.height],
                     outline=(210, 210, 215))
        dr.rectangle([pad * 2 + tw - 1, y - 1, pad * 2 + tw + oi.width, y + oi.height],
                     outline=(210, 210, 215))
        dr.rectangle([pad * 3 + tw * 2 - 1, y - 1, pad * 3 + tw * 2 + ni.width, y + ni.height],
                     outline=(80, 150, 145))
        y += max(ri.height, oi.height, ni.height) + 14

    if cim:
        y += 12
        dr.text((pad, y), ct, fill=(20, 20, 20), font=f_t)
        y += 26
        dr.text((pad, y), "（左=設計稿 右=實拍，左上角 8× 放大）  " + cnote,
                fill=(150, 60, 40), font=f_s)
        y += 20
        im.paste(cim.resize((cim_w, cim_h), Image.LANCZOS), (pad, y))

    im.save(OUT)
    print("→", OUT, im.size)


if __name__ == "__main__":
    main()
