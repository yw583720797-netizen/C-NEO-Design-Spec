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
import refscale          # noqa: E402  倍率與視窗尺寸的唯一來源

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
    refi = Image.open(ref_path)
    # 參考圖有透明像素（Figma 匯出會在右/下留 1px 透明邊；圓角幀的四個角也是）。
    # 轉成 RGB 後那些像素變黑，會被當成「255 級的差異」白送一筆誤差。
    # 透明 = 設計稿未指定 → 不該計分。
    has_a = refi.mode in ("RGBA", "LA") or \
        (refi.mode == "P" and "transparency" in refi.info)
    ref = refi.convert("RGB")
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
    mask = None
    nskip = 0
    if has_a:
        al = np.asarray(refi.convert("RGBA").crop((0, 0, w, h)), np.uint8)[:, :, 3]
        mask = al >= 250
        nskip = int(mask.size - mask.sum())
    if mask is not None and nskip:
        print("   · 忽略参考图透明像素 %d（%.3f%%）" % (nskip, 100.0 * nskip / mask.size),
              flush=True)

    def sc(x, m=None):
        v = x if m is None else x[m]
        if v.size == 0:
            return 0.0, 0.0, 0.0
        return (float(v.mean()), float(100.0 * (v > 32).mean()),
                float(100.0 * (v > 64).mean()))

    m_all = None if (mask is None or not nskip) else mask
    mean0, p32_0, p64_0 = sc(d, m_all)
    bands = []
    for y in range(0, h, 80):
        s = d[y:y + 80]
        sm = None if m_all is None else m_all[y:y + 80]
        bm, bp32, _ = sc(s, sm)
        bands.append((bm, bp32, y // 2))
    bands.sort(reverse=True)
    return {
        "tag": tag, "w": w, "h": h,
        "size_delta": [dw, dh],
        "masked": nskip,
        "mean": mean0,
        "p32": p32_0,
        "p64": p64_0,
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
        # 視窗尺寸取**設計尺寸**（見 refscale.css_size 的註釋）：用 `round(參考圖寬/S)`
        # 反推會得到 1921 這種比版面寬 1px 的值，而 `.stage` 是 `margin:0 auto` 居中 ——
        # 視窗多 1px 就讓整頁落到半像素上、全頁一起變糊。
        W, H = refscale.css_size(tag, ref, S)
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
        # 畫布必須恰好等於 `round(設計×S)`。這是「截圖器有沒有把佈局視口釘住」的
        # 唯一可靠守衛：一旦視口飄了，站點的 `applyFit()` 就會把整頁 zoom 一下，
        # 讀數整體漂移（實測同一頁畫布 2966/3009/3010/3011 四種、>32 在 2.5%~10.3% 跳）。
        # 以前沒有這道檢查，所以「某一輪突然變差」只能靠人記得比對。
        cur_sz = Image.open(sp).size
        exp_sz = (round(W * S), round(H * S))
        if cur_sz != exp_sz:
            print("   ! 畫布 %dx%d != 期望 %dx%d（截圖器沒釘住視口，讀數不可信）"
                  % (cur_sz[0], cur_sz[1], exp_sz[0], exp_sz[1]), flush=True)
        r = compare(tag, rp, sp)
        r["S"] = S
        r["css"] = [W, H]
        r["canvas"] = [cur_sz[0], cur_sz[1]]
        r["canvas_ok"] = list(cur_sz) == list(exp_sz)
        r["secs"] = round(time.time() - t0, 1)
        results.append(r)
        print("[%2d/%2d] %-12s S=%.3f %5dx%-6d %s 均值=%6.2f  >32=%5.2f%%  >64=%5.2f%%  最差带 y=%s"
              % (i + 1, len(tags), tag, S, W, H, "畫布OK" if r["canvas_ok"] else "畫布偏!",
                 r["mean"], r["p32"], r["p64"],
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
    bad_canvas = [r["tag"] for r in results
                  if r.get("canvas_ok") is False]
    if bad_canvas:
        lines += ["", "畫布不等於 round(設計×S) 的頁（%d）：%s"
                  % (len(bad_canvas), " ".join(bad_canvas))]
    if missing:
        lines += ["", "尚未校验(%d): %s" % (len(missing), " ".join(missing))]
    txt = "\n".join(lines)
    open(os.path.join(QA, "qa_report.txt"), "w", encoding="utf-8").write(txt)
    print("\n" + txt)


if __name__ == "__main__":
    main()
