# -*- coding: utf-8 -*-
"""单页像素比对（原生分辨率版）。

参考图是 Figma 按 2x（或 Figma 能给出的最大倍率）导出的，因此正确做法是：
  1) 用同样的倍率给页面截图（device-scale-factor = ref宽/1920）；
  2) 两张图**不做任何缩放**直接相减。
缩放后再比会引入重采样误差，把真实差异淹没在抗锯齿噪声里。

用法:
  python diff_page.py <tag> [shot.png] [--bands 20] [--heat out.png] [--use-cached]
  python diff_page.py 942-251                    # 自动按参考图倍率截图（默认重截）
  python diff_page.py 942-251 --use-cached       # 复用 .figma/shots 里的旧图，仅调试用
"""
import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
PY = sys.executable


def ref_scale(tag, ref):
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            return float(m[tag]["S"])
    return ref.size[0] / 1920.0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    tag = args[0]
    shot = None
    for a in args[1:]:
        if a.endswith(".png") and not a.startswith("--"):
            shot = a
    nb = 20
    if "--bands" in args:
        nb = int(args[args.index("--bands") + 1])
    heat = args[args.index("--heat") + 1] if "--heat" in args else None

    rp = os.path.join(REFS, tag + ".png")
    if not os.path.exists(rp):
        raise SystemExit("缺参考图: " + rp + "（先跑 export_refs.py）")
    ref = Image.open(rp).convert("RGB")
    S = ref_scale(tag, ref)
    W = int(round(ref.size[0] / S))
    H = int(round(ref.size[1] / S))

    if shot:
        sp = shot if os.path.isabs(shot) else os.path.join(ROOT, shot)
        fresh = False
    else:
        sp = os.path.join(SHOTS, "p_%s.png" % tag)
        # 預設**一定重新截圖**。舊邏輯是「檔案存在就複用」，於是改完代碼再跑 diff
        # 會拿到改動前的舊圖，得出「零退化」的假結論——文字顏色那次就是這樣被瞞過去的。
        fresh = "--use-cached" not in args
    if fresh:
        # 沙箱的 safe-delete 守衛壞了（刪檔會讓整支腳本直接崩且無輸出），所以用**改名**清場：
        # 舊圖挪到固定後綴 .old（os.replace 會覆蓋上一個 .old，不會堆積）。
        # 不清場的話，只要 Chrome 寫入失敗，舊圖還在原地，就會拿**改動前**的圖比對。
        if os.path.exists(sp):
            try:
                os.replace(sp, sp + ".old")
            except OSError as e:
                raise SystemExit("無法移走舊截圖 %s: %s" % (sp, e))
        subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag,
                        str(W), str(H), sp, "%.4f" % S, "9000"],
                       cwd=ROOT, capture_output=True)
        if not os.path.exists(sp):
            raise SystemExit("✗ 截圖失敗（Chrome 沒產出檔案），拒絕用舊圖比對: " + sp)
    elif not os.path.exists(sp):
        subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag,
                        str(W), str(H), sp, "%.4f" % S, "9000"],
                       cwd=ROOT, capture_output=True)
    if not os.path.exists(sp):
        raise SystemExit("缺截图: " + sp)

    cur = Image.open(sp).convert("RGB")
    if cur.size != ref.size:
        dw = abs(cur.size[0] - ref.size[0])
        dh = abs(cur.size[1] - ref.size[1])
        print("提示: 截图 %s，参考 %s（相差 %d x %d）" % (cur.size, ref.size, dw, dh))
        # 以前是**無條件**按最小公共區域比對，於是「截圖整體少了/多了一行」這種
        # 真實偏移會被悄悄吃掉，報告看起來還是很漂亮。高 16000px 級的頁面差 1 行
        # 是 Chrome 的已知捨入行為（16385 vs 16384），容忍；再大就是真的不對了。
        if dw > 2 or dh > 2:
            raise SystemExit(
                "✗ 尺寸不符已超過容忍值（%d x %d px）：截圖 %s vs 參考 %s。\n"
                "  這意味著版面真的偏了，不要再按最小公共區域比對、把差異藏起來。\n"
                "  先查倍率 S（%s）與 .figma/refs/pages/_meta.json 是否一致。"
                % (dw, dh, cur.size, ref.size, S))
    cw = min(cur.size[0], ref.size[0])
    ch = min(cur.size[1], ref.size[1])
    a = np.asarray(ref.crop((0, 0, cw, ch)), dtype=np.int16)
    b = np.asarray(cur.crop((0, 0, cw, ch)), dtype=np.int16)
    d = np.abs(a - b).max(axis=2)

    print("== %s ==  倍率 S=%.5f  比对区 %dx%d" % (tag, S, cw, ch))
    print("平均绝对差 %.2f    差异>32 占比 %.2f%%    差异>64 占比 %.2f%%"
          % (d.mean(), 100.0 * (d > 32).mean(), 100.0 * (d > 64).mean()))

    band = int(round(40 * S))
    rows = []
    for y in range(0, ch, band):
        seg = d[y:y + band]
        rows.append((seg.mean(), 100.0 * (seg > 32).mean(), y / S))
    rows.sort(reverse=True)
    print("\n差异最大的 %d 个横向条带（40 CSS px）：" % nb)
    for m, p, cy in rows[:nb]:
        print("  css y=%6.0f..%-6.0f  均值=%7.2f  >32=%6.2f%%" % (cy, cy + 40, m, p))

    seg = int(round(120 * S))
    print("\n横向分区（每 120 CSS px）：")
    cols = d.mean(axis=0)
    for x in range(0, cw, seg):
        print("  css x=%5.0f..%-5.0f %6.2f" % (x / S, min(x + seg, cw) / S, cols[x:x + seg].mean()))

    if heat:
        hm = np.zeros((ch, cw, 3), dtype=np.uint8)
        hm[..., 0] = np.clip(d * 4, 0, 255)
        hm[..., 1] = np.clip(d * 1.2, 0, 255)
        base = np.asarray(cur.crop((0, 0, cw, ch)).convert("L"), dtype=np.float32)
        hm = (base[..., None] * 0.35 + hm * 0.75).clip(0, 255).astype(np.uint8)
        outp = heat if os.path.isabs(heat) else os.path.join(ROOT, heat)
        Image.fromarray(hm).resize((cw // 2, ch // 2), Image.LANCZOS).save(outp)
        print("\n热力图 ->", outp)


if __name__ == "__main__":
    main()
