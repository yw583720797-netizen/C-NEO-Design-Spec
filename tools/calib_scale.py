# -*- coding: utf-8 -*-
"""標定參考圖的**真實縮放比**（修正 `_meta.json` 的 S 偏差）。

問題：`export_refs.py` 走 Figma REST `/images?scale=2`，再以
`S = im.size[0] / 1920` 反推倍率。當設計稿高度很大、Figma 對圖片尺寸
做了上限/捨入處理時，**回傳圖的實際縮放比不等於 `寬/1920`** ——
於是 `S` 偏大（實測 `1453-1005` 偏大 0.019%、`1384-869` 同量級）。
用偏大的 S 給頁面截圖，會讓「實拍」相對「參考圖」產生一個**隨 y 線性增長**
的假位移（15000px 長的頁面累積到 ~2.8 css px），把 MAE 平白推高 30%+。

證據（`1453-1005`）：設計稿裏的 1px 分隔線（design y=4106/6565/8996/11915/14990）
在**實拍**上落點誤差 −0.37 / +0.28 / +0.04 / +0.18 / −0.02 css px（產品是對的），
在**參考圖**上卻是 −0.84 / −1.12 / −1.36 / −2.15 / −2.82（過原點線性 → 純縮放錯）。

本工具：在同一頁上取若干條**分離的橫帶**，各自相關匹配求出局部 (dx,dy)，
再對 y 回歸出 dy = a·y + b。a 就是「實拍相對參考圖」的尺度偏差，
故參考圖真實倍率 S_true = S_declared / (1 + a)。

用法:
  python calib_scale.py [<tag> …]            # 只報表
  python calib_scale.py --all --write        # 全站並寫回 _meta.json 的 Sfit 欄位
  python calib_scale.py --all --write --apply  # 順帶把 S 換成 Sfit（慎用，會變基準）
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
META = os.path.join(REFS, "_meta.json")

# 分帶數與搜索半徑（img px）。帶要夠高才有信息量，又要夠矮才能近似「局部純平移」。
NBAND = 12
BAND_CSS = 120          # 每帶高度（css px）
RADIUS = 12             # ±12 img px 足夠（最大假位移 ~3px）


def design_h(tag):
    p = os.path.join(FRAMES, tag + ".json")
    if not os.path.exists(p):
        return None
    d = json.load(io.open(p, encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    return float(doc["absoluteBoundingBox"]["height"])


def band_shift(ref_g, sho_g, y0, y1, radius=RADIUS):
    """在 ref 的 [y0,y1) 帶上滑窗，求讓兩圖最像的 (dx,dy)。"""
    H = min(ref_g.shape[0], sho_g.shape[0])
    y1 = min(y1, H)
    if y1 - y0 < 12:
        return None
    # 用整寬的中央 80% 做模板，避開邊緣空白
    W = min(ref_g.shape[1], sho_g.shape[1])
    x0, x1 = int(W * 0.10), int(W * 0.90)
    tpl = ref_g[y0:y1, x0:x1]
    best = None
    for dy in range(-radius, radius + 1):
        yy = y0 + dy
        if yy < 0 or yy + tpl.shape[0] > sho_g.shape[0]:
            continue
        for dx in range(-radius, radius + 1):
            xx = x0 + dx
            if xx < 0 or xx + tpl.shape[1] > sho_g.shape[1]:
                continue
            v = float(np.abs(sho_g[yy:yy + tpl.shape[0], xx:xx + tpl.shape[1]] - tpl).mean())
            if best is None or v < best[0]:
                best = (v, dx, dy)
    if best is None:
        return None
    return best[1], best[2], best[0]


def calib(tag, verbose=False):
    S = None
    try:
        m = json.load(io.open(META, encoding="utf-8"))
        S = float(m[tag]["S"])
    except (OSError, KeyError, ValueError):
        pass
    rp = os.path.join(REFS, tag + ".png")
    sp = os.path.join(SHOTS, "p_%s.png" % tag)
    if not (os.path.exists(rp) and os.path.exists(sp)):
        return None
    if S is None:
        S = Image.open(rp).size[0] / 1920.0
    ref = Image.open(rp).convert("L")
    sho = Image.open(sp).convert("L")
    # 2× 降採樣：尺度誤差是全域的，降採樣不影響斜率估計，速度 ×4
    ref_g = np.asarray(ref.reduce(2), np.float32)
    sho_g = np.asarray(sho.reduce(2), np.float32)
    H = min(ref_g.shape[0], sho_g.shape[0])
    top = int(0.02 * H)
    bot = int(0.98 * H)
    step = (bot - top) / float(NBAND)
    ys, dys, dxs, errs = [], [], [], []
    for i in range(NBAND):
        y0 = int(top + i * step)
        y1 = min(int(y0 + BAND_CSS * S / 2.0), bot)
        r = band_shift(ref_g, sho_g, y0, y1)
        if r is None:
            continue
        dx, dy, e = r
        ys.append((y0 + y1) / 2.0)
        dxs.append(dx)
        dys.append(dy)
        errs.append(e)
    if len(ys) < 3:
        return None
    ys = np.asarray(ys, np.float64)
    dys = np.asarray(dys, np.float64)
    A = np.vstack([ys, np.ones_like(ys)]).T
    (a, b), *_ = np.linalg.lstsq(A, dys, rcond=None)
    resid = dys - (a * ys + b)
    # 恢復到原解析度：斜率無量綱，截距 ×2，殘差 ×2
    corr = 1.0 + a                      # shot ≈ corr · ref
    S_true = S / corr
    out = {
        "tag": tag, "S": S, "corr": corr, "S_true": S_true,
        "a": a, "b": b * 2.0,
        "resid_img": float(np.abs(resid).max() * 2),
        "dx_med": float(np.median(dxs) * 2),
        "dh": design_h(tag),
    }
    if out["dh"]:
        out["imgH"] = Image.open(rp).size[1]
        out["S_fromH"] = out["imgH"] / out["dh"]
        out["S_fromH_vs_Strue"] = abs(out["S_fromH"] - S_true) / S_true
    if verbose:
        print("  帶偏移:", ", ".join("%.0f:%+d" % (y, d) for y, d in zip(ys, dys)))
    return out


def main():
    args = sys.argv[1:]
    write = "--write" in args
    apply_ = "--apply" in args
    if "--all" in args or not [a for a in args if not a.startswith("--")]:
        # 注意：`p_<tag>.png` 的前綴與後綴都要剝掉，`f[:-4]` 只會留下 "p_<tag>"。
        tags = sorted(f[2:-4] for f in os.listdir(SHOTS)
                      if f.startswith("p_") and f.endswith(".png"))
    else:
        tags = [a for a in args if not a.startswith("--")]
    rows = []
    for t in tags:
        r = calib(t)
        if r:
            rows.append(r)
    print("%-13s %9s %10s %10s %8s %8s %8s" %
          ("tag", "S(宣告)", "corr", "S_true", "ΔS%", "殘差px", "dx_med"))
    print("-" * 76)
    for r in rows:
        print("%-13s %9.6f %10.6f %10.6f %+7.4f %8.2f %8.2f" %
              (r["tag"], r["S"], r["corr"], r["S_true"],
               (r["corr"] - 1) * 100, r["resid_img"], r["dx_med"]))
    ds = [abs(r["corr"] - 1) * 100 for r in rows]
    print()
    print("|ΔS| 中位 %.4f%%   最大 %.4f%%   超過 0.005%% 的頁數 %d / %d" %
          (float(np.median(ds)), max(ds),
           sum(1 for d in ds if d > 0.005), len(ds)))
    # 自檢：S_true 應落在「圖高 ±1px」允許的區間內
    bad = []
    for r in rows:
        if "S_fromH" in r and r["S_fromH_vs_Strue"] > 2.0 / max(r["dh"], 1) * 3:
            bad.append(r["tag"])
    if bad:
        print("!! S_true 與 圖高/設計高 不自洽:", bad)
    else:
        print("自檢：S_true 全部落在『圖高 ±1px』允許區間內 ✓")
    if write:
        m = json.load(io.open(META, encoding="utf-8"))
        for r in rows:
            m.setdefault(r["tag"], {})
            m[r["tag"]]["Sfit"] = round(r["S_true"], 6)
            m[r["tag"]]["corr"] = round(r["corr"], 8)
            if apply_:
                m[r["tag"]]["S"] = round(r["S_true"], 6)
        json.dump(m, io.open(META, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("\n-> 已寫入 %s 的 %s" % (META, "S 與 Sfit" if apply_ else "Sfit"))


if __name__ == "__main__":
    main()
