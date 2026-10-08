# -*- coding: utf-8 -*-
"""量化「焦點環」與卡面的幾何關係 —— 用像素說話，不靠眼睛。

卡面位置不靠猜色：由 hover_preview.py 用 getBoundingClientRect() 報出焦點卡的
.g 真實盒模型（<a> 是 display:contents 沒有盒子，所以量內層 .g），
卡面 = .g 再內縮 left:0 / top:10 / 384×500（見 tools/inspect_cards.py 的產出）。
焦點環位置則從截圖裡量：環是 2px 細線，整行 ~390px / 整列 ~500px 都是 teal，
用「每行/每列 teal 像素數 > 150」即可精準挑出四條邊，
卡面內部的圖標雖然也有鄰近色，但湊不出整行整列，天然被排除。

上下留邊不相等 ⇒ 環看起來是歪的。

用法: python tools/ring_metric.py
"""
import json
import os
from PIL import Image

TEAL = (34, 180, 179)                    # --c-teal #22B4B3
X_LO, X_HI = 700, 1220                   # 焦點卡左右各留 60px 餘量
Y_LO, Y_HI = 200, 800                    # 只取第一排（第二排 .g 從視窗 y≈792 起）
ROW_MIN, COL_MIN = 150, 150
FACE_INSET_TOP = 10                      # 卡面 .s 相對 .g 的 top
FACE_W, FACE_H = 384, 500


def near(p, ref, tol=30):
    return all(abs(p[i] - ref[i]) <= tol for i in range(3))


def analyse(png, label):
    px = Image.open(png).convert("RGB").load()
    rect = json.load(open(png + ".rect.json", encoding="utf-8"))

    # 瀏覽器報的真實卡面盒
    fl = rect["x"]; ft = rect["y"] + FACE_INSET_TOP
    fb = ft + FACE_H - 1; fr = fl + FACE_W - 1

    t_rows, t_cols = [], []
    for y in range(Y_LO, Y_HI):
        n = sum(1 for x in range(X_LO, X_HI) if near(px[x, y], TEAL))
        if n > ROW_MIN:
            t_rows.append(y)
    for x in range(X_LO, X_HI):
        n = sum(1 for y in range(Y_LO, Y_HI) if near(px[x, y], TEAL))
        if n > COL_MIN:
            t_cols.append(x)

    print("=" * 68)
    print(label)
    print("  卡面（瀏覽器實測）: y %d..%d (高 %d)  x %d..%d (寬 %d)"
          % (ft, fb, fb - ft + 1, fl, fr, fr - fl + 1))
    if not t_rows or not t_cols:
        print("  焦點環: 未偵測到"); return
    rt, rb, rl, rr = min(t_rows), max(t_rows), min(t_cols), max(t_cols)
    print("  焦點環（截圖實測）: y %d..%d (高 %d)  x %d..%d (寬 %d)"
          % (rt, rb, rb - rt + 1, rl, rr, rr - rl + 1))
    gt, gb, gl, gr = ft - rt, rb - fb, fl - rl, rr - fr
    print("  留邊 : 上 %-4d 下 %-4d 左 %-4d 右 %-4d" % (gt, gb, gl, gr))
    print("  上下差 %-3d px   左右差 %-3d px   （皆 0 = 環與卡面完全對稱）"
          % (abs(gt - gb), abs(gl - gr)))


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    analyse("_qa/hover_before.png", "改動前：outline 掛在 .g 上（.g 比卡面高 10px、圓角 20px≠26px）")
    analyse("_qa/hover_after.png", "改動後：box-shadow 疊環，貼著卡面（圓角自動跟隨 26px）")
