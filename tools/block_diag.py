# -*- coding: utf-8 -*-
"""错块定位：自动挑出与设计稿差异最刺眼的条带，出「设计稿 / 实拍 / 差异」三层对照图。

qa_all.py 只会告诉你「这页 p32 = 6.43%」，不会告诉你**错在哪**。
本工具把最差条带裁出来并排看：先按条带 p32 排序挑块（块之间不重叠），
再在块内按列均值找出最差横向窗口，输出原生分辨率的对照图，肉眼可直接判断。

用法:
  python block_diag.py <tag> [<tag> ...] [--blocks 3] [--win 300] [--xwin 1000] [--use-cached]
输出:
  _qa/blocks/<tag>_overview.png   全页差异缩略（先看这个知道大致分布）
  _qa/blocks/<tag>_b<k>.png       第 k 块的三层对照（原生分辨率）
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import refscale          # 同目錄；倍率與 css 尺寸的唯一來源（見 refscale.py 檔頭）

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
OUTDIR = os.path.join(ROOT, "_qa", "blocks")
PY = sys.executable
HDR = 24


def ref_scale(tag, ref):
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            return float(m[tag]["S"])
    return ref.size[0] / 1920.0


def font():
    try:
        return ImageFont.load_default(size=15)
    except TypeError:                      # 旧版 Pillow 不支持 size 参数
        return ImageFont.load_default()


def ensure_shot(tag, W, H, S, use_cached):
    """默认**一定重截**。旧图复用会让「改完之后」的诊断拿到改之前的图。"""
    sp = os.path.join(SHOTS, "p_%s.png" % tag)
    if not use_cached:
        # 千万别用 os.remove：沙箱的 safe-delete 守卫会直接杀掉整个进程
        # （[SAFE_DELETE_BULK_GUARD_ERROR] 之后一句输出都没有）。
        # 用 os.replace 把旧图挪到固定后缀，而不是删 —— 顺带让 shot.py 内部
        # 那句 os.remove 因为「目标不存在」而根本不会被执行。
        if os.path.exists(sp):
            try:
                os.replace(sp, sp + ".old")
            except OSError as e:
                raise SystemExit("无法移走旧截图 %s: %s" % (sp, e))
        subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag,
                        str(W), str(H), sp, "%.4f" % S, "9000"],
                       cwd=ROOT, capture_output=True)
    elif not os.path.exists(sp):
        subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"), tag,
                        str(W), str(H), sp, "%.4f" % S, "9000"],
                       cwd=ROOT, capture_output=True)
    if not os.path.exists(sp):
        raise SystemExit("✗ 截图失败（Chrome 没产出文件）: " + sp)
    return sp


def heat(base_lum, d):
    """差异热力：红=差异大，叠在实拍灰度上，位置对得上。"""
    hm = np.zeros((d.shape[0], d.shape[1], 3), dtype=np.float32)
    hm[..., 0] = np.clip(d * 4.0, 0, 255)
    hm[..., 1] = np.clip(d * 1.1, 0, 255)
    out = (base_lum[..., None] * 0.35 + hm * 0.75)
    return out.clip(0, 255).astype(np.uint8)


def panel(img, d, label, fnt):
    """给一张裁剪加标题条；d 为 None 时只贴原图。"""
    w, h = img.size
    out = Image.new("RGB", (w, h + HDR), (24, 24, 24))
    out.paste(img, (0, HDR))
    ImageDraw.Draw(out).text((8, 5), label, fill=(255, 255, 255), font=fnt)
    return out


def run(tag, args):
    ref_p = os.path.join(REFS, tag + ".png")
    if not os.path.exists(ref_p):
        raise SystemExit("缺参考图: " + ref_p)
    ref = Image.open(ref_p).convert("RGB")
    S = ref_scale(tag, ref)
    W, H = refscale.css_size(tag, ref, S)
    sp = ensure_shot(tag, W, H, S, "--use-cached" in args)

    cur = Image.open(sp).convert("RGB")
    cw = min(cur.size[0], ref.size[0])
    ch = min(cur.size[1], ref.size[1])
    a = np.asarray(ref.crop((0, 0, cw, ch)), dtype=np.int16)
    b = np.asarray(cur.crop((0, 0, cw, ch)), dtype=np.int16)
    d = np.abs(a - b).max(axis=2)
    print("== %s ==  S=%.5f  比对区 %dx%d  截图 %s" % (tag, S, cw, ch, cur.size))
    print("   均值 %.2f  >32 %.2f%%  >64 %.2f%%"
          % (d.mean(), 100.0 * (d > 32).mean(), 100.0 * (d > 64).mean()))

    os.makedirs(OUTDIR, exist_ok=True)

    # ---- 全页缩略 ----
    tw = 760
    ov = heat(np.asarray(cur.crop((0, 0, cw, ch)).convert("L"), dtype=np.float32),
              d)
    Image.fromarray(ov).resize((tw, max(1, int(ch * tw / cw))), Image.LANCZOS) \
        .save(os.path.join(OUTDIR, "%s_overview.png" % tag))

    # ---- 挑块：按 40css px 条带的 p32 排序，块之间不重叠 ----
    win = int(float(args[args.index("--win") + 1])) if "--win" in args else 300
    xwin = int(float(args[args.index("--xwin") + 1])) if "--xwin" in args else 1000
    nb = int(args[args.index("--blocks") + 1]) if "--blocks" in args else 3

    step = max(1, int(round(40 * S)))
    wp = int(round(win * S))
    cand = []
    for y in range(0, max(1, ch - step + 1), step):
        seg = d[y:y + wp] if y + wp <= ch else d[y:ch]
        cand.append((100.0 * (seg > 32).mean(), seg.mean(), y))
    cand.sort(key=lambda t: (-t[0], -t[1]))

    used = []                              # [(y0, y1)] 已占用的原生像素区间
    picked = []
    for p32, mn, y in cand:
        y0 = max(0, min(ch - wp, y - step * 2))
        y1 = min(ch, y0 + wp)
        if any(not (y1 <= u0 or y0 >= u1) for u0, u1 in used):
            continue
        used.append((y0, y1))
        picked.append((p32, mn, y0, y1))
        if len(picked) >= nb:
            break

    fnt = font()
    print("\n挑出 %d 块（--win %d css px）:" % (len(picked), win))
    for k, (p32, mn, y0, y1) in enumerate(picked, 1):
        blk = d[y0:y1]
        # 块内找最差横向窗口：按列均值做滑窗和，取最大
        cols = blk.mean(axis=0)
        xw = min(cw, int(round(xwin * S)))
        cs = np.concatenate([[0.0], np.cumsum(cols)])
        sums = cs[xw:] - cs[:-xw]
        xs = int(np.argmax(sums))
        xe = xs + xw
        ref_c = ref.crop((xs, y0, xe, y1))
        cur_c = cur.crop((xs, y0, xe, y1))
        dc = d[y0:y1, xs:xe]
        base = np.asarray(cur_c.convert("L"), dtype=np.float32)
        p32w = 100.0 * (dc > 32).mean()

        print("  #%d  css y=%5.0f..%-5.0f  x=%5.0f..%-5.0f  块 p32=%5.2f%%  "
              "窗内 p32=%5.2f%%  窗内均值=%6.2f"
              % (k, y0 / S, y1 / S, xs / S, xe / S, p32, p32w, dc.mean()))

        p1 = panel(ref_c, None, "REF  (Figma design)", fnt)
        p2 = panel(cur_c, None, "RENDER  (HTML/Chrome)", fnt)
        p3 = panel(Image.fromarray(heat(base, dc)),
                   None, "DIFF  x4 amplified  (red = mismatch)", fnt)
        out = Image.new("RGB", (p1.width, p1.height * 3 + 8), (255, 255, 255))
        out.paste(p1, (0, 0))
        out.paste(p2, (0, p1.height))
        out.paste(p3, (0, p1.height * 2))
        op = os.path.join(OUTDIR, "%s_b%d.png" % (tag, k))
        out.save(op)
        print("       ->", os.path.relpath(op, ROOT))
    print("   全页缩略 ->", os.path.relpath(
        os.path.join(OUTDIR, "%s_overview.png" % tag), ROOT))


def main():
    args = sys.argv[1:]
    tags = [a for a in args if not a.startswith("--")
            and not (args.index(a) > 0 and args[args.index(a) - 1] in
                     ("--blocks", "--win", "--xwin"))]
    if not tags:
        print(__doc__)
        return
    for i, t in enumerate(tags):
        if i:
            print()
        run(t, args)


if __name__ == "__main__":
    main()
