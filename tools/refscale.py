# -*- coding: utf-8 -*-
"""參考圖倍率的**唯一來源**：一律讀 `.figma/refs/pages/_meta.json`。

為什麼要專門開一個檔：倍率以前是用 `參考圖寬 / 1920` 反推的，而 Figma 對超大圖
有兩條硬上限 —— **邊長 16384** 與**總像素 2^25 = 33554432**，任一超限就把整張圖
**均勻縮小**到上限內。此時回傳寬度 ≠ `設計寬 × 請求倍率`，拿它反推的 S 必然**偏大**；
再用偏大的 S 截圖，內容就比參考圖大 ε，長頁出現 `dy ≈ ε·y` 的假位移
（實測 ε≈0.019%、y=15000px ⇒ 2.8 css px，足以讓長頁 MAE 虛高 39%）。

正解：**自己指定倍率**（落在兩條上限之下就恆被原樣採納），把實際倍率寫進 meta；
所有工具都從 meta 讀。參見 `calib_scale.py`（量偏差）與 `reexport_refs.py`（重導）。

用法：
    import refscale
    S = refscale.ref_scale(tag, ref)
    W, H = refscale.css_size(tag, ref, S)
"""
import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
META = os.path.join(REFS, "_meta.json")
_CACHE = {}


def meta():
    if not _CACHE:
        try:
            _CACHE.update(json.load(open(META, encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return _CACHE


def ref_scale(tag, ref=None):
    """該頁參考圖的縮放比。ref 只作最後的兜底（舊圖沒有 meta 時）。"""
    v = meta().get(tag) or {}
    if v.get("S"):
        return float(v["S"])
    return (ref.size[0] / 1920.0) if ref is not None else 2.0


def css_size(tag, ref, S):
    """截圖用的 css 尺寸（視窗大小）。

    優先序：
      1. `_meta.json` 的**設計尺寸**（等於頁面自己渲染出來的 `--page-w/--page-h`）；
      2. 退路才用 `round(參考圖寬 / S)` 反推。

    **為什麼不能用反推**：Figma 匯出時對某一軸會「向上取整」，實測 34 頁裡有 16 頁
    各溢出 1px —— 反推就變成 1921×15182（設計是 1920×15181），而 `.stage` 是
    `margin:0 auto` 居中的：視窗比版面寬 1px，整個版面就被推成半像素偏移，全頁抗鋸齒
    一起變糊（實測 1122-538 的 >32 從 1.34% 漲到 1.76%、1957-36276 從 1.21% 漲到 1.68%）。
    取 `floor` 而不取 `round`：萬一設計寬真帶小數（如 1920.6），floor 讓版面**溢出**
    視窗 —— 居中不會產生空隙，偏移恆為 0；round 反而會留出 0.2px 的居中偏移。
    參考圖多出的那 1px 交給比對端按最小公共區域裁掉。
    """
    import math
    v = meta().get(tag) or {}
    dw, dh = v.get("designW"), v.get("designH")
    if not dw:
        dw = ref.size[0] / S
    if not dh:
        dh = ref.size[1] / S
    return int(math.floor(dw)), int(math.floor(dh))
