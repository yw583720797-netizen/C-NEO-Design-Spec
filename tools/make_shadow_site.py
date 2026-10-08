# -*- coding: utf-8 -*-
"""建立「影子站點」：把 site/ 複製一份到 _qa/site_before/，並把頁面產物換成
指定的舊版本，用於「修復前 vs 修復後」同圖對比。

為什麼要影子站點：先前是把舊產物直接覆蓋回 site/assets/pages 再截圖，
結果沙箱把 425-445.js 寫成了一整片 NUL 字節（44538 bytes 全 0）。影子站點
讓真實 site/ 完全不被觸碰。

用法:
  python tools/make_shadow_site.py                     # 預設用 _backup/pages_before_colorfix
  python tools/make_shadow_site.py <舊產物目錄>
"""
import os
import shutil
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
SITE = os.path.join(ROOT, "site")
SHADOW = os.path.join(ROOT, "_qa", "site_before")


def main():
    src_pages = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "_backup", "pages_before_colorfix")
    if not os.path.isdir(src_pages):
        raise SystemExit("舊產物目錄不存在: " + src_pages)

    if os.path.exists(SHADOW):
        # 沙箱刪除不可靠，改用改名清場
        shutil.move(SHADOW, SHADOW + ".prev")
    print("複製 site/ ->", SHADOW)
    shutil.copytree(SITE, SHADOW)
    n = 0
    for f in sorted(os.listdir(src_pages)):
        if not f.endswith(".js"):
            continue
        shutil.copy2(os.path.join(src_pages, f),
                     os.path.join(SHADOW, "assets", "pages", f))
        n += 1
    print("換入舊頁面產物 %d 個" % n)

    # 完整性檢查：影子站點裡不能有 NUL 字節的頁面
    bad = []
    for f in sorted(os.listdir(os.path.join(SHADOW, "assets", "pages"))):
        if not f.endswith(".js"):
            continue
        b = open(os.path.join(SHADOW, "assets", "pages", f), "rb").read()
        if not b or b.count(0):
            bad.append((f, len(b)))
    print("影子站點頁面數 %d，NUL 損壞 %d" % (n, len(bad)))
    for f, sz in bad:
        print("   ! %s %d bytes" % (f, sz))
    print("入口:", os.path.join(SHADOW, "index.html"))


if __name__ == "__main__":
    main()
