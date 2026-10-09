# -*- coding: utf-8 -*-
"""text_baseline.py —— 量「站點文字相對設計稿的垂直偏移」，跨頁、按 (fontSize, lineHeight) 分組。

背景：文字區佔全站殘差的絕大部分，其中一大塊是**整體垂直位移**
（位移搜索顯示 dx=+1 dy=-1 native px 就能讓文字區 MAE 降 43%）。
垂直偏移的來源是「基線擺放」：Figma 按字體度量把首行基線放在它算出的位置，
瀏覽器則用 `line-height` 的半行距（half-leading）+ 字體 ascent 擺基線。
兩者用的度量表（hhea / OS-2 typo / win）若不同，就會差零點幾 px —— 且在
多行文字上逐行累積（行距若也被算錯，偏移隨行數放大）。

所以這裡**分行量**：對每個多行 TEXT 節點，找出每一行的墨跡帶，
分別與設計稿的同一行比對 Δy0，看偏移是「常數」還是「隨第幾行線性增長」。

用法: python tools/text_baseline.py <tag> [<tag> …] [--min 8]
"""
import json
import os
import sys
from collections import defaultdict

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def row_profile(L, thr=18.0):
    """回傳每一列是否含墨（相對本區最亮背景），用於切出文字行。"""
    bg = np.percentile(L, 92)
    m = (bg - L) > thr
    return m


def bands(m, min_h=2, gap=2):
    """把「有墨的列」聚成行帶；回傳 [(y0, y1, 墨像素數)]（區內相對座標）。"""
    rows = m.sum(axis=1)
    on = rows > 0
    out = []
    y = 0
    N = len(on)
    while y < N:
        if not on[y]:
            y += 1
            continue
        y0 = y
        blank = 0
        while y < N and blank <= gap:
            if on[y]:
                blank = 0
            else:
                blank += 1
            y += 1
        y1 = y - blank
        if y1 - y0 >= min_h:
            out.append((y0, y1 - 1, int(rows[y0:y1].sum())))
    return out


def main():
    a = sys.argv[1:]
    tags = [x for x in a if not x.startswith("--")]
    min_n = int(a[a.index("--min") + 1]) if "--min" in a else 8
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    groups = defaultdict(list)          # (fs, lh) -> [(Δy0_per_line…)]
    linewise = defaultdict(list)        # (fs, lh, 行序) -> [Δy0]

    for tag in tags:
        S = float(meta[tag]["S"])
        ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
        sh = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
        H = min(ref.shape[0], sh.shape[0]); W = min(ref.shape[1], sh.shape[1])
        Lr, Ls = lum(ref[:H, :W]), lum(sh[:H, :W])
        d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        nodes = []; walk(doc, nodes)
        rb = doc.get("absoluteBoundingBox") or {}
        ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0
        for n in nodes:
            if n.get("visible") is False or n.get("type") != "TEXT":
                continue
            bb = n.get("absoluteBoundingBox"); ch = (n.get("characters") or "")
            if not bb or not ch.strip() or "\n" not in ch:
                continue
            st = n.get("style") or {}
            lh = st.get("lineHeightPx") or st.get("lineHeightPercentFontSize")
            if not lh:
                continue
            x0 = max(0, int(round((bb["x"] - ox) * S))); y0 = max(0, int(round((bb["y"] - oy) * S)))
            x1 = min(W, int(round((bb["x"] - ox + bb["width"]) * S)))
            y1 = min(H, int(round((bb["y"] - oy + bb["height"]) * S)))
            if x1 - x0 < 20 or y1 - y0 < 10:
                continue
            br = bands(row_profile(Lr[y0:y1, x0:x1]))
            bs = bands(row_profile(Ls[y0:y1, x0:x1]))
            if len(br) < 2 or len(br) != len(bs):
                continue
            k = (st.get("fontSize"), round(float(lh), 2))
            for i, (A, B) in enumerate(zip(br, bs)):
                dy = (B[0] - A[0]) / S                # CSS px，>0 = 站點偏下
                groups[k].append(dy)
                linewise[(k[0], k[1], i)].append(dy)

    print("按 (fontSize, lineHeight) 彙總 —— Δy0 為正 = 站點字比設計稿**偏下**（CSS px）")
    print("%-18s %6s %9s %9s %9s" % ("fontSize/lineHeight", "n", "中位Δy0", "均值Δy0", "散布σ"))
    print("-" * 62)
    for k in sorted(groups, key=lambda k: (-len(groups[k]))):
        v = np.array(groups[k], float)
        if len(v) < min_n:
            continue
        print("%-18s %6d %9.2f %9.2f %9.2f"
              % ("%g/%g" % (k[0], k[1]), len(v), np.median(v), v.mean(), v.std()))

    print("\n逐行看（同一 (fontSize, lineHeight) 的第 i 行）—— 偏移是否隨行號線性增長：")
    keys = sorted({(k[0], k[1]) for k in linewise}, key=lambda k: -len(linewise.get((k[0], k[1], 0), [])))
    for fs, lh in keys[:6]:
        seq = []
        for i in range(12):
            v = linewise.get((fs, lh, i))
            if not v:
                break
            seq.append("%d:%+.2f" % (i, float(np.median(v))))
        if len(seq) >= 2:
            print("  %-14s %s" % ("%g/%g" % (fs, lh), "  ".join(seq)))


if __name__ == "__main__":
    main()
