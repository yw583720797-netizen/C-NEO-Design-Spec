"""把节点树压平成一行一节点的清单，按 y 排序，方便按区块读取
用法: python flatten.py <tree.json> <out.txt> [maxdepth]
"""
import json
import sys


def clamp(v):
    return max(0, min(255, int(round(v * 255))))


def hexs(c):
    return f"#{clamp(c.get('r',0)):02X}{clamp(c.get('g',0)):02X}{clamp(c.get('b',0)):02X}"


def paints(node, key):
    out = []
    for f in node.get(key) or []:
        if f.get("visible") is False:
            continue
        t = f.get("type")
        if t == "SOLID":
            c = f.get("color") or {}
            op = c.get("a", 1) * f.get("opacity", 1)
            out.append(hexs(c) if abs(op - 1) < 0.01 else f"{hexs(c)}@{op:.2f}")
        elif t and t.startswith("GRADIENT"):
            st = ">".join(hexs(s.get("color", {})) for s in f.get("gradientStops", []))
            extra = ""
            if f.get("gradientHandlePositions"):
                extra = "@" + ",".join(
                    f"({round(p.get('x',0),2)},{round(p.get('y',0),2)})" for p in f["gradientHandlePositions"]
                )
            out.append(f"{t.replace('GRADIENT_','')}[{st}]{extra}")
        elif t in ("IMAGE", "VIDEO"):
            out.append("IMG")
    return out


def main():
    tree, out = sys.argv[1], sys.argv[2]
    maxd = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    d = json.load(open(tree, encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    ox = (doc.get("absoluteBoundingBox") or {}).get("x", 0)
    oy = (doc.get("absoluteBoundingBox") or {}).get("y", 0)
    rows = []

    def walk(n, path, dep):
        if dep > maxd:
            return
        bb = n.get("absoluteBoundingBox") or {}
        x = (bb.get("x") or 0) - ox
        y = (bb.get("y") or 0) - oy
        typ = n.get("type")
        seg = [f"y{y:>8.1f} x{x:>8.1f} {bb.get('width',0):>8.1f}x{bb.get('height',0):<8.1f}"]
        seg.append(f"{typ:<11}")
        seg.append(str(n.get("name"))[:30].ljust(31))
        if n.get("visible") is False:
            seg.append("HIDDEN")
        s = paints(n, "fills")
        if s:
            seg.append("fill:" + ",".join(s)[:50])
        st = n.get("strokes") or []
        if st and n.get("strokeWeight"):
            seg.append(f"str:{hexs(st[0].get('color') or {})}/{n.get('strokeWeight')}")
        r = n.get("cornerRadius")
        if r is None:
            rr = n.get("rectangleCornerRadii")
            if rr:
                r = "/".join(str(int(v)) if v == int(v) else str(v) for v in rr)
        if r:
            seg.append(f"r:{r}")
        if n.get("opacity") not in (None, 1):
            seg.append(f"op:{round(n.get('opacity'),2)}")
        for e in n.get("effects") or []:
            if e.get("visible") is not False:
                c = e.get("color") or {}
                seg.append(
                    f"fx:{e.get('type')}/{hexs(c)}@{round(c.get('a',1),2)}"
                    f"/y{e.get('offset',{}).get('y')}/b{e.get('radius')}"
                )
        if typ == "TEXT":
            tst = n.get("style") or {}
            seg.append(f"TXT<{n.get('characters','')}>")
            seg.append(
                f"[{tst.get('fontFamily')}|{tst.get('fontWeight')}|{tst.get('fontSize')}|lh{tst.get('lineHeightPx')}"
                f"|ls{tst.get('letterSpacing')}|{tst.get('textAlignHorizontal')}"
                + (f"|{tst.get('textCase')}" if tst.get("textCase") else "")
                + "]"
            )
        if n.get("layoutMode") and n.get("layoutMode") != "NONE":
            seg.append(
                f"AUTO{n.get('layoutMode')[0]}/gap{n.get('itemSpacing')}"
                f"/pad{n.get('paddingLeft')},{n.get('paddingTop')},{n.get('paddingRight')},{n.get('paddingBottom')}"
                f"/{n.get('primaryAxisAlignItems','')},{n.get('counterAxisAlignItems','')}"
            )
        if n.get("clipsContent"):
            seg.append("CLIP")
        if n.get("rotation"):
            seg.append(f"rot{round(n['rotation'],2)}")
        seg.append("| " + path)
        rows.append((y, x, "  " * dep + " ".join(str(s) for s in seg)))
        for c in n.get("children", []):
            walk(c, path + "/" + str(c.get("name"))[:20], dep + 1)

    walk(doc, doc.get("name", "root"), 0)
    rows.sort(key=lambda t: (round(t[0] / 4), t[1]))
    with open(out, "w", encoding="utf-8") as f:
        for _, _, line in rows:
            f.write(line + "\n")
    print(f"wrote {len(rows)} nodes -> {out}")

    import collections
    c = collections.Counter(r[2].strip().split(" ")[0].replace("y", "") for r in rows)
    print("y range:", min(r[0] for r in rows), "->", max(r[0] for r in rows))


if __name__ == "__main__":
    main()
