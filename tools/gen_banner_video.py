# -*- coding: utf-8 -*-
"""用稿中 banner 自带的素材合成一段「无缝循环」的 banner 动效视频。

背景：Figma 只能导出图片填充的静态首帧，稿里那层叫「jimeng-…-极简抽象流体波浪背景
淡蓝色淡粉色渐变，柔和通透，超级缓慢上下微微动效，右侧浮动」的动效素材拿不到原始视频。
所以这里用它自己的图（+底图）按稿中描述的动效意图重新合成一段真视频：

  · 動效層：極緩慢上下漂浮 ±14px、左右 ±9px（對應「上下微微動效、右側浮動」）
  · 底圖層：更慢的反向視差，營造縱深
  · 柔光帶：一條柔光自左向右緩慢掃過（對應「柔和通透」）
  · 所有正弦都以整週期為循環長度 → 首尾嚴絲合縫，可無縫 loop

輸出：
  site/assets/img/banner-motion.webm / .mp4 / banner-motion-poster.jpg
"""
import json
import math
import os
import subprocess
import sys

import imageio_ffmpeg
from PIL import Image, ImageChops, ImageFilter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FIG = os.path.join(ROOT, "site", "assets", "fig")
OUTDIR = os.path.join(ROOT, "site", "assets", "img")
FRAMEDIR = os.path.join(ROOT, "_qa", "vidframes")

W, H = 1920, 564            # banner 版面尺寸（CSS px）
SS = 2                      # 内部渲染倍率
FPS = 30
DUR = 8.0                   # 循環長度（秒）—— 原 10s 一整圈太慢，縮到 8s
N = int(FPS * DUR)

BG_REF = "90a3310283f02abc5f79e2e37eacfbd4e298de97"      # 底圖
MO_REF = "7b397ed390e5c1f9e1c5656c114fbc24e5c1f43f"      # 動效層（jimeng 流體波浪）
MO_X, MO_Y = 0.0, 117.5                                  # 動效層在 banner 中的位置

# 動效層四周外擴量：必須 ≥ 對應方向的最大位移，否則位移到極值時會露邊。
MX, MT, MB = 56, 52, 12
# 位移走**橢圓軌跡**（x 用 sin、y 用 cos），不是「兩個正弦」也不是單一正弦。
# 原因：正弦在極值處導數為 0 —— 量出來的逐幀差最小到過 0.0022，
# 畫面上就是「動一下停一下／某些頁面看著根本沒動」（用戶的原話）。
# 橢圓上速度恆 ≥ min(兩半軸)·2π/T > 0，永遠不停；兩個頻率都是整週期 → 循環仍然嚴絲合縫。
AMP_Y, AMP_X = 22.0, 14.0   # 橢圓的縱／橫半軸（CSS px）
BG_SCALE = 1.035            # 底圖固定放大量（提供視差餘量）
BG_AMP_Y, BG_AMP_X = 8.0, 6.0
LT_A, LT_B = 460.0, 90.0    # 柔光帶：橫向掃動 + 縱向輕微起伏（同樣走橢圓，不會停）


def resolve(ref):
    m = json.load(open(os.path.join(FIG, "_map.json"), encoding="utf-8"))
    for v in m.values():
        if v.get("ref") == ref:
            return os.path.join(FIG, v["f"])
    raise SystemExit("找不到引用图：%s" % ref)


def extended_motion(path):
    """把動效層四周按邊緣像素外擴，避免位移時露出底圖。"""
    src = Image.open(path).convert("RGB")
    ex, et, eb = MX * SS, MT * SS, MB * SS
    out = Image.new("RGB", (src.width + ex * 2, src.height + et + eb))
    out.paste(src, (ex, et))
    col_l = src.crop((0, 0, 1, src.height)).resize((ex, src.height), Image.Resampling.BILINEAR)
    col_r = src.crop((src.width - 1, 0, src.width, src.height)).resize(
        (ex, src.height), Image.Resampling.BILINEAR)
    out.paste(col_l, (0, et))
    out.paste(col_r, (ex + src.width, et))
    row_t = src.crop((0, 0, src.width, 1)).resize((src.width, et), Image.Resampling.BILINEAR)
    row_b = src.crop((0, src.height - 1, src.width, src.height)).resize(
        (src.width, eb), Image.Resampling.BILINEAR)
    out.paste(row_t, (ex, 0))
    out.paste(row_b, (ex, et + src.height))
    # 四角
    out.paste(col_l.crop((0, 0, ex, 1)).resize((ex, et), Image.Resampling.BILINEAR), (0, 0))
    out.paste(col_r.crop((0, src.height - 1, ex, src.height)).resize(
        (ex, eb), Image.Resampling.BILINEAR), (ex + src.width, et + src.height))
    out.paste(row_t.crop((0, 0, 1, et)).resize((ex, et), Image.Resampling.BILINEAR), (0, 0))
    out.paste(row_t.crop((src.width - 1, 0, src.width, et)).resize(
        (ex, et), Image.Resampling.BILINEAR), (ex + src.width, 0))
    out.paste(row_b.crop((0, 0, 1, eb)).resize((ex, eb), Image.Resampling.BILINEAR),
              (0, et + src.height))
    out.paste(row_b.crop((src.width - 1, 0, src.width, eb)).resize(
        (ex, eb), Image.Resampling.BILINEAR), (ex + src.width, et + src.height))
    return out


def soft_light():
    """一條柔光帶（單通道），用 screen 疊上去代表「柔和通透」的流動感。"""
    lw, lh = 1100 * SS, 620 * SS
    small = Image.new("L", (lw // 4, lh // 4), 0)
    px = small.load()
    w4, h4 = lw // 4, lh // 4
    cx, cy = w4 / 2.0, h4 / 2.0
    for y in range(h4):
        yy = (y - cy) / (h4 / 2.0)
        for x in range(w4):
            d = math.hypot((x - cx) / (w4 / 2.0), yy)
            px[x, y] = int(max(0.0, 1.0 - d) ** 2 * 120)
    return small.resize((lw, lh), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(60 * SS))


def render_frames(dump=False):
    """逐幀渲染，直接 yield 最終尺寸的 PIL 圖（不落盤）。

    為什麼不再寫 JPEG 序列：先前那條路（寫 f%04d.jpg 再讓 ffmpeg 按序號讀）
    編碼出來的成品多了一幀、內容整體錯位 —— 量出來「末幀→首幀」的那一步
    是普通步長的 3 倍（源幀明明只有 1.0 倍），播起來就是每循環一次跳一下。
    改成把原始像素直接餵給 ffmpeg，幀數與順序都由我們自己決定，這類錯位不可能再發生，
    順便省掉一次 JPEG 有損來回。
    """
    bg_path, mo_path = resolve(BG_REF), resolve(MO_REF)
    print("底图: %s   动效层: %s" % (os.path.basename(bg_path), os.path.basename(mo_path)))
    bw, bh = W * SS, H * SS
    bg = Image.open(bg_path).convert("RGB").resize(
        (int(bw * BG_SCALE), int(bh * BG_SCALE)), Image.Resampling.LANCZOS)
    mo = extended_motion(mo_path)
    light = soft_light()
    print("bg=%s  motion=%s  light=%s" % (bg.size, mo.size, light.size))

    if dump:
        os.makedirs(FRAMEDIR, exist_ok=True)
    bx0 = (bg.width - bw) // 2
    by0 = (bg.height - bh) // 2
    for i in range(N):
        a = 2 * math.pi * (i / float(N))
        # 橢圓軌跡：sin/cos 同頻 → 速度恆不為 0（見檔頭 AMP_* 的說明）
        dx = AMP_X * math.sin(a)
        dy = AMP_Y * math.cos(a)
        bdx = -BG_AMP_X * math.sin(a)
        bdy = -BG_AMP_Y * math.cos(a)

        canvas = Image.new("RGB", (bw, bh))
        lx = max(0, min(bg.width - bw, int(bx0 + bdx * SS)))
        ly = max(0, min(bg.height - bh, int(by0 + bdy * SS)))
        canvas.paste(bg.crop((lx, ly, lx + bw, ly + bh)), (0, 0))
        canvas.paste(mo, (int((MO_X - MX + dx) * SS), int((MO_Y - MT + dy) * SS)))

        layer = Image.new("RGB", (bw, bh), 0)
        layer.paste(light.convert("RGB"),
                    (int(bw / 2 - light.width / 2 + LT_A * math.sin(a) * SS),
                     int(bh * 0.5 - light.height / 2 + LT_B * math.cos(a) * SS)))
        canvas = ImageChops.screen(canvas, layer)

        frame = canvas.resize((W, H), Image.Resampling.LANCZOS)
        if dump:
            frame.save(os.path.join(FRAMEDIR, "f%04d.jpg" % i), quality=92)
        if i % 30 == 0:
            print("  frame %3d/%d" % (i, N), flush=True)
        yield frame
    print("帧渲染完成（%d 帧 @ %d fps，循環 %.1fs）" % (N, FPS, DUR))


def encode(dump=False):
    """一路吃原始像素，同時出 webm + mp4，並用首幀寫 poster。

    輸入用 rawvideo 而不是圖片序列：ffmpeg 不必去猜起始序號、也不會補幀／丟幀，
    「餵幾幀就是幾幀」，首尾才能嚴絲合縫地接上。
    """
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    webm = os.path.join(OUTDIR, "banner-motion.webm")
    mp4 = os.path.join(OUTDIR, "banner-motion.mp4")
    poster = os.path.join(OUTDIR, "banner-motion-poster.jpg")
    proc = subprocess.Popen(
        [ff, "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS),
         "-i", "-",
         "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "30", "-row-mt", "1",
         "-pix_fmt", "yuv420p", "-an", webm,
         "-c:v", "libx264", "-crf", "20", "-preset", "slow",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", mp4],
        stdin=subprocess.PIPE)
    first = None
    n = 0
    for frame in render_frames(dump=dump):
        if first is None:
            first = frame
        proc.stdin.write(frame.tobytes())
        n += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg 編碼失敗（exit %s）" % proc.returncode)
    if first is not None:
        first.save(poster, quality=92)
    print("編碼完成：餵入 %d 幀（應為 %d）" % (n, N))
    for p in (webm, mp4, poster):
        print("%-42s %8.2f MB" % (os.path.basename(p), os.path.getsize(p) / 1024 / 1024))


if __name__ == "__main__":
    encode(dump="--dump" in sys.argv)
