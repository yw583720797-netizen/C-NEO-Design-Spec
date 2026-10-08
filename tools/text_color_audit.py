# -*- coding: utf-8 -*-
"""審計正文文字顏色：設計稿（頂層 fills）vs 編譯產物。

Figma REST 的 TEXT 節點，填充在**節點頂層** `fills`，不在 `style` 裡；
`styleOverrideTable[k].fills` 才是 run 級覆蓋。本腳本按這條規則統計。

用法: python tools/text_color_audit.py
"""
import collections
import json
import os
import re

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
PAGES = os.path.join(ROOT, "site", "assets", "pages")


def rgba(f):
    """fill -> 顏色字串（含 opacity）"""
    c = f.get("color") or {}
    r, g, b = [int(round(255 * c.get(k, 0))) for k in "rgb"]
    a = float(c.get("a", 1))
    op = f.get("opacity", 1)
    a *= 1 if op is None else float(op)
    if a >= 0.999:
        return "#%02X%02X%02X" % (r, g, b)
    return "rgba(%d,%d,%d,%s)" % (r, g, b, round(a, 3))


def txt_colors(node):
    """回傳 (base_color, [run_colors])"""
    fills = [f for f in (node.get("fills") or []) if isinstance(f, dict)]
    solid = [f for f in fills if f.get("type") == "SOLID"]
    if solid:
        base = rgba(solid[0])
    elif fills:
        base = "<%s>" % "+".join(sorted(set(f.get("type", "?") for f in fills)))
    else:
        base = "<EMPTY>"
    runs = []
    tb = node.get("styleOverrideTable") or {}
    for k, v in tb.items():
        if not isinstance(v, dict):
            continue
        rf = [f for f in (v.get("fills") or []) if isinstance(f, dict)]
        rs = [f for f in rf if f.get("type") == "SOLID"]
        if rs:
            runs.append(rgba(rs[0]))
    return base, runs


def walk(n, base_cnt, run_cnt, page, hidden=False):
    """hidden=True 表示自身或任一祖先 visible:false（Figma 這樣的不繪製）。"""
    h = hidden or n.get("visible") is False
    if n.get("type") == "TEXT":
        b, rs = txt_colors(n)
        base_cnt[(b, h)].append(page)
        for r in rs:
            run_cnt[(r, h)].append(page)
    for k in n.get("children") or []:
        walk(k, base_cnt, run_cnt, page, h)


def main():
    base_cnt = collections.defaultdict(list)
    run_cnt = collections.defaultdict(list)
    nfiles = 0
    for fn in sorted(os.listdir(FRAMES)):
        if not fn.endswith(".json"):
            continue
        nfiles += 1
        d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        walk(doc, base_cnt, run_cnt, fn[:-5])

    def show(title, cnt):
        vis = collections.Counter()
        hid = collections.Counter()
        for (c, h), lst in cnt.items():
            (hid if h else vis)[c] += len(lst)
        print("=" * 76)
        print("%s   （可見 %d / 隱藏 %d）" % (title, sum(vis.values()), sum(hid.values())))
        print("=" * 76)
        print("  %-24s %8s %8s" % ("顏色", "可見", "隱藏"))
        for c in sorted(set(vis) | set(hid), key=lambda x: -(vis[x] + hid[x])):
            print("  %-24s %8d %8d" % (c, vis[c], hid[c]))
        print("  ── 可見 %d 種 / 隱藏 %d 種" % (len(vis), len(hid)))
        return vis

    print("設計稿：%d 個畫板" % nfiles)
    print()
    vis_base = show("A. TEXT 基色（按可見性拆分）", base_cnt)
    print()
    show("B. TEXT run 覆蓋色", run_cnt)

    # ---- 編譯產物
    pc = collections.Counter()
    total_div = 0
    nodiv = []
    for fn in sorted(os.listdir(PAGES)):
        if not fn.endswith(".js"):
            continue
        s = open(os.path.join(PAGES, fn), encoding="utf-8").read()
        i = s.find("window.CNEO_PAGES")
        if i < 0:
            continue
        body = s[i:]
        hits = re.findall(r"(?<![\w-])color:(#[0-9A-Fa-f]{3,8}|rgba?\([^)]*\))", body)
        total_div += len(re.findall(r"font-family:", body))
        if not hits:
            nodiv.append(fn[:-3])
        for h in hits:
            pc[h] += 1

    print()
    print("=" * 76)
    print("C. 編譯產物 color 聲明（%d 個文本 div 中命中 %d 條）" % (total_div, sum(pc.values())))
    print("=" * 76)
    for c, n in pc.most_common():
        print("  %-26s %5d 次" % (c, n))
    print("  ── 共 %d 種" % len(pc))
    print()
    print("  ⚠ 完全沒有任何 color 聲明的頁面（%d 頁）:" % len(nodiv))
    print("   ", ", ".join(nodiv))


if __name__ == "__main__":
    main()
