"""把思源黑体 CN 按站点实际用到的字符子集化，输出 woff2 自托管。
用法: python subset_font.py
"""
import glob
import os
import re
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
SITE = os.path.join(ROOT, "site")
FONTDIR = os.path.join(SITE, "assets", "fonts")
SRCDIR = os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts")
os.makedirs(FONTDIR, exist_ok=True)

WEIGHTS = {
    400: "SourceHanSansCN-Regular.otf",
    500: "SourceHanSansCN-Medium.otf",
    700: "SourceHanSansCN-Bold.otf",
}

# ---------- 1. 收集字符 ----------
# 一律走 tools/font_chars.py（單一來源）。這裡以前自帶一套 `isprintable()` 過濾，
# 會把 U+00A0 NBSP 靜默丟掉 —— 站點有 144 處 `1.\xa0…`，缺了它行寬就偏。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_chars                                    # noqa: E402

chars = font_chars.subset_chars(SITE)
CHARS = "".join(sorted(chars))
print(f"unique chars: {len(CHARS)}  (含 U+00A0 NBSP: {'是' if chr(0xA0) in chars else '否'})")

# ---------- 2. 子集化 ----------
# 注意：一定要保留 hinting，且不要 --desubroutinize。
# 之前用 --no-hinting --desubroutinize，小字號（13~14px，左側菜單）的 CJK 在
# Chrome/DirectWrite 下會被柵格化得偏粗——看起來就是「一級菜單字體太粗」。
# 同解析度逐像素比對：帶 hinting 後 18px/700 的頂欄選項卡從 1.056 收斂到 0.993，
# 14px/400 的導航主項收斂到約 1.0（詳見 _qa/ 下的字重標定記錄）。
PY = sys.executable
out_list = []
for w, fn in WEIGHTS.items():
    src = os.path.join(SRCDIR, fn)
    if not os.path.exists(src):
        print("MISSING", src)
        continue
    dst = os.path.join(FONTDIR, f"SourceHanSansCN-{w}.woff2")
    cmd = [PY, "-m", "fontTools.subset", src,
           f"--text={CHARS}",
           "--flavor=woff2",
           "--layout-features=*",
           "--hinting",
           "--no-desubroutinize",
           "--recalc-bounds",
           f"--output-file={dst}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAIL", w, r.stdout[-800:], r.stderr[-800:])
        continue
    out_list.append((w, dst, os.path.getsize(dst)))
    print(f"OK  w{w}  {os.path.basename(dst)}  {os.path.getsize(dst)/1024:.1f} KB")

total = sum(x[2] for x in out_list)
print(f"total {total/1024:.1f} KB")
