# -*- coding: utf-8 -*-
"""掃全站「同頁同組件實例」的文字樣式分歧，並對帳 .figma/style_fixes.json。

用法: python verify_style_fixes.py [--all] [--fixes <.json>]

為什麼需要它
------------
Figma 的組件實例可以單獨覆蓋樣式（字號/行距/顏色…），而 REST 回傳裡
**看不出「這是覆蓋」** —— 每個實例回來的都是一份完整的 style，沒有
`isOverride` 之類的標記。設計稿裡難免留下改到一半的殘留，表現為
「同一組卡片裡有一張標題或正文跟別人不一樣」，肉眼要一頁一頁看才找得到。

唯一能自動發現的信號是**同頁內、同一個「組件內節點」展開出來的實例，
樣式應該一致**：

    id 形如  I2597:9019;2153:8481
             └ 實例 id ┘ └ 組件內節點 id ┘

分號後面那截才是組件裡的節點身份；同一頁裡它相同的實例，共享同一份
組件樣式，除非有人在實例上覆蓋過。所以「同頁同組件節點、樣式卻不同」
就是把覆蓋揪出來的判據。

它和 compile_pages.py 的關係
----------------------------
`compile_pages.py` 的 `load()` 會讀 `.figma/style_fixes.json` 把確認要
還原的實例改回去。本工具只**報告**，不改任何東西，並把每一條分歧標上
「已入修正表 / 未處理」，方便決定要不要補進表裡。

退出碼：有「未入表的分歧」時為 1（可接進 CI），否則 0。
"""
import collections
import glob
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".figma", "raw", "frames")
DEFAULT_FIXES = os.path.join(ROOT, ".figma", "style_fixes.json")

# 至少要有這麼多實例，多數派才算「組件預設」——2 個實例時無從判斷誰是對的。
MIN_INSTANCES = 3


def hexc(c):
    return "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in (c["r"], c["g"], c["b"]))


def sig(node):
    st = node.get("style") or {}
    color = "-"
    for f in node.get("fills") or []:
        if isinstance(f, dict) and f.get("visible") is not False and f.get("type") == "SOLID":
            color = hexc(f["color"])
            break
    return (st.get("fontFamily"), st.get("fontPostScriptName"), st.get("fontWeight"),
            st.get("fontSize"), st.get("lineHeightPx"), st.get("letterSpacing"), color)


def load_fixes(path):
    try:
        raw = json.load(io.open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def scan_page(path):
    """回傳 [(組件內節點 id, 多數派樣式, {樣式: [(節點 id, 文本)]})]。"""
    d = json.load(io.open(path, encoding="utf-8"))
    root = list(d["nodes"].values())[0]["document"]
    groups = collections.defaultdict(list)

    def walk(n):
        if n.get("type") == "TEXT":
            nid = n.get("id") or ""
            if ";" in nid:
                groups[nid.split(";", 1)[1]].append(
                    (nid, (n.get("characters") or "").replace("\n", "/")[:18], sig(n)))
        for k in n.get("children") or []:
            walk(k)

    walk(root)
    out = []
    for comp, items in groups.items():
        sigs = collections.defaultdict(list)
        for nid, txt, s in items:
            sigs[s].append((nid, txt))
        if len(sigs) < 2:
            continue
        major = max(sigs.values(), key=len)
        out.append((comp, len(items), major[0] if major else None,
                    sorted(sigs.items(), key=lambda kv: -len(kv[1]))))
    return out


def main():
    args = sys.argv[1:]
    show_all = "--all" in args
    fixes_path = DEFAULT_FIXES
    if "--fixes" in args:
        fixes_path = args[args.index("--fixes") + 1]
    fixes = load_fixes(fixes_path)
    minimum = 0 if show_all else MIN_INSTANCES

    total = 0
    covered = 0
    unhandled = 0
    for p in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        tag = os.path.basename(p)[:-5]
        for comp, n_inst, _major_sig, sigs in scan_page(p):
            if n_inst < minimum:
                continue
            # 注意 sigs 是 [(style, [(id, text)]), …]；要取的是 style 本身，
            # 早先漏了 [0]，拿到 (style, list) 整元組再跟 style 比，恆不相等，
            # 三個樣式全被標成「少數」。
            major = max(sigs, key=lambda kv: len(kv[1]))[0]
            minor = [(s, v) for s, v in sigs if s != major]
            if not minor:
                continue
            total += 1
            print("=== %s   組件內節點 %s   %d 個實例 / %d 種樣式"
                  % (tag, comp, n_inst, len(sigs)))
            for s, v in sigs:
                mark = "" if s == major else "   ← 少數"
                print("    size=%-6s lh=%-6s wt=%-4s color=%-9s %2d 個%s"
                      % (s[3], s[4], s[2], s[6], len(v), mark))
                for nid, txt in v[:3]:
                    in_fix = "  [已在修正表]" if nid in fixes else ""
                    print("        %-28s %s%s" % (nid, txt, in_fix))
            done = all(nid in fixes for _, v in minor for nid, _ in v)
            if done:
                covered += 1
                print("    -> 少數派全部已入修正表")
            else:
                unhandled += 1
                print("    -> **有未入修正表的少數派**")
            print()

    print("分歧「頁 × 組件節點」共 %d 處：已入表 %d，未處理 %d" % (total, covered, unhandled))
    print("修正表: %s（%d 條）" % (os.path.relpath(fixes_path, ROOT), len(fixes)))
    if unhandled:
        print("結論: 有未處理的分歧 —— 要嘛補進修正表，要嘛確認那是設計上有意的變體。")
    else:
        print("結論: 全部已對帳。")
    return 1 if unhandled else 0


if __name__ == "__main__":
    sys.exit(main())
