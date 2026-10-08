"""扫描节点树，汇总出现过的字段与取值枚举，供编译器覆盖设计。

用法: python schema.py <tag> [<tag> ...]
  tag 形如 1023-374（.figma/raw/frames/<tag>.json）或 tree_1023-374
"""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
RAW = os.path.join(ROOT, ".figma", "raw")

ENUM_FIELDS = [
    "blendMode", "strokeAlign", "scaleMode", "imageTransform", "textAlignHorizontal",
    "textAlignVertical", "textAutoResize", "constraints", "layoutAlign", "layoutMode",
    "primaryAxisAlignItems", "counterAxisAlignItems", "primaryAxisSizingMode",
    "counterAxisSizingMode", "isMask", "booleanOperation", "arcData", "dashPattern",
    "cornerRadius", "rectangleCornerRadii", "clipsContent", "layoutPositioning",
    "itemReverseZIndex", "strokesIncludedInLayout", "stackWrap", "stackPrimaryAlignItems",
    "stackCounterAlignItems", "stackMode", "stackPositioning", "stackSpacing",
    "stackPadding", "stackPrimarySizing", "stackCounterSizing", "stackWrapMode",
]


def load(tag):
    for base, pre in ((FRAMES, ""), (RAW, "tree_")):
        p = os.path.join(base, pre + tag + ".json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            return list(d["nodes"].values())[0]["document"]
    raise SystemExit("not found: " + tag)


def main():
    tags = sys.argv[1:]
    types = defaultdict(int)
    keys = defaultdict(set)
    enums = defaultdict(Counter)
    fills = defaultdict(int)
    effects = defaultdict(int)
    gradtypes = defaultdict(int)
    fonts = defaultdict(int)
    missing_bb = 0
    total = 0

    def walk(n):
        nonlocal missing_bb, total
        total += 1
        t = n.get("type")
        types[t] += 1
        for k, v in n.items():
            keys[t].add(k)
            if k in ENUM_FIELDS:
                try:
                    enums[k][json.dumps(v, ensure_ascii=False)[:90]] += 1
                except Exception:
                    pass
        for f in n.get("fills") or []:
            if isinstance(f, dict):
                ft = f.get("type")
                fills[ft] += 1
                if ft and ft.startswith("GRADIENT"):
                    gradtypes[ft] += 1
        for e in n.get("effects") or []:
            if isinstance(e, dict):
                effects[e.get("type")] += 1
        if t == "TEXT":
            st = n.get("style") or {}
            fonts["%s|%s|%s|%s" % (st.get("fontFamily"), st.get("fontWeight"),
                                   st.get("fontSize"), st.get("lineHeightPx"))] += 1
        if not n.get("absoluteBoundingBox"):
            missing_bb += 1
        for c in n.get("children", []):
            walk(c)

    seen = set()
    for tag in tags:
        if tag in seen:
            continue
        seen.add(tag)
        walk(load(tag))

    out = []
    out.append("节点总数 %d，缺少 absoluteBoundingBox 的 %d 个" % (total, missing_bb))
    out.append("\n== 类型分布 ==")
    for k, v in sorted(types.items(), key=lambda x: -x[1]):
        out.append("  %-20s %6d" % (k, v))
    out.append("\n== 各类型出现过的字段 ==")
    for k in sorted(keys):
        out.append("  %-20s %s" % (k, " ".join(sorted(keys[k]))))
    out.append("\n== 枚举字段取值 ==")
    for k in sorted(enums):
        vals = sorted(enums[k].items(), key=lambda x: -x[1])[:12]
        out.append("  %-26s %s" % (k, "  ".join("%s×%d" % (a, b) for a, b in vals)))
    out.append("\n== fills 类型 ==")
    for k, v in sorted(fills.items(), key=lambda x: -x[1]):
        out.append("  %-24s %6d" % (k, v))
    out.append("\n== effects 类型 ==")
    for k, v in sorted(effects.items(), key=lambda x: -x[1]):
        out.append("  %-24s %6d" % (k, v))
    out.append("\n== 字体组合（前 40）==")
    for k, v in sorted(fonts.items(), key=lambda x: -x[1])[:40]:
        out.append("  %-64s %6d" % (k, v))

    txt = "\n".join(out)
    print(txt)
    p = os.path.join(ROOT, "_qa", "schema.txt")
    open(p, "w", encoding="utf-8").write(txt)


if __name__ == "__main__":
    main()
