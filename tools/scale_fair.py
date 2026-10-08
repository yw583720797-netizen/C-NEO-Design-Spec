# -*- coding: utf-8 -*-
"""公平尺度比对：把「设计稿 vs 实拍」的差异按**空间尺度**拆开。

同一个差异，在不同观察尺度下量级完全不同：
  · 原始像素尺度（S）—— 含全部抗锯齿/降采样噪声
  · 轻度低通（σ≈1 ref px）—— 保留 1 像素以上的结构
  · 1× CSS px —— 用户肉眼在 100% 缩放下真正能分辨的尺度

若第 3 档骤降 → 说明差异是「亚像素细节」，不是版式/内容不对。

用法:
  python scale_fair.py <tag> [<tag> …]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")


def one(tag):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    shot = Image.open(os.path.join(SHOTS, "p_%s.png" % tag)).convert("RGB")
    W = min(ref.width, shot.width); H = min(ref.height, shot.height)
    ref = ref.crop((0, 0, W, H)); shot = shot.crop((0, 0, W, H))

    def mae(a, b):
        return float(np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).mean())

    out = {"tag": tag, "S": S, "wh": [W, H]}
    out["raw"] = round(mae(ref, shot), 3)
    r2 = ref.filter(ImageFilter.GaussianBlur(1.0))
    s2 = shot.filter(ImageFilter.GaussianBlur(1.0))
    out["blur1"] = round(mae(r2, s2), 3)
    r3 = ref.filter(ImageFilter.GaussianBlur(2.0))
    s3 = shot.filter(ImageFilter.GaussianBlur(2.0))
    out["blur2"] = round(mae(r3, s3), 3)
    w1 = int(round(W / S)); h1 = int(round(H / S))
    out["at1x"] = round(mae(ref.resize((w1, h1), Image.LANCZOS),
                            shot.resize((w1, h1), Image.LANCZOS)), 3)
    out["p32_raw"] = round(float((np.abs(np.asarray(ref, np.int16) -
                                         np.asarray(shot, np.int16)).max(axis=2) > 32)
                                 .mean() * 100), 2)
    return out


def main():
    tags = sys.argv[1:] or ["1384-869", "1453-1005", "1871-6048", "1831-8683",
                            "2597-9011", "942-251"]
    print("%-13s %7s | %9s %9s %9s %9s | %8s" %
          ("tag", "S", "原始尺度", "σ1 低通", "σ2 低通", "1× CSS px", ">32 占比"))
    print("-" * 78)
    rows = []
    for t in tags:
        try:
            r = one(t)
        except Exception as e:
            print("%-13s  ! %s" % (t, e)); continue
        rows.append(r)
        print("%-13s %7.3f | %9.2f %9.2f %9.2f %9.2f | %7.2f%%" %
              (t, r["S"], r["raw"], r["blur1"], r["blur2"], r["at1x"], r["p32_raw"]))
    if rows:
        a = np.array([[r["raw"], r["blur1"], r["blur2"], r["at1x"]] for r in rows])
        print("-" * 78)
        print("平均          %7s | %9.2f %9.2f %9.2f %9.2f" %
              ("", a[:, 0].mean(), a[:, 1].mean(), a[:, 2].mean(), a[:, 3].mean()))
        s2 = [r for r in rows if r["S"] >= 1.95]
        if s2:
            b = np.array([[r["raw"], r["blur1"], r["blur2"], r["at1x"]] for r in s2])
            print("其中 S=2 的 %d 页 %7s | %9.2f %9.2f %9.2f %9.2f" %
                  (len(s2), "", b[:, 0].mean(), b[:, 1].mean(), b[:, 2].mean(), b[:, 3].mean()))
    json.dump(rows, open(os.path.join(ROOT, "_qa", "scale_fair.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
