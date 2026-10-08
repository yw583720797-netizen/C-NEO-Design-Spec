# -*- coding: utf-8 -*-
"""hotspot.py —— 全站差異熱點定位。

現有工具的分工：`qa_all.py` 只給一個總 MAE，`err_attr.py` 給「按區域類型」的
歸因，`shell_attr.py` 給「外殼 vs 內容」的分帳 —— 但都回答不了
**「這一頁上，到底哪幾塊地方最不像？」**

本工具對每一頁做「滑窗內的絕對差積分」，找出能量最高的 N 個熱點，
再回到畫板 JSON 查那個座標上是哪些節點（取最深/最小的那個），
輸出 CSS 座標 + 節點名 + 強度。這樣才能逐條解釋、逐條決定要不要修。

強度定義：
  dens = 窗口內 Σ|ΔL| / 窗口面積   （平均差異，跨區域可比）
  mass = 窗口內 Σ|ΔL|              （總量，大面積元素會佔優）

用法:
  python tools/hotspot.py 2597-9011 1377-1762
  python tools/hotspot.py --all --top 8 --json _qa/hotspot.json
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
WIN = 48          # 窗口邊長（CSS px）
STEP = 12         # 滑窗步長


def lum(a):
    return 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]


def load_nodes(tag):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    ox, oy = doc["absoluteBoundingBox"]["x"], doc["absoluteBoundingBox"]["y"]
    out = []

    def w(n, anc=True):
        vis = anc and n.get("visible") is not False
        bb = n.get("absoluteBoundingBox")
        if vis and bb:
            out.append({"name": str(n.get("name"))[:30], "type": n.get("type"),
                        "x": bb["x"] - ox, "y": bb["y"] - oy,
                        "w": bb["width"], "h": bb["height"],
                        "depth": len(out)})
        for c in n.get("children") or []:
            w(c, vis)

    w(doc)
    return out


def node_at(nodes, x, y):
    """找包含 (x,y) 的最深節點（面積最小者優先）。"""
    best = None
    for n in nodes:
        if n["x"] - 1 <= x <= n["x"] + n["w"] + 1 and n["y"] - 1 <= y <= n["y"] + n["h"] + 1:
            if best is None or n["w"] * n["h"] < best["w"] * best["h"]:
                best = n
    return best


def hotspots(tag, top=8, win=WIN, step=STEP, sheet=None, cw=380, ch=110):
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    S = float(meta[tag]["S"])
    p = os.path.join(SHOTS, "p_%s.png" % tag)
    if not os.path.exists(p):
        return None
    ref_im = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    shot_im = Image.open(p).convert("RGB")
    ref = np.asarray(ref_im, np.float32)
    shot = np.asarray(shot_im, np.float32)
    H = min(ref.shape[0], shot.shape[0]); W = min(ref.shape[1], shot.shape[1])
    d = np.abs(lum(ref[:H, :W]) - lum(shot[:H, :W]))
    mae = float(d.mean())

    # 積分圖 O(1) 求窗口和
    ii = np.zeros((H + 1, W + 1), np.float64)
    ii[1:, 1:] = np.cumsum(np.cumsum(d, axis=0), axis=1)
    ws = max(2, int(round(win * S / 2)))
    st = max(1, int(round(step * S / 2)))
    ys = np.arange(0, max(1, H - ws), st)
    xs = np.arange(0, max(1, W - ws), st)
    if len(ys) == 0 or len(xs) == 0:
        return None
    Y0, X0 = np.meshgrid(ys, xs, indexing="ij")
    Y1, X1 = Y0 + ws, X0 + ws
    ssum = ii[Y1, X1] - ii[Y0, X1] - ii[Y1, X0] + ii[Y0, X0]
    area = float(ws * ws)
    dens = ssum / area

    nodes = load_nodes(tag)
    spots = []
    work = dens.copy()
    for _ in range(top):
        i = int(np.argmax(work))
        r, c = divmod(i, work.shape[1])
        if work[r, c] <= 0.4:
            break
        py0, px0 = ys[r], xs[c]
        cx = (px0 + ws / 2.0) / S
        cy = (py0 + ws / 2.0) / S
        nd = node_at(nodes, cx, cy)
        spots.append({"cx": round(cx, 1), "cy": round(cy, 1),
                      "dens": round(float(dens[r, c]), 2),
                      "mass": round(float(ssum[r, c]), 1),
                      "node": (nd or {}).get("name"), "ntype": (nd or {}).get("type"),
                      "nx": round((nd or {}).get("x", 0), 1) if nd else None,
                      "ny": round((nd or {}).get("y", 0), 1) if nd else None,
                      "nw": round((nd or {}).get("w", 0), 1) if nd else None,
                      "nh": round((nd or {}).get("h", 0), 1) if nd else None})
        y0 = max(0, r - max(1, ws // st)); y1 = min(work.shape[0], r + max(1, ws // st) + 1)
        x0 = max(0, c - max(1, ws // st)); x1 = min(work.shape[1], c + max(1, ws // st) + 1)
        work[y0:y1, x0:x1] = 0

    if sheet and spots:
        fnt = None
        for fp in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
            if os.path.exists(fp):
                try:
                    fnt = ImageFont.truetype(fp, 17)
                    break
                except OSError:
                    pass
        tw, th = int(cw * S), int(ch * S)
        cols = 2
        pad, head = 12, 30
        canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad,
                                   len(spots) * (th + head + pad) + 54), (250, 250, 252))
        dr = ImageDraw.Draw(canvas)
        dr.text((pad, 10), "%s  差異熱點（左=設計稿 右=實拍，%d CSS px 窗口）"
                % (tag, cw), fill=(20, 20, 20), font=ImageFont.truetype(
                    r"C:\Windows\Fonts\msyh.ttc", 19) if os.path.exists(
                    r"C:\Windows\Fonts\msyh.ttc") else fnt)
        yy = 44
        for s in spots:
            cx, cy = s["cx"] * S, s["cy"] * S
            x0 = int(max(0, min(ref_im.width - tw, cx - tw / 2)))
            y0 = int(max(0, min(ref_im.height - th, cy - th / 2)))
            a = ref_im.crop((x0, y0, x0 + tw, y0 + th))
            b = shot_im.crop((x0, y0, x0 + tw, y0 + th))
            canvas.paste(a, (pad, yy))
            canvas.paste(b, (pad * 2 + tw, yy))
            dr.rectangle([pad - 1, yy - 1, pad + tw, yy + th], outline=(210, 210, 215))
            dr.rectangle([pad * 2 + tw - 1, yy - 1, pad * 2 + tw + tw, yy + th],
                         outline=(200, 80, 60))
            dr.text((pad, yy - 20), "(%s,%s) 密度%s  %s" % (s["cx"], s["cy"], s["dens"], s["node"]),
                    fill=(160, 70, 50), font=fnt)
            yy += th + head + pad
        canvas.save(sheet)
        print("→", sheet, canvas.size)

    return {"tag": tag, "S": S, "mae": round(mae, 3), "spots": spots}


def main():
    a = sys.argv[1:]
    # 帶值的選項：值本身不是位置參數，必須一起從 tags 裡剔掉。
    # （先前只剔了 --top 的值，`--sheet _qa/x.png` 會把路徑當成頁面 tag，
    #   於是 _meta.json 查不到 → KeyError 崩在最後一步，前頭的結果白印。）
    VAL = ("--json", "--top", "--sheet")
    vals = set(a[a.index(k) + 1] for k in VAL if k in a and a.index(k) + 1 < len(a))
    out = a[a.index("--json") + 1] if "--json" in a else None
    top = int(a[a.index("--top") + 1]) if "--top" in a else 8
    sheet_arg = a[a.index("--sheet") + 1] if "--sheet" in a else None
    tags = [t for t in a if not t.startswith("--") and t not in vals]
    if "--all" in a or not tags:
        tags = sorted(f[:-4] for f in os.listdir(SHOTS)
                      if f.startswith("p_") and f.endswith(".png"))

    res = []
    do_sheet = "--sheet" in a
    for t in tags:
        if not do_sheet:
            sh = None
        elif sheet_arg:
            sh = sheet_arg if len(tags) == 1 else os.path.join(
                ROOT, "_qa", "hotspot_%s.png" % t)
        else:
            sh = os.path.join(ROOT, "_qa", "hotspot_%s.png" % t)
        r = hotspots(t, top=top, sheet=sh)
        if r:
            res.append(r)
            print("=== %-12s MAE %.2f ===" % (r["tag"], r["mae"]))
            for s in r["spots"]:
                print("   (%6.1f,%7.1f) 密度%6.2f 質量%9.0f  ← %s [%s] %sx%s"
                      % (s["cx"], s["cy"], s["dens"], s["mass"],
                         s["node"], s["ntype"], s["nw"], s["nh"]))
    if out:
        json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n→", out, "（%d 頁）" % len(res))


if __name__ == "__main__":
    main()
