# -*- coding: utf-8 -*-
"""nav_tree_probe.py —— 量「側欄二級菜單的樹線有沒有接上」。

問題長相：「二級菜單的線互相連不上」。肉眼只能說「斷了」，說不出斷多少、
斷在哪、該怎麼改。本工具把它壓成兩個數：

  * 占空比：樹線所在那一列上，暗像素佔整段的百分比（設計稿 88%，舊站 41%）
  * 段數  ：該列暗像素被切成幾段（設計稿 **1 段**，舊站 5 段 = 4 個 22px 的洞）

段的首尾 y 也會印出來，可直接拿去對 CSS 的 `top` / `height`。

定位不手填座標：從 `frames/<tag>.json` 的「菜單欄」底下，按
`/菜單欄/菜單/<tab>/<組名>` 逐組取出該組子菜單裡的樹線 Vector
（`name == "Vector"`；同層 Icon 的子節點叫「路徑」，不會誤收），
聚合成區域後，在設計稿與站點圖上取同一區域逐列統計。

**兩個坑**（都踩過）：
  1. 圖層名是**簡體**（`菜单栏` / `菜单` / `字体`），只有文字內容是繁體 ——
     按繁體名去找會一條線都找不到。
  2. 一棵「菜單欄」底下掛著**設計 + 模式兩個 tab 的全部組**，且未展開組的
     子菜單在 JSON 裡照樣有 bbox（y 一直排到 4500+）。所以**不能把所有 Vector
     的 bbox 併起來** —— 那會得到一坨跨 tab 的區域，讀數全是噪音。必須按組切。

用法:
  python tools/nav_tree_probe.py 1080-282                    # 設計稿 vs p_<tag>.png
  python tools/nav_tree_probe.py 1080-282 --group 字体
  python tools/nav_tree_probe.py 1080-282 --shot _qa/_tmp/x.png
  python tools/nav_tree_probe.py --all --group 字体          # 掃全部頁
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
SHOTS = os.path.join(ROOT, ".figma", "shots")

DARK = 242.0        # 亮度低於此值算「有線」
PAD_X = 2           # 左右各留 2px，避開水平段的抗鋸齒尾巴
PAD_Y = 6


def groups_of(tag):
    """回傳 [(tab, 組名, 子項數, {x0,x1,y0,y1}), …]，座標是畫板絕對設計座標。"""
    fp = os.path.join(FRAMES, tag + ".json")
    if not os.path.exists(fp):
        return []
    d = json.load(open(fp, encoding="utf-8"))
    root = list(d["nodes"].values())[0]["document"]
    out = []

    def walk(n, path):
        parts = path.split("/")
        # '' / 菜单栏 / 菜单 / <tab> / <組名>
        if len(parts) == 5 and parts[1] == "菜单栏" and parts[2] == "菜单":
            xs, ys = [], []

            def pick(m, p2):
                if m.get("name") == "Vector":
                    b = m.get("absoluteBoundingBox")
                    if b:
                        xs.extend([b["x"], b["x"] + b["width"]])
                        ys.extend([b["y"], b["y"] + b["height"]])
                for c in m.get("children") or []:
                    pick(c, p2)

            pick(n, "")
            kids = [c for c in (n.get("children") or []) if c.get("name") == "菜单"]
            if xs:
                out.append((parts[3], parts[4], len(kids),
                            {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)}))
            return          # 不再往裡走，避免把子節點重複當成組
        for c in n.get("children") or []:
            walk(c, path + "/" + c.get("name", ""))

    walk(root, "")
    return out


def origin_of(tag):
    """畫板原點：設計稿 PNG 的 (0,0) 對應的 Figma 絕對座標。"""
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    b = list(d["nodes"].values())[0]["document"].get("absoluteBoundingBox") or {}
    return b.get("x", 0.0), b.get("y", 0.0)


def scale_of(tag):
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            return float(m[tag]["S"])
    return Image.open(os.path.join(REFS, tag + ".png")).size[0] / 1920.0


def runs_of(lum, col, r0, r1):
    m = lum[r0:r1, col] < DARK
    runs, cur = [], None
    for i, b in enumerate(m):
        if b and cur is None:
            cur = i
        if not b and cur is not None:
            runs.append((r0 + cur, r0 + i - 1))
            cur = None
    if cur is not None:
        runs.append((r0 + cur, r1 - 1))
    return runs


def stat(label, lum, g, S, ox, oy):
    c0 = int((g["x0"] - ox) * S) - PAD_X
    c1 = int((g["x0"] - ox) * S) + int(20 * S)
    r0 = int((g["y0"] - oy) * S) + PAD_Y
    r1 = int((g["y1"] - oy) * S) - PAD_Y
    band = lum[r0:r1, c0:c1]
    mn = band.min(axis=0)
    cands = [j for j in range(band.shape[1]) if mn[j] < DARK]
    if not cands:
        print("      %-6s 區域內無線（未展開 / 沒渲染）" % label)
        return None
    j = max(cands, key=lambda k: int((band[:, k] < DARK).sum()))
    runs = runs_of(lum, c0 + j, r0, r1)
    ink = sum(b - a + 1 for a, b in runs)
    total = r1 - r0
    head = ", ".join("%.1f~%.1f" % (a / S, b / S) for a, b in runs[:4])
    print("      %-6s 列 px=%d (design x=%.1f)  暗行 %d/%d (%.0f%%)  **段數=%d**  y: %s%s"
          % (label, c0 + j, ox + (c0 + j) / S, ink, total, ink / total * 100,
             len(runs), head, " …" if len(runs) > 4 else ""))
    return len(runs), ink / total


def main():
    argv = sys.argv[1:]
    shot, want, tags, all_pages = None, None, [], False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--shot":
            shot = argv[i + 1]; i += 2
        elif a == "--group":
            want = argv[i + 1]; i += 2
        elif a == "--all":
            all_pages = True; i += 1
        else:
            tags.append(a); i += 1
    if all_pages:
        tags = sorted(x[:-5] for x in os.listdir(FRAMES) if x.endswith(".json"))
    if not tags:
        print(__doc__)
        return
    for tag in tags:
        gs = groups_of(tag)
        if not gs:
            print("%s: 畫板 JSON 裡找不到菜單欄樹線" % tag)
            continue
        if want:
            picked = [g for g in gs if want in g[1] or g[1] in want]
            if not picked:
                # 繁簡差異（稿裡圖層名是簡體）→ 退化成「共同字符數」判定
                ws = set(want)
                picked = [g for g in gs if len(set(g[1]) & ws) >= max(1, len(want) // 2)]
            gs = picked or gs
        S = scale_of(tag)
        ox, oy = origin_of(tag)
        ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")).astype(float)
        site = None
        sp = shot or os.path.join(SHOTS, "p_%s.png" % tag)
        if os.path.exists(sp):
            site = np.asarray(Image.open(sp).convert("RGB")).astype(float)
        print("== %s  S=%.4f  站點圖=%s" % (tag, S, os.path.relpath(sp, ROOT) if os.path.exists(sp) else "缺失"))
        for tab, name, nkid, g in gs:
            print("  組「%s」(tab=%s, %d 個子項)  design y %.1f~%.1f" % (name, tab, nkid, g["y0"], g["y1"]))
            stat("設計稿", ref.mean(axis=2), g, S, ox, oy)
            if site is not None:
                stat("站點", site.mean(axis=2), g, S, ox, oy)


if __name__ == "__main__":
    main()
