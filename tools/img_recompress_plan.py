#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""全量盤點：每張素材「原 PNG」vs「無損 WebP」的體積，給重壓方案定價。

產出：
  _miaoda/img_plan.json   { 站內相對路徑: {png, lossless, q95, ratio, mode} }
  控制台匯總。

  python tools/img_recompress_plan.py                    # 預設 method=6
  python tools/img_recompress_plan.py --method 4 --jobs 8
"""
import argparse
import io
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
DIRS = ["assets/fig", "assets/img", "assets/gif"]


def one(args):
    relpath, method = args
    p = os.path.join(SITE, relpath)
    size_in = os.path.getsize(p)
    ext = os.path.splitext(p)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg"):
        return relpath, dict(png=size_in, lossless=None, note="非點陣（原樣複製）")
    try:
        im = Image.open(p)
        mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
        im = im.convert(mode)
        b = io.BytesIO()
        im.save(b, "WEBP", lossless=True, method=method, exact=True)
        ll = b.tell()
        return relpath, dict(png=size_in, lossless=ll, mode=mode,
                             w=im.width, h=im.height)
    except Exception as e:                                    # noqa: BLE001
        return relpath, dict(png=size_in, lossless=None, err=str(e))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", type=int, default=6)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()

    jobs = []
    for d in DIRS:
        full = os.path.join(SITE, d)
        if not os.path.isdir(full):
            continue
        for fn in sorted(os.listdir(full)):
            if os.path.isfile(os.path.join(full, fn)):
                jobs.append((f"{d}/{fn}", a.method))

    print(f"{len(jobs)} 個素材，method={a.method}，並行 {a.jobs} …")
    t0 = time.time()
    out = {}
    done = 0
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for rel, rec in ex.map(one, jobs, chunksize=4):
            out[rel] = rec
            done += 1
            if done % 50 == 0:
                el = time.time() - t0
                print(f"  {done}/{len(jobs)}  {el:.0f}s  預計 {el / done * len(jobs):.0f}s")
    os.makedirs(os.path.join(ROOT, "_miaoda"), exist_ok=True)
    jp = os.path.join(ROOT, "_miaoda", "img_plan.json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)

    conv = [v for v in out.values() if v.get("lossless")]
    bigger = [k for k, v in out.items()
              if v.get("lossless") and v["lossless"] > v["png"]]
    tin = sum(v["png"] for v in out.values())
    tll = sum(v["lossless"] if v.get("lossless") else v["png"] for v in out.values())
    print(f"\n耗時 {time.time() - t0:.0f}s")
    print(f"可轉 {len(conv)} / 共 {len(out)}")
    print(f"原體積 {tin / 1e6:.1f} MB → 無損 {tll / 1e6:.1f} MB（{100.0 * tll / tin:.1f}%）")
    print(f"無損後反而更大的：{len(bigger)} 張")
    for k in bigger[:12]:
        v = out[k]
        print(f"  {os.path.basename(k):<26} {v['png'] / 1024:7.0f}K → {v['lossless'] / 1024:7.0f}K")
    by_dir = {}
    for k, v in out.items():
        d = k.split("/")[1]
        s = by_dir.setdefault(d, [0, 0, 0])
        s[0] += v["png"]
        s[1] += v.get("lossless") or v["png"]
        s[2] += 1
    print("\n分目錄：")
    for d, (i, o, n) in sorted(by_dir.items()):
        print(f"  assets/{d:<6}{n:4d} 張  {i / 1e6:7.1f} MB → {o / 1e6:7.1f} MB"
              f"  ({100.0 * o / i:5.1f}%)")
    print(f"\n清單 -> {jp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
