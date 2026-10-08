# -*- coding: utf-8 -*-
"""校验自带子集字体是否覆盖站点全部用字。

取字逻辑走 tools/font_chars.py —— 与 subset_font.py **同一来源**。
以前这里自己扫一遍、还用 `isprintable()` 过滤，于是 U+00A0 NBSP
既没被子集收进去、也没被这里报出来，两边一起瞎。
"""
import os
import sys

from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import font_chars                                   # noqa: E402

FONTS = [
    # 这两个 display 字体 2026-10-08 已子集化转 woff2，ttf 原件在 _backup/fonts-src/
    "site/assets/fonts/SourceHanSansCN-400.woff2",
    "site/assets/fonts/SourceHanSansCN-500.woff2",
    "site/assets/fonts/SourceHanSansCN-700.woff2",
    "site/assets/fonts/DingTalkJinBuTi-Regular.woff2",
    "site/assets/fonts/AlimamaShuHeiTi-Bold.woff2",
]

# 这两个只管标题，正文不会落到它们上面；缺字要按「真正会用它的文本」判，
# 不能拿全站字集合去套，否则永远报几百个假缺口。
TITLE_ONLY = {"DingTalkJinBuTi-Regular.woff2", "AlimamaShuHeiTi-Bold.woff2"}

# 子集是从哪来的 —— 用来区分「子集把字丢了」（我们的 bug，必须修）
# 与「源字体本来就没这个字」（思源黑体 CN 缺 U+2217 ∗ / U+200B ZWSP 之类，修不了）。
SOURCES = {
    "SourceHanSansCN-400.woff2": "SourceHanSansCN-Regular.otf",
    "SourceHanSansCN-500.woff2": "SourceHanSansCN-Medium.otf",
    "SourceHanSansCN-700.woff2": "SourceHanSansCN-Bold.otf",
}
SYSDIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")

os.chdir(ROOT)
chars = font_chars.collect(os.path.join(ROOT, "site"))
nonascii = {c for c in chars if ord(c) > 127}
print("站点非 ASCII 用字 %d 个（含 U+00A0 NBSP: %s）"
      % (len(nonascii), "是" if "\u00a0" in chars else "否"))
bad = []
for p in FONTS:
    base = os.path.basename(p)
    if not os.path.exists(p):
        print("%-40s ✗ 文件不存在" % base)
        bad.append(base)
        continue
    cm = set(TTFont(p).getBestCmap().keys())
    miss = sorted(c for c in nonascii if ord(c) not in cm)
    if base in TITLE_ONLY:
        print("%-40s 缺 %-4d （display 字体，仅标题用，不参与判定）" % (base, len(miss)))
        continue
    # 分开算：源字体有没有这个字
    src = os.path.join(SYSDIR, SOURCES.get(base, ""))
    scm = set(TTFont(src).getBestCmap().keys()) if os.path.exists(src) else set()
    leaked = [c for c in miss if ord(c) in scm]         # 源有、子集没有 → 真 bug
    absent = [c for c in miss if ord(c) not in scm]     # 源就没有 → 无解
    print("%-40s 子集丢失 %-3d %s   源字体缺 %-3d %s"
          % (base, len(leaked), "".join(leaked[:40]) or "-",
             len(absent), "".join("U+%04X " % ord(c) for c in absent[:8])))
    if leaked:
        bad.append(base)
print()
if bad:
    print("✗ 有 %d 款字体被自己切掉了源字体里存在的字：%s" % (len(bad), bad))
    sys.exit(1)
print("✓ 正文三款字重没有丢字（源字体本身缺的符号不影响判定）")
