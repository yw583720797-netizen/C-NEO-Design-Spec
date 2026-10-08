# -*- coding: utf-8 -*-
"""校驗「側欄二級菜單 ↔ 頁內小節標題」的對應關係（滾動聯動用）。

滾動聯動要靠「子項標籤 → 頁面裡那個小節標題節點」的映射。
標籤來自 Figma 的「菜單/设计」「菜單/模式」組件，小節標題是畫板裡真正的
標題文字節點（編譯成產物裡的 <div class="t">）。兩邊是各自維護的，
所以每次加頁 / 改頁名之後都應該跑一遍這個腳本。

用法: python verify_spy.py [--full]

輸出：
  · 每個頁面的子項標籤 → 命中節點（top / left / font-size / 顏色）
  · 多義命中（同一段文字在頁面裡出現多次）
  · 未命中（標籤在頁面裡找不到對應標題）
  · 標題被判為「非標題」的（font-size < 20，多半是命中了正文裡的同名字）
"""
import io
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGES = os.path.join(ROOT, "site", "assets", "pages")
NAV = os.path.join(PAGES, "_nav.js")

# 手寫頁（顏色系統）沒有可解析的產物，用小節錨點代替
COLOR_MAP = {"設計原則": "#anchor-palette", "色板": "#anchor-palette-top"}

T_RE = re.compile(r'<div class="t" style="([^"]*)"[^>]*>(.*?)</div>', re.S)


def style_of(s):
    d = {}
    for k, v in re.findall(r"([a-z-]+):([^;]+);?", s):
        d[k.strip()] = v.strip()
    return d


def texts_of(tag):
    """讀產物，取出全部文字節點 (text, left, top, font-size, color)。"""
    p = os.path.join(PAGES, tag + ".js")
    if not os.path.exists(p):
        return None
    raw = open(p, encoding="utf-8").read()
    i = raw.index("=", raw.index("CNEO_PAGES["))
    body = json.loads(raw[i + 1:].rstrip().rstrip(";")).get("body", "")
    out = []
    for st, txt in T_RE.findall(body):
        s = style_of(st)
        out.append({
            "text": re.sub(r"\s+", "", txt),
            "raw": txt,
            "left": float(s.get("left", "0").replace("px", "") or 0),
            "top": float(s.get("top", "0").replace("px", "") or 0),
            "fs": float(s.get("font-size", "0").replace("px", "") or 0),
            "color": s.get("color", ""),
        })
    return out


def load_nav():
    raw = open(NAV, encoding="utf-8").read()
    return json.loads(raw[raw.index("{"):raw.rindex("}") + 1])


def main():
    full = "--full" in sys.argv
    nav = load_nav()
    tot_lab = tot_ok = tot_multi = tot_none = tot_low = 0
    bad = []

    for tab in nav["tabs"]:
        for item in tab["items"]:
            kids = item.get("children") or []
            if not kids:
                continue
            tag = item["page"]
            print("\n=== [%s] %s  (%s)  %d 個小節"
                  % (tab["key"], item["label"], tag, len(kids)))
            if tag == "color":
                for k in kids:
                    print("    %-24s -> %s" % (k, COLOR_MAP.get(k, "?")))
                    tot_lab += 1
                    tot_ok += 1
                continue
            nodes = texts_of(tag)
            if nodes is None:
                print("    !! 沒有產物檔案")
                bad.append((tag, "no-artifact"))
                continue
            for k in kids:
                key = re.sub(r"\s+", "", k)
                hits = [n for n in nodes if n["text"] == key]
                tot_lab += 1
                if not hits:
                    tot_none += 1
                    print("    %-26s !! 未命中" % k)
                    bad.append((tag + "/" + k, "未命中"))
                    continue
                head = [h for h in hits if h["fs"] >= 20]
                pick = (head or hits)[0]
                flag = ""
                if len(hits) > 1:
                    tot_multi += 1
                    flag += "  [多義 x%d]" % len(hits)
                if pick["fs"] < 20:
                    tot_low += 1
                    flag += "  [非標題 fs=%g]" % pick["fs"]
                else:
                    tot_ok += 1
                if flag:
                    bad.append((tag + "/" + k, flag.strip()))
                if full or flag:
                    print("    %-26s -> top=%-7g fs=%-5g %s%s"
                          % (k, pick["top"], pick["fs"], pick["color"], flag))

    print("\n" + "=" * 66)
    print("子項標籤 %d 個：乾淨命中 %d / 未命中 %d / 多義或非標題 %d"
          % (tot_lab, tot_ok, tot_none, tot_multi + tot_low))
    if bad:
        print("有疑慮的條目：")
        for b in bad:
            print("   -", b[0], b[1])
    else:
        print("全部標籤都能乾淨對應到一個頁內小節標題。")


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
