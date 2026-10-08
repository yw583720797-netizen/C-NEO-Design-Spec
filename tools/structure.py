"""打印指定根节点的结构树（含坐标/尺寸/纯色/文本）
用法: python structure.py <tree.json> <根节点名片段> [depth] [minWidth]
"""
import json
import sys


def clamp(v):
    return max(0, min(255, int(round(v * 255))))


def solid(node):
    out = []
    for f in node.get("fills") or []:
        if f.get("visible") is False:
            continue
        t = f.get("type")
        if t == "SOLID":
            c = f.get("color") or {}
            op = c.get("a", 1) * f.get("opacity", 1)
            hx = f"#{clamp(c.get('r',0)):02X}{clamp(c.get('g',0)):02X}{clamp(c.get('b',0)):02X}"
            out.append(hx if abs(op - 1) < 0.01 else f"{hx}@{op:.2f}")
        elif t and t.startswith("GRADIENT"):
            stops = ">".join(
                f"#{clamp(s.get('color',{}).get('r',0)):02X}{clamp(s.get('color',{}).get('g',0)):02X}{clamp(s.get('color',{}).get('b',0)):02X}"
                for s in f.get("gradientStops", [])
            )
            out.append(f"{t.replace('GRADIENT_','')}[{stops}]")
        elif t in ("IMAGE", "VIDEO"):
            out.append("IMAGE")
    return out


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return list(d["nodes"].values())[0]["document"]


def find(doc, needle):
    hits = []

    def walk(n):
        if needle in str(n.get("name")):
            hits.append(n)
        for c in n.get("children", []):
            walk(c)

    walk(doc)
    return hits


def main():
    path, needle = sys.argv[1], sys.argv[2]
    maxd = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    doc = load(path)
    hits = find(doc, needle)
    if not hits:
        print("no match")
        return
    root = hits[0]
    badv = root.get("absoluteBoundingBox") or {}
    print(f"ROOT {root.get('name')} ({root.get('id')}) {badv.get('width')}x{badv.get('height')} @({badv.get('x')},{badv.get('y')})  fills={solid(root)}")
    print(f"     opacity={root.get('opacity')} radius={root.get('cornerRadius')} strokes={[(s.get('type'), s.get('color')) for s in (root.get('strokes') or [])][:2]}")

    def walk(n, d=1):
        if d > maxd:
            return
        bb = n.get("absoluteBoundingBox") or {}
        ind = "  " * d
        typ = n.get("type")
        bits = [f"{typ:<10}", f"{str(n.get('name'))[:36]:<38}"]
        bits.append(f"({bb.get('x'):>9.1f},{bb.get('y'):>9.1f}) {bb.get('width'):>8.1f}x{bb.get('height'):<8.1f}")
        s = solid(n)
        if s:
            bits.append("fill=" + ",".join(s)[:44])
        r = n.get("cornerRadius") or n.get("rectangleCornerRadii")
        if r:
            bits.append(f"r={r}")
        if n.get("opacity") not in (None, 1):
            bits.append(f"op={n.get('opacity')}")
        st = n.get("strokes") or []
        if st:
            sw = n.get("strokeWeight")
            col = st[0].get("color") or {}
            bits.append(f"stroke=#{clamp(col.get('r',0)):02X}{clamp(col.get('g',0)):02X}{clamp(col.get('b',0)):02X}/{sw}")
        ef = n.get("effects") or []
        for e in ef:
            if e.get("visible") is not False:
                c = e.get("color") or {}
                bits.append(f"fx={e.get('type')} #{clamp(c.get('r',0)):02X}{clamp(c.get('g',0)):02X}{clamp(c.get('b',0)):02X}@{round(c.get('a',1),2)} y{e.get('offset',{}).get('y')} b{e.get('radius')} s{e.get('spread')}")
        if typ == "TEXT":
            tst = n.get("style") or {}
            bits.append(f'<<{n.get("characters","")[:70]}>>')
            bits.append(f"[{tst.get('fontFamily')} {tst.get('fontWeight')} {tst.get('fontSize')}/{tst.get('lineHeightPx')} ls{tst.get('letterSpacing')} {tst.get('textAlignHorizontal')}]")
        if n.get("layoutMode") and n.get("layoutMode") != "NONE":
            bits.append(f"AUTO:{n.get('layoutMode')} gap{n.get('itemSpacing')} pad({n.get('paddingLeft')},{n.get('paddingRight')},{n.get('paddingTop')},{n.get('paddingBottom')})")
        print(ind + " ".join(bits))
        for c in n.get("children", []):
            walk(c, d + 1)

    for c in root.get("children", []):
        walk(c, 1)


if __name__ == "__main__":
    main()
