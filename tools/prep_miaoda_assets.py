#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把站點裡的二進制素材整理成「妙搭應用存儲」上傳集。

做兩件事：
  1. PNG / JPG → WebP（**預設無損**；見下方「為什麼是無損」），
     其餘原樣複製（GIF 動圖、webm/mp4、woff2）。
  2. 產出 `_miaoda/upload/_manifest.json`，記錄
     `原相對路徑 -> 上傳檔名 / 原體積 / 新體積`，給 upload 腳本和 img-map 用。

**不動 `site/` 裡的任何原檔** —— 本地開發版繼續吃 PNG，
線上版由 `assets/js/img-map.js` 在運行時換成應用存儲的遠端地址。

為什麼是無損（2026-10-12 改）
------------------------------
原本是 WebP **q82 有損**，154MB → 22.4MB（13%）。2026-10-12 收到回報
「圖片壓得太厲害、有點糊」。實測（tools/img_quality_probe.py，只算可見像素的 PSNR）：

    q82   13.4%   PSNR 34.5~46.1 dB   ← 筆畫邊緣出現斑點狀髒化，中文小字尤其明顯
    q95   25.6%   PSNR 35.3~52.5 dB
    無損  57.7%   PSNR ∞（逐像素相同）

而且**無損反而比原 PNG 小 42%**（507 張 fig 圖 150.3MB → 86.3MB）——
因為這些是線條/純色為主的 UI 圖，PNG 的 zlib 對它們本來就不划算。
全站 525 個素材只有 1 個（banner-motion-poster.jpg）無損後變大，逐圖回退保留原檔即可。

配額從來不是約束：平台應用存儲 **700 GiB**，q82 時代用不到 30MB；
換無損後約 89MB，仍只佔 0.012%。所以這裡不值得用畫質換體積。

**舊版還有一個 bug**：回退條件寫成 `size >= size_in and size_in < 40000`，
所以 40KB 以上的圖即使壓完更大也照用 —— `if6339419793f.png`（251KB 表格圖）
被壓成 286KB 的有損 WebP（**更大且更糊**，而無損只要 79KB）。
現在的回退是無條件的：產物 ≥ 原檔就保留原檔。

  python tools/prep_miaoda_assets.py                  # 無損（預設，推薦）
  python tools/prep_miaoda_assets.py --quality 95     # 有損 q95（不推薦，僅備用）
  python tools/prep_miaoda_assets.py --fresh          # 先清空輸出目錄重做
  python tools/prep_miaoda_assets.py --force          # 不清目錄，但全部重轉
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
MODEF = os.path.join(OUT, "_mode.json")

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
    ap.add_argument("--quality", type=int, default=None,
                    help="WebP 有損品質 0-100。**不給＝無損**（推薦，見檔頭說明）")
    ap.add_argument("--method", type=int, default=6, help="WebP 壓縮方法 0-6（越大越慢越小）")
    ap.add_argument("--fresh", action="store_true",
                    help="先清空輸出目錄重做（預設是**續跑**：已存在的產物直接沿用）")
    ap.add_argument("--force", action="store_true",
                    help="不清目錄，但忽略續跑、全部重轉")
    a = ap.parse_args()

    # 預設不對 OUT 做遞歸刪除：這個沙箱的刪除通道（含 safe-delete 守衛）本身會壞，
    # 而且上次就是它把程序打斷、連 manifest 都沒寫出來。要重做用 --fresh 自己負責。
    if a.fresh and os.path.isdir(OUT):
        shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)

    lossless = a.quality is None
    if lossless:
        kw = dict(lossless=True, method=a.method, exact=True)
    else:
        kw = dict(quality=a.quality, method=a.method)

    # 壓縮模式指紋：換模式（q82 → 無損）時若還按續跑走，會把舊的有損產物當成
    # 「已是最新」直接沿用，靜默地不生效 —— 所以指紋一變就自動全部重轉。
    mode = {"lossless": lossless, "quality": a.quality, "method": a.method}
    old_mode = None
    if os.path.exists(MODEF):
        try:
            old_mode = json.load(open(MODEF, encoding="utf-8"))
        except Exception:                                       # noqa: BLE001
            old_mode = None
    force = a.force
    if old_mode is not None and old_mode != mode and not force:
        print("偵測到壓縮模式變更 %s → %s，全部重轉" % (old_mode, mode))
        force = True

    manifest = {}
    n_conv = n_copy = n_skip = n_fallback = 0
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
            if not force and os.path.exists(pre) and os.path.getmtime(pre) >= os.path.getmtime(sp):
                out_name = stem + ".webp"
                n_skip += 1
            elif not force and os.path.exists(os.path.join(dst_dir, name)) and \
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
                    im.save(dp, "WEBP", **kw)
                    # 保險：萬一「壓」完反而更大（小圖 / 純色圖 / 已經是 jpg 的照片），
                    # 退回原檔。**無條件適用**，不是只看 40KB 以下 —— 舊版就是漏了
                    # 大圖，讓 251KB 的表格圖被換成 286KB 的有損 WebP。
                    # 注意：永遠 copyfile，絕不動 site/ 裡的源檔。
                    if os.path.getsize(dp) >= size_in:
                        out_name = name
                        shutil.copyfile(sp, os.path.join(dst_dir, out_name))
                        n_fallback += 1
                    else:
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
    with open(MODEF, "w", encoding="utf-8") as f:
        json.dump(mode, f, ensure_ascii=False, indent=1)

    print("轉換 %d / 回退原檔 %d / 直拷 %d / 續用 %d（共 %d 條）"
          % (n_conv, n_fallback, n_copy, n_skip, len(manifest)))
    print("模式 %s" % ("無損 WebP" if lossless else "有損 WebP q%d" % a.quality))
    print("原體積 %.1f MB → 上傳集 %.1f MB（%.0f%%）"
          % (b_in / 1e6, b_out / 1e6, 100.0 * b_out / max(b_in, 1)))
    print("輸出 ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
