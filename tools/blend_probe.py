# -*- coding: utf-8 -*-
"""blend_probe.py —— 量 blendMode 的「實際像素後果」。

編譯鏈完全沒讀 `blendMode`（grep 零命中），但「沒實現」不等於「看得出差」。
本工具直接回答：稿面（Figma 按 blendMode 混合）與產物（我們全按 NORMAL 畫）
在**這些元素的作用區域**上，像素到底差多少。

對象只有兩類（可見鏈上）：
  · `effect.DROP_SHADOW` + `MULTIPLY`  → 陰影環帶
  · `stroke.SOLID` + `LUMINOSITY`      → 描邊那一圈

數學預期（源碼 over 混合的差異）：
  DROP_SHADOW:  Δ = α·Cs·(1 − Cb)      ← Cb 是陰影落在的底色
  stroke LUMI:  Δ = Cs − SetLum(Cb, Lum(Cs))

用法:
  python tools/blend_probe.py 2597-9011 1080-282
"""
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")


def walk(n, anc=True):
    out = [(n, anc and n.get("visible") is not False)]
    for c in n.get("children") or []:
        out += walk(c, out[-1][1] if False else (anc and n.get("visible") is not False))
    return out


def flat(n, anc=True):
    r = []
    vis = anc and n.get("visible") is not False
    r.append((n, vis))
    for c in n.get("children") or []:
        r += flat(c, vis)
    return r


def probe(tag):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    ref = np.asarray(Image.open(os.path.join(REFS, tag + ".png")).convert("RGB"), np.float32)
    path = os.path.join(SHOTS, "p_%s.png" % tag)
    if not os.path.exists(path):
        print("  %s: 缺 p_ 截圖，跳過" % tag)
        return []
    shot = np.asarray(Image.open(path).convert("RGB"), np.float32)
    H = min(ref.shape[0], shot.shape[0]); W = min(ref.shape[1], shot.shape[1])
    ref, shot = ref[:H, :W], shot[:H, :W]

    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    ox, oy = doc["absoluteBoundingBox"]["x"], doc["absoluteBoundingBox"]["y"]

    rows = []
    for n, vis in flat(doc):
        if not vis:
            continue
        bb = n.get("absoluteBoundingBox")
        if not bb:
            continue
        # ---- effect DROP_SHADOW + MULTIPLY ----
        for e in n.get("effects") or []:
            if not isinstance(e, dict) or e.get("type") != "DROP_SHADOW":
                continue
            if e.get("blendMode") != "MULTIPLY" or not e.get("visible", True):
                continue
            off = e.get("offset") or {}
            rad = float(e.get("radius") or 0)
            spread = float(e.get("spread") or 0)
            c = e.get("color") or {}
            a = c.get("a", 1)
            x0 = (bb["x"] - ox) * S; y0 = (bb["y"] - oy) * S
            x1 = (bb["x"] - ox + bb["width"]) * S; y1 = (bb["y"] - oy + bb["height"]) * S
            g = 6 + rad + abs(spread) + max(abs(off.get("x", 0)), abs(off.get("y", 0)))
            # 只取「節點外側」的環帶：外形外擴 g，再去掉節點本身
            ax0, ay0 = int(max(0, x0 - g * S)), int(max(0, y0 - g * S))
            ax1, ay1 = int(min(W, x1 + g * S)), int(min(H, y1 + g * S))
            ix0, iy0 = int(max(0, x0)), int(max(0, y0))
            ix1, iy1 = int(min(W, x1)), int(min(H, y1))
            if ax1 - ax0 < 6 or ay1 - ay0 < 6:
                continue
            mask = np.ones((ay1 - ay0, ax1 - ax0), bool)
            mask[iy0 - ay0:iy1 - ay0, ix0 - ax0:ix1 - ax0] = False
            if mask.sum() < 200:
                continue
            rr = ref[ay0:ay1, ax0:ax1][mask]
            ss = shot[ay0:ay1, ax0:ax1][mask]
            Lr = 0.299 * rr[:, 0] + 0.587 * rr[:, 1] + 0.114 * rr[:, 2]
            Ls = 0.299 * ss[:, 0] + 0.587 * ss[:, 1] + 0.114 * ss[:, 2]
            # 理論上限：Δ = α·Cs·(1−Cb)，Cb 取實拍亮度
            Cs = np.array([c.get("r", 0), c.get("g", 0), c.get("b", 0)], np.float32)
            Cb = np.clip(Ls / 255.0, 0, 2)
            pred = (a * Cs[:, None] * (1 - Cb)[None, :]).max(axis=0) * 255
            rows.append({"tag": tag, "kind": "shadow", "name": str(n.get("name"))[:20],
                         "n": int(mask.sum()),
                         "alpha": a, "color": "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in Cs),
                         "dmean": float(np.abs(Lr - Ls).mean()),
                         "dmax": float(np.abs(Lr - Ls).max()),
                         "cb_mean": float(Ls.mean()),
                         "pred_mean": float(pred.mean()),
                         "pred_max": float(pred.max())})
        # ---- stroke SOLID + LUMINOSITY ----
        for s in n.get("strokes") or []:
            if not isinstance(s, dict) or s.get("type") != "SOLID":
                continue
            if s.get("blendMode") != "LUMINOSITY" or not s.get("visible", True):
                continue
            sw = float(n.get("strokeWeight") or 0)
            if sw < 0.4:
                continue
            c = s.get("color") or {}
            Cs = np.array([c.get("r", 0), c.get("g", 0), c.get("b", 0)], np.float32) * 255
            x0 = (bb["x"] - ox) * S; y0 = (bb["y"] - oy) * S
            x1 = (bb["x"] - ox + bb["width"]) * S; y1 = (bb["y"] - oy + bb["height"]) * S
            t = max(2.0, sw * S + 2)
            ax0, ay0 = int(max(0, x0 - t)), int(max(0, y0 - t))
            ax1, ay1 = int(min(W, x1 + t)), int(min(H, y1 + t))
            if ax1 - ax0 < 6 or ay1 - ay0 < 6:
                continue
            mask = np.ones((ay1 - ay0, ax1 - ax0), bool)
            ix0, iy0 = int(max(0, x0 + t)), int(max(0, y0 + t))
            ix1, iy1 = int(min(W, x1 - t)), int(min(H, y1 - t))
            if ix1 > ix0 and iy1 > iy0:
                mask[iy0 - ay0:iy1 - ay0, ix0 - ax0:ix1 - ax0] = False
            if mask.sum() < 50:
                continue
            rr = ref[ay0:ay1, ax0:ax1][mask]
            ss = shot[ay0:ay1, ax0:ax1][mask]
            Lr = 0.299 * rr[:, 0] + 0.587 * rr[:, 1] + 0.114 * rr[:, 2]
            Ls = 0.299 * ss[:, 0] + 0.587 * ss[:, 1] + 0.114 * ss[:, 2]
            # LUMINOSITY 換掉的是**色度**（保留底層色相、換上描邊亮度），
            # 亮度幾乎不變 → 必須另量色度，否則會漏報。
            chr_r = rr[:, 0] - rr[:, 2]
            chr_s = ss[:, 0] - ss[:, 2]
            lum_cs = 0.299 * Cs[0] + 0.587 * Cs[1] + 0.114 * Cs[2]
            rows.append({"tag": tag, "kind": "stroke", "name": str(n.get("name"))[:20],
                         "n": int(mask.sum()), "alpha": None,
                         "color": "#%02X%02X%02X" % tuple(int(round(v)) for v in Cs),
                         "w": sw, "lum_cs": round(float(lum_cs), 1),
                         "dmean": float(np.abs(Lr - Ls).mean()),
                         "dmax": float(np.abs(Lr - Ls).max()),
                         "chroma_ref": float(chr_r.mean()),
                         "chroma_shot": float(chr_s.mean()),
                         "dchroma": float(np.abs(chr_r - chr_s).mean()),
                         "cb_mean": float(Ls.mean())})
    return rows


def main():
    tags = [t for t in sys.argv[1:] if not t.startswith("--")] or ["2597-9011"]
    allr = []
    for t in tags:
        r = probe(t)
        allr += r
        if r:
            print("=== %s ===" % t)
            for x in r:
                if x["kind"] == "shadow":
                    print("  陰影 %-20s α=%.2f %s  區域%dpx  |Δ|均值 %.3f 最大 %.2f  "
                          "底色亮度 %.0f  理論Δ均值 %.3f 最大 %.2f"
                          % (x["name"], x["alpha"], x["color"], x["n"], x["dmean"], x["dmax"],
                             x["cb_mean"], x["pred_mean"], x["pred_max"]))
                else:
                    print("  描邊 %-20s %s w=%.2f Lum=%.0f 區域%5dpx |Δ亮度| 均值 %.3f 最大 %.2f "
                          "| 色度(R-B) 稿 %+.1f 站 %+.1f 差 %.1f"
                          % (x["name"], x["color"], x["w"], x["lum_cs"], x["n"],
                             x["dmean"], x["dmax"],
                             x["chroma_ref"], x["chroma_shot"], x["dchroma"]))
    if allr:
        import collections
        for kind in ("shadow", "stroke"):
            xs = [x for x in allr if x["kind"] == kind]
            if not xs:
                continue
            d = np.array([x["dmean"] for x in xs])
            print("—— %s 共 %d 處：|Δ|均值 %.3f  中位 %.3f  最大 %.2f"
                  % (kind, len(xs), d.mean(), float(np.median(d)), d.max()))


if __name__ == "__main__":
    main()
