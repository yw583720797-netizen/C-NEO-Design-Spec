# -*- coding: utf-8 -*-
"""line_probe.py —— 逐行比對一個 TEXT 節點在「設計稿」與「實拍」上的排版。

動機：`hotspot.py` 指出全站差異熱點幾乎全在 TEXT 上（密度 75~97，即平均差 30%+），
但同一批文字在兩邊的**墨量比是 0.98~1.00**（總量對得上）。這意味著差異不在
「字重/顏色」，而在**逐行的位置與折行**。本工具把這件事量到行級：

對每個 TEXT 節點，在稿與實拍上各取同一像素框，用水平投影切出行帶，
逐行報「墨跡左端 x / 右端 x / 寬度」，並列出兩邊的 Δ ——
Δx0 一致 = 整段位移；Δw 同號遞增 = 字距；行數或行內容不同 = 折行點不同。

用法:
  python tools/line_probe.py 1080-282
  python tools/line_probe.py 1080-282 --name 副标题
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def rows_of(band, ink_thr):
    """水平投影 → 行帶（連續的「有墨」行）。"""
    ink = (band < ink_thr).sum(axis=1)
    on = ink > max(1, band.shape[1] * 0.005)
    spans = []
    st = None
    for i, v in enumerate(on):
        if v and st is None:
            st = i
        elif not v and st is not None:
            if i - st >= 2:
                spans.append((st, i))
            st = None
    if st is not None and len(on) - st >= 2:
        spans.append((st, len(on)))
    return spans


def line_box(band, y0, y1, ink_thr):
    seg = band[y0:y1]
    cols = (seg < ink_thr).sum(axis=0)
    idx = np.nonzero(cols > 0)[0]
    if len(idx) == 0:
        return None
    return int(idx[0]), int(idx[-1])


def probe(tag, namefilter=None, img=None):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    sp = os.path.join(SHOTS, "p_%s.png" % tag)
    if not os.path.exists(sp):
        print("缺 p_ 截圖")
        return
    shot = np.asarray(Image.open(sp).convert("RGB"), np.float32)

    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    ox, oy = doc["absoluteBoundingBox"]["x"], doc["absoluteBoundingBox"]["y"]
    nodes = []
    def w(n):
        nodes.append(n)
        for c in n.get("children") or []:
            w(c)
    w(doc)

    for n in nodes:
        if n.get("type") != "TEXT" or n.get("visible") is False:
            continue
        nm = str(n.get("name"))
        ch = n.get("characters") or ""
        if namefilter and namefilter not in nm and namefilter not in ch:
            continue
        bb = n["absoluteBoundingBox"]
        x0 = int(round((bb["x"] - ox) * S)); y0 = int(round((bb["y"] - oy) * S))
        x1 = int(round((bb["x"] - ox + bb["width"]) * S))
        y1 = int(round((bb["y"] - oy + bb["height"]) * S))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        br = lum(ref[y0:y1, x0:x1])
        bs = lum(shot[y0:y1, x0:x1])
        if br.size == 0 or bs.size == 0:
            continue
        # 墨色閾值：兩邊各自取（底色 - 40），避免一邊有偏色時失效
        thr_r = np.percentile(br, 92) - 40
        thr_s = np.percentile(bs, 92) - 40
        rr = rows_of(br, thr_r)
        rs = rows_of(bs, thr_s)
        st = n.get("style") or {}
        print("=" * 96)
        print("%s  %s  fs=%s align=%s lh=%.1f  bbox %dx%d css  (S=%.2f)"
              % (tag, nm[:28], st.get("fontSize"), st.get("textAlignHorizontal"),
                 st.get("lineHeightPx") or 0, bb["width"], bb["height"], S))
        print("   設計稿 %d 行 vs 實拍 %d 行" % (len(rr), len(rs)))
        print("   %-5s | %-13s %-22s | %-13s %-22s | %s"
              % ("行", "稿 y(css)", "稿 墨跡 x0..x1 (w)", "站 y(css)", "站 墨跡 x0..x1 (w)", "Δx0 / Δw"))
        for i in range(max(len(rr), len(rs))):
            a = line_box(br, *rr[i], thr_r) if i < len(rr) else None
            b = line_box(bs, *rs[i], thr_s) if i < len(rs) else None
            ya = "%.0f..%.0f" % (rr[i][0] / S, rr[i][1] / S) if i < len(rr) else "—"
            yb = "%.0f..%.0f" % (rs[i][0] / S, rs[i][1] / S) if i < len(rs) else "—"
            sa = "(%4d..%4d w%4d)" % (a[0], a[1], a[1] - a[0] + 1) if a else "        —          "
            sb = "(%4d..%4d w%4d)" % (b[0], b[1], b[1] - b[0] + 1) if b else "        —          "
            dd = ("%+5d / %+5d" % (b[0] - a[0], (b[1] - b[0]) - (a[1] - a[0]))) if (a and b) else "—"
            print("   %-5d | %-13s %-22s | %-13s %-22s | %s" % (i, ya, sa, yb, sb, dd))

        if img:
            rr_im = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB") \
                .crop((x0, y0, x1, y1))
            ss_im = Image.open(sp).convert("RGB").crop((x0, y0, x1, y1))
            da = np.abs(np.asarray(rr_im, np.float32) - np.asarray(ss_im, np.float32))
            dm = np.clip(da.max(axis=2) * 4, 0, 255).astype(np.uint8)
            di = Image.fromarray(255 - dm).convert("RGB")   # 反相：越黑=越不像
            hh = rr_im.height
            cv = Image.new("RGB", (rr_im.width * 3 + 40, hh + 46), (250, 250, 252))
            dr = ImageDraw.Draw(cv)
            ft = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 18)
            cv.paste(rr_im, (10, 36)); cv.paste(ss_im, (rr_im.width + 20, 36))
            cv.paste(di, (rr_im.width * 2 + 30, 36))
            for k, lb in enumerate(("設計稿", "實拍", "差異(×4 反相)")):
                dr.text((10 + k * (rr_im.width + 10), 8), lb, fill=(20, 20, 20), font=ft)
            for i in range(len(rr) + 1):
                yy = 36 + i * int(round((st.get("lineHeightPx") or 28) * S))
                if yy < hh + 36:
                    dr.line([(10, yy), (cv.width - 10, yy)], fill=(215, 150, 140))
            cv.save(img)
            print("   → %s %s" % (img, cv.size))


if __name__ == "__main__":
    a = sys.argv[1:]
    nf = a[a.index("--name") + 1] if "--name" in a else None
    im = a[a.index("--image") + 1] if "--image" in a else None
    tags = [t for t in a if not t.startswith("--") and t not in (nf, im)] or ["1080-282"]
    for t in tags:
        probe(t, nf, im)
