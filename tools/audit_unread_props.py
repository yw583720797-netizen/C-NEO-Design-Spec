# -*- coding: utf-8 -*-
"""审计：Figma 画板里存在、但编译链**没读**的属性，各自影响多少节点。

回答「和设计稿的出入还能不能优化」——先把「压根没实现」的东西列清楚，
再谈像素层面的抗锯齿噪声。

用法:
  python audit_unread_props.py            # 全站统计
  python audit_unread_props.py <tag>      # 单页明细
"""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")

# 渲染相关的节点类型（BOOLEAN_OPERATION / GROUP 等容器不算自身渲染）
RENDER = {"FRAME", "RECTANGLE", "ELLIPSE", "POLYGON", "STAR", "VECTOR",
          "LINE", "TEXT", "INSTANCE", "COMPONENT", "COMPONENT_SET"}


def is_ident(t):
    if not t:
        return True
    m = t[:2]
    return (abs(m[0][0] - 1) < 1e-6 and abs(m[0][1]) < 1e-6 and
            abs(m[1][0]) < 1e-6 and abs(m[1][1] - 1) < 1e-6)


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def audit(nodes, tag, acc):
    for n in nodes:
        t = n.get("type")
        if n.get("visible") is False:
            continue
        bb = n.get("absoluteBoundingBox")
        # 只算真的会画出来的：有 bbox、且不是纯容器（容器也可能有 fills）
        if t == "GROUP" or t == "BOOLEAN_OPERATION":
            haspaint = bool(n.get("fills")) or bool(n.get("strokes"))
            if not haspaint:
                continue
        if t not in RENDER and t != "GROUP" and t != "BOOLEAN_OPERATION":
            continue

        # ① cornerSmoothing —— Figma 的 iOS 超椭圆圆角
        cs = n.get("cornerSmoothing") or 0
        if cs > 0:
            acc["cornerSmoothing"].append((tag, n.get("name"), cs,
                                           n.get("cornerRadius")))

        # ② imageTransform —— 图片裁切矩阵（FILL/CROP 只靠 cover 近似）
        for f in n.get("fills") or []:
            if isinstance(f, dict) and f.get("type") in ("IMAGE",) and not is_ident(f.get("imageTransform")):
                acc["imageTransform"].append((tag, n.get("name"),
                                              f.get("scaleMode"),
                                              f.get("imageTransform")))

        # ③ blendMode
        bm = n.get("blendMode")
        if bm and bm not in ("PASS_THROUGH", "NORMAL"):
            acc["blendMode"].append((tag, n.get("name"), bm))
        for f in (n.get("fills") or []) + (n.get("strokes") or []):
            if isinstance(f, dict):
                b = f.get("blendMode")
                if b and b not in ("PASS_THROUGH", "NORMAL"):
                    acc["paintBlendMode"].append((tag, n.get("name"), b))

        # ④ dashPattern
        if n.get("dashPattern"):
            acc["dashPattern"].append((tag, n.get("name"), n.get("dashPattern")))

        # ⑤ relativeTransform 非单位阵（位移+旋转+翻转）
        rt = n.get("relativeTransform")
        if not is_ident(rt):
            m = rt[:2]
            rot = (abs(m[0][0]) > 1e-6 and abs(m[0][1] / m[0][0]) > 1e-6) or \
                  (abs(m[1][0]) > 1e-6 and abs(m[1][1] / m[1][0]) > 1e-6)
            flip = (m[0][0] * m[1][1] - m[0][1] * m[1][0]) < 0
            acc["relativeTransform"].append((tag, n.get("name"), t, rot, flip,
                                             bb.get("width") if bb else None,
                                             bb.get("height") if bb else None))

        # ⑥ TEXT 专属：没读的排版属性
        if t == "TEXT":
            st = n.get("style") or {}
            if (st.get("textDecoration") or "NONE") != "NONE":
                acc["textDecoration"].append((tag, n.get("name"),
                                              st.get("textDecoration")))
            if (st.get("paragraphSpacing") or 0) > 0:
                acc["paragraphSpacing"].append((tag, n.get("name"),
                                                st.get("paragraphSpacing")))
            if (st.get("paragraphIndent") or 0) > 0:
                acc["paragraphIndent"].append((tag, n.get("name"),
                                                st.get("paragraphIndent")))
            if (st.get("textCase") or "ORIGINAL") != "ORIGINAL":
                acc["textCase"].append((tag, n.get("name"), st.get("textCase")))
            fam = st.get("fontFamily")
            if fam:
                acc["font__" + str(fam)].append((tag, n.get("name")))
            sty = st.get("fontStyle")
            if sty:
                acc["fontstyle__" + str(sty)].append((tag, n.get("name")))
            lhu = st.get("lineHeightUnit")
            acc["lhunit__" + str(lhu)].append((tag, n.get("name")))

        # ⑦ effects 里没读的字段
        for e in n.get("effects") or []:
            if not isinstance(e, dict):
                continue
            if e.get("type") in ("INNER_SHADOW", "DROP_SHADOW"):
                if e.get("blendMode") and e["blendMode"] not in ("PASS_THROUGH", "NORMAL"):
                    acc["effectBlendMode"].append((tag, n.get("name"), e.get("blendMode")))
                if e.get("showShadowBehindNode") is not None:
                    acc["showShadowBehindNode"].append((tag, n.get("name"), e.get("showShadowBehindNode")))
                if e.get("offset") and (e["offset"].get("x") and e["offset"].get("y")):
                    pass
            if e.get("type") == "LAYER_BLUR" or e.get("type") == "BACKGROUND_BLUR":
                acc["blur"].append((tag, n.get("name"), e.get("type"), e.get("radius")))
        # ⑧ clipsContent 容器裁切
        if n.get("clipsContent") is True:
            acc["clipsContent"].append((tag, n.get("name")))
        # ⑨ stroke 非 INSIDE 对齐
        if n.get("strokes"):
            sa = n.get("strokeAlign") or "INSIDE"
            if sa != "INSIDE":
                acc["strokeAlign_" + sa].append((tag, n.get("name")))
        # ⑩ image 填充的滤镜
        for f in n.get("fills") or []:
            if isinstance(f, dict) and f.get("filters"):
                acc["imageFilters"].append((tag, n.get("name"), f.get("filters")))


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    acc = defaultdict(list)
    files = sorted(f for f in os.listdir(FRAMES) if f.endswith(".json"))
    for fn in files:
        tag = fn[:-5]
        if only and tag != only:
            continue
        d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        nodes = []
        walk(doc, nodes)
        audit(nodes, tag, acc)

    keys = [k for k in acc if not k.startswith("font__") and
            not k.startswith("fontstyle__") and not k.startswith("lhunit__")]
    keys.sort()
    print("=" * 78)
    print("编译链【没读】的属性 —— 影响节点数（可见、会渲染的）")
    print("=" * 78)
    for k in keys:
        v = acc[k]
        pages = sorted(set(x[0] for x in v))
        print("\n### %-22s %d 个节点 / %d 页" % (k, len(v), len(pages)))
        if len(v) <= 12:
            for x in v:
                print("    ", x)
        else:
            for x in v[:8]:
                print("    ", x)
            print("     … 共 %d" % len(v))

    print("\n" + "=" * 78)
    print("字体族 / 字重 使用分布（TEXT 节点）")
    print("=" * 78)
    for k in sorted(acc):
        if k.startswith("font__"):
            print("  %-52s %d" % (k[6:], len(acc[k])))
    for k in sorted(acc):
        if k.startswith("fontstyle__"):
            print("  style: %-46s %d" % (k[11:], len(acc[k])))
    for k in sorted(acc):
        if k.startswith("lhunit__"):
            print("  lineHeightUnit: %-35s %d" % (k[10:], len(acc[k])))


if __name__ == "__main__":
    main()
