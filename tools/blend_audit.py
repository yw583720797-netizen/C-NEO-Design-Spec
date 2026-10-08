# -*- coding: utf-8 -*-
"""blend_audit.py —— 混合模式（blendMode）影响面审计。

为什么需要它：
  `fill.blendMode` / `effect.blendMode` 在编译链里**完全没被读**（grep 零命中）。
  但「影响面」必须按 **节点可见性 + paint 可见性 + 祖先可见性** 分层统计，
  否则会把「隐藏备用件」也算进来，把工作量放大一个数量级（踩过）。

输出四张表：
  A. 全部节点上的 blendMode（不过滤）—— 与历史统计对齐用
  B. 仅「可见链」上的 blendMode —— 真实渲染影响面
  C. 可见影响的逐条明细（tag / 节点名 / 类型 / 尺寸 / 位置 / 参数）
  D. 按 blendMode 值聚合的「节点数 / 页数 / 总覆盖面积」

用法：
  python tools/blend_audit.py                 # 摘要
  python tools/blend_audit.py --detail        # 附逐条明细
  python tools/blend_audit.py --json out.json
"""
import json
import os
import sys
import collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(doc):
    out = []

    def rec(n, anc_vis):
        vis = anc_vis and (n.get("visible") is not False)
        out.append((n, vis))
        for c in n.get("children") or []:
            rec(c, vis)

    rec(doc, True)
    return out


def norm(bm):
    if bm in (None, "NORMAL", "PASS_THROUGH"):
        return None
    return bm


def scan():
    rows_all = []       # 不过滤
    rows_vis = []       # 可见链
    for fn in sorted(os.listdir(FRAMES)):
        if not fn.endswith(".json"):
            continue
        tag = fn[:-5]
        d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        for n, vis in walk(doc):
            if n.get("type") in ("PAGE", "DOCUMENT"):
                continue
            fs = [f for f in (n.get("fills") or []) if isinstance(f, dict)]
            ss = [s for s in (n.get("strokes") or []) if isinstance(s, dict)]
            es = [e for e in (n.get("effects") or []) if isinstance(e, dict)]
            item = None
            for kind, arr in (("fill", fs), ("stroke", ss), ("effect", es)):
                for p in arr:
                    bm = norm(p.get("blendMode"))
                    if bm is None:
                        continue
                    pv = p.get("visible", True)
                    if item is None:
                        bb = n.get("absoluteBoundingBox") or {}
                        item = {"tag": tag, "name": str(n.get("name"))[:34],
                                "type": n.get("type"), "node_vis": vis,
                                "w": round(bb.get("width") or 0, 1),
                                "h": round(bb.get("height") or 0, 1),
                                "hits": []}
                    item["hits"].append((kind, p.get("type"), bm, pv))
            if item:
                rows_all.append(item)
                if vis and all(h[3] for h in item["hits"]):
                    rows_vis.append(item)
    return rows_all, rows_vis


def agg(rows):
    c = collections.Counter()
    pages = collections.defaultdict(set)
    area = collections.Counter()
    for it in rows:
        for kind, pt, bm, pv in it["hits"]:
            key = "%s.%s" % (kind, bm)
            c[key] += 1
            pages[key].add(it["tag"])
            area[key] += it["w"] * it["h"]
    return c, pages, area


def main():
    a = sys.argv[1:]
    detail = "--detail" in a
    out = None
    if "--json" in a:
        i = a.index("--json")
        out = a[i + 1]

    rows_all, rows_vis = scan()
    ca, pa, aa = agg(rows_all)
    cv, pv, av = agg(rows_vis)

    print("=" * 78)
    print("A. 全部節點（不過濾，含隱藏備用件）  條目 %d" % len(rows_all))
    for k, n in ca.most_common():
        print("   %-26s %5d 處  %2d 頁  覆蓋 %9.0f px²" % (k, n, len(pa[k]), aa[k]))
    print()
    print("B. 僅可見鏈（節點可見 ∧ paint 可見）  條目 %d" % len(rows_vis))
    for k, n in cv.most_common():
        print("   %-26s %5d 處  %2d 頁  覆蓋 %9.0f px²" % (k, n, len(pv[k]), av[k]))
    if not cv:
        print("   （空）")
    print()
    print("C. 可見影響明細" + ("" if detail else "（加 --detail 展開）"))
    if detail:
        for it in rows_vis:
            print("   %-12s %-10s %-34s %6.1fx%-6.1f %s"
                  % (it["tag"], it["type"], it["name"], it["w"], it["h"],
                     "; ".join("%s/%s%s" % (k, t, ":" + b) for k, t, b, _ in it["hits"])))
    print()
    print("D. 按值聚合（可見）")
    val = collections.Counter()
    for it in rows_vis:
        for kind, pt, bm, pv2 in it["hits"]:
            val[bm] += 1
    for bm, n in val.most_common():
        print("   %-16s %d" % (bm, n))

    if out:
        json.dump({"all": rows_all, "visible": rows_vis},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n→", out)


if __name__ == "__main__":
    main()
