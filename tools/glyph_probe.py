# -*- coding: utf-8 -*-
"""glyph_probe.py —— 判断 CJK 正文字的差异是「边缘更软」还是「字干更粗」。

原理：对同一段文字区域，扫一遍阈值 t，统计 `暗像素数(t)` 与 `平均笔画覆盖`。
  * 若「shot 在**高**阈值下也多」→ 字干本身更粗（真・字重差）。
  * 若「shot 只在**低**阈值（浅灰）下多、高阈值持平」→ 只是边缘更软/抗锯齿更重。

用法: python tools/glyph_probe.py <tag> <fs> <fw> [n个节点]
"""
import json
import os
import sys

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


def main():
    tag = sys.argv[1]
    fs = int(float(sys.argv[2])); fw = int(float(sys.argv[3]))
    nmax = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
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

    ths = [40, 80, 120, 160, 190, 205, 215, 225]
    rows = []
    for n in nodes:
        if n.get("visible") is False or n.get("type") != "TEXT":
            continue
        st = n.get("style") or {}
        if st.get("fontSize") != fs or st.get("fontWeight") != fw:
            continue
        bb = n.get("absoluteBoundingBox"); ch = (n.get("characters") or "")
        if not bb or not ch.strip():
            continue
        x0 = max(0, int(round((bb["x"] - ox) * S))); y0 = max(0, int(round((bb["y"] - oy) * S)))
        x1 = min(W, int(round((bb["x"] - ox + bb["width"]) * S)))
        y1 = min(H, int(round((bb["y"] - oy + bb["height"]) * S)))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        R = Lr[y0:y1, x0:x1]; C = Ls[y0:y1, x0:x1]
        bg = max(np.percentile(R, 92), np.percentile(C, 92))
        row = [ch[:20].replace("\n", "⏎"), bg]
        for t in ths:
            row.append(int((R < t).sum()) - int((C < t).sum()))
        rows.append(row)
        if len(rows) >= nmax:
            break

    print("區域: %s  字號 %g/%d  樣本 %d 條" % (tag, fs, fw, len(rows)))
    print("每格 = (設計暗像素 − 站點暗像素)，**負數 = 站點更黑/更粗**")
    print("%-22s %6s | %s" % ("內容", "bg", "  ".join("%6d" % t for t in ths)))
    print("-" * 110)
    for r in rows:
        print("%-22s %6.0f | %s" % (r[0], r[1], "  ".join("%+6d" % v for v in r[2:])))
    if rows:
        print("-" * 110)
        cols = np.array([r[2:] for r in rows], float)
        print("%-22s %6s | %s" % ("合计", "", "  ".join("%+6d" % v for v in cols.sum(axis=0))))
        base = cols.sum(axis=0)
        print("阈值      : " + "  ".join("%6d" % t for t in ths))
        print("差异占设计 : " + "  ".join("%5.1f%%" % (100.0 * v / max(1, abs(base[0])))
                                        for v in base))


if __name__ == "__main__":
    main()
