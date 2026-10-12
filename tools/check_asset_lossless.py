# -*- coding: utf-8 -*-
"""校驗「妙搭上傳集」的素材是否與站點原檔**逐像素相同**。

回答「線上素材到底清不清楚」這類問題的唯一可靠辦法：解碼上傳集的 WebP，
與 `site/assets/` 的原檔逐像素比。**不要用 PSNR 門檻判**——
本專案的口徑是「逐像素相同」，任何非 0 的最大通道差都算退化（硬約定 91）。

映射關係直接讀 `_miaoda/upload/_list.tsv`（`站點相對路徑 <TAB> 上傳集檔`），
所以它同時也驗證了「上傳集有沒有漏、有沒有多」。

  python tools/check_asset_lossless.py [--jobs 8] [--show 20]
"""
import io
import os
import sys
import numpy as np
from multiprocessing import Pool
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIST = os.path.join(ROOT, "_miaoda", "upload", "_list.tsv")
IMG_EXT = (".png", ".jpg", ".jpeg")


def read_list():
    rows = []
    with io.open(LIST, encoding="utf-8-sig") as f:
        for ln in f:
            ln = ln.rstrip("\r\n")
            if not ln:
                continue
            parts = ln.split("\t")
            if len(parts) != 2:
                continue
            key, dst = parts[0].strip(), parts[1].strip()
            assert "\ufeff" not in key, "BOM 混進 key：%r" % key
            rows.append((key, dst))
    return rows


def px(path):
    im = Image.open(path)
    im.load()
    return np.asarray(im.convert("RGBA"), dtype=np.int16)


def check(job):
    key, dst = job
    src = os.path.join(ROOT, "site", key.replace("/", os.sep))
    tgt = os.path.join(ROOT, dst.replace("/", os.sep))
    ks, ds = os.path.splitext(key)[1].lower(), os.path.splitext(dst)[1].lower()
    rec = dict(key=key, dst=dst, kind=None, note="")

    if not os.path.exists(tgt):
        rec.update(kind="missing", note="上傳集裡沒有這個檔")
        return rec
    if ks not in IMG_EXT:
        rec.update(kind="verbatim", note="非點陣圖（gif/mp4/json），原樣直傳")
        return rec
    if ds != ".webp":
        rec.update(kind="verbatim",
                   note="無損 WebP 反而更大 → 逐圖回退，維持原檔")
        return rec
    if not os.path.exists(src):
        rec.update(kind="missing", note="站點原檔不見了")
        return rec

    a, b = px(src), px(tgt)
    rec["size_src"] = os.path.getsize(src)
    rec["size_dst"] = os.path.getsize(tgt)
    if a.shape != b.shape:
        rec.update(kind="shape", note="尺寸不一致 %s vs %s" % (a.shape, b.shape))
        return rec
    d = np.abs(a - b)
    rec["maxdiff"] = int(d.max())
    rec["meandiff"] = float(d.mean())
    rec.update(kind="same" if rec["maxdiff"] == 0 else "lossy",
               note="" if rec["maxdiff"] == 0 else "有像素差異")
    return rec


def main():
    jobs = 8
    show = 20
    for i, a in enumerate(sys.argv):
        if a == "--jobs":
            jobs = int(sys.argv[i + 1])
        if a == "--show":
            show = int(sys.argv[i + 1])

    rows = read_list()
    with Pool(jobs) as pool:
        recs = pool.map(check, rows, chunksize=8)

    kinds = {}
    for r in recs:
        kinds.setdefault(r["kind"], []).append(r)

    print("上傳集 ↔ 站點原檔 · 逐像素校驗（口徑：最大通道差必須為 0）")
    print("映射來源 %s，共 %d 條\n" % (os.path.relpath(LIST, ROOT), len(recs)))

    same = kinds.get("same", [])
    verb = kinds.get("verbatim", [])
    lost = kinds.get("lossy", [])
    miss = kinds.get("missing", [])
    bad = kinds.get("shape", [])

    print("  [%s] 逐像素相同          %3d 條" % ("OK " if not lost else "!! ", len(same)))
    print("  [OK ] 原樣直傳（非 WebP）  %3d 條" % len(verb))
    print("  [%s] 有像素差異          %3d 條" % ("!! " if lost else "OK ", len(lost)))
    print("  [%s] 缺失 / 尺寸不符      %3d 條" % ("!! " if (miss or bad) else "OK ",
                                              len(miss) + len(bad)))

    if verb:
        print("\n  原樣直傳明細：")
        for r in verb[:show]:
            print("     %-44s %s" % (r["key"], r["note"]))

    if lost:
        print("\n  有像素差異（按最大通道差降序）：")
        for r in sorted(lost, key=lambda x: -x["maxdiff"])[:show]:
            print("     %-44s max=%3d mean=%.3f" % (r["key"], r["maxdiff"], r["meandiff"]))

    for r in (miss + bad):
        print("  !! %s —— %s" % (r["key"], r["note"]))

    ss = sum(r.get("size_src", 0) for r in same)
    sd = sum(r.get("size_dst", 0) for r in same)
    print("\n  逐像素相同那批的體積：原檔 %.1f MB → 上傳集 %.1f MB（%.0f%%）"
          % (ss / 1048576, sd / 1048576, 100.0 * sd / ss if ss else 0))

    ok = not lost and not miss and not bad
    print("\n%s" % ("✓ 全部通過：線上素材與原檔逐像素一致，沒有二次壓縮"
                    if ok else "✗ 有問題項，見上"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
