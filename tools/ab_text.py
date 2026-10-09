# -*- coding: utf-8 -*-
"""ab_text.py —— 「同一頁、只加一條 CSS」的文字渲染單變量 A/B。

為什麼需要它：全站殘差的大頭已經定位到文字區（非文字區 MAE ~1.0，文字區 11~20，
正文密集頁上 16/400 一組就佔全頁總差的 50%~62%）。要判斷「某一條 CSS 開關能不能
把文字拉近設計稿」，就必須**同頁、同腳本、逐條**對照 —— 不同頁的文字 MAE 散佈很大。

做法：影子站點複製真實 `site/`，只在 `index.html` 的 `</head>` 前注入一個
`<style>`（其餘位元組不動），所以差別只可能來自這一條 CSS。

輸出四組數：
  * 全頁 均值 / >32% / >64%        —— 與 qa_all 同口徑，可跨工具比較
  * 文字區 MAE                     —— 只統計 Figma TEXT 節點的外接矩形
  * 16/400 區 MAE 與墨量比中位數   —— 當前最大的一塊殘差

用法:
  python tools/ab_text.py <tag> --css '<CSS>' [--css '<CSS2>']…  [--base]
  python tools/ab_text.py 1358-1091 --css '' --css 'html{text-autospace:no-autospace}'
"""
import io
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
SITE = os.path.join(ROOT, "site")
SHADOW = os.path.join(ROOT, "_qa", "site_abtext")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
OUT = os.path.join(ROOT, "_qa", "abtext")
PY = sys.executable
MARK = "<!--ABTEXT-->"


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def build_shadow(css):
    """影子站點 + 在 </head> 前注入 <style>（清掉上一次注入）。"""
    prev = SHADOW + ".prev"
    if os.path.exists(prev):
        # 沙箱下 os.remove/shutil.rmtree 走系統回收站、狀態檔可能損壞，
        # 這裡用 Windows 原生的 `rd`（前幾輪已驗證可靠）。
        subprocess.run(["cmd", "/c", "rd", "/s", "/q", prev.replace("/", "\\")],
                       capture_output=True)
    if os.path.exists(SHADOW):
        shutil.move(SHADOW, prev)
    shutil.copytree(SITE, SHADOW)
    p = os.path.join(SHADOW, "index.html")
    s = io.open(p, encoding="utf-8").read()
    tag = "<style>%s</style>%s" % (css, MARK) if css else ""
    s = s.replace("</head>", tag + "</head>")
    io.open(p, "w", encoding="utf-8").write(s)
    return SHADOW


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def ink_amt(L, thr=18.0):
    bg = np.percentile(L, 92)
    m = (bg - L) > thr
    if m.sum() < 6:
        return None
    return float(((bg - L) * m).sum())


def regions(tag, S):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []; walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    ox, oy = rb.get("x") or 0.0, rb.get("y") or 0.0
    allt, t16 = [], []
    for n in nodes:
        if n.get("visible") is False or n.get("type") != "TEXT":
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb or not (n.get("characters") or "").strip():
            continue
        r = (int(round((bb["x"] - ox) * S)), int(round((bb["y"] - oy) * S)),
             int(round((bb["x"] - ox + bb["width"]) * S)),
             int(round((bb["y"] - oy + bb["height"]) * S)))
        allt.append(r)
        st = n.get("style") or {}
        if st.get("fontSize") == 16.0 and st.get("fontWeight") == 400:
            t16.append(r)
    return allt, t16


def measure(tag, shot_path, S, reg):
    allt, t16 = reg
    refi = Image.open(os.path.join(REFS, tag + ".png"))
    ref = np.asarray(refi.convert("RGB"), np.int16)
    sh = np.asarray(Image.open(shot_path).convert("RGB"), np.int16)
    H = min(ref.shape[0], sh.shape[0]); W = min(ref.shape[1], sh.shape[1])
    ref, sh = ref[:H, :W], sh[:H, :W]
    d = np.abs(ref - sh).max(axis=2)
    has_a = refi.mode in ("RGBA", "LA")
    if has_a:
        al = np.asarray(refi.convert("RGBA"), np.uint8)[:H, :W, 3]
        v = d[al >= 250]
    else:
        v = d.ravel()

    def acc(rects):
        m = np.zeros(d.shape, dtype=bool)
        for x0, y0, x1, y1 in rects:
            x0 = max(0, min(x0, W)); y0 = max(0, min(y0, H))
            x1 = max(0, min(x1, W)); y1 = max(0, min(y1, H))
            if x1 > x0 and y1 > y0:
                m[y0:y1, x0:x1] = True
        return (float(d[m].mean()) if m.any() else 0.0, float(100.0 * m.mean()))

    # 16/400 墨量比
    Lr, Ls = lum(ref.astype(np.float32)), lum(sh.astype(np.float32))
    ratios = []
    for x0, y0, x1, y1 in t16:
        x0 = max(0, x0 - 3); y0 = max(0, y0 - 3)
        x1 = min(W, x1 + 3); y1 = min(H, y1 + 3)
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        r = ink_amt(Lr[y0:y1, x0:x1]); s = ink_amt(Ls[y0:y1, x0:x1])
        if r and s:
            ratios.append(s / r)
    med = float(np.median(ratios)) if ratios else 0.0
    return dict(mean=float(v.mean()), p32=float(100.0 * (v > 32).mean()),
                p64=float(100.0 * (v > 64).mean()),
                tmae=acc(allt)[0], t16mae=acc(t16)[0], t16pct=acc(t16)[1], ink=med)


def shoot(tag, S, out, shadow_dir):
    import refscale
    ref = Image.open(os.path.join(REFS, tag + ".png"))
    W, H = refscale.css_size(tag, ref, S)
    if os.path.exists(out):
        os.replace(out, out + ".old")
    env = dict(os.environ)
    if shadow_dir:
        env["CNEO_SITE"] = os.path.join(shadow_dir, "index.html")
    subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag, str(W), str(H),
                    out, "%.4f" % S, "12000"], cwd=ROOT, env=env, capture_output=True)
    return out


def main():
    a = sys.argv[1:]
    tag = a[0]
    css_list = [a[i + 1] for i, v in enumerate(a) if v == "--css"]
    if not css_list:
        css_list = [""]
    import refscale
    S = refscale.ref_scale(tag)
    reg = regions(tag, S)
    os.makedirs(OUT, exist_ok=True)
    print("%s  S=%.4f  樣本：TEXT %d 個、16/400 %d 個" % (tag, S, len(reg[0]), len(reg[1])))
    print("%-44s %7s %7s %7s | %7s %7s | %7s" %
          ("CSS 開關", "均值", ">32%", ">64%", "文字MAE", "16/400", "墨量比"))
    print("-" * 100)
    base = None
    for i, css in enumerate(css_list):
        shadow = build_shadow(css) if css else None
        out = os.path.join(OUT, "%s_%02d.png" % (tag, i))
        shoot(tag, S, out, shadow)
        if not os.path.exists(out):
            print("%-44s 截圖失敗" % (css[:42] or "(基準)"))
            continue
        m = measure(tag, out, S, reg)
        label = css[:42] if css else "(基準 · 無注入)"
        if base is None and not css:
            base = m
        extra = ""
        if base and css:
            extra = "  Δ均值%+.3f Δ文字%+.3f Δ墨%+.4f" % (
                m["mean"] - base["mean"], m["tmae"] - base["tmae"], m["ink"] - base["ink"])
        print("%-44s %7.3f %7.3f %7.3f | %7.3f %7.3f | %7.4f%s" %
              (label, m["mean"], m["p32"], m["p64"], m["tmae"], m["t16mae"], m["ink"], extra))


if __name__ == "__main__":
    main()
