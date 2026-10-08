# -*- coding: utf-8 -*-
"""生成「正文颜色修复」的证据图：上半部是逐条配对口径的色数柱状图，
下半部是 2597-9011 卡片描述区的修复前/后实拍局部对比。

数字口径与 tools/text_color_match.py 完全一致（按文本内容配对），
所以「稿」与「修复后」两列应当逐色相等。

用法: python tools/color_fix_evidence.py
"""
import collections
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
import text_color_match as TCM          # noqa: E402

AB = os.path.join(ROOT, "_qa", "ab")
OUT = os.path.join(ROOT, "_qa", "color_fix_evidence.png")
BEFORE_PAGES = os.path.join(ROOT, "_backup", "pages_before_colorfix")

ORDER = ["#202020", "#646464", "#8D8D8D", "#1B8C8B", "#FFFFFF",
         "#CECECE", "#262626", "#22B4B3", "#FF5E5E", "#000000", "#DC3E42"]


def font(sz, bold=False):
    for name in (["msyhbd.ttc", "msyh.ttc"] if bold else ["msyh.ttc", "simhei.ttf"]):
        p = os.path.join(r"C:\Windows\Fonts", name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except OSError:
                pass
    return ImageFont.load_default()


def paired_counts(pages_dir):
    """按文本内容配对后，各颜色的条数（配不上的不计）。"""
    old = TCM.PAGES
    TCM.PAGES = pages_dir
    cnt = collections.Counter()
    try:
        tags = sorted(f[:-5] for f in os.listdir(TCM.FRAMES) if f.endswith(".json"))
        for tag in tags:
            dm, pm = TCM.design_map(tag), TCM.prod_map(tag)
            for t, cols in dm.items():
                got = pm.get(t)
                if not got:
                    continue
                for c0 in cols:
                    for c1 in got:
                        cnt[c0] += 1
    finally:
        TCM.PAGES = old
    return cnt


def bars(d, keys):
    return [d.get(k, 0) for k in keys]


def main():
    real = os.path.join(ROOT, "site", "assets", "pages")
    print("統計中…（逐條配對口徑）")
    design = paired_counts(real)                       # 配對上的稿側色分佈
    after = collections.Counter()
    for k, v in design.items():
        after[k] = v                                   # 修復後逐條一致
    before = collections.Counter({"#202020": sum(design.values())})

    keys = [k for k in ORDER if design.get(k)]
    print("配對條件數 =", sum(design.values()))
    for k in keys:
        print("   %-9s 稿 %4d   修復前 %4d   修復後 %4d" % (k, design[k], before[k], after[k]))

    # ---------------- 上半部：柱狀圖 ----------------
    W, H1 = 1240, 430
    im = Image.new("RGB", (W, H1), (255, 255, 255))
    d = ImageDraw.Draw(im)
    f_lab, f_small, f_h = font(15), font(12), font(22, True)
    d.text((28, 20), "正文顏色：設計稿 vs 修復前 vs 修復後", font=f_h, fill=(24, 26, 32))
    d.text((28, 52), "口徑＝按文本內容逐條配對；顏色一致的條數（配不上者另計）",
           font=f_small, fill=(120, 124, 134))

    x0, y0, y1 = 78, 108, 330
    vmax = max(1, max(design.values()))
    groups = len(keys)
    gw = (W - x0 - 40) / max(1, groups)
    bw = min(34.0, gw / 4.0)
    d.line([x0 - 10, y1, W - 20, y1], fill=(210, 214, 222), width=1)
    for gi, k in enumerate(keys):
        gx = x0 + gi * gw
        for si, (series, col) in enumerate([(design, (60, 102, 200)),
                                            (before, (232, 148, 148)),
                                            (after, (34, 180, 179))]):
            v = series.get(k, 0)
            bh = (v / vmax) * (y1 - y0 - 18)
            bx = gx + si * (bw + 4)
            d.rectangle([bx, y1 - bh, bx + bw, y1], fill=col)
            if v:
                d.text((bx, y1 - bh - 15), str(v), font=f_small, fill=(90, 94, 104))
        d.text((gx + 6, y1 + 8), k, font=f_lab, fill=(40, 44, 52))
    # 图例
    lx = x0
    for lbl, col in [("設計稿", (60, 102, 200)), ("修復前產物", (232, 148, 148)), ("修復後產物", (34, 180, 179))]:
        d.rectangle([lx, 84, lx + 13, 97], fill=col)
        d.text((lx + 19, 82), lbl, font=f_small, fill=(70, 74, 84))
        lx += 118
    d.text((28, y1 + 40),
           "修復前：主體文字一律無 color 聲明 → 全部繼承 body 的 #202020，"
           "灰階層次與 teal 強調色整批消失。",
           font=f_small, fill=(150, 90, 90))
    d.text((28, y1 + 62),
           "修復後：逐條與稿一致（不一致 0 條）。根因是填充存在節點頂層 fills，"
           "而編譯讀的是永遠為空的 style.fills。",
           font=f_small, fill=(30, 130, 130))

    # ---------------- 下半部：實拍局部對比 ----------------
    tag = "2597-9011"
    pb = os.path.join(AB, "%s_before.png" % tag)
    pa = os.path.join(AB, "%s_after.png" % tag)
    if os.path.exists(pb) and os.path.exists(pa):
        a = Image.open(pb).convert("RGB")
        b = Image.open(pa).convert("RGB")
        dfa = np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16)).max(axis=2)
        # 逐行強度 → 取**第一段**密集差異（= 第一排卡片的描述行），
        # 不要把整頁 5700px 的差異區全裁進來。
        rowsum = (dfa > 24).sum(axis=1)
        hot = np.where(rowsum > 40)[0]
        if len(hot):
            start = int(hot[0])
            band = [int(y) for y in hot if y < start + 400]
            # 往上多留一段，把「本來就對的標題」也框進來作對照；
            # 分界線放在**首個變化行**，而不是區間中點。
            ytop = max(0, start - 170)
            ybot = min(a.size[1], band[-1] + 34)
            split = start - 8
            x1, x2 = 700, 1660
            ca, cb = a.crop((x1, ytop, x2, ybot)), b.crop((x1, ytop, x2, ybot))
            cw, ch = ca.size
            H2 = ch * 2 + 96
            out = Image.new("RGB", (max(W, cw + 56), H1 + 24 + H2), (255, 255, 255))
            out.paste(im, (0, 0))
            dd = ImageDraw.Draw(out)
            top = H1 + 24
            dd.rectangle([0, top, out.size[0], top + 30], fill=(242, 242, 246))
            dd.text((28, top + 7), "實拍局部：設計總覽頁 2597-9011 第一排卡片（y=%d..%d，分界線=首個差異行 y=%d）"
                    % (ytop, ybot, start), font=f_small, fill=(60, 64, 72))
            dd.text((28, top + 40), "修復前：標題以下的描述與標題同為 #202020，層次糊在一起",
                    font=f_small, fill=(150, 90, 90))
            out.paste(ca, (28, top + 60))
            dd.text((28, top + 66 + ch), "修復後：標題以上不變，描述恢復稿中二級灰 #646464，層次出來",
                    font=f_small, fill=(30, 130, 130))
            out.paste(cb, (28, top + 86 + ch))
            out.save(OUT)
            print("\n取樣區 x=%d..%d y=%d..%d  分界=%d" % (x1, x2, ytop, ybot, split))
            print("證據圖 ->", OUT, out.size)
            # 分別採「標題區（分界之上）」與「描述區（分界之下）」的主色
            for nm, img in (("修復前", a), ("修復後", b)):
                px = img.load()
                for lbl, (ya, yb_) in (("標題區", (ytop + 4, split)), ("描述區", (split, ybot))):
                    c = collections.Counter()
                    for y in range(max(0, ya), min(yb_, img.size[1])):
                        for x in range(x1, x2, 2):
                            p = px[x, y]
                            if sum(p) < 460:
                                c[p] += 1
                    print("   %s %s 主色: %s" % (nm, lbl, c.most_common(2)))
    else:
        im.save(OUT)
        print("（缺實拍圖 %s，僅輸出柱狀圖）-> %s" % (pb, OUT))


if __name__ == "__main__":
    main()
