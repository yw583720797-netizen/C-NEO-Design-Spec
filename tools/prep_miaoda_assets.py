#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把站點裡的二進制素材整理成「妙搭應用存儲」上傳集。

做兩件事：
  1. PNG / JPG → WebP(q82)（保留 alpha），其餘原樣複製（GIF 動圖、webm/mp4）。
  2. 產出 `_miaoda/upload/_manifest.json`，記錄
     `原相對路徑 -> 上傳檔名 / 原體積 / 新體積`，給 upload 腳本和 img-map 用。

**不動 `site/` 裡的任何原檔** —— 本地開發版繼續吃 PNG，
線上版由 `assets/js/img-map.js` 在運行時換成應用存儲的遠端地址。

  python tools/prep_miaoda_assets.py
  python tools/prep_miaoda_assets.py --quality 86
"""
import argparse
import json
import os
import shutil
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
OUT = os.path.join(ROOT, "_miaoda", "upload")

# 收這些子目錄（css/js/pages 走倉庫，不進存儲）。
# fonts 也走存儲：平台規則明文「字體屬平台資源，不應提交 git」，
# 而且字體本來就在 .gitignore 裡 —— 漏掉它會讓線上版拿不到字體、整站回退系統字。
DIRS = ["assets/fig", "assets/img", "assets/gif", "assets/fonts"]


def rel(p):
    """源檔 → 站內相對路徑（如 assets/fig/x.png），也是映射表的鍵。"""
    return os.path.relpath(p, SITE).replace("\\", "/")


def relup(p):
    """產物 → 上傳集內的相對路徑（如 assets/fig/x.webp）。

    注意別用 rel()：產物在 _miaoda/upload 下、不在 site/ 下，
    relpath 會回一堆 `../`（第一版就是這樣，能跑但很容易看錯）。
    """
    return os.path.relpath(p, OUT).replace("\\", "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quality", type=int, default=82, help="WebP 品質（預設 82）")
    ap.add_argument("--method", type=int, default=6, help="WebP 壓縮方法 0-6（越大越慢越小）")
    ap.add_argument("--fresh", action="store_true",
                    help="先清空輸出目錄重做（預設是**續跑**：已存在的產物直接沿用）")
    a = ap.parse_args()

    # 預設不對 OUT 做遞歸刪除：這個沙箱的刪除通道（含 safe-delete 守衛）本身會壞，
    # 而且上次就是它把程序打斷、連 manifest 都沒寫出來。要重做用 --fresh 自己負責。
    if a.fresh and os.path.isdir(OUT):
        shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)

    manifest = {}
    n_conv = n_copy = n_skip = 0
    b_in = b_out = 0

    for d in DIRS:
        src_dir = os.path.join(SITE, d)
        if not os.path.isdir(src_dir):
            print("  ! 跳過不存在的目錄", d)
            continue
        dst_dir = os.path.join(OUT, d)
        os.makedirs(dst_dir, exist_ok=True)

        for name in sorted(os.listdir(src_dir)):
            sp = os.path.join(src_dir, name)
            if not os.path.isfile(sp):
                continue
            stem, ext = os.path.splitext(name)
            ext_l = ext.lower()
            size_in = os.path.getsize(sp)

            # 續跑：上一次已經產出、且比源檔新 → 直接用
            pre = os.path.join(dst_dir, stem + ".webp")
            if os.path.exists(pre) and os.path.getmtime(pre) >= os.path.getmtime(sp):
                out_name = stem + ".webp"
                n_skip += 1
            elif os.path.exists(os.path.join(dst_dir, name)) and \
                    os.path.getmtime(os.path.join(dst_dir, name)) >= os.path.getmtime(sp):
                out_name = name
                n_skip += 1
            elif ext_l in (".png", ".jpg", ".jpeg"):
                out_name = stem + ".webp"
                dp = os.path.join(dst_dir, out_name)
                try:
                    im = Image.open(sp)
                    has_alpha = im.mode in ("RGBA", "LA") or (
                        im.mode == "P" and "transparency" in im.info)
                    if im.mode not in ("RGB", "RGBA"):
                        im = im.convert("RGBA" if has_alpha else "RGB")
                    im.save(dp, "WEBP", quality=a.quality, method=a.method,
                            exact=False)
                    # 保險：萬一「壓」完反而更大（小圖 / 純色圖），退回原檔
                    # 注意：永遠 copyfile，絕不動 site/ 裡的源檔。
                    if os.path.getsize(dp) >= size_in and size_in < 40000:
                        out_name = name
                        shutil.copyfile(sp, os.path.join(dst_dir, out_name))
                    n_conv += 1
                except Exception as e:  # noqa: BLE001
                    print("  ! 轉換失敗，原樣複製:", name, e)
                    shutil.copyfile(sp, os.path.join(dst_dir, name))
                    out_name = name
                    n_copy += 1
            else:
                out_name = name
                shutil.copyfile(sp, os.path.join(dst_dir, out_name))
                n_copy += 1

            size_out = os.path.getsize(os.path.join(dst_dir, out_name))
            b_in += size_in
            b_out += size_out
            manifest[rel(sp)] = {
                "upload": relup(os.path.join(dst_dir, out_name)),
                "bytes_in": size_in,
                "bytes_out": size_out,
            }

    with open(os.path.join(OUT, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1, sort_keys=True)

    print("轉換 %d / 直拷 %d / 續用 %d（共 %d 條）"
          % (n_conv, n_copy, n_skip, len(manifest)))
    print("原體積 %.1f MB → 上傳集 %.1f MB（%.0f%%）"
          % (b_in / 1e6, b_out / 1e6, 100.0 * b_out / max(b_in, 1)))
    print("輸出 ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
