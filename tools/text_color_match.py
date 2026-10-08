# -*- coding: utf-8 -*-
"""按「文本內容」逐條對齊：設計稿可見 TEXT 的顏色 vs 編譯產物同文本的 color。

用於回答「正文顏色是不是都一樣了」——種類對齊 ≠ 逐條對齊。

用法: python tools/text_color_match.py [tag ...]
"""
import collections
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
# 可用 CNEO_PAGES_DIR 指向別的產物目錄（例如 _backup/pages_before_colorfix）做回歸對照
PAGES = os.environ.get("CNEO_PAGES_DIR") or os.path.join(ROOT, "site", "assets", "pages")

SHELL_NAMES = {"菜单栏", "header", "遮罩", "banner组合"}


def rgba(f):
    c = f.get("color") or {}
    r, g, b = [int(round(255 * c.get(k, 0))) for k in "rgb"]
    a = float(c.get("a", 1))
    op = f.get("opacity", 1)
    a *= 1 if op is None else float(op)
    return ("#%02X%02X%02X" % (r, g, b)) if a >= 0.999 else "rgba(%d,%d,%d,%s)" % (r, g, b, round(a, 3))


def norm(t):
    """比對用的歸一化：去空白、統一 CJK 空格。"""
    return re.sub(r"\s+", "", t or "")


def design_map(tag):
    """可見（且非外殼子樹）TEXT -> 顏色。同文本多色時回傳 list。"""
    d = json.load(open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    out = collections.defaultdict(list)

    def walk(n, in_shell=False):
        sh = in_shell or (n.get("name") in SHELL_NAMES)
        if n.get("visible") is False:
            return
        if n.get("type") == "TEXT" and not sh:
            t = norm(n.get("characters"))
            if t:
                fills = [f for f in (n.get("fills") or []) if isinstance(f, dict)]
                solid = [f for f in fills if f.get("type") == "SOLID"]
                out[t].append(rgba(solid[0]) if solid else "<NON-SOLID>")
        for k in n.get("children") or []:
            walk(k, sh)

    walk(doc)
    return out


def prod_map(tag):
    p = os.path.join(PAGES, tag + ".js")
    s = open(p, encoding="utf-8").read()
    s = (s.replace("\\u003c", "<").replace("\\u003e", ">")
          .replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t"))
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    out = collections.defaultdict(list)
    for m in re.finditer(r'<div class="t" style="([^"]*)"[^>]*>(.*?)</div>', s, re.S):
        css, body = m.group(1), m.group(2)
        c = re.search(r"(?:^|;)color:([^;]+)", css)
        txt = re.sub(r"<[^>]+>", "", body)
        txt = (txt.replace("&amp;", "&").replace("&lt;", "<")
                  .replace("&gt;", ">").replace("&quot;", '"'))
        t = norm(txt)
        if t:
            out[t].append(c.group(1) if c else "<NO-COLOR>")
    return out


def main():
    tags = sys.argv[1:]
    if not tags:
        tags = sorted(f[:-5] for f in os.listdir(FRAMES) if f.endswith(".json"))
    conf = collections.Counter()      # (設計稿色, 產物色) -> 次數
    miss = []                          # 稿有、產物無
    perpage = collections.Counter()    # 每頁不一致條數
    for tag in tags:
        dm = design_map(tag)
        pm = prod_map(tag)
        for t, cols in dm.items():
            got = pm.get(t)
            if not got:
                miss.append((tag, cols[0], t))
                continue
            for c0 in cols:
                for c1 in got:
                    conf[(c0, c1)] += 1
                    if c0 != c1:
                        perpage[tag] += 1
    print("=" * 78)
    print("產物目錄：%s" % PAGES)
    print("=" * 78)
    bad = [(k, v) for k, v in conf.items() if k[0] != k[1]]
    ok = sum(v for k, v in conf.items() if k[0] == k[1])
    for (a, b), n in sorted(bad, key=lambda kv: -kv[1])[:15]:
        print("  稿 %-22s → 產物 %-22s  %5d 次" % (a, b, n))
    print("  ── 顏色一致 %d 條 / 不一致 %d 條 （不一致率 %.2f%%）"
          % (ok, sum(v for _, v in bad),
             100.0 * sum(v for _, v in bad) / max(1, ok + sum(v for _, v in bad))))
    if perpage:
        print()
        print("  錯色最多的頁面（前 12）:")
        for t, n in perpage.most_common(12):
            print("    %-14s %4d 條" % (t, n))
    print()
    print("=" * 78)
    print("稿可見但產物裡找不到對應文本（%d 條，前 25）" % len(miss))
    print("=" * 78)
    bypage = collections.Counter(t for t, _, _ in miss)
    for t, n in bypage.most_common(12):
        print("  %-14s %3d 條" % (t, n))
    print()
    for tag, c, t in miss[:25]:
        print("  [%s] %-10s %s" % (tag, c, t[:56]))


if __name__ == "__main__":
    main()
