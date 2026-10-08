# -*- coding: utf-8 -*-
"""量 Figma 列表（lineTypes / lineIndentations）在稿面上的真实几何。

设计稿 PNG 上「• 1. 模型交付…」的项目符号在 REST JSON 里**不存在**——
Figma 把它当渲染期产物，只在节点上留 `lineTypes` / `lineIndentations` 两个数组。
所以缩进量只能从像素上反推：项目符号与正文之间一定有一段横向空白，
把它当分界，左边那一小簇就是符号，右边就是正文起点。

用法:
  python list_metrics.py [tag ...] [--max 6] [--levels 1]
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
RAW = os.path.join(ROOT, ".figma", "raw", "frames")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")


def ref_scale(tag):
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            return float(m[tag]["S"])
    return None


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def clusters(col_on, gap):
    """把 True 列段按空隙 gap 合并成簇，返回 [(x0, x1)]。"""
    xs = np.flatnonzero(col_on)
    if xs.size == 0:
        return []
    out = []
    s = p = xs[0]
    for v in xs[1:]:
        if v - p > gap:
            out.append((int(s), int(p) + 1))
            s = v
        p = v
    out.append((int(s), int(p) + 1))
    return out


def rows_of(ink, min_ink):
    on = ink.sum(axis=1) >= min_ink
    out = []
    y = 0
    n = len(on)
    while y < n:
        if not on[y]:
            y += 1
            continue
        y0 = y
        while y < n and on[y]:
            y += 1
        out.append((y0, y))
    return out


def main():
    a = sys.argv[1:]
    mx = int(a[a.index("--max") + 1]) if "--max" in a else 6
    want = a[a.index("--levels") + 1] if "--levels" in a else None
    tags = [x for x in a if not x.startswith("--")
            and not (a.index(x) > 0 and a[a.index(x) - 1] in ("--max", "--levels"))]
    if not tags:
        tags = sorted(os.path.splitext(os.path.basename(p))[0]
                      for p in os.listdir(RAW))
    grand = []
    for tag in tags:
        doc = json.load(open(os.path.join(RAW, tag + ".json"), encoding="utf-8"))
        root = list(doc["nodes"].values())[0]["document"]
        nodes = []
        walk(root, nodes)
        picks = []
        for n in nodes:
            if n.get("type") != "TEXT":
                continue
            lt = n.get("lineTypes") or []
            if not lt or all(x == "NONE" for x in lt):
                continue
            picks.append(n)
        if not picks:
            continue
        ref = Image.open(os.path.join(REFS, tag + ".png")).convert("L")
        S = ref_scale(tag) or (ref.size[0] / 1920.0)
        rb = root["absoluteBoundingBox"]
        ox, oy = rb["x"], rb["y"]
        arr = np.asarray(ref, dtype=np.int16)
        print("== %s ==  S=%.5f  列表文本节点 %d 个" % (tag, S, len(picks)))
        shown = 0
        for n in picks:
            b = n.get("absoluteBoundingBox")
            if not b:
                continue
            lt = n.get("lineTypes") or []
            li = n.get("lineIndentations") or [0] * len(lt)
            if want and all(str(v) != want for v in li):
                continue
            cx, cy = b["x"] - ox, b["y"] - oy
            px0, py0 = int(round(cx * S)), int(round(cy * S))
            px1 = min(arr.shape[1], int(round((cx + b["width"]) * S)))
            py1 = min(arr.shape[0], int(round((cy + b["height"] + 8) * S)))
            if px1 - px0 < 20 or py1 - py0 < 10:
                continue
            reg = arr[py0:py1, px0:px1]
            ink = reg < 200
            min_ink = max(1, (px1 - px0) // 500)
            rr = rows_of(ink, min_ink)
            if not rr:
                continue
            f0 = rr[0]
            c = clusters(ink[f0[0]:f0[1]].any(axis=0), max(2, int(3 * S)))
            fs = (n.get("style") or {}).get("fontSize")
            head = "%s fs=%-5s lvl=%-2s types=%s  nodeX=%.1f  w=%.0f 行数=%d" % (
                (n.get("name") or "")[:16], fs, li[0] if li else 0,
                ",".join(sorted(set(lt)))[:18], cx, b["width"], len(rr))
            print("  " + head)
            if len(c) >= 2:
                b0 = (c[0][0] + px0) / S, (c[0][1] + px0) / S
                t0 = (c[1][0] + px0) / S
                print("     符号 x=%.1f..%.1f（中心 %.1f，宽 %.1f）  正文起 x=%.1f  "
                      "→ 相对节点 +%.1f / 符号中心左移 %.1f"
                      % (b0[0], b0[1], (b0[0] + b0[1]) / 2, b0[1] - b0[0], t0,
                         t0 - cx, t0 - cx - (b0[0] + b0[1]) / 2))
                grand.append((li[0] if li else 0, t0 - cx, (b0[0] + b0[1]) / 2 - cx, fs))
            else:
                print("     只找到 %d 簇：%s（符号与正文粘在一起或该行没符号）"
                      % (len(c), [((x0 + px0) / S, (x1 + px0) / S) for x0, x1 in c]))
            shown += 1
            if shown >= mx:
                break
        print()

    if grand:
        print("=== 汇总（相对节点的缩进 / 符号中心 / 字号）===")
        import collections
        g = collections.defaultdict(list)
        for lvl, t, bc, fs in grand:
            g[(lvl, fs)].append((t, bc))
        for k in sorted(g, key=lambda x: (x[0], str(x[1]))):
            v = g[k]
            tm = sum(x[0] for x in v) / len(v)
            bm = sum(x[1] for x in v) / len(v)
            print("  级别=%s 字号=%s  样本=%2d  正文缩进=%.2f  符号中心=%.2f"
                  % (k[0], k[1], len(v), tm, bm))


if __name__ == "__main__":
    main()
