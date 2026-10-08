"""解析 Figma 节点树 -> 结构化设计规格摘要
用法:
  python digest.py outline <tree.json> [depth]
  python digest.py colors  <tree.json>
  python digest.py type    <tree.json>
  python digest.py dump    <tree.json> <node_name_substr>
"""
import json
import sys
from collections import Counter


def clamp(v):
    return max(0, min(255, int(round(v * 255))))


def fill_to_hex(f):
    c = f.get("color") or {}
    r, g, b = clamp(c.get("r", 0)), clamp(c.get("g", 0)), clamp(c.get("b", 0))
    a = c.get("a", 1) * f.get("opacity", 1)
    hx = f"#{r:02X}{g:02X}{b:02X}"
    return hx, round(a, 3)


def solid_of(node):
    out = []
    for f in node.get("fills") or []:
        if f.get("visible") is False:
            continue
        if f.get("type") == "SOLID":
            out.append(fill_to_hex(f))
    return out


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    return doc


def cmd_outline(path, depth=2):
    doc = load(path)
    print(f"# {doc.get('name')}  {doc.get('absoluteBoundingBox',{}).get('width')}x{doc.get('absoluteBoundingBox',{}).get('height')}")

    def walk(n, d=0):
        if d > depth:
            return
        bb = n.get("absoluteBoundingBox") or {}
        ind = "  " * d
        extra = ""
        if n.get("type") == "TEXT":
            extra = f'  "{n.get("characters","")[:44]}"'
        print(f"{ind}{n.get('type'):<11} {str(n.get('name'))[:46]:<48} y={bb.get('y')} {bb.get('width')}x{bb.get('height')}{extra}")
        for c in n.get("children", []):
            walk(c, d + 1)

    walk(doc)


def cmd_colors(path):
    doc = load(path)
    cnt = Counter()
    samples = {}

    def walk(n):
        for hx, a in solid_of(n):
            key = (hx, a)
            cnt[key] += 1
            samples.setdefault(key, str(n.get("name"))[:40])
        for c in n.get("children", []):
            walk(c)

    walk(doc)
    print(f"共 {len(cnt)} 种纯色，按出现次数:")
    for (hx, a), c in cnt.most_common():
        print(f"  {hx}  a={a:<5} x{c:<4}  e.g. {samples[(hx,a)]}")

    # 渐变
    grads = Counter()

    def walk2(n):
        for f in n.get("fills") or []:
            if f.get("type", "").startswith("GRADIENT"):
                stops = " -> ".join(f"{fill_to_hex({'color':s.get('color',{})})[0]}" for s in f.get("gradientStops", []))
                grads[(f.get("type"), stops)] += 1
        for c in n.get("children", []):
            walk2(c)

    walk2(doc)
    if grads:
        print(f"\n共 {len(grads)} 种渐变:")
        for (t, s), c in grads.most_common():
            print(f"  {t:<28} {s}  x{c}")


def cmd_type(path):
    doc = load(path)
    seen = {}

    def walk(n):
        if n.get("type") == "TEXT":
            st = n.get("style") or {}
            key = (
                st.get("fontFamily"), st.get("fontWeight"), st.get("fontSize"),
                round(st.get("lineHeightPx") or 0, 1), round(st.get("letterSpacing") or 0, 2),
                st.get("textAlignHorizontal"), st.get("textCase"),
                tuple(solid_of(n)),
            )
            seen.setdefault(key, []).append(n.get("characters", "")[:30])
        for c in n.get("children", []):
            walk(c)

    walk(doc)
    print(f"共 {len(seen)} 种文字样式:")
    for k, ex in sorted(seen.items(), key=lambda x: -(x[0][2] or 0)):
        fam, w, sz, lh, ls, al, tc, col = k
        print(f"  {fam} {w} {sz}px / lh {lh} / ls {ls} / {al} / case={tc} / {col}   x{len(ex)}  e.g. {ex[0]}")


def cmd_dump(path, needle):
    doc = load(path)
    hits = []

    def walk(n, d=0):
        if needle in str(n.get("name")):
            hits.append((n, d))
        for c in n.get("children", []):
            walk(c, d + 1)

    walk(doc)
    print(f"命中 {len(hits)} 处")
    for n, d in hits[:6]:
        bb = n.get("absoluteBoundingBox") or {}

        def walk2(x, dd):
            if dd > 5:
                return
            b = x.get("absoluteBoundingBox") or {}
            ind = "  " * dd
            s = solid_of(x)
            tx = f'  "{x.get("characters","")[:60]}"' if x.get("type") == "TEXT" else ""
            print(f"{ind}{x.get('type'):<10} {str(x.get('name'))[:34]:<36} ({b.get('x')},{b.get('y')}) {b.get('width')}x{b.get('height')} {s}{tx}")
            for c in x.get("children", []):
                walk2(c, dd + 1)

        print(f"\n--- {n.get('name')} @({bb.get('x')},{bb.get('y')}) {bb.get('width')}x{bb.get('height')} ---")
        for c in n.get("children", []):
            walk2(c, 1)


if __name__ == "__main__":
    a = sys.argv[1:]
    tree = a[1]
    if a[0] == "outline":
        cmd_outline(tree, int(a[2]) if len(a) > 2 else 2)
    elif a[0] == "colors":
        cmd_colors(tree)
    elif a[0] == "type":
        cmd_type(tree)
    elif a[0] == "dump":
        cmd_dump(tree, a[2])
