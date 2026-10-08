# -*- coding: utf-8 -*-
"""逐頁比對：設計稿 TEXT 節點 vs 編譯產物文本 div，找出「沒被渲染的文字」。

思路：兩邊都抽 characters（去掉首尾空白），做集合差。
輸出每頁：設計稿 TEXT 數（可見/隱藏）、產物文本 div 數、未命中的文字樣本。

用法: python tools/text_coverage.py [tag ...]
"""
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
PAGES = os.path.join(ROOT, "site", "assets", "pages")


def design_texts(tag):
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    vis, hid = [], []
    skipped_parent = []

    def walk(n):
        v = n.get("visible")
        if n.get("type") == "TEXT":
            t = (n.get("characters") or "").strip()
            if t:
                (hid if v is False else vis).append((t, n.get("name") or ""))
            return
        if v is False:
            # 整棵子樹都不繪製：統計其下文本
            stack = [n]
            while stack:
                m = stack.pop()
                if m.get("type") == "TEXT":
                    t = (m.get("characters") or "").strip()
                    if t:
                        hid.append((t, m.get("name") or ""))
                stack.extend(m.get("children") or [])
            return
        for k in n.get("children") or []:
            walk(k)

    walk(doc)
    return vis, hid


def prod_texts(tag):
    """產物 JS 裡的 HTML 是 JSON 轉義過的（\\u003cdiv class=\\"t\\"），先還原再抽。"""
    p = os.path.join(PAGES, tag + ".js")
    if not os.path.exists(p):
        return []
    s = open(p, encoding="utf-8").read()
    s = (s.replace("\\u003c", "<").replace("\\u003e", ">")
          .replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t"))
    # 其餘非 ASCII 仍是 \uXXXX 轉義，一併還原
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    out = []
    for m in re.finditer(r'<div class="t"[^>]*>(.*?)</div>', s, re.S):
        txt = re.sub(r"<[^>]+>", "", m.group(1))
        txt = (txt.replace("&amp;", "&").replace("&lt;", "<")
                  .replace("&gt;", ">").replace("&quot;", '"'))
        out.append(txt.strip())
    return out


def main():
    tags = sys.argv[1:]
    if not tags:
        tags = sorted(f[:-5] for f in os.listdir(FRAMES) if f.endswith(".json"))
    tot_v = tot_h = tot_p = 0
    for tag in tags:
        vis, hid = design_texts(tag)
        prod = prod_texts(tag)
        tot_v += len(vis)
        tot_h += len(hid)
        tot_p += len(prod)
        pset = set(prod)
        # 產物裡的文本可能被 run 拆成 span，這裡做「包含」匹配
        joined = "\n".join(prod)
        miss = [t for t, _ in vis if t not in pset and t not in joined]
        print("=" * 78)
        print("%-14s 稿可見TEXT=%-5d 稿隱藏TEXT=%-5d 產物文本div=%-5d 未命中=%d"
              % (tag, len(vis), len(hid), len(prod), len(miss)))
        if miss:
            for t, nm in [(t, n) for t, n in vis if t in miss[:12]][:8]:
                print("    ✗ [%s] %s" % (nm[:14], t[:52]))
    print("=" * 78)
    print("合計：可見 %d / 隱藏 %d / 產物 %d" % (tot_v, tot_h, tot_p))


if __name__ == "__main__":
    main()
