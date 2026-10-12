# -*- coding: utf-8 -*-
"""生成「banner 换页流畅度」的两张交付证据图。

图 1：切页过渡的逐帧胶片条（总览 → 图标，切页发生在 t≈120ms）
图 2：切到有视频动效层页面时的「露白」窗口，修复前 / 修复后的时序对比

输入依赖 `tools/_probe/banner_glitch.mjs --shots` 的产物：
  node tools/_probe/banner_glitch.mjs <url> <outDir> <cdpPort> --shots
  python tools/banner_swap_evidence.py [shotsDir]     # 默认 ../_qa/banner_shots/shot_swap_to_video

注意：截图帧是**真实用户口径**（未开 reduced-motion，动画照常播），
所以每帧间隔 ~35~65ms（captureScreenshot 的往返开销），过渡期只有 4 帧覆盖。
"""
import os
import re
import sys
import glob
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
T = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, "_qa", "banner_shots", "shot_swap_to_video")
OUT = os.path.join(PROJ, "deliverables")
BG = (249, 249, 251)
INK = (32, 32, 32)
DIM = (120, 120, 124)
RED = (176, 40, 40)
GRN = (16, 120, 76)
TEAL = (0, 130, 130)
BLUE = (36, 92, 168)
LINE = (214, 216, 222)


def F(sz, bold=False):
    for p in ((r"C:\Windows\Fonts\msyhbd.ttc",) if bold else ()) + (r"C:\Windows\Fonts\msyh.ttc",):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            continue
    return ImageFont.load_default()


def parse_t(p):
    m = re.search(r"_(\d+)ms\.jpg$", os.path.basename(p))
    return int(m.group(1)) if m else -1


def nearest(files, t):
    return min(files, key=lambda p: abs(parse_t(p) - t))


# ---------------------------------------------------------------- 图 1
def fig_filmstrip():
    files = sorted(glob.glob(os.path.join(T, "s*.jpg")))
    if not files:
        sys.exit("缺帧：%s（先跑 tools/_probe/banner_glitch.mjs --shots）" % T)

    BAN = 226                                   # banner 区域高（原图 768×248，banner 占 564*0.4）
    picks = [101, 188, 269, 333, 399, 469]      # 切页 ≈120ms，之后是 340ms 过渡
    frames = [nearest(files, t) for t in picks]

    FW = 350
    FH = round(BAN * FW / 768)
    GAP = 10
    PAD = 28
    W = PAD * 2 + FW * len(frames) + GAP * (len(frames) - 1)
    # 下半：同一小块放大 1.8×，只取标题 + 副标题首行
    box = (150, 42, 430, 118)
    ZOOM = 1.8
    ZW = round((box[2] - box[0]) * ZOOM)
    ZH = round((box[3] - box[1]) * ZOOM)
    zframes = frames[1:5]
    H = 74 + FH + 34 + 30 + ZH + 28 + 34 + 84

    sh = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(sh)
    dr.text((PAD, 16), "banner 換頁過渡 · 逐幀（真實動效口徑，未開 reduced-motion）", font=F(19), fill=INK)
    dr.text((PAD, 44), "路由 #/2597-9011 «总览» → #/1083-354 «图标»，切頁發生在 t≈120ms；"
                       "過渡 = 標題 / 副標題 / 圖標 0.34s 上浮 7px + 淡入", font=F(15), fill=DIM)

    y = 74
    for i, fp in enumerate(frames):
        im = Image.open(fp).convert("RGB").crop((0, 0, 768, BAN)).resize((FW, FH), Image.LANCZOS)
        x = PAD + i * (FW + GAP)
        dr.rectangle([x - 1, y - 1, x + FW, y + FH], outline=LINE)
        sh.paste(im, (x, y))
        t = parse_t(fp)
        if t < 120:
            cap, col = "切頁前（舊頁）", DIM
        elif t < 460:
            cap, col = "過渡中  t=%dms" % t, RED
        else:
            cap, col = "過渡結束  t=%dms" % t, GRN
        dr.text((x, y + FH + 8), cap, font=F(14, True), fill=col)

    # 裁一小块放大看「上浮」：标题行
    y2 = y + FH + 34
    dr.text((PAD, y2), "同一小块放大 %.1f×（標題 / 副標題的垂直位置與濃淡）：" % ZOOM, font=F(16, True), fill=INK)
    y2 += 30
    for i, fp in enumerate(zframes):
        im = Image.open(fp).convert("RGB").crop(box).resize((ZW, ZH), Image.LANCZOS)
        x = PAD + i * (ZW + 14)
        dr.rectangle([x - 1, y2 - 1, x + ZW, y2 + ZH], outline=LINE)
        sh.paste(im, (x, y2))
        dr.text((x, y2 + ZH + 6), "t=%dms" % parse_t(fp), font=F(13), fill=DIM)

    y3 = y2 + ZH + 34
    dr.text((PAD, y3), "修復前：整塊硬切，沒有一幀中間態 —— 標題同步換、底圖等解碼，"
                       "看起來是「跳」過去。", font=F(15), fill=RED)
    dr.text((PAD, y3 + 26), "修復後：標題由 7px 下方浮上來、同時由透明轉為全不透明；"
                            "底圖仍是一幀乾淨切換（底圖參與淡入會露出 .banner 的白底）。",
            font=F(15), fill=GRN)
    dr.text((PAD, y3 + 52), "首屏不播（banner-early.js 已在腳本執行時套好，標題沒變），"
                            "prefers-reduced-motion 下整段關掉 —— QA 的像素口徑不變。", font=F(14), fill=TEAL)

    p = os.path.join(OUT, "banner換頁過渡_逐幀.png")
    sh.save(p)
    print("->", p, sh.size)


# ---------------------------------------------------------------- 图 2
def fig_blank_window():
    W, H = 1180, 560
    PAD = 34
    sh = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(sh)

    dr.text((PAD, 18), "切到「有視頻動效層」的 12 個頁面時，banner 會露出白底", font=F(19), fill=INK)
    dr.text((PAD, 46), "成因：`.banner.has-motion` 一掛上就把 `.banner__bg` 設 display:none，"
                       "而 `<video>` 這時還沒有第一幀", font=F(15), fill=DIM)

    X0, X1 = PAD + 132, W - PAD - 24
    total = 60.0                                 # 0~60ms

    def x(t):
        return X0 + (X1 - X0) * (t / total)

    rows = [
        ("修復前", 8.5, 25.8, 0.0, 30.0,
         "has-motion 立刻掛上 → 底圖被藏、影片還沒畫面（readyState=0）",
         "白底可見 約 17ms", RED),
        ("修復後", 0.6, 32.2, 32.2, 40.0,
         "底圖一路頂著，等 loadeddata（readyState=4）才切過去",
         "露白 0ms", GRN),
    ]
    y = 104
    for name, tA, tB, tC, tD, note, verdict, col in rows:
        dr.text((PAD, y + 8), name, font=F(17, True), fill=col)
        # 轨道
        dr.rectangle([X0, y + 12, X1, y + 40], fill=(238, 239, 243))
        if name == "修復前":
            dr.rectangle([x(0), y + 12, x(tA), y + 40], fill=(196, 208, 200))     # 舊底圖
            dr.rectangle([x(tA), y + 12, x(tB), y + 40], fill=(214, 106, 106))    # 露白
            dr.rectangle([x(tC + 25.8), y + 12, x(tD), y + 40], fill=(150, 178, 214))
        else:
            dr.rectangle([x(0), y + 12, x(tB), y + 40], fill=(150, 190, 168))     # 新底圖頂著
            dr.rectangle([x(tC), y + 12, x(tD), y + 40], fill=(150, 178, 214))
        dr.text((X0 + 8, y + 52), note, font=F(14), fill=DIM)
        dr.text((X1 - 4, y + 52), verdict, font=F(15, True), fill=col, anchor="ra")
        y += 96

    # 图例
    y += 4
    for col, lab, dx in (((150, 190, 168), "靜態底圖（該頁的設計底圖）", 0),
                         ((214, 106, 106), "露白：banner 只剩白底", 268),
                         ((150, 178, 214), "影片動效層", 540)):
        dr.rectangle([X0 + dx, y, X0 + dx + 18, y + 14], fill=col, outline=LINE)
        dr.text((X0 + dx + 26, y - 2), lab, font=F(14), fill=INK)
    y += 40

    # 结论
    dr.line([PAD, y, W - PAD, y], fill=LINE)
    y += 16
    dr.text((PAD, y), "為什麼「底圖頂著」是無縫的：12 個有動效的頁面共用同一張底圖 "
                      "i4e9c36…，與合成影片的底同源，", font=F(15), fill=INK)
    dr.text((PAD, y + 24), "接上去看不出來。修復後剩下的是「影片本身的解碼時間」，"
                           "不再有白底露出。", font=F(15), fill=INK)
    dr.text((PAD, y + 52), "量測：tools/_probe/banner_glitch.mjs（逐 8ms 採樣 has-motion / "
                           "底圖 display / video.readyState / 是否有畫面），三種場景露白樣本皆為 0。",
            font=F(14), fill=TEAL)

    p = os.path.join(OUT, "banner切視頻頁_露白修復.png")
    sh.save(p)
    print("->", p, sh.size)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_filmstrip()
    fig_blank_window()
