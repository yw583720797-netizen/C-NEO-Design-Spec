# -*- coding: utf-8 -*-
"""「外殼 vs 內容」誤差分帳。

外殼（頂欄 0..64、左側欄 0..248）是**手寫**的，內容區是**編譯**的。
本工具按區把誤差質量分開，回答：殘差主要是外殼拖的，還是內容沒還原？

用法:
  python shell_attr.py [--all | <tag> …] [--json out.json]
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")

HEAD_H = 64.0
RAIL_W = 248.0


def one(tag):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    shot = Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB")
    W = min(ref.width, shot.width); H = min(ref.height, shot.height)
    a = np.asarray(ref.crop((0, 0, W, H)), np.int16)
    b = np.asarray(shot.crop((0, 0, W, H)), np.int16)
    diff = np.abs(a - b).max(axis=2).astype(np.float32)
    tot = float(diff.sum())
    hy = int(round(HEAD_H * S))
    rx = int(round(RAIL_W * S))
    out = {}
    def part(name, m):
        area = int(m.sum())
        mass = float(diff[m].sum())
        out[name] = {"area_pct": round(area / diff.size * 100, 2),
                     "mass_pct": round(mass / tot * 100, 2) if tot else 0,
                     "density": round(mass / area, 3) if area else 0}
    Y = np.arange(H)[:, None] * np.ones((1, W), bool)
    X = np.ones((H, 1), bool) * np.arange(W)[None, :]
    head = Y < hy
    rail = (Y >= hy) & (X < rx)
    content = (Y >= hy) & (X >= rx)
    part("header", head)
    part("sidebar", rail)
    part("content", content)
    out["mae"] = round(float(diff.mean()), 3)
    out["S"] = S
    return out


def main():
    a = sys.argv[1:]
    out_json = None
    if "--json" in a:
        i = a.index("--json"); out_json = a[i + 1]; del a[i:i + 2]
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    tags = sorted(meta) if (not a or a[0] == "--all") else a
    rows = {}
    print("%-13s %6s | %-22s | %-22s | %-22s" %
          ("tag", "MAE", "頂欄", "左側欄", "內容區"))
    print("%-13s %6s | %7s %7s %6s | %7s %7s %6s | %7s %7s %6s" %
          ("", "", "面積%", "質量%", "密度", "面積%", "質量%", "密度",
           "面積%", "質量%", "密度"))
    print("-" * 96)
    tot = {"header": [0, 0], "sidebar": [0, 0], "content": [0, 0]}
    for t in tags:
        try:
            r = one(t)
        except Exception as e:
            print("%-13s  ! %s" % (t, e)); continue
        rows[t] = r
        cells = []
        for k in ("header", "sidebar", "content"):
            v = r[k]
            cells.append("%7.2f %7.2f %6.2f" % (v["area_pct"], v["mass_pct"], v["density"]))
        print("%-13s %6.2f | %s | %s | %s" % (t, r["mae"], cells[0], cells[1], cells[2]))
        for k in tot:
            pass
    # 汇总（按面积加权平均，只比密度）
    print("-" * 96)
    agg = {k: [] for k in ("header", "sidebar", "content")}
    for t, r in rows.items():
        for k in agg:
            agg[k].append((r[k]["area_pct"], r[k]["density"], r[k]["mass_pct"]))
    for k in ("header", "sidebar", "content"):
        v = np.array(agg[k])
        print("平均 %-8s 面積%5.1f%%  Σ質量%5.1f%%  密度 %6.3f" %
              (k, v[:, 0].mean(), v[:, 2].mean(), v[:, 1].mean()))
    if out_json:
        json.dump(rows, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("→ %s" % out_json)


if __name__ == "__main__":
    main()
