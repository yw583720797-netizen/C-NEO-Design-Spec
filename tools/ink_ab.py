# -*- coding: utf-8 -*-
"""ink_ab.py —— 「同一頁、加不同 Chrome 旗標」的字重（墨量）單變量 A/B。

為什麼要單獨做這件事：`text_metrics.py` 只能讀**已同步好的** `p_<tag>.png`，
一次只能看一個狀態；而字重這種系統性偏差必須「同頁、同腳本、逐旗標」對照才有意義
——不同頁的墨量比散佈可達 ±0.03，足以蓋掉要測的那點差異。

用法:
  python tools/ink_ab.py <tag> [--fs 16 --fw 400] [--flag "--font-render-hinting=none"]...
                            [--base <已截好的png>]
  * 不給 --base 就先按當前站點截一張作基準。
  * 每個 --flag 各截一張、各報一次；最後印出「相對基準」的墨量比中位數變化。
"""
import json
import os
import sys
from collections import defaultdict

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
QA = os.path.join(ROOT, "_qa")


def walk(n, out):
    out.append(n)
    for c in n.get("children") or []:
        walk(c, out)


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def ink_amt(L, thr=18.0):
    """相對本塊最亮背景的「墨量」（亮度差加權和），與 text_metrics.ink_box 同口徑。"""
    bg = np.percentile(L, 92)
    m = (bg - L) > thr
    if m.sum() < 6:
        return None
    return float(((bg - L) * m).sum())


def text_nodes(tag):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    nodes = []
    walk(doc, nodes)
    rb = doc.get("absoluteBoundingBox") or {}
    return nodes, (rb.get("x") or 0.0), (rb.get("y") or 0.0)


def measure(tag, shot_path, S, want_fs=None, want_fw=None):
    """回傳 (n, ink比中位數, ink比均值, 逐條清單)。"""
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    sh = np.asarray(Image.open(shot_path).convert("RGB"), np.float32)
    H = min(ref.shape[0], sh.shape[0]); W = min(ref.shape[1], sh.shape[1])
    Lr, Ls = lum(ref[:H, :W]), lum(sh[:H, :W])
    nodes, ox, oy = text_nodes(tag)
    vals = []
    for n in nodes:
        if n.get("visible") is False or n.get("type") != "TEXT":
            continue
        bb = n.get("absoluteBoundingBox"); ch = (n.get("characters") or "")
        if not bb or not ch.strip():
            continue
        st = n.get("style") or {}
        if want_fs is not None and st.get("fontSize") != want_fs:
            continue
        if want_fw is not None and st.get("fontWeight") != want_fw:
            continue
        x0 = max(0, int(round((bb["x"] - ox) * S)) - 3)
        y0 = max(0, int(round((bb["y"] - oy) * S)) - 3)
        x1 = min(W, int(round((bb["x"] - ox + bb["width"]) * S)) + 3)
        y1 = min(H, int(round((bb["y"] - oy + bb["height"]) * S)) + 3)
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        r = ink_amt(Lr[y0:y1, x0:x1]); s = ink_amt(Ls[y0:y1, x0:x1])
        if not r or not s:
            continue
        vals.append((s / r, ch[:26].replace("\n", "⏎")))
    if not vals:
        return 0, 0.0, 0.0, []
    arr = np.array([v[0] for v in vals], float)
    return len(arr), float(np.median(arr)), float(arr.mean()), vals


def main():
    a = sys.argv[1:]
    tag = a[0]
    fs = int(a[a.index("--fs") + 1]) if "--fs" in a else 16
    fw = int(a[a.index("--fw") + 1]) if "--fw" in a else 400
    flags = [a[i + 1] for i, v in enumerate(a) if v == "--flag"]
    base = a[a.index("--base") + 1] if "--base" in a else None
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])

    import cshot
    import refscale
    ref = Image.open(os.path.join(REFS, tag + ".png"))
    W, H = refscale.css_size(tag, ref, S)

    if not base:
        base = os.path.join(QA, "ink_ab_base.png")
        cshot.cshot(tag, W, H, base, "%.4f" % S)
    n, med, avg, _ = measure(tag, base, S, fs, fw)
    print("基準（無額外旗標）        n=%3d  ink比 中位=%.4f 均值=%.4f" % (n, med, avg))
    base_med = med

    for i, f in enumerate(flags, 1):
        out = os.path.join(QA, "ink_ab_f%d.png" % i)
        cshot.cshot(tag, W, H, out, "%.4f" % S, extra=f)
        n, med, avg, _ = measure(tag, out, S, fs, fw)
        print("旗標 %-34s n=%3d  ink比 中位=%.4f 均值=%.4f  Δ中位=%+.4f"
              % (f, n, med, avg, med - base_med))


if __name__ == "__main__":
    main()
