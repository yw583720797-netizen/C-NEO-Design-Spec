# -*- coding: utf-8 -*-
"""A/B 驗證「根 frame 填充畫在 .page 上」這一項的像素收益（單變量隔離）。

做法：影子站點複製真實 `site/`，只把頁面產物裡的 `"pageBg":{...}` **改成 null**
（app.js 讀不到就不上底色）—— 其餘一個字節都不動，所以差別只可能來自這一項。

輸出：兩張對照的 均值 / >32% / >64%，以及三行證據圖 `_qa/pagebg_evidence.png`
（設計稿 / 無 pageBg / 有 pageBg）。

用法: python tools/ab_pagebg.py [tag …]      # 預設 1377-1762 2433-9043
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

import refscale

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
SITE = os.path.join(ROOT, "site")
SHADOW = os.path.join(ROOT, "_qa", "site_nopagebg")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
OUT = os.path.join(ROOT, "_qa", "pagebg")
PY = sys.executable


def build_shadow():
    """影子站點 + 把 pageBg 中和掉（逐個 .js 用正則把值換成 null）。"""
    if os.path.exists(SHADOW):
        shutil.move(SHADOW, SHADOW + ".prev")
    shutil.copytree(SITE, SHADOW)
    n = 0
    for f in sorted(os.listdir(os.path.join(SHADOW, "assets", "pages"))):
        if not f.endswith(".js"):
            continue
        p = os.path.join(SHADOW, "assets", "pages", f)
        s = io.open(p, encoding="utf-8").read()
        s2 = re.sub(r'"pageBg":\{[^}]*\}', '"pageBg":null', s)
        if s2 != s:
            io.open(p, "w", encoding="utf-8").write(s2)
            n += 1
    print("影子站點 %s（中和 pageBg 的頁面 %d 個）" % (SHADOW, n))


def metrics(ref_p, shot_p):
    refi = Image.open(ref_p)
    ref = refi.convert("RGB")
    cur = Image.open(shot_p).convert("RGB")
    w = min(ref.size[0], cur.size[0])
    h = min(ref.size[1], cur.size[1])
    a = np.asarray(ref.crop((0, 0, w, h)), np.int16)
    b = np.asarray(cur.crop((0, 0, w, h)), np.int16)
    d = np.abs(a - b).max(axis=2)
    has_a = refi.mode in ("RGBA", "LA")
    m = None
    if has_a:
        al = np.asarray(refi.convert("RGBA").crop((0, 0, w, h)), np.uint8)[:, :, 3]
        m = al >= 250
    v = d if m is None else d[m]
    return (float(v.mean()), float(100.0 * (v > 32).mean()),
            float(100.0 * (v > 64).mean()), d, m)


def shoot(tag, S, out, shadow):
    ref = Image.open(os.path.join(REFS, tag + ".png"))
    W, H = refscale.css_size(tag, ref, S)
    if os.path.exists(out):
        os.replace(out, out + ".old")
    env = dict(os.environ)
    if shadow:
        env["CNEO_SITE"] = os.path.join(SHADOW, "index.html")
    subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag, str(W), str(H),
                    out, "%.4f" % S, "9000"], cwd=ROOT, env=env, capture_output=True)
    return out


def main():
    tags = [a for a in sys.argv[1:] if not a.startswith("--")] or ["1377-1762", "2433-9043"]
    os.makedirs(OUT, exist_ok=True)
    build_shadow()
    panels = []
    print("\n%-12s %-30s %-30s %s" % ("tag", "無 pageBg  均值/>32%/>64%", "有 pageBg  均值/>32%/>64%", "結論"))
    print("-" * 96)
    for tag in tags:
        S = refscale.ref_scale(tag)
        rp = os.path.join(REFS, tag + ".png")
        a_p = shoot(tag, S, os.path.join(OUT, "%s_nobg.png" % tag), True)
        b_p = shoot(tag, S, os.path.join(OUT, "%s_bg.png" % tag), False)
        ma = metrics(rp, a_p)
        mb = metrics(rp, b_p)
        print("%-12s %6.2f /%6.2f%% /%6.2f%%            %6.2f /%6.2f%% /%6.2f%%            %s"
              % (tag, ma[0], ma[1], ma[2], mb[0], mb[1], mb[2],
                 "有 pageBg 更好" if mb[0] <= ma[0] else "有 pageBg 更差"))
        panels.append((tag, rp, a_p, b_p, ma, mb))

    # 證據圖：每頁三行（設計稿 / 無 pageBg / 有 pageBg），取最刺眼的一段
    rows = []
    for tag, rp, a_p, b_p, ma, mb in panels:
        ref = Image.open(rp).convert("RGB")
        A = Image.open(a_p).convert("RGB")
        B = Image.open(b_p).convert("RGB")
        d = ma[3]           # metrics 回 (均值, >32, >64, 差異圖, 掩膜)
        h = min(d.shape[0], ref.size[1])
        band = 400
        best = max(range(0, max(1, h - band), band), key=lambda y: d[y:y + band].mean())
        crop = lambda im: im.crop((0, best, min(im.size[0], 1920), min(best + band, im.size[1])))
        tri = [crop(ref), crop(A), crop(B)]
        w = min(x.size[0] for x in tri)
        row = Image.new("RGB", (w, sum(x.size[1] for x in tri) + 16), (255, 255, 255))
        y = 0
        for im in tri:
            row.paste(im, (0, y))
            y += im.size[1] + 8
        rows.append((tag, row))
    if rows:
        W = min(r[1].size[0] for r in rows)
        out = Image.new("RGB", (W, sum(r[1].size[1] + 40 for r in rows)), (255, 255, 255))
        dr = ImageDraw.Draw(out)
        y = 0
        for tag, row in rows:
            dr.text((6, y + 4), "%s  上=設計稿  中=無 pageBg  下=有 pageBg" % tag, fill=(20, 20, 20))
            y += 20
            out.paste(row.crop((0, 0, W, row.size[1])), (0, y))
            y += row.size[1] + 20
        p = os.path.join(ROOT, "_qa", "pagebg_evidence.png")
        out.save(p)
        print("\n證據圖 -> %s" % p)


if __name__ == "__main__":
    main()
