# -*- coding: utf-8 -*-
"""定位：某个 css y 区间里有哪些节点（默认只看 TEXT）。

block_diag.py 告诉你「css y=7532..7832 这块错得最狠」，
本工具接着回答「这块在画板里是什么」——节点名、类型、绝对坐标、字号/行高/字距、
文本样式与内容，直接和产物对照。

用法:
  python node_at.py <tag> <y0> <y1> [--x0 A] [--x1 B] [--all] [--limit 40]
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
RAW = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, out, root):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out, root)


def base_style(n):
    """TEXT 的填充在节点顶层 fills（run 覆盖才在 styleOverrideTable）。"""
    st = dict(n.get("style") or {})
    if n.get("fills"):
        st["_fills"] = n["fills"]
    if n.get("textCase"):
        st["_textCase"] = n["textCase"]
    return st


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        print(__doc__)
        return
    tag, y0, y1 = a[0], float(a[1]), float(a[2])
    x0 = float(a[a.index("--x0") + 1]) if "--x0" in a else -1e9
    x1 = float(a[a.index("--x1") + 1]) if "--x1" in a else 1e9
    lim = int(a[a.index("--limit") + 1]) if "--limit" in a else 40
    only_text = "--all" not in a

    doc = json.load(open(os.path.join(RAW, tag + ".json"), encoding="utf-8"))
    root = list(doc["nodes"].values())[0]["document"]
    rb = root["absoluteBoundingBox"]
    ox, oy = rb["x"], rb["y"]
    nodes = []
    walk(root, nodes, root)
    print("画板 %s  「%s」  %dx%d  css 原点偏移 x=%.0f y=%.0f  共 %d 节点"
          % (tag, root.get("name"), rb["width"], rb["height"], ox, oy, len(nodes)))

    hit = []
    if "--all" in a:
        for n in nodes:
            b = n.get("absoluteBoundingBox")
            if not b or not b.get("width") or not b.get("height"):
                continue
            cy0, cy1 = b["y"] - oy, b["y"] + b["height"] - oy
            cx0, cx1 = b["x"] - ox, b["x"] + b["width"] - ox
            if cy1 <= y0 or cy0 >= y1:
                continue
            if cx1 <= x0 or cx0 >= x1:
                continue
            hit.append((cy0, n, (cx0, cy0, b["width"], b["height"])))
    else:
        for n in nodes:
            if n.get("type") != "TEXT":
                continue
            b = n.get("absoluteBoundingBox")
            if not b or not b.get("height"):
                continue
            cy0, cy1 = b["y"] - oy, b["y"] + b["height"] - oy
            cx0, cx1 = b["x"] - ox, b["x"] + b["width"] - ox
            if cy1 <= y0 or cy0 >= y1:
                continue
            if cx1 <= x0 or cx0 >= x1:
                continue
            hit.append((cy0, n, (cx0, cy0, b["width"], b["height"])))

    hit.sort(key=lambda t: (t[0], t[2][0]))
    print("命中 %d 个%s（css y %.0f..%.0f）：\n"
          % (len(hit), "" if only_text else "节点", y0, y1))
    for cy0, n, (cx, cy, w, h) in hit[:lim]:
        st = base_style(n)
        fs = st.get("fontSize")
        lh = st.get("lineHeightPx")
        ls = st.get("letterSpacing")
        fam = st.get("fontFamily")
        extra = ""
        if n.get("type") == "TEXT":
            extra = "  fs=%s lh=%s ls=%s fam=%s" % (fs, lh, ls, fam)
        print("  %-9s %-28s css(%7.1f,%7.1f) %7.1fx%-7.1f%s"
              % (n.get("type"), (n.get("name") or "")[:28], cx, cy, w, h, extra))
        if n.get("type") == "TEXT":
            ch = (n.get("characters") or "").replace("\n", "⏎")
            print("            文: %s" % (ch[:150] + ("..." if len(ch) > 150 else "")))
            if len(hit) == 1 or lim <= 12:
                for k in ("textAlignHorizontal", "textAlignVertical",
                          "textAutoResize", "lineHeightPercentFontSize"):
                    if st.get(k) is not None:
                        print("            %s=%s" % (k, st[k]))

    if len(hit) > lim:
        print("\n（只显示前 %d 个，共 %d）" % (lim, len(hit)))


if __name__ == "__main__":
    main()
