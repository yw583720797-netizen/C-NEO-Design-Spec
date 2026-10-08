# -*- coding: utf-8 -*-
"""全站 1:1 QA：逐页按参考图倍率截图并与设计稿做像素比对。

输出：
  _qa/qa_report.txt   人读报告（按差异从大到小）
  _qa/qa_report.json  机器可读结果

用法:
  python qa_all.py                 # 全部页面
  python qa_all.py 942-251 809-197 # 指定页面
"""
import ctypes
import json
import os
import sys
import time

import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
sys.path.insert(0, os.path.join(ROOT, "tools"))
from shot import shot  # noqa: E402

REFS = os.path.join(ROOT, ".figma", "refs", "pages")
SHOTS = os.path.join(ROOT, ".figma", "shots")
QA = os.path.join(ROOT, "_qa")
MON = os.path.join(QA, "monitor.log")
os.makedirs(SHOTS, exist_ok=True)


class _MEMSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def _mem():
    """(已用物理内存%, 可用物理GB, 可用页面文件GB)。用 ctypes 直取，无第三方依赖、开销可忽略。"""
    try:
        s = _MEMSTATUSEX()
        s.dwLength = ctypes.sizeof(s)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return (s.dwMemoryLoad, s.ullAvailPhys / 2 ** 30, s.ullAvailPageFile / 2 ** 30)
    except Exception:                      # noqa: BLE001  取证代码绝不能反过来搞挂主流程
        return (float("nan"), float("nan"), float("nan"))


def mon(msg):
    """把一行取证信息同时写到 stderr 和 monitor.log —— 机器若硬挂，日志末行即现场。"""
    line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
    print("MON " + line, file=sys.stderr, flush=True)
    try:
        with open(MON, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def compare(tag, ref_path, cur_path):
    ref = Image.open(ref_path).convert("RGB")
    cur = Image.open(cur_path).convert("RGB")
    dw = abs(cur.size[0] - ref.size[0])
    dh = abs(cur.size[1] - ref.size[1])
    # 和 diff_page.py 同一個問題：以前是無條件按最小公共區域比對，
    # 「截圖整體多/少一行」這種真實偏移會被悄悄吃掉。這裡記進報告並大聲印出來。
    # （高 16000px 級頁面差 1 行是 Chrome 的已知捨入，容忍。）
    if dw or dh:
        print("   ! 尺寸不符 %s vs %s（相差 %dx%d）" % (cur.size, ref.size, dw, dh),
              flush=True)
    w = min(ref.size[0], cur.size[0])
    h = min(ref.size[1], cur.size[1])
    a = np.asarray(ref.crop((0, 0, w, h)), dtype=np.int16)
    b = np.asarray(cur.crop((0, 0, w, h)), dtype=np.int16)
    d = np.abs(a - b).max(axis=2)
    bands = []
    for y in range(0, h, 80):
        s = d[y:y + 80]
        bands.append((float(s.mean()), float(100.0 * (s > 32).mean()), y // 2))
    bands.sort(reverse=True)
    return {
        "tag": tag, "w": w, "h": h,
        "size_delta": [dw, dh],
        "mean": float(d.mean()),
        "p32": float(100.0 * (d > 32).mean()),
        "p64": float(100.0 * (d > 64).mean()),
        "worst": [{"y": y, "mean": round(m, 2), "p32": round(p, 2)} for m, p, y in bands[:5]],
    }


def main():
    want = sys.argv[1:]
    meta = json.load(open(os.path.join(REFS, "_meta.json"), encoding="utf-8"))
    idx = json.load(open(os.path.join(ROOT, "site", "assets", "pages", "_index.json"),
                         encoding="utf-8"))
    order = [p["id"] for p in sorted(idx, key=lambda x: x.get("order", 0))]
    tags = want or order

    # 累積模式：一次 tool call 的牆鐘上限約 5 分鐘，34 頁跑不完會被外部殺掉，
    # 所以支援分塊跑 —— 每次把結果併進 _qa/qa_report.json（同 tag 以本次為準），
    # 這樣即使中途被打斷，已完成的頁面也不會白跑。QA_RESET=1 可清空重來。
    rj = os.path.join(QA, "qa_report.json")
    prev = {}
    if not os.environ.get("QA_RESET") and os.path.exists(rj):
        try:
            for r in json.load(open(rj, encoding="utf-8")):
                prev[r["tag"]] = r
        except (ValueError, KeyError, TypeError):
            prev = {}

    def dump():
        merged = dict(prev)
        for r in results:
            merged[r["tag"]] = r
        out = sorted(merged.values(), key=lambda r: -r["p32"])
        json.dump(out, open(rj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return out

    results = []
    t0 = time.time()
    # 每次用唯一檔名，完全不刪檔 —— 沙箱的刪除會走系統回收站，
    # 而它的狀態檔本身可能損壞（SAFE_DELETE_BULK_GUARD_ERROR），
    # 一旦刪除失敗就會讓整輪 QA 掛掉。唯一檔名天生保證「檔案存在＝這次截的」。
    run_id = time.strftime("%H%M%S")
    for i, tag in enumerate(tags):
        rp = os.path.join(REFS, tag + ".png")
        if not os.path.exists(rp):
            print("[%2d/%2d] %-12s 跳过：无参考图" % (i + 1, len(tags), tag), flush=True)
            continue
        S = float(meta.get(tag, {}).get("S") or 2.0)
        ref = Image.open(rp)
        W = int(round(ref.size[0] / S))
        H = int(round(ref.size[1] / S))
        sp = os.path.join(SHOTS, "q_%s.%s.png" % (tag, run_id))
        # 截图前后各记一行：Chrome 峰值只出现在 shot() 内部，若死机就落在这一对之间
        m0 = _mem()
        mon("开始 %-12s css=%dx%d S=%.3f 内存占用=%.1f%% 可用=%.1fGB(页面文件%.1fGB)"
            % (tag, W, H, S, m0[0], m0[1], m0[2]))
        t1 = time.time()
        shot(tag, W, H, sp, "%.4f" % S, 12000)
        m1 = _mem()
        mon("结束 %-12s 用时=%.1fs 内存占用=%.1f%% 可用=%.1fGB(页面文件%.1fGB)"
            % (tag, time.time() - t1, m1[0], m1[1], m1[2]))
        if not os.path.exists(sp):
            print("[%2d/%2d] %-12s 截图失败" % (i + 1, len(tags), tag), flush=True)
            continue
        r = compare(tag, rp, sp)
        r["S"] = S
        r["css"] = [W, H]
        r["secs"] = round(time.time() - t0, 1)
        results.append(r)
        print("[%2d/%2d] %-12s S=%.3f %5dx%-6d 均值=%6.2f  >32=%5.2f%%  >64=%5.2f%%  最差带 y=%s"
              % (i + 1, len(tags), tag, S, W, H, r["mean"], r["p32"], r["p64"],
                 r["worst"][0]["y"] if r["worst"] else "-"), flush=True)
        dump()

    results = dump()
    missing = [t for t in order if t not in {r["tag"] for r in results}]
    lines = ["# 全站 1:1 像素校验报告  (本次 %d 页 / 累计 %d/%d 页，耗时 %.0fs)"
             % (len(tags), len(results), len(order), time.time() - t0),
             "",
             "%-12s %6s %10s %8s %8s %8s  %s" % ("页面", "S", "尺寸", "均值", ">32%", ">64%", "最差条带"),
             "-" * 96]
    for r in results:
        w0 = r["worst"][0] if r["worst"] else {"y": 0, "p32": 0}
        lines.append("%-12s %6.3f %5dx%-5d %8.2f %8.2f %8.2f  y=%s(>32=%.1f%%)"
                     % (r["tag"], r["S"], r["css"][0], r["css"][1], r["mean"], r["p32"], r["p64"],
                        w0["y"], w0["p32"]))
    if results:
        lines += ["", "平均: 均值=%.2f  >32=%.2f%%  >64=%.2f%%" %
                  (sum(r["mean"] for r in results) / len(results),
                   sum(r["p32"] for r in results) / len(results),
                   sum(r["p64"] for r in results) / len(results))]
    if missing:
        lines += ["", "尚未校验(%d): %s" % (len(missing), " ".join(missing))]
    txt = "\n".join(lines)
    open(os.path.join(QA, "qa_report.txt"), "w", encoding="utf-8").write(txt)
    print("\n" + txt)


if __name__ == "__main__":
    main()
