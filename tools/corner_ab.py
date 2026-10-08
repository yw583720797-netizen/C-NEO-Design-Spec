# -*- coding: utf-8 -*-
"""corner_ab.py —— 超橢圓圓角（Figma cornerSmoothing）指數標定。

背景：稿中 996 個可見節點帶 `cornerSmoothing=1.0`（r=12/26/11.4/30），
Figma 用的是 iOS 式超橢圓；CSS `border-radius` 是正圓，`corner_probe` 實測
輪廓平均差 1.39 CSS px。Chrome 154 已支援 `corner-shape`，但**指數取多少**
沒有權威換算表 —— 所以不猜，直接掃參數、逐檔與設計稿比對。

做法：把 site/ 複製成影子站點，往 index.html 注入一條 `<style id="cn-corner">`
控制 `corner-shape`，逐個候選值截同一頁，再用與 `corner_probe` 完全相同的
「次像素左邊界」量法，對每個帶圓角節點求輪廓偏差，比誰最貼稿。

用法:
  python tools/corner_ab.py 942-251
  python tools/corner_ab.py 942-251 --vals round,superellipse(3),squircle,superellipse(5)
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOOLS = os.path.join(ROOT, "tools")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
SHADOW = os.path.join(ROOT, "_qa", "site_corner")
OUTDIR = os.path.join(ROOT, "_qa", "corner_ab")
PY = r"C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe"

sys.path.insert(0, TOOLS)
import corner_probe as CP  # noqa: E402  復用它的 left_edge

MARK = '<style id="cn-corner">'


def prepare_shadow():
    """影子站點：site/ → _qa/site_corner/（真實 site/ 全程只讀）。"""
    if os.path.exists(SHADOW):
        subprocess.run(["cmd", "/c", "rd", "/s", "/q", SHADOW.replace("/", "\\")],
                       check=False, capture_output=True)
    shutil.copytree(os.path.join(ROOT, "site"), SHADOW)
    return os.path.join(SHADOW, "index.html")


def inject(idx, css):
    """把注入樣式寫進影子站點的 index.html（可反覆覆寫）。"""
    s = open(idx, encoding="utf-8").read()
    i = s.find(MARK)
    if i >= 0:
        j = s.find("</style>", i)
        s = s[:i] + css + s[j + len("</style>"):]
    else:
        k = s.find("</head>")
        s = s[:k] + css + "\n" + s[k:]
    open(idx, "w", encoding="utf-8").write(s)


def collect(tag, rmin=8.0, smin=0.5):
    """挑出「可見 ∧ cornerSmoothing≥smin ∧ r≥rmin ∧ 有填充」的節點及其像素框。"""
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    out = []
    def w(n, anc=True):
        vis = anc and n.get("visible") is not False
        if vis:
            sm = float(n.get("cornerSmoothing") or 0)
            r = n.get("cornerRadius")
            bb = n.get("absoluteBoundingBox")
            if (sm >= smin and r and r >= rmin and bb
                    and bb["width"] >= r * 2 + 4 and bb["height"] >= r * 2 + 4):
                out.append({"name": str(n.get("name"))[:18], "r": r, "sm": sm,
                            "type": n.get("type"),
                            "x0": int(round((bb["x"] - (doc["absoluteBoundingBox"]["x"])) * S)),
                            "y0": int(round((bb["y"] - (doc["absoluteBoundingBox"]["y"])) * S))})
        for c in n.get("children") or []:
            w(c, vis)
    w(doc)
    return out, S


def measure(ref_arr, shot_arr, nodes, S, rmin):
    """對每個節點量左上角 r×r 的輪廓偏差（ref 像素）。"""
    H = min(ref_arr.shape[0], shot_arr.shape[0])
    W = min(ref_arr.shape[1], shot_arr.shape[1])
    Lr, Ls = CP.lum(ref_arr[:H, :W]), CP.lum(shot_arr[:H, :W])
    acc = []
    attempts = 0
    for nd in nodes:
        r = nd["r"]
        rr = int(round(r * S))
        bx0, by0 = max(0, nd["x0"] - 3), max(0, nd["y0"] - 3)
        bx1, by1 = min(W, nd["x0"] + rr + 2), min(H, nd["y0"] + rr + 2)
        a0 = by0 + int((by1 - by0) * 0.08)
        a1 = by0 + int((by1 - by0) * 0.96)
        if a1 - a0 < 4:
            continue
        attempts += 1
        er = CP.left_edge(Lr, a0, a1, bx0, bx1)
        es = CP.left_edge(Ls, a0, a1, bx0, bx1)
        if er is None or es is None:
            continue
        good = ~(np.isnan(er) | np.isnan(es))
        if good.sum() < 4:
            continue
        dd = es[good] - er[good]
        acc.append((np.abs(dd).mean(), np.abs(dd).max(),
                    float(np.abs(Lr[a0:a1, bx0:bx1] - Ls[a0:a1, bx0:bx1]).mean()),
                    r, float(dd.mean())))
    return acc, attempts


def main():
    a = sys.argv[1:]
    tag = a[0] if a and not a[0].startswith("--") else "942-251"
    vals = ["round", "superellipse(3)", "squircle", "superellipse(5)", "superellipse(6)"]
    if "--vals" in a:
        vals = [v.strip() for v in a[a.index("--vals") + 1].split(",")]
    rmin = 8.0
    if "--rmin" in a:
        rmin = float(a[a.index("--rmin") + 1])

    os.makedirs(OUTDIR, exist_ok=True)
    idx = prepare_shadow()
    keep = "--keep" in a
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref_im = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    W = int(round(ref_im.width / S))
    Hcss = int(round(ref_im.height / S))
    print("頁 %s  S=%.3f  設計稿 %dx%d → CSS %dx%d" % (tag, S, ref_im.width, ref_im.height, W, Hcss))

    nodes, _ = collect(tag, rmin=rmin)
    print("帶圓角候選節點 %d 個\n" % len(nodes))

    ref_arr = np.asarray(ref_im, np.float32)
    results = []
    for val in vals:
        css = "%s\n[style*=\"border-radius\"]{corner-shape:%s !important;}\n</style>" % (MARK, val)
        inject(idx, css)
        out = os.path.join(OUTDIR, "%s_%s.png" % (tag, val.replace("(", "").replace(")", "").replace(".", "p")))
        env = dict(os.environ, CNEO_SITE=os.path.join(SHADOW, "index.html"))
        r = subprocess.run([PY, os.path.join(TOOLS, "shot.py"), tag, str(W), str(Hcss), out, "2"],
                           env=env, capture_output=True, text=True)
        if not os.path.exists(out):
            print("  %-20s 截圖失敗: %s" % (val, (r.stderr or r.stdout or "")[-200:]))
            continue
        shot_arr = np.asarray(Image.open(out).convert("RGB"), np.float32)
        acc, attempts = measure(ref_arr, shot_arr, nodes, S, rmin)
        if not acc:
            print("  %-20s 無法量測（嘗試 %d）" % (val, attempts))
            continue
        v = np.array([[x[0], x[1], x[2], x[3], x[4]] for x in acc])
        results.append((val, len(acc), v[:, 0].mean(), v[:, 1].mean(),
                        v[:, 2].mean(), v[:, 4].mean()))
        print("  %-20s n=%d/%d 平均絕對偏差 %.3f ref px (%.3f CSS)  最大 %.3f  區域MAE %.2f  帶號均值 %+.3f"
              % (val, len(acc), attempts, v[:, 0].mean(), v[:, 0].mean() / S, v[:, 1].mean(),
                 v[:, 2].mean(), v[:, 4].mean()))

    print()
    if results:
        best = min(results, key=lambda x: x[2])
        print("→ 最優：%s（平均絕對偏差 %.3f ref px = %.3f CSS px）"
              % (best[0], best[2], best[2] / S))
    if not keep:
        subprocess.run(["cmd", "/c", "rd", "/s", "/q", SHADOW.replace("/", "\\")],
                       check=False, capture_output=True)
    else:
        print("（影子站點保留在 %s）" % SHADOW)


if __name__ == "__main__":
    main()
