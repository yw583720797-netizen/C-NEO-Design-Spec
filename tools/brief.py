"""紧凑规格提取：输出可直接用于写 CSS 的字段
用法: python brief.py <名称片段> [--index N]
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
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
            st = " ".join(f"{hx(s['color'])} {round(s['position']*100)}%" for s in f.get("gradientStops", []))
            # handle positions
            g = "LINEAR" if t.endswith("LINEAR") else "RADIAL"
            out.append(f"GRAD{g}[{st}]{'' if abs(op-1)<.01 else f'/{op:.2f}'}")
        elif t == "IMAGE":
            out.append("IMG:" + f.get("imageRef", "")[:8])
    return out


def strokes(n):
    if not n.get("strokes"):
        return ""
    s = n["strokes"][0]
    if s.get("type") != "SOLID":
        return ""
    w = n.get("strokeWeight")
    al = n.get("strokeAlign")
    return f" stroke={hx(s['color'])}/{w}/{al}"


def effects(n):
    out = []
    for e in n.get("effects") or []:
        if e.get("visible") is False:
            continue
        t = e.get("type")
        if t == "DROP_SHADOW":
            c = e.get("color") or {}
            out.append(f"shadow {hx(c)}@{round(c.get('a',1),2)} x{e.get('offset',{}).get('x')} y{e.get('offset',{}).get('y')} blur{e.get('radius')} spread{e.get('spread',0)} {e.get('blendMode')}")
        elif t == "LAYER_BLUR":
            out.append(f"blur({e.get('radius')})")
        elif t == "BACKGROUND_BLUR":
            out.append(f"backdrop-blur({e.get('radius')})")
        elif t == "GLASS":
            out.append("GLASS")
    return " | ".join(out) if out else ""


def geom(n):
    r = n.get("cornerRadius")
    rr = n.get("rectangleCornerRadii")
    s = ""
    if r:
        s += f" r={r}"
    if rr and len(set(rr)) > 1:
        s += f" radii={rr}"
    return s


def line(n, ind=0):
    bb = n.get("absoluteBoundingBox") or {}
    p = "  " * ind
    bits = [f"{p}{n.get('type'):<9} {str(n.get('name'))[:30]:<32}"]
    bits.append(f"({bb.get('x'):>8.1f},{bb.get('y'):>8.1f}) {bb.get('width'):>7.1f}x{bb.get('height'):<7.1f}")
    f = fills(n)
    if f:
        bits.append("fill=" + ",".join(f))
    bits.append(geom(n).strip())
    bits.append(strokes(n).strip())
    if n.get("opacity") not in (None, 1):
        bits.append(f"op={round(n['opacity'],3)}")
    e = effects(n)
    if e:
        bits.append("{" + e + "}")
    if n.get("layoutMode") and n.get("layoutMode") != "NONE":
        bits.append(f"AUTO:{n['layoutMode']} gap{n.get('itemSpacing')} pad(L{n.get('paddingLeft')} R{n.get('paddingRight')} T{n.get('paddingTop')} B{n.get('paddingBottom')}) align({n.get('primaryAxisAlignItems')}/{n.get('counterAxisAlignItems')})")
    if n.get("clipsContent"):
        bits.append("clip")
    if n.get("type") == "TEXT":
        st = n.get("style") or {}
        bits.append(f"“{n.get('characters','')[:60]}” [{st.get('fontFamily')} {st.get('fontWeight')} {st.get('fontSize')}/{st.get('lineHeightPx')} ls{st.get('letterSpacing')} {st.get('textAlignHorizontal')}]")
    return " ".join(x for x in bits if x)


def walk(n, ind, maxd):
    print(line(n, ind))
    if ind >= maxd:
        if n.get("children"):
            print("  " * ind + f"... ({len(n['children'])} children)")
        return
    for c in n.get("children", []) or []:
        walk(c, ind + 1, maxd)


def it(n):
    yield n
    for c in n.get("children", []) or []:
        yield from it(c)


def main():
    a = sys.argv[1:]
    needle = a[0]
    maxd = 2
    idx = 0
    if "--index" in a:
        idx = int(a[a.index("--index") + 1])
    for x in a:
        if x.isdigit() and x != needle:
            maxd = int(x)
    doc = list(json.load(open(TREE, encoding="utf-8"))["nodes"].values())[0]["document"]
    hits = [n for n in it(doc) if needle == str(n.get("name"))]
    if not hits:
        hits = [n for n in it(doc) if needle in str(n.get("name"))]
    if not hits:
        print("no match:", needle)
        return
    n = hits[min(idx, len(hits) - 1)]
    bb = n.get("absoluteBoundingBox") or {}
    print(f"### {n.get('name')} ({n.get('id')}) @({bb.get('x')},{bb.get('y')}) {bb.get('width')}x{bb.get('height')}  [match {len(hits)} idx {idx}]")
    walk(n, 0, maxd)


if __name__ == "__main__":
    main()
