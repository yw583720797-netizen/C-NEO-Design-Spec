# -*- coding: utf-8 -*-
"""text_geom.py —— 逐節點印出「墨跡外接框」的四邊差（native px 與 CSS px），
用來分辨文字殘差到底是：
  * **整體平移**   Δx0 ≈ Δx1 ≠ 0、Δw ≈ 0
  * **字距/字寬**  Δw 隨行長單調變化（左右差分攤開）
  * **字重**       Δx0 < 0 且 Δx1 > 0（向兩側均勻外擴）、Δw > 0

用法: python tools/text_geom.py <tag> <fs> <fw> [--n 12] [--css]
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


def box(L, thr=18.0):
    bg = np.percentile(L, 92)
    m = (bg - L) > thr
    if m.sum() < 6:
        return None
    ys, xs = np.nonzero(m)
    return xs.min(), xs.max(), ys.min(), ys.max()


def main():
    a = sys.argv[1:]
    tag = a[0]; fs = float(a[1]); fw = int(float(a[2]))
    n_show = int(a[a.index("--n") + 1]) if "--n" in a else 12
    in_css = "--css" in a
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    k = (1.0 / S) if in_css else 1.0
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    sh = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
    H = min(ref.shape[0], sh.shape[0]); W = min(ref.shape[1], sh.shape[1])
    Lr, Ls = lum(ref[:H, :W]), lum(sh[:H, :W])
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []; walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0

    unit = "CSS px" if in_css else "native px"
    print("%s   %s  (%s，S=%.4f)" % (tag, "%g/%d" % (fs, fw), unit, S))
    print("%-24s | %6s %6s %6s %6s | %6s %6s" % ("內容", "Δx0", "Δx1", "Δy0", "Δy1", "Δw", "Δh"))
    print("-" * 80)
    acc = []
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
        if x1 - x0 < 6 or y1 - y0 < 6:
            continue
        R = box(Lr[y0:y1, x0:x1]); C = box(Ls[y0:y1, x0:x1])
        if not R or not C:
            continue
        dx0 = (C[0] - R[0]) * k; dx1 = (C[1] - R[1]) * k
        dy0 = (C[2] - R[2]) * k; dy1 = (C[3] - R[3]) * k
        dw = (C[1] - C[0]) - (R[1] - R[0]); dh = (C[3] - C[2]) - (R[3] - R[2])
        acc.append((dx0, dx1, dy0, dy1, dw * k, dh * k, R[1] - R[0], ch[:22].replace("\n", "⏎")))
        if len(acc) <= n_show:
            print("%-24s | %+6.2f %+6.2f %+6.2f %+6.2f | %+6.2f %+6.2f"
                  % (acc[-1][7], dx0, dx1, dy0, dy1, dw * k, dh * k))
    if acc:
        v = np.array([r[:6] for r in acc], float)
        print("-" * 80)
        print("%-24s | %+6.2f %+6.2f %+6.2f %+6.2f | %+6.2f %+6.2f   n=%d"
              % ("均值", *v.mean(axis=0), len(acc)))
        print("%-24s | %6.2f %6.2f %6.2f %6.2f | %6.2f %6.2f" % ("散布σ", *v.std(axis=0)))
        # 相關性：Δw 是否隨行長單調（字距假說）
        wid = np.array([r[6] for r in acc], float)
        if len(wid) > 3 and wid.std() > 0:
            c = np.corrcoef(wid, v[:, 4])[0, 1]
            print("\n相關(設計行寬, Δw) = %+.3f  %s" % (c,
                  "← 正相關：像字距/字寬差" if c > 0.4 else
                  ("← 負相關" if c < -0.4 else "← 無關：非字距問題")))


if __name__ == "__main__":
    main()
