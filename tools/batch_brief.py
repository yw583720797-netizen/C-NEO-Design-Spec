"""批量紧凑提取（从 UTF-8 文件读取查询，避免 shell 编码问题）
queries.txt 每行: 节点名|depth|index
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
TREE = os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")


def hx(c):
    return "#%02X%02X%02X" % (round(c.get("r", 0) * 255), round(c.get("g", 0) * 255), round(c.get("b", 0) * 255))


def fills(n):
    out = []
    for f in n.get("fills") or []:
        if f.get("visible") is False:
            continue
        t = f.get("type")
        op = f.get("opacity", 1)
        if t == "SOLID":
            a = (f.get("color") or {}).get("a", 1) * op
            out.append(hx(f["color"]) + ("" if abs(a - 1) < .01 else f"/{a:.2f}"))
        elif t and t.startswith("GRADIENT"):
            st = " ".join(f"{hx(s['color'])}{'' if abs(s['color'].get('a',1)-1)<.01 else '@'+str(round(s['color'].get('a',1),2))} {round(s['position']*100)}%" for s in f.get("gradientStops", []))
            g = "linear" if t.endswith("LINEAR") else "radial"
            out.append(f"{g}([{st}])" + ("" if abs(op - 1) < .01 else f"/{op:.2f}"))
        elif t == "IMAGE":
            out.append("IMG:" + f.get("imageRef", "")[:8])
    return out


def strokes(n):
    if not n.get("strokes"):
        return ""
    s = n["strokes"][0]
    if s.get("type") != "SOLID":
        return ""
    return f" stroke={hx(s['color'])}/{n.get('strokeWeight')}/{n.get('strokeAlign')}"


def effects(n):
    out = []
    for e in n.get("effects") or []:
        if e.get("visible") is False:
            continue
        t = e.get("type")
        if t == "DROP_SHADOW":
            c = e.get("color") or {}
            out.append(f"shadow {hx(c)}@{round(c.get('a',1),2)} x{e.get('offset',{}).get('x')} y{e.get('offset',{}).get('y')} b{e.get('radius')} s{e.get('spread',0)} {e.get('blendMode')}")
        elif t == "LAYER_BLUR":
            out.append(f"blur({e.get('radius')})")
        elif t == "BACKGROUND_BLUR":
            out.append(f"backdropblur({e.get('radius')})")
        elif t == "GLASS":
            out.append("GLASS")
    return " | ".join(out)


def line(n, ind=0):
    bb = n.get("absoluteBoundingBox") or {}
    p = "  " * ind
    bits = [f"{p}{n.get('type'):<9} {str(n.get('name'))[:30]:<32}",
            f"({bb.get('x'):>8.1f},{bb.get('y'):>8.1f}) {bb.get('width'):>7.1f}x{bb.get('height'):<7.1f}"]
    f = fills(n)
    if f:
        bits.append("fill=" + ",".join(f))
    r = n.get("cornerRadius")
    rr = n.get("rectangleCornerRadii")
    if r:
        bits.append(f"r={r}")
    if rr and len(set(rr)) > 1:
        bits.append(f"radii={rr}")
    s = strokes(n)
    if s:
        bits.append(s.strip())
    if n.get("opacity") not in (None, 1):
        bits.append(f"op={round(n['opacity'],3)}")
    e = effects(n)
    if e:
        bits.append("{" + e + "}")
    if n.get("layoutMode") and n.get("layoutMode") != "NONE":
        bits.append(f"AUTO:{n['layoutMode']} gap{n.get('itemSpacing')} pad(L{n.get('paddingLeft')}R{n.get('paddingRight')}T{n.get('paddingTop')}B{n.get('paddingBottom')}) align({n.get('primaryAxisAlignItems')}/{n.get('counterAxisAlignItems')})")
    if n.get("clipsContent"):
        bits.append("clip")
    if n.get("type") == "TEXT":
        st = n.get("style") or {}
        bits.append(f"“{n.get('characters','')[:70]}” [{st.get('fontFamily')} {st.get('fontWeight')} {st.get('fontSize')}/{st.get('lineHeightPx')} ls{st.get('letterSpacing')} {st.get('textAlignHorizontal')}]")
    return " ".join(x for x in bits if x)


def walk(n, ind, maxd, out):
    out.append(line(n, ind))
    if ind >= maxd:
        if n.get("children"):
            out.append("  " * ind + f"... ({len(n['children'])} children)")
        return
    for c in n.get("children", []) or []:
        walk(c, ind + 1, maxd, out)


def it(n):
    yield n
    for c in n.get("children", []) or []:
        yield from it(c)


def main():
    qf = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, ".figma", "dumps", "queries.txt")
    of = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, ".figma", "dumps", "_brief.log")
    doc = list(json.load(open(TREE, encoding="utf-8"))["nodes"].values())[0]["document"]
    alln = list(it(doc))
    out = []
    for raw in open(qf, encoding="utf-8"):
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        parts = raw.split("|")
        needle = parts[0].strip()
        maxd = int(parts[1]) if len(parts) > 1 and parts[1].strip() else 2
        idx = int(parts[2]) if len(parts) > 2 and parts[2].strip() else 0
        hits = [n for n in alln if needle == str(n.get("name"))] or [n for n in alln if needle in str(n.get("name"))]
        if not hits:
            out.append(f"### NOT FOUND: {needle}")
            continue
        n = hits[min(idx, len(hits) - 1)]
        bb = n.get("absoluteBoundingBox") or {}
        out.append(f"\n### {n.get('name')} ({n.get('id')}) @({bb.get('x')},{bb.get('y')}) {bb.get('width')}x{bb.get('height')}  [match {len(hits)} idx {idx}]")
        walk(n, 1, maxd, out)
    open(of, "w", encoding="utf-8").write("\n".join(out))
    print("written", of, len(out), "lines")


if __name__ == "__main__":
    main()
