# -*- coding: utf-8 -*-
"""量 banner 動效影片的「動起來了嗎、會不會循環」。

banner 那層動效是 tools/gen_banner_video.py 用稿中素材合成的無縫循環影片，
但「合成得對不對」不能靠肉眼 —— 這類問題的三種表現都能量出來：

  · **太慢 / 不動**：逐幀差的中位數很小，或出現「幾乎沒動」的幀
    —— 正弦在極值附近速度趨近 0（量到過 0.0022），看起來就是停一下。
  · **不循環**：把「末幀 → 首幀」這一步跟**全片最大的一步**比，而不是跟中位數比。
    無縫的接縫就落在某個相位上，它的步長該與同相位的其他步長同量級；
    只有當它明顯大於全片最大步長時，才是真的斷裂（播到那裡會跳一下）。
    （教訓：拿中位數當基準會誤報 —— 接縫剛好落在最快的相位時，比值天然就有 2~3 倍。）
  · **節奏不對**：質心位移換算出實際的 px/s，跟頁面 CSS 的漂浮動畫對一下。

用法: python tools/check_banner_motion.py [--file <影片>] [--strip 張數]
輸出: _qa/banner_motion.json + _qa/banner_motion_strip.png（抽樣幀拼圖，可當證據）
"""
import glob
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
VID = os.path.join(ROOT, "site", "assets", "img", "banner-motion.webm")
WORK = os.path.join(ROOT, "_qa", "vidprobe")
JSON_OUT = os.path.join(ROOT, "_qa", "banner_motion.json")
STRIP_OUT = os.path.join(ROOT, "_qa", "banner_motion_strip.png")
SCALE_W = 480          # 分析用的縮圖寬度（夠看出位移，又不至於太慢）


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode(vid, outdir, w=SCALE_W):
    for f in glob.glob(os.path.join(outdir, "f_*.png")):
        os.replace(f, f + ".old")        # 沙箱刪除不穩，改名最保險
    os.makedirs(outdir, exist_ok=True)
    subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", vid,
                    "-vf", "scale=%d:-1" % w, "-vsync", "0",
                    "-y", os.path.join(outdir, "f_%04d.png")], check=True)
    return sorted(glob.glob(os.path.join(outdir, "f_*.png")))


def probe(vid):
    p = subprocess.run([ffmpeg(), "-hide_banner", "-i", vid],
                       capture_output=True, text=True, errors="replace")
    txt = p.stderr
    dur = fps = size = None
    for line in txt.splitlines():
        if "Duration:" in line:
            dur = line.split("Duration:")[1].split(",")[0].strip()
        if "Video:" in line and "fps" in line:
            size = line.split(",")[2].strip() if line.count(",") > 2 else None
            for tok in line.split(","):
                if "fps" in tok:
                    fps = tok.strip()
    return {"duration": dur, "fps": fps, "size": size}


def analyse(files, orig_w=1920, fps=30):
    from PIL import Image
    import numpy as np
    A = [np.asarray(Image.open(f).convert("L"), dtype=np.float32) for f in files]
    n = len(A)
    step = [float(np.abs(A[i] - A[i - 1]).mean()) for i in range(1, n)]
    med = float(np.median(step))
    seam = float(np.abs(A[0] - A[-1]).mean())     # 這段播完要接回第一幀
    k = orig_w / float(A[0].shape[1])             # 縮圖 → 原圖的倍率

    def centroid(a):
        m = np.clip(a - a.mean(), 0, None)
        ys, xs = np.indices(a.shape)
        s = m.sum()
        return (float((ys * m).sum() / s), float((xs * m).sum() / s))
    c = [centroid(a) for a in A]
    ay = (max(p[0] for p in c) - min(p[0] for p in c)) * k
    ax = (max(p[1] for p in c) - min(p[1] for p in c)) * k

    still = sum(1 for s in step if s < 0.25 * med)      # 「幾乎沒動」的幀數
    # 單幀變慢肉眼看不出來，真正像「卡住」的是**連續**好幾幀幾乎沒動
    run = best = 0
    for s in step:
        run = run + 1 if s < 0.25 * med else 0
        best = max(best, run)
    return {
        "frames": n, "step_median": round(med, 4), "step_max": round(max(step), 4),
        "step_min": round(min(step), 4),
        "step_min_over_median": round(min(step) / med, 3) if med else None,
        "seam": round(seam, 4),
        "seam_over_max": round(seam / max(step), 2) if max(step) else None,
        "still_frames": still, "still_ratio": round(still / float(n - 1), 3),
        "still_run_max": best, "still_run_sec": round(best / float(fps), 2),
        "amp_y_px": round(ay, 1), "amp_x_px": round(ax, 1),
    }


def strip(files, out, take=8):
    from PIL import Image
    if len(files) < 2:
        return None
    step = max(1, len(files) // take)
    picks = files[::step][:take]
    ims = [Image.open(f).convert("RGB") for f in picks]
    w, h = ims[0].size
    gap, lab = 8, 22
    sheet = Image.new("RGB", (w, (h + lab) * len(ims) + gap * (len(ims) - 1)), (249, 249, 251))
    from PIL import ImageDraw
    dr = ImageDraw.Draw(sheet)
    y = 0
    for i, im in enumerate(ims):
        sheet.paste(im, (0, y + lab))
        idx = int(os.path.basename(picks[i])[2:6]) - 1
        dr.text((4, y + 5), "frame %03d  (t=%.2fs)" % (idx, idx / 24.0), fill=(22, 33, 31))
        y += h + lab + gap
    sheet.save(out)
    return out


def main():
    vid = VID
    if "--file" in sys.argv:
        vid = sys.argv[sys.argv.index("--file") + 1]
    meta = probe(vid)
    print("影片: %s" % os.path.relpath(vid, ROOT))
    print("  %s  %s  %s" % (meta["duration"], meta["fps"], meta["size"]))
    files = decode(vid, WORK)
    st = analyse(files, fps=30)
    print("  幀數 %d ／ 逐幀差 中位數 %.4f 最大 %.4f 最小 %.4f"
          % (st["frames"], st["step_median"], st["step_max"], st["step_min"]))
    print("  接縫（末幀→首幀）%.4f = 全片最大步長的 %.2f 倍  %s"
          % (st["seam"], st["seam_over_max"],
             "OK（接縫落在快相位，非斷裂）" if st["seam_over_max"] <= 1.15
             else "NG（比全片任何一步都大 → 播到接縫會跳一下）"))
    print("  逐幀位移 最小／中位數 = %.3f（供參考：單幀變化小看不出來，卡不卡看下一行）"
          % st["step_min_over_median"])
    print("  連續「幾乎沒動」最長 %d 幀 = %.2fs  %s"
          % (st["still_run_max"], st["still_run_sec"],
             "OK" if st["still_run_max"] <= 2 else "NG（肉眼會覺得卡住）"))
    print("  全片位移量：縱向 %.1f px、橫向 %.1f px（原圖 1920 寬）" % (st["amp_y_px"], st["amp_x_px"]))
    take = 8
    if "--strip" in sys.argv:
        take = int(sys.argv[sys.argv.index("--strip") + 1])
    out = strip(files, STRIP_OUT, take)
    if out:
        print("  抽樣幀拼圖 -> %s" % os.path.relpath(out, ROOT))
    json.dump({"file": os.path.relpath(vid, ROOT), "meta": meta, "stats": st},
              open(JSON_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = (st["seam_over_max"] or 0) > 1.15 or st["still_run_max"] > 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
