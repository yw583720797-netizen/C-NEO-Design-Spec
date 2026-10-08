"""打印页面节点树轮廓。

用法: python outline.py <tag> [depth] [--at y0,y1]
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
RAW = os.path.join(ROOT, ".figma", "raw")


def load(tag):
    for base, pre in ((FRAMES, ""), (RAW, "tree_")):
        p = os.path.join(base, pre + tag + ".json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            return list(d["nodes"].values())[0]["document"]
    raise SystemExit("not found " + tag)


def main():
    tag = sys.argv[1]
    depth = int(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else 3
    win = None
    if "--at" in sys.argv:
        a = sys.argv[sys.argv.index("--at") + 1]
        win = tuple(float(x) for x in a.split(","))
    doc = load(tag)
    org = doc.get("absoluteBoundingBox") or {}
    ox, oy = org.get("x", 0), org.get("y", 0)
    lines = ["%s  %s  %sx%s  origin=(%s,%s)"
             % (tag, doc.get("name"), org.get("width"), org.get("height"), ox, oy)]
    if win:
        lines[0] += "   [仅显示 y %s..%s]" % win

    def walk(n, d):
        bb = n.get("absoluteBoundingBox") or {}
        y0 = bb.get("y", 0) - oy
        if win and not (y0 + bb.get("height", 0) > win[0] and y0 < win[1]):
            return
        vis = "" if n.get("visible", True) else "  [hidden]"
        fx = ""
        for e in n.get("effects") or []:
            if e.get("visible", True):
                fx += "%s(r=%s) " % (e.get("type"), e.get("radius") or e.get("startRadius"))
        fl = ""
        for f in (n.get("fills") or [])[:1]:
            if isinstance(f, dict):
                fl = f.get("type") or ""
                if fl == "SOLID":
                    c = f.get("color") or {}
                    fl = "#%02X%02X%02X@%.2f" % (int(255 * c.get("r", 0)), int(255 * c.get("g", 0)),
                                                 int(255 * c.get("b", 0)), c.get("a", 1))
        txt = ""
        if n.get("type") == "TEXT":
            s = (n.get("characters") or "").replace("\n", "\\n")
            txt = ' "%s"' % (s[:34] + ("…" if len(s) > 34 else ""))
        lines.append("%s%-2d %-13s %-26s y=%-8.1f x=%-8.1f %6.1fx%-7.1f %s%s%s%s"
                     % ("  " * (d + 1), d, n.get("type"), str(n.get("name"))[:26], y0,
                        bb.get("x", 0) - ox, bb.get("width", 0), bb.get("height", 0),
                        fl, fx, txt, vis))
        if d >= depth:
            return
        for c in n.get("children", []):
            walk(c, d + 1)

    if win:
        for c in doc.get("children", []):
            walk(c, 0)
    else:
        walk(doc, 0)
    txt = "\n".join(lines)
    p = os.path.join(ROOT, "_qa", "outline_%s.txt" % tag.replace(":", "-"))
    open(p, "w", encoding="utf-8").write(txt)
    print("->", p, len(lines), "lines")


if __name__ == "__main__":
    main()
