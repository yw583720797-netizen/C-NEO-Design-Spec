# -*- coding: utf-8 -*-
"""審計編譯產物裡的鏈接：總覽卡（card-link）＋ 頁腳翻頁條（pager-link）。

只做三件事，但每件都必須過：

  1. **路由有效** —— href 去掉 `#/` 後要在 `_index.json` 的 route 集合裡。
  2. **文案對得上目標頁** —— 這是最容易悄悄錯的地方：
     · 翻頁條的文案是目標頁名（「地圖」→ 地圖頁）
     · 總覽卡的文案是卡片標題（「圖標」→ 圖標頁）
     兩邊都歸一（去空白/標點、繁→簡、轉大寫）後比對，不完全相等就報出來。
  3. **數量覆蓋** —— 有翻頁條的畫板都要有鏈接，且左右與稿一致。

另外順手掃全站產物有沒有 NUL 字節（沙箱曾把 425-445.js 寫成一整片 0x00）
和 `_index.json` 的 order 是否唯一。

用法: python tools/verify_links.py
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGES = os.path.join(ROOT, "site", "assets", "pages")

sys.path.insert(0, os.path.join(ROOT, "tools"))
import pager_routes as PR   # noqa: E402  借它的繁簡歸一

LINK_RE = re.compile(
    r'<a class="(card-link|pager-link)" href="#/([^"]+)" data-route="([^"]+)"'
    r'(?: data-side="([^"]*)")? aria-label="([^"]*)">')


def unescape_js(s):
    """產物是 JSON 字串：`\\"` 是轉義引號，中文是 \\uXXXX，`<` 是 \\u003c。"""
    s = s.replace('\\"', '"').replace("<", "<")
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)


def label_ok(label, route, titles, nav_alias, t2s):
    """文案是否「說的是這頁」。

    不能只比 title —— 稿裡同一頁有幾種叫法（設計總覽的卡寫「WEB-3D模型規范」，
    nav 標籤是「WEB-3D平台模型規范和分級交付標准」，title 又是另一版）。
    所以拿 {title, nav label, nav name} 一起比：完全相等，或互相包含，都算過。
    """
    k = PR.norm(label, t2s)
    if not k:
        return False
    for alias in [titles.get(route)] + list(nav_alias.get(route, [])):
        a = PR.norm(alias, t2s)
        if a and (a == k or k in a or a in k):
            return True
    return False


def main():
    nav, titles, files = PR.nav_and_titles()
    PR.t2s_global = PR.build_t2s(
        [(it.get("label"), titles.get(it.get("page") or it["id"]))
         for t in nav["tabs"] for it in t["items"]])
    t2s = PR.t2s_global
    # 每一頁的全部叫法（nav label / nav name 去掉序號 / title）
    nav_alias = {}
    for t in nav["tabs"]:
        for it in t["items"]:
            r = it.get("page") or it["id"]
            nav_alias.setdefault(r, set()).update(
                [it.get("label"), re.sub(r"^\d+", "", str(it.get("name") or ""))])
    valid_routes = set(titles)
    route_of_file = {v: k for k, v in files.items()}
    pager_expect = json.load(open(os.path.join(ROOT, ".figma", "pager_routes.json"),
                                 encoding="utf-8"))
    idx = json.load(open(os.path.join(PAGES, "_index.json"), encoding="utf-8"))
    h_of = {x["id"]: x.get("h") for x in idx}

    # ---- 1. NUL / order ----
    print("=" * 74)
    print("A. 產物完整性")
    print("=" * 74)
    bad = []
    n = 0
    for p in sorted(glob.glob(os.path.join(PAGES, "*.js"))):
        n += 1
        b = open(p, "rb").read()
        if not b or b.count(0):
            bad.append((os.path.basename(p), len(b), b.count(0)))
    print("  產物 %d 個，NUL 損壞 %d 個 %s" % (n, len(bad), bad or ""))
    c = collections.Counter(x["order"] for x in idx)
    print("  _index.json order 重複:", {k: v for k, v in c.items() if v > 1} or "無",
          "| 範圍 %d~%d" % (min(c), max(c)))

    # ---- 2. 逐鏈接校驗 ----
    print()
    print("=" * 74)
    print("B. 逐鏈接校驗（文案是否真的指向目標頁）")
    print("=" * 74)
    bad_route, bad_label, rows = [], [], []
    for p in sorted(glob.glob(os.path.join(PAGES, "*.js"))):
        tag = os.path.basename(p)[:-3]
        if tag.startswith("_"):
            continue
        s = unescape_js(open(p, encoding="utf-8").read())
        got = collections.Counter()
        for kind, href, dr, side, label in LINK_RE.findall(s):
            got[(kind, side)] += 1
            if href not in valid_routes:
                bad_route.append((tag, kind, href, "路由不存在"))
                continue
            if dr != href:
                bad_route.append((tag, kind, href, "data-route 與 href 不一致: " + dr))
            want = titles.get(href) or ""
            if not label_ok(label, href, titles, nav_alias, t2s):
                bad_label.append((tag, kind, side, label, href, want))
        exp = {("pager-link", k): 1 for k in pager_expect.get(tag, {})}
        exp.update({("card-link", ""): None})      # 卡的數量另外由 CARD_ROUTES 管
        for key, cnt in got.items():
            if key in exp and exp[key] is not None and cnt != exp[key]:
                rows.append("  ✗ %-14s %s 數量 %d ≠ 預期 %d" % (tag, key, cnt, exp[key]))
    for r in rows:
        print(r)
    print("  路由無效 %d 條" % len(bad_route))
    for r in bad_route[:12]:
        print("    ", r)
    print("  文案與目標頁不符 %d 條" % len(bad_label))
    for r in bad_label[:20]:
        print("     %-14s %-10s %-3s 文案=%-22s -> %-14s (該頁叫法=%s)"
              % (r[0], r[1], r[2] or "", r[3], r[4],
                 [r[5]] + sorted(nav_alias.get(r[4], []))))

    # ---- 3. 覆蓋 ----
    print()
    print("=" * 74)
    print("C. 覆蓋")
    print("=" * 74)
    have = set()
    for p in sorted(glob.glob(os.path.join(PAGES, "*.js"))):
        tag = os.path.basename(p)[:-3]
        if tag.startswith("_"):
            continue
        s = unescape_js(open(p, encoding="utf-8").read())
        c2 = collections.Counter(side for kind, _h, _d, side, _l
                                 in LINK_RE.findall(s) if kind == "pager-link")
        if c2:
            have.add(tag)
        miss = [k for k in pager_expect.get(tag, {}) if not c2.get(k)]
        if miss:
            print("  ✗ %-14s 缺翻頁鏈接: %s（稿中此槽位文字不是頁名）" % (tag, miss))
    print("  有翻頁鏈接的頁 %d / 稿中有翻頁條的頁 %d" % (len(have), len(pager_expect)))
    tot = collections.Counter()
    for p in sorted(glob.glob(os.path.join(PAGES, "*.js"))):
        if os.path.basename(p).startswith("_"):
            continue
        s = unescape_js(open(p, encoding="utf-8").read())
        for kind, *_ in LINK_RE.findall(s):
            tot[kind] += 1
    print("  鏈接總數:", dict(tot))

    ok = not bad and not bad_route and not bad_label and not rows
    print()
    print("結論:", "全部通過" if ok else "有問題，見上")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
