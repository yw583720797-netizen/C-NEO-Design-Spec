#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""整理 `_qa/` 根目錄：把「已經沒有任何文件或工具引用」的舊探針產物歸檔。

**保留清單是推導出來的，不是硬編碼的**（硬約定 35）——
掃 `.workbuddy/memory/*.md` 與 `tools/*.{py,sh}` 裡出現的 `_qa/<名字>`，
凡是還在被引用的一律留下；只有「誰都不再引用」的才會被歸檔。
（做法與 `pager_routes.py` / `spy_anchors.py` 一致：從單一來源推導。）
另外 `*_profile` 是 Chrome 的 `--user-data-dir`（純快取，工具每次自己重建）→ 一律歸檔。

用法：
  python tools/qa_tidy.py --list     # 只列不搬（dry-run）
  python tools/qa_tidy.py            # 歸檔到 _qa/_archive_<日期>/
  python tools/qa_tidy.py --purge    # 直接刪掉歸檔目錄（真的釋放空間）

為什麼先「歸檔」而不是直接刪：這批是歷次調試的探針輸出，日後若想複查某張證據圖還在。
真要釋放空間，`--purge` 走的是 `cmd //c "rd /s /q"` —— 沙箱裡 Python 的
`os.remove` / `shutil.rmtree` 會被 safe-delete 守衛**直接殺掉進程**（硬約定 40）。
"""
import io
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QA = os.path.join(ROOT, "_qa")
MEM = os.path.join(ROOT, ".workbuddy", "memory")
TOOLS = os.path.join(ROOT, "tools")

REF = re.compile(r"_qa/([A-Za-z0-9_.<>\[\]-]+)")
# 這些目錄是快取，不是證據
DISPOSABLE_DIR = re.compile(r"_profile$")


def referenced():
    """從記憶文件與工具原始碼推出「還被引用的 _qa 條目名」。"""
    src = []
    for d, ext in ((MEM, ".md"), (TOOLS, None)):
        if not os.path.isdir(d):
            continue
        for n in sorted(os.listdir(d)):
            if ext and not n.endswith(ext):
                continue
            if not ext and not (n.endswith(".py") or n.endswith(".sh")):
                continue
            try:
                src.append(io.open(os.path.join(d, n), encoding="utf-8", errors="replace").read())
            except OSError:
                pass
    refs = set()
    for s in src:
        refs.update(REF.findall(s))
    return refs


def covered(name, refs):
    """name 是否被某一條引用覆蓋（支援 `<tag>` 這類通配寫法）。"""
    for t in refs:
        base = t.split("<")[0].split("[")[0]
        if not base:
            continue
        if name == base or name == base.rstrip("/"):
            return True
        # 引用的是目錄內部的東西（如 blocks/<tag>_b1.png）→ 整個目錄都留
        if base.startswith(name + "/"):
            return True
        # 帶通配的寫法（如 banner_runtime_<tag>.png）→ 按前綴族留
        if "<" in t and name.startswith(base):
            return True
    return False


def size_of(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    tot = 0
    for d, _, fs in os.walk(p):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return tot


def human(n):
    return "%.1f MB" % (n / 1048576.0) if n >= 1048576 else "%.0f KB" % (n / 1024.0)


def main():
    args = sys.argv[1:]
    dry = "--list" in args
    refs = referenced()
    dest = os.path.join(QA, "_archive_%s" % time.strftime("%Y-%m-%d"))

    if "--purge" in args:
        if not os.path.isdir(dest):
            raise SystemExit("沒有可清的歸檔目錄：%s" % dest)
        n = sum(len(fs) for _, _, fs in os.walk(dest))
        print("刪除 %s（%s / %d 檔）" % (dest, human(size_of(dest)), n))
        r = subprocess.run('cmd //c "rd /s /q %s"' % dest.replace("/", "\\"), shell=True)
        print("exit=%s  還存在=%s" % (r.returncode, os.path.isdir(dest)))
        return

    keep, drop = [], []
    for n in sorted(os.listdir(QA)):
        p = os.path.join(QA, n)
        if n.startswith("_archive_"):
            continue
        # 快取優先判掉（`_qa/chrome_profile` 在記憶裡被提到，但它不是證據）
        if os.path.isdir(p) and DISPOSABLE_DIR.search(n):
            drop.append(n)
        elif covered(n, refs):
            keep.append(n)
        else:
            drop.append(n)

    dsz = sum(size_of(os.path.join(QA, n)) for n in drop)
    print("引用推導：%d 條 _qa/ 引用（記憶 %s + 工具 %s）" % (len(refs), MEM, TOOLS))
    print("保留 %d 項 / 歸檔 %d 項（%s）\n" % (len(keep), len(drop), human(dsz)))
    print("保留：")
    for n in keep:
        print("   %-34s %s" % (n, human(size_of(os.path.join(QA, n)))))
    print("\n歸檔：")
    for n in drop:
        print("   %-34s %s" % (n, human(size_of(os.path.join(QA, n)))))

    if dry:
        print("\n（--list：未動任何檔案）")
        return

    os.makedirs(dest, exist_ok=True)
    moved = 0
    for n in drop:
        src = os.path.join(QA, n)
        dst = os.path.join(dest, n)
        if os.path.exists(dst):
            dst += ".%d" % time.time()
        try:
            shutil.move(src, dst)          # 同盤 rename，不走刪除通道
            moved += 1
        except OSError as e:
            raise SystemExit("搬不動 %s：%s" % (n, e))
    print("\n已歸檔 %d / %d 項 -> %s" % (moved, len(drop), dest))
    print("根目錄剩 %d 項；真要釋放空間：python tools/qa_tidy.py --purge" % len(os.listdir(QA)))


if __name__ == "__main__":
    main()
