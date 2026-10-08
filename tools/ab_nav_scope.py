# -*- coding: utf-8 -*-
"""證明「側欄改動不外溢」：把改動整塊關掉，和基線逐像素比，差異必須全落在側欄內。

為什麼要這個：滾動聯動動了 app.js（側欄重繪、滾動監聽）和 app.css（::after 膠囊）。
「內容區一個像素都沒動」這種話不能靠推理說，得量。

做法：把 site/ 複製成影子站點，往影子站點的 app.css 末尾追加一條覆寫，
分別造出兩種「關掉」的版本：
  nav_off  整個 .nav-sub 不渲染      → 這塊的一切差異都該消失
  cap_off  只關掉新的 ::after 膠囊 + 選中文字色 → 只該剩下面積極小的差異
各自與未動過的基線同參數截圖，逐像素相減：
  · 內容區（x ≥ 300）平均絕對差必須是 0
  · 任何有差異的像素，x 必須 < 262（= 影子站點裡 .rail 的右邊界）

用法: python tools/ab_nav_scope.py [tag…]      預設 425-445 1083-354 1162-749 1023-374
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PY = sys.executable
SITE = os.path.join(ROOT, "site")
SHADOW = os.path.join(ROOT, "_qa", "site_navscope")
OUT = os.path.join(ROOT, "_qa", "navscope")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")

# 內容區起點：.rail 是 flex:0 0 248px（border-box），左側沒有頁面偏移時佔 x 0..248。
# 取 300 留足餘量，避免把側欄自身的光暈/投影誤當成內容。
CONTENT_X = 300
RAIL_RIGHT = 262

PATCHES = [
    ("nav_off", "#navScroll .nav-sub{display:none !important}\n",
     "整個二級菜單區域不渲染"),
    ("cap_off", "#navScroll .nav-sub__item::after{display:none !important}\n"
                "#navScroll .nav-sub__item.is-current{color:var(--c-ink-3) !important}\n",
     "只關掉新增的選中膠囊 + 選中文字色"),
    # 反向驗證：把「已移除」的一級選中態徑向光暈重新注入，
    # 差異就等於這次刪掉的那一層 —— 它必須全部落在側欄內。
    ("active_glow_back",
     "#navScroll .nav-item.is-active::before{content:'';position:absolute;inset:0;"
     "border-radius:var(--r-item);"
     "background:radial-gradient(60% 90% at 50% 55%,rgba(139,204,193,.48) 0%,"
     "rgba(59,163,151,.32) 45%,rgba(59,163,151,0) 78%);"
     "filter:blur(10px);pointer-events:none}\n",
     "把已刪掉的一級選中態徑向光暈重新注入（差異＝這次刪的那層）"),
]


def page_size(tag):
    m = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    r = m[tag]
    return int(round(r["w"] / r["S"])), int(round(r["h"] / r["S"]))


def make_shadow():
    if os.path.exists(SHADOW):
        shutil.move(SHADOW, SHADOW + ".prev")
    shutil.copytree(SITE, SHADOW)


def write_css(extra):
    css = os.path.join(SHADOW, "assets", "css", "app.css")
    base = open(os.path.join(SITE, "assets", "css", "app.css"), encoding="utf-8").read()
    with open(css, "w", encoding="utf-8") as f:
        f.write(base + "\n/* --- ab_nav_scope 注入 --- */\n" + extra)


def shoot(tag, w, h, out, site=None):
    if os.path.exists(out):
        os.replace(out, out + ".old")
    env = dict(os.environ)
    if site:
        env["CNEO_SITE"] = site
    else:
        env.pop("CNEO_SITE", None)
    subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"),
                    tag, str(w), str(h), out, "1.0", "9000"],
                   cwd=ROOT, env=env, capture_output=True, timeout=300)
    return os.path.exists(out) and os.path.getsize(out) > 0


def cmp(base_png, other_png):
    a = np.asarray(Image.open(base_png).convert("RGB"), dtype=np.int16)
    b = np.asarray(Image.open(other_png).convert("RGB"), dtype=np.int16)
    hh = min(a.shape[0], b.shape[0])
    a, b = a[:hh], b[:hh]
    d = np.abs(a - b).max(axis=2)
    ys, xs = np.nonzero(d)
    if not len(xs):
        return {"n": 0, "max_x": None, "max_diff": 0, "content_mae": 0.0}
    return {"n": int(len(xs)), "max_x": int(xs.max()), "min_x": int(xs.min()),
            "max_diff": int(d.max()),
            "max_y": int(ys.max()), "min_y": int(ys.min()),
            "content_mae": float(d[:, CONTENT_X:].mean()),
            "content_max": int(d[:, CONTENT_X:].max())}


def main():
    tags = sys.argv[1:] or ["425-445", "1083-354", "1162-749", "1023-374"]
    os.makedirs(OUT, exist_ok=True)
    print("建立影子站點 ...")
    make_shadow()
    fails = 0
    for tag in tags:
        w, h = page_size(tag)
        base = os.path.join(OUT, "%s_base.png" % tag)
        if not shoot(tag, w, h, base):
            print("%-10s 基線截圖失敗" % tag)
            fails += 1
            continue
        print("%-10s %dx%d" % (tag, w, h))
        for name, css, desc in PATCHES:
            write_css(css)
            p = os.path.join(OUT, "%s_%s.png" % (tag, name))
            if not shoot(tag, w, h, p, site=os.path.join(SHADOW, "index.html")):
                print("   %-8s 截圖失敗" % name)
                fails += 1
                continue
            r = cmp(base, p)
            ok = (r["content_max"] == 0) and (r["max_x"] is None or r["max_x"] < RAIL_RIGHT)
            if not ok:
                fails += 1
            print("   %-8s %s  差異像素 %6d  最大 x=%s（側欄右界 %d）  內容區 max=%d  "
                  "全域最大差=%d  x 範圍 %s..%s"
                  % (name, "OK " if ok else "NG!", r["n"], r["max_x"], RAIL_RIGHT,
                     r["content_max"], r["max_diff"], r["min_x"], r["max_x"]))
            print("            （%s）" % desc)
    print()
    print("=== %s" % ("全部差異都落在側欄內，內容區零影響" if not fails
                      else "有 %d 處不符，看上面 NG" % fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
