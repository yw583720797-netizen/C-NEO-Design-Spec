# -*- coding: utf-8 -*-
"""盤點「自身帶變換、且**有子節點**」的容器（這才是真正會出錯的一類）。

為什麼只有這一類會錯：`.g` 容器是**嵌套**的 —— 子節點的 `left/top` 是在**父層的
局部座標系**裡解釋的。而 `box()` 給的是 `absoluteBoundingBox 相減`（絕對座標差）：

  · 父層沒有變換時：絕對差 == 局部座標差，沒問題；
  · 父層有變換（旋轉/翻轉）時：兩者不等 —— 子節點會整體錯位。

另外**葉子**節點（VECTOR/TEXT/RECTANGLE）不受影響：
  · VECTOR 已經走 `_rt_matrix()`（把翻轉/旋轉寫成 matrix + origin 0 0，是對的）；
  · 純翻轉的 RECTANGLE/TEXT 只是自身鏡像，位置仍用 AABB（正確）；
  · 所以只需要盯「有 children 的節點」。

判據：`relativeTransform` 的線性部分不是單位矩陣（det≠1 或非對角），
且 `children` 非空。輸出：頁面 / 節點 id / 名字 / 變換 / 子節點數。

用法:
  python tools/rot_containers.py [--all] [--tol 0.5]     # 列出所有「變換容器」
  python tools/rot_containers.py <tag> --detail          # 附每個子節點的座標差
"""
import io
import json
import math
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def classify(rt):
    """線性部分的類型：id / flip / rotθ / rotθ+flip / scale。"""
    a, c = rt[0][0], rt[1][0]
    b, d = rt[0][1], rt[1][1]
    det = a * d - b * c
    if (abs(a - 1) < 1e-6 and abs(b) < 1e-6 and abs(c) < 1e-6 and abs(d - 1) < 1e-6):
        return "id", None
    ang = math.degrees(math.atan2(c, a))
    if abs(abs(det) - 1) < 1e-4:
        return ("flip %gdeg" % ang) if det < 0 else ("rot %gdeg" % ang), ang
    return "scale %.3f" % det, ang


def local_err(node, parent_bb, parent_rt):
    """現行「AABB 相減」與「rt 平移（真正的局部座標）」的差距（px）。"""
    bb = node.get("absoluteBoundingBox")
    rt = node.get("relativeTransform")
    if not bb or not rt or not parent_bb:
        return None
    ax = bb["x"] - parent_bb["x"]
    ay = bb["y"] - parent_bb["y"]
    # 父層的變換把「自身局部座標」轉到「祖父座標」；孩子的位置要表達在父層局部座標裡，
    # 而 Figma 的 rt 平移就是它 —— 直接比較 AABB 差有多大。
    px, py = rt[0][2], rt[1][2]
    return math.hypot(ax - px, ay - py), (ax, ay), (px, py)


def main():
    args = sys.argv[1:]
    tags = [a for a in args if not a.startswith("--")]
    if "--all" in args or not tags:
        tags = [f[:-5] for f in sorted(os.listdir(FRAMES)) if f.endswith(".json")]
    detail = "--detail" in args
    nhit = 0
    pages = 0
    for tag in tags:
        raw = json.load(io.open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
        doc = list(raw["nodes"].values())[0]["document"]
        hits = []

        def walk(node, parent_bb):
            rt = node.get("relativeTransform")
            kind = None
            if rt:
                kind, ang = classify(rt)
            kids = node.get("children") or []
            if rt and kind != "id" and kids:
                hits.append((node, kind, kids))
            for k in kids:
                walk(k, node.get("absoluteBoundingBox") or parent_bb)

        walk(doc, None)
        if hits:
            pages += 1
            print("=== %s   %d 個「變換容器」" % (tag, len(hits)))
            for node, kind, kids in hits:
                pts = [node.get("name"), node.get("id"), kind, len(kids)]
                print("   %-16s %-12s %-16s 子節點 %d" % (str(pts[0])[:16], pts[1], pts[2], pts[3]))
                if detail:
                    pbb = node.get("absoluteBoundingBox")
                    for k in kids:
                        e = local_err(k, pbb, node.get("relativeTransform"))
                        if e:
                            err, av, rv = e
                            print("        %-14s AABB差=(%9.1f,%9.1f)  局部=(%9.1f,%9.1f)  差 %.1fpx"
                                  % (str(k.get("name"))[:14], av[0], av[1], rv[0], rv[1], err))
                nhit += 1
            print()
    print("合計 %d 個變換容器，分佈在 %d / %d 頁" % (nhit, pages, len(tags)))


if __name__ == "__main__":
    main()
