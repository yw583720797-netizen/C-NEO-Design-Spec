# -*- coding: utf-8 -*-
"""把兩個 display 字體（DingTalk JinBuTi / Alimama ShuHeiTi）按站點實際用字
子集化並轉 woff2。

背景：這兩個字體原本是**未壓縮的 TTF 直接傳到應用存儲**的
（DingTalkJinBuTi-Regular.ttf 2.13 MB + AlimamaShuHeiTi-Bold.ttf 1.36 MB = 3.49 MB），
佔了首屏最大一塊。站點全部 34 頁加起來只用到 1398 個不同字符（CJK 1277），
子集化後預期降到幾百 KB。

參數與 subset_font.py **完全一致**：`--hinting --no-desubroutinize`。
這不是可選項 —— 去掉 hinting 後小字號 CJK 在 Chrome/DirectWrite 下會被柵格化得偏粗
（踩過一次「一級菜單字體太粗」，同解析度逐像素比對才收斂）。display 字體雖然字號偏大，
但沒有理由冒第二次同樣的風險。

用法:
  python tools/subset_display_fonts.py                 # 直接寫進 site/assets/fonts/
  python tools/subset_display_fonts.py --out-dir DIR   # 先寫到別處試（不動 site/）
"""
import argparse
import glob
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
SITE = os.path.join(ROOT, "site")
FONTDIR = os.path.join(SITE, "assets", "fonts")

# (源檔名, 輸出檔名)
FONTS = [
    ("AlimamaShuHeiTi-Bold.ttf", "AlimamaShuHeiTi-Bold.woff2"),
    ("DingTalkJinBuTi-Regular.ttf", "DingTalkJinBuTi-Regular.woff2"),
]


def collect_chars(site):
    """與 subset_font.py 同一套收集邏輯 —— 兩邊用字集必須一致，
    否則同一段文字在不同字體間會出現「這個字有、那個字沒有」的回退斷層。"""
    chars = set()
    for pat in ("**/*.html", "**/*.js", "**/*.css"):
        for f in glob.glob(os.path.join(site, pat), recursive=True):
            s = open(f, encoding="utf-8", errors="replace").read()
            chars.update(s)
    chars = {c for c in chars if c.isprintable() or c == " "}
    chars.update(chr(i) for i in range(0x20, 0x7F))
    chars.update("　、。〃々「」『』（）〔〕【】《》〈〉—–…‥·※！＂＃＄％＆＇＊＋，－．／"
                 "０１２３４５６７８９：；＜＝＞？＠ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
                 "［＼］＾＿｀ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ｛｜｝～")
    chars.update("•‣▪◦→←↑↓↔✓✔✕✗×＋－％‰°©®™’‘“”…")
    return "".join(sorted(chars))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=None,
                    help="輸出目錄（預設直接寫 site/assets/fonts/）")
    ap.add_argument("--src-dir", default=None,
                    help="源字體目錄（預設 site/assets/fonts/）")
    a = ap.parse_args()

    outdir = a.out_dir or FONTDIR
    srcdir = a.src_dir or FONTDIR
    os.makedirs(outdir, exist_ok=True)

    chars = collect_chars(SITE)
    print("站點用到的不同字符: %d" % len(chars))

    rows = []
    for src_name, dst_name in FONTS:
        src = os.path.join(srcdir, src_name)
        if not os.path.exists(src):
            print("MISSING", src)
            continue
        size_in = os.path.getsize(src)
        dst = os.path.join(outdir, dst_name)
        cmd = [sys.executable, "-m", "fontTools.subset", src,
               "--text=%s" % chars,
               "--flavor=woff2",
               "--layout-features=*",
               "--hinting",
               "--no-desubroutinize",
               "--recalc-bounds",
               # fontTools **預設會抹掉 `.notdef` 的輪廓**（欄位說明寫得很含蓄：
               # --no-notdef-outline "[default]"）。後果是「字體沒有的字」從
               # 原來的缺字方塊 ▯ 變成**一整片空白**——同尺寸逐像素比對時
               # 最大差直接到 255，看起來像子集把字形弄壞了，其實字形一模一樣。
               # 瀏覽器會按 font-family 逐字回退（後面還有 C-NEO Sans / 微軟雅黑），
               # 所以線上看不出來；但沒必要留一個「只在某些引擎下才現形」的差異。
               "--notdef-outline",
               "--output-file=%s" % dst]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print("FAIL %s\n%s\n%s" % (src_name, r.stdout[-600:], r.stderr[-600:]))
            continue
        size_out = os.path.getsize(dst)
        rows.append((src_name, dst_name, size_in, size_out))
        print("OK  %-32s %7.0f KB -> %6.1f KB  (%.0f%%)"
              % (src_name, size_in / 1024, size_out / 1024,
                 100.0 * size_out / size_in))

    if rows:
        bi = sum(r[2] for r in rows)
        bo = sum(r[3] for r in rows)
        print("合計 %.2f MB -> %.0f KB（省 %.0f%%）"
              % (bi / 1e6, bo / 1024, 100.0 * (1 - bo / bi)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
