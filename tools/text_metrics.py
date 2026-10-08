# -*- coding: utf-8 -*-
"""文字墨迹几何量测：对指定（或自动挑样的）TEXT 节点，在参考图与实拍图上分别
求「墨迹外接框 + 质心 + 墨量」，比较四组量：
    Δcx / Δcy      位置偏移（CSS px）
    Δw / Δh        墨迹尺寸差（字号/字距/字重）
    ink 比         墨量比（字重）
按字号×字重分组统计，可以直接看出「是不是某个字号/字重整体不对」。

用法:
  python text_metrics.py <tag> [--n 12] [--out json]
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


def ink_box(L, thr=18.0):
    """相对本块最亮背景的暗墨迹外接框 + 质心 + 墨量。"""
    bg = np.percentile(L, 92)
    m = (bg - L) > thr
    if m.sum() < 6:
        return None
    ys, xs = np.nonzero(m)
    w = xs.max() - xs.min() + 1
    h = ys.max() - ys.min() + 1
    wgt = (bg - L) * m
    return {"x0": int(xs.min()), "y0": int(ys.min()), "w": int(w), "h": int(h),
            "cx": float((xs * wgt[m]).sum() / wgt[m].sum()),
            "cy": float((ys * wgt[m]).sum() / wgt[m].sum()),
            "ink": float(wgt.sum())}


def main():
    a = sys.argv[1:]
    tag = a[0]
    n_show = 12
    if "--n" in a:
        n_show = int(a[a.index("--n") + 1])
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    shot = np.asarray(Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB"), np.float32)
    H = min(ref.shape[0], shot.shape[0])
    W = min(ref.shape[1], shot.shape[1])
    Lr, Ls = lum(ref[:H, :W]), lum(shot[:H, :W])

    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []
    walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0

    groups = defaultdict(list)
    print("%-6s %-6s | %-28s | %7s %7s | %7s %7s | %6s" %
          ("fs", "fw", "内容", "Δcx", "Δcy", "Δw", "Δh", "ink比"))
    print("-" * 92)
    for n in nodes:
        if n.get("visible") is False or n.get("type") != "TEXT":
            continue
        bb = n.get("absoluteBoundingBox")
        ch = (n.get("characters") or "")
        if not bb or not ch.strip():
            continue
        st = n.get("style") or {}
        x0 = int(round((bb["x"] - ox) * S)); y0 = int(round((bb["y"] - oy) * S))
        x1 = int(round((bb["x"] - ox + bb["width"]) * S)); y1 = int(round((bb["y"] - oy + bb["height"]) * S))
        pad = 3
        X0, Y0 = max(0, x0 - pad), max(0, y0 - pad)
        X1, Y1 = min(W, x1 + pad), min(H, y1 + pad)
        if X1 - X0 < 4 or Y1 - Y0 < 4:
            continue
        r = ink_box(Lr[Y0:Y1, X0:X1])
        s = ink_box(Ls[Y0:Y1, X0:X1])
        if not r or not s:
            continue
        dcx = (s["cx"] - r["cx"]) / S
        dcy = (s["cy"] - r["cy"]) / S
        dw = (s["w"] - r["w"]) / S
        dh = (s["h"] - r["h"]) / S
        ratio = s["ink"] / r["ink"] if r["ink"] else 0
        key = (st.get("fontSize"), st.get("fontWeight"), st.get("fontFamily"))
        groups[key].append((dcx, dcy, dw, dh, ratio, ch[:26].replace("\n", "⏎"), r["w"] / S))
        if len(groups[key]) <= 2:
            print("%-6s %-6s | %-28s | %7.2f %7.2f | %7.2f %7.2f | %6.3f" %
                  (st.get("fontSize"), st.get("fontWeight"), ch[:26].replace("\n", "⏎"),
                   dcx, dcy, dw, dh, ratio))

    print("\n" + "=" * 92)
    print("按 (字号, 字重, 字体) 分组 —— 单位 CSS px")
    print("=" * 92)
    print("%-24s %5s | %8s %8s | %8s %8s | %8s %8s" %
          ("组", "n", "Δcx均值", "Δcx散布", "Δcy均值", "Δcy散布", "ink比中位", "墨宽"))
    for k in sorted(groups, key=lambda k: (-len(groups[k]))):
        v = np.array([[x[0], x[1], x[2], x[3], x[4]] for x in groups[k]], float)
        print("%-24s %5d | %8.3f %8.3f | %8.3f %8.3f | %8.3f %8.2f" %
              ("%s/%s" % (k[0], k[1]), len(v), v[:, 0].mean(), v[:, 0].std(),
               v[:, 1].mean(), v[:, 1].std(), float(np.median(v[:, 4])),
               float(np.median([x[6] for x in groups[k]]))))
        bad = [x for x in groups[k] if abs(x[0]) > 1.5 or abs(x[1]) > 1.5 or
               x[4] < 0.94 or x[4] > 1.06]
        if bad:
            print("        ↳ 异常 %d 条:" % len(bad))
            for x in bad[:6]:
                print("           Δcx%+6.2f Δcy%+6.2f ink%.3f  %s"
                      % (x[0], x[1], x[4], x[5][:30]))


if __name__ == "__main__":
    main()
