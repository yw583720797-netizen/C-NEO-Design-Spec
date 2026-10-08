# -*- coding: utf-8 -*-
"""残差归因：把「设计稿 vs 实拍」的逐像素差按区域分类统计。

单看 MAE 只能知道「差多少」，不能知道「差在哪」。
本工具从画板 JSON 构造若干掩膜（文字/图标/图片/图形边缘），
再看误差质量（Σ|diff|）在这些区域里的分布 —— 密度比面积更说明问题。

用法:
  python err_attr.py <tag> [<tag> …] [--json out.json]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def load_nodes(tag):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []
    walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    return nodes, (rb.get("x") or 0.0, rb.get("y") or 0.0)


def mask_from(nodes, ox, oy, S, W, H, kinds):
    """kinds 里挑节点，返回 bool 掩膜（含 2px 膨胀）。"""
    m = np.zeros((H, W), np.uint8)
    n_hit = 0
    for n in nodes:
        if n.get("visible") is False:
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb:
            continue
        t = n.get("type")
        hit = False
        if "text" in kinds and t == "TEXT":
            hit = True
        elif "vector" in kinds and t in ("VECTOR", "LINE", "BOOLEAN_OPERATION"):
            hit = True
        elif "image" in kinds:
            for f in n.get("fills") or []:
                if isinstance(f, dict) and f.get("type") == "IMAGE":
                    hit = True
                    break
        elif "shape" in kinds:
            if t in ("RECTANGLE", "ELLIPSE", "FRAME", "INSTANCE",
                     "COMPONENT", "POLYGON", "STAR"):
                if n.get("fills") or n.get("strokes"):
                    hit = True
        if not hit:
            continue
        n_hit += 1
        x0 = int(round((bb["x"] - ox) * S))
        y0 = int(round((bb["y"] - oy) * S))
        x1 = int(round((bb["x"] - ox + bb["width"]) * S))
        y1 = int(round((bb["y"] - oy + bb["height"]) * S))
        x0, x1 = max(0, min(W, x0)), max(0, min(W, x1))
        y0, y1 = max(0, min(H, y0)), max(0, min(H, y1))
        if x1 > x0 and y1 > y0:
            m[y0:y1, x0:x1] = 1
    if n_hit == 0:
        return np.zeros((H, W), bool), 0
    mi = Image.fromarray(m * 255, "L").filter(ImageFilter.MaxFilter(5))  # 2px 膨胀
    return np.asarray(mi, dtype=np.uint8) > 0, n_hit


def edge_mask(nodes, ox, oy, S, W, H):
    """图形边缘：每个「有填充/描边的形状」bbox 的 ±1.5px 外框。"""
    m = np.zeros((H, W), np.uint8)
    for n in nodes:
        if n.get("visible") is False:
            continue
        if n.get("type") not in ("RECTANGLE", "ELLIPSE", "FRAME", "INSTANCE",
                                 "COMPONENT", "POLYGON", "STAR", "VECTOR",
                                 "LINE", "BOOLEAN_OPERATION"):
            continue
        if not (n.get("fills") or n.get("strokes")):
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb:
            continue
        b = int(round(1.5 * S))
        x0 = int(round((bb["x"] - ox) * S)) - b
        y0 = int(round((bb["y"] - oy) * S)) - b
        x1 = int(round((bb["x"] - ox + bb["width"]) * S)) + b
        y1 = int(round((bb["y"] - oy + bb["height"]) * S)) + b
        x0, x1 = max(0, min(W - 1, x0)), max(0, min(W - 1, x1))
        y0, y1 = max(0, min(H - 1, y0)), max(0, min(H - 1, y1))
        if x1 <= x0 or y1 <= y0:
            continue
        m[y0, x0:x1 + 1] = 1
        m[y1, x0:x1 + 1] = 1
        m[y0:y1 + 1, x0] = 1
        m[y0:y1 + 1, x1] = 1
    return m > 0


def analyze(tag, verbose=True, noshell=False):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta.get(tag, {}).get("S") or 2.0)
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    shot = Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB")
    W = min(ref.width, shot.width)
    H = min(ref.height, shot.height)
    ref = np.asarray(ref.crop((0, 0, W, H)), dtype=np.int16)
    shot = np.asarray(shot.crop((0, 0, W, H)), dtype=np.int16)
    diff = np.abs(ref - shot).max(axis=2).astype(np.float32)   # 逐像素最大通道差

    nodes, (ox, oy) = load_nodes(tag)
    mt, nt = mask_from(nodes, ox, oy, S, W, H, {"text"})
    mi, ni = mask_from(nodes, ox, oy, S, W, H, {"image"})
    mv, nv = mask_from(nodes, ox, oy, S, W, H, {"vector"})
    me = edge_mask(nodes, ox, oy, S, W, H)

    if noshell:
        hy = int(round(64.0 * S))
        rx = int(round(248.0 * S))
        keep = np.zeros((H, W), bool)
        keep[hy:, rx:] = True
        diff = diff * keep
        area = float(keep.sum())
        # 骨架区域重算，避免面积比被外壳拉高
    else:
        area = float(W * H)
    total_mass = float(diff.sum())

    res = {"tag": tag, "S": S, "wh": [W, H], "mae": round(float(diff.mean()), 3),
           "scope": "content-only" if noshell else "full"}
    res["regions"] = {}

    def add(name, mask, n):
        a = int(mask.sum())
        mass = float(diff[mask].sum())
        res["regions"][name] = {
            "nodes": n,
            "area_pct": round(a / area * 100, 2),
            "err_mass_pct": round(mass / total_mass * 100, 2) if total_mass else 0,
            "err_density": round(mass / a, 2) if a else 0,
        }

    add("text", mt, nt)
    add("vector", mv, nv)
    add("image", mi, ni)
    # 剩余 = 非文字非图标非图片（图形/留白）
    other = ~(mt | mv | mi)
    add("flat/other", other, 0)
    res["regions"]["flat/other"]["nodes"] = -1
    # 边缘（与上面重叠，单独看）
    add("edge_band", me, 0)
    res["redundant"] = {
        "text∩edge_pct": round(float((mt & me).sum()) / max(1, int(me.sum())) * 100, 1)
    }

    if verbose:
        print("=" * 84)
        print("%-12s S=%.3f  %dx%d  MAE=%.2f  总误差质量=%.3g  [%s]" %
              (tag, S, W, H, res["mae"], total_mass, res["scope"]))
        print("-" * 84)
        print("%-12s %7s %10s %12s %12s" % ("区域", "节点", "面积占比", "误差占质量", "误差密度"))
        order = ["text", "vector", "image", "flat/other", "edge_band"]
        for k in order:
            r = res["regions"][k]
            print("%-12s %7s %9.2f%% %11.2f%% %12.2f" %
                  (k, r["nodes"] if r["nodes"] >= 0 else "-",
                   r["area_pct"], r["err_mass_pct"], r["err_density"]))
        print("  (误差密度 = Σ|diff| / 掩膜像素数，可跨区域直接比大小)")
    return res


def main():
    a = sys.argv[1:]
    out = None
    noshell = "--noshell" in a
    if noshell:
        a.remove("--noshell")
    if "--json" in a:
        i = a.index("--json")
        out = a[i + 1]
        del a[i:i + 2]
    if not a:
        a = ["1384-869", "1453-1005", "1871-6048", "1831-8683", "942-251"]
    res = [analyze(t, noshell=noshell) for t in a]
    if out:
        json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n→ %s" % out)


if __name__ == "__main__":
    main()
