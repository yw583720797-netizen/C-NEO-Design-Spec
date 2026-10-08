"""按名称打印节点的原始 JSON（裁剪版，用于精确还原）
用法:
  python show.py <名称> [depth] [--index N] [--full]
  python show.py --list              列出所有唯一名称
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TREE = os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")

KEEP = {
    "id", "name", "type", "absoluteBoundingBox", "relativeTransform", "opacity", "visible",
    "fills", "strokes", "strokeWeight", "strokeAlign", "strokeDashes", "individualStrokeWeights",
    "cornerRadius", "rectangleCornerRadii", "effects", "blendMode", "isMask", "clipsContent",
    "layoutMode", "primaryAxisAlignItems", "counterAxisAlignItems", "primaryAxisSizingMode",
    "counterAxisSizingMode", "itemSpacing", "counterAxisSpacing", "paddingLeft", "paddingRight",
    "paddingTop", "paddingBottom", "layoutWrap", "layoutAlign", "layoutGrow", "layoutPositioning",
    "constraints", "characters", "style", "characterStyleOverrides", "styleOverrideTable",
    "fillGeometry", "strokeGeometry", "strokeCap", "strokeJoin", "arcData", "rotation",
    "isFixedAspectRatio", "componentId", "overrides", "componentProperties", "boundVariables",
    "exportSettings", "scrollBehavior",
}


def load():
    d = json.load(open(TREE, encoding="utf-8"))
    return list(d["nodes"].values())[0]["document"]


def trim(n, depth, maxd, full=False):
    o = {}
    for k, v in n.items():
        if k == "children":
            if depth >= maxd:
                if v:
                    o["_children_count"] = len(v)
            else:
                o["children"] = [trim(c, depth + 1, maxd, full) for c in v]
            continue
        if full or k in KEEP:
            o[k] = v
    return o


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    flags = {x for x in sys.argv[1:] if x.startswith("--")}
    doc = load()
    if not a or a[0] == "--list":
        names = sorted({str(n.get("name")) for n in _iter(doc)})
        print("\n".join(names))
        return
    needle = a[0]
    maxd = int(a[1]) if len(a) > 1 else 2
    idx = 0
    if "--index" in flags:
        idx = int(sys.argv[sys.argv.index("--index") + 1])
    hits = [n for n in _iter(doc) if needle == str(n.get("name")) or needle in str(n.get("name"))]
    if not hits:
        print("no match:", needle)
        return
    n = hits[min(idx, len(hits) - 1)]
    bb = n.get("absoluteBoundingBox") or {}
    print(f"# {n.get('name')} ({n.get('id')}) {bb.get('width')}x{bb.get('height')} @({bb.get('x')},{bb.get('y')})   [共 {len(hits)} 个匹配, index={idx}]")
    print(json.dumps(trim(n, 0, maxd, "--full" in flags), ensure_ascii=False, indent=1))


def _iter(n):
    yield n
    for c in n.get("children", []) or []:
        yield from _iter(c)


if __name__ == "__main__":
    main()
