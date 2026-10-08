# -*- coding: utf-8 -*-
"""在 Figma 原始帧 JSON 中按区间列出节点（默认按页面 CSS 坐标）。

用法:
  python region_nodes.py <tag> <y0> <y1> [x0] [x1] [--all] [--text]
      --all   列出所有相交节点（默认只列最深的叶子/可见节点）
      --text  只列带文字内容的 TEXT 节点
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FR = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, ox, oy, depth, out, path):
    bb = n.get("absoluteBoundingBox")
    if bb:
        x = bb["x"] - ox
        y = bb["y"] - oy
        out.append((depth, n, x, y, bb["width"], bb["height"], path))
    for c in n.get("children", []) or []:
        walk(c, ox, oy, depth + 1, out, path + [n.get("name", "?")])


def main():
    a = sys.argv[1:]
    tag = a[0]
    y0, y1 = float(a[1]), float(a[2])
    rest = [v for v in a[3:] if not v.startswith("--")]
    x0 = float(rest[0]) if len(rest) > 0 else 0.0
    x1 = float(rest[1]) if len(rest) > 1 else 1920.0
    show_all = "--all" in a
    only_text = "--text" in a

    d = json.load(open(os.path.join(FR, tag + ".json"), encoding="utf-8"))
    root = list(d["nodes"].values())[0]["document"]
    ox = root["absoluteBoundingBox"]["x"]
    oy = root["absoluteBoundingBox"]["y"]
    nodes = []
    walk(root, ox, oy, 0, nodes, [])
    hits = []
    for depth, n, x, y, w, h, path in nodes:
        if y + h <= y0 or y >= y1:
            continue
        if x + w <= x0 or x >= x1:
            continue
        if only_text and n.get("type") != "TEXT":
            continue
        if not show_all and n.get("type") in ("FRAME", "GROUP"):
            # 只在没有子节点命中时列出
            if any(c.get("absoluteBoundingBox") for c in (n.get("children") or [])):
                continue
        txt = ""
        if n.get("type") == "TEXT":
            txt = "  \"" + (n.get("characters", "") or "").replace("\n", "\\n")[:40] + "\""
        fills = n.get("fills") or []
        fdesc = ""
        for f in fills:
            if f.get("type") == "SOLID" and f.get("visible") is not False:
                c = f.get("color", {})
                fdesc += " fill=#%02x%02x%02x@%.2f" % (
                    int(c.get("r", 0) * 255), int(c.get("g", 0) * 255),
                    int(c.get("b", 0) * 255), f.get("opacity", 1))
            elif f.get("type") in ("IMAGE", "VIDEO"):
                fdesc += " fill=%s(%s)" % (f["type"], (f.get("imageRef") or "")[:8])
        mask = " [isMask]" if n.get("isMask") else ""
        hits.append((y, x, depth, n.get("type"), n.get("name"), x, y, w, h, fdesc, mask, txt,
                     len(path)))
    hits.sort(key=lambda t: (t[0], t[1]))
    print("%-8s %-14s %-22s %8s %8s %8s %8s" % ("y", "type", "name", "x", "y", "w", "h"))
    for _, _, depth, t, name, x, y, w, h, fdesc, mask, txt, dl in hits:
        print("%-8.0f %-14s %-22s %8.0f %8.0f %8.0f %8.0f  d%-3d%s%s%s"
              % (y, t, (name or "")[:22], x, y, w, h, depth, fdesc, mask, txt))


if __name__ == "__main__":
    main()
