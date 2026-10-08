# -*- coding: utf-8 -*-
"""sync_shots.py —— 把最新的 q_<tag>.<run>.png 同步成 p_<tag>.png。

**為什麼需要這個**：`qa_all.py` 每次跑都用**唯一文件名** `q_<tag>.<run_id>.png`
存截圖（刻意如此，避免復用舊圖 —— 見 CONVENTIONS 14），但診斷工具
（`hotspot.py` / `line_probe.py` / `err_attr.py` …）讀的是**固定名** `p_<tag>.png`。
兩者一脫節，診斷就會拿十幾天前的截圖去比，結論全是假的。

本輪就踩了這個：`hotspot.py` 報「側欄菜單整列錯位」，一半原因是真的 bug，
另一半是因為那張 `p_1377-1762.png` 停在 **17 天前**，而中間外殼渲染邏輯已經改過。

**排序必須用 mtime，不能用 run_id 字符串** —— run_id 是 `HHMMSS`，
跨天會重複（`164435` 比 `163422` 大，但日期更早），按字符串排會選到舊圖。

用法:
  python tools/sync_shots.py              # 同步全部 34 頁
  python tools/sync_shots.py 1377-1762 …  # 只同步指定頁
"""
import os
import re
import shutil
import sys
import time

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
SHOTS = os.path.join(ROOT, ".figma", "shots")
PAT = re.compile(r"^q_(.+)\.(\d{6})\.png$")


def latest_q():
    """每頁最新的 q_ 截圖（按 mtime）。"""
    best = {}
    for f in os.listdir(SHOTS):
        m = PAT.match(f)
        if not m:
            continue
        tag = m.group(1)
        t = os.path.getmtime(os.path.join(SHOTS, f))
        if tag not in best or t > best[tag][1]:
            best[tag] = (f, t)
    return best


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("-")]
    best = latest_q()
    n_new = n_same = 0
    for tag in sorted(best):
        if want and tag not in want:
            continue
        src_name, t = best[tag]
        src = os.path.join(SHOTS, src_name)
        dst = os.path.join(SHOTS, "p_%s.png" % tag)
        if os.path.exists(dst):
            old = os.path.getmtime(dst)
            if abs(old - t) < 1:
                n_same += 1
                continue
            flag = "更新" if t > old else "!! 舊於現有"
        else:
            flag = "新建"
        shutil.copy2(src, dst)
        print("  %-12s %-9s %s  <- %s" % (tag, flag, time.strftime("%m-%d %H:%M", time.localtime(t)), src_name))
        n_new += 1
    print("同步完成：寫入 %d 頁，已最新 %d 頁" % (n_new, n_same))


if __name__ == "__main__":
    main()
