# -*- coding: utf-8 -*-
"""受控实验：同一段文字 + 同一字体，逐个开关 OpenType 特性，看哪个能复现设计稿的排布。

背景：1384-869 的正文第 1 行，设计稿里「），」的逗号墨迹在 x=707.7，
我们渲染出来在 701.5 —— 早 6.2px。字宽、字符串、起点都已核对一致，
所以嫌疑落在「浏览器默认启用了某个特性、Figma 没启用」上。
这里把候选开关各渲一行，量同一前缀的墨迹宽度，与设计稿比。

用法: python feat_probe.py [tag] [--x0 360] [--prefix-file f]
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
OUT = os.path.join(ROOT, "_qa", "feat_probe.png")
HTML = os.path.join(ROOT, "_qa", "feat_probe.html")
PY = sys.executable
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# 待测前缀（到第一个全角逗号为止，含逗号）
PREFIX = "1.\u00a0模型交付：FBX格式（兼容UE最新穩定版），"

VARIANTS = [
    ("baseline (默认)", ""),
    ("font-kerning:none", "font-kerning:none;"),
    ("kern 0", 'font-feature-settings:"kern" 0;'),
    ("palt 1", 'font-feature-settings:"palt" 1;'),
    ("halt 1", 'font-feature-settings:"halt" 1;'),
    ("palt+halt 1", 'font-feature-settings:"palt" 1,"halt" 1;'),
    ("east-asian:prop-width", "font-variant-east-asian:proportional-width;"),
    ("text-rendering:geometric", "text-rendering:geometricPrecision;"),
    ("kern 1 (显式)", 'font-feature-settings:"kern" 1;'),
]

ROW_H = 30
BASE = 20


def build():
    rows = []
    for i, (name, css) in enumerate(VARIANTS):
        rows.append(
            '<div class="row" style="top:%dpx"><span class="lab">%02d %s</span>'
            '<span class="tx" style="%s">%s</span></div>'
            % (BASE + i * ROW_H, i, name, css, PREFIX))
    html = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:'C-NEO Sans';font-weight:400;font-style:normal;
 src:url('../site/assets/fonts/SourceHanSansCN-400.woff2') format('woff2');font-display:block}
html,body{margin:0;background:#fff}
.row{position:absolute;left:0;width:1500px;height:%dpx;white-space:pre-wrap}
.lab{position:absolute;left:0;width:300px;font:12px/30px monospace;color:#888;overflow:hidden}
.tx{position:absolute;left:400px;top:0;width:1200px;white-space:pre-wrap;
 font-family:'C-NEO Sans','Source Han Sans CN',sans-serif;font-weight:400;font-size:16px;
 line-height:24px;color:#202020;text-align:left}
</style>%s""" % (ROW_H, "".join(rows))
    open(HTML, "w", encoding="utf-8").write(html)


def main():
    build()
    h = BASE * 2 + ROW_H * len(VARIANTS)
    prof = os.path.join(ROOT, "_qa", "feat_probe_profile")
    os.makedirs(prof, exist_ok=True)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                    "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--allow-file-access-from-files", "--force-prefers-reduced-motion",
                    "--user-data-dir=" + prof, "--no-first-run", "--disable-extensions",
                    "--virtual-time-budget=4000", "--window-size=1500,%d" % h,
                    "--screenshot=" + OUT, "file:///" + HTML.replace("\\", "/")],
                   capture_output=True, timeout=120)
    if not os.path.exists(OUT):
        raise SystemExit("截图失败")
    a = np.asarray(Image.open(OUT).convert("L"), dtype=np.int16)
    print("行高 %d  截图 %s" % (ROW_H, a.shape))
    print()
    print("  %-26s %-9s %-9s %s" % ("变体", "墨迹起", "墨迹止", "宽"))
    for i, (name, _css) in enumerate(VARIANTS):
        y0 = BASE + i * ROW_H
        reg = a[y0:y0 + ROW_H, :]
        m = reg < 200
        xs = np.flatnonzero(m.any(axis=0))
        if xs.size == 0:
            print("  %-26s  (无墨)" % name)
            continue
        print("  %-26s %9.1f %9.1f %9.2f" % (name, xs[0], xs[-1] + 1, xs[-1] + 1 - xs[0]))
    print()
    print("  设计稿基准（同一前缀）：宽 326.6（墨迹 385.0..711.6）")


if __name__ == "__main__":
    main()
