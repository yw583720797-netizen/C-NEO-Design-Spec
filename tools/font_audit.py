# -*- coding: utf-8 -*-
"""font_audit.py —— 設計稿的字號/行高/字重組合 vs 站點 token 表。

動機：`hotspot.py` 顯示全站誤差熱點幾乎全在 TEXT 上，密度 75~97；
再往下查，根因往往不是字重或顏色（墨量比 0.98~1.00 很準），而是
**行高差幾 px** —— 單行看不出，多行就會整段累積位移（1080-282 的 banner
副標題：稿 19/28.5，站上 `--t-intro` 寫死 19/32，第 5 行就偏了 16px）。

本工具把設計稿裡所有 TEXT 的 (fontSize, lineHeightPx, fontWeight, family)
按出現次數列出來，並與 `tokens.css` 的 `--t-*` 表逐條對照，指出不一致。

用法:
  python tools/font_audit.py            # 全站聚合
  python tools/font_audit.py --tag 1080-282
"""
import collections
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
TOKENS = os.path.join(ROOT, "site", "assets", "css", "tokens.css")


def tokens():
    """解析 --t-xxx: <weight> <size>px/<lh>px <family>; 得到 {(size,lh,weight)}"""
    if not os.path.exists(TOKENS):
        return {}
    s = open(TOKENS, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"--(t-[\w-]+)\s*:\s*(\d{3})\s+([\d.]+)px\s*/\s*([\d.]+)px", s):
        out[m.group(1)] = (float(m.group(3)), float(m.group(4)), int(m.group(2)))
    return out


def scan(tag=None):
    rows = collections.Counter()
    pages = collections.defaultdict(set)
    samples = {}
    names = [tag + ".json"] if tag else sorted(
        f for f in os.listdir(FRAMES) if f.endswith(".json"))
    for fn in names:
        t = fn[:-5]
        d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]

        def w(n, anc=True):
            vis = anc and n.get("visible") is not False
            if vis and n.get("type") == "TEXT":
                st = n.get("style") or {}
                fs = round(float(st.get("fontSize") or 0), 2)
                lh = round(float(st.get("lineHeightPx") or 0), 2)
                fw = int(st.get("fontWeight") or 0)
                fam = str(st.get("fontFamily") or "")
                key = (fs, lh, fw, fam)
                rows[key] += 1
                pages[key].add(t)
                if key not in samples:
                    samples[key] = (str(n.get("name"))[:22],
                                    (n.get("characters") or "")[:26].replace("\n", " "))
            for c in n.get("children") or []:
                w(c, vis)

        w(doc)
    return rows, pages, samples


def main():
    a = sys.argv[1:]
    tag = a[a.index("--tag") + 1] if "--tag" in a else None
    rows, pages, samples = scan(tag)
    tk = tokens()
    tk_by_size = collections.defaultdict(list)
    for name, v in tk.items():
        tk_by_size[(v[0], v[1])].append((name, v[2]))

    print("=" * 104)
    print("設計稿 TEXT 樣式組合（按出現次數；tag=%s）" % (tag or "ALL"))
    print("%-7s %-8s %-6s %-24s %6s %4s  %-24s %s"
          % ("字號", "行高", "字重", "字族", "次數", "頁", "樣本", "站點 token 對照"))
    for key, cnt in rows.most_common(40):
        fs, lh, fw, fam = key
        hit = tk_by_size.get((fs, lh))
        if hit:
            mark = "✓ " + ",".join("%s(w%d)" % h for h in hit)
        else:
            same_size = [nm for (s2, l2), lst in tk_by_size.items() if s2 == fs
                         for nm, w2 in lst]
            if same_size:
                als = []
                for (s2, l2), lst in tk_by_size.items():
                    if s2 == fs:
                        als += ["%s=%s/%s" % (nm, s2, l2) for nm, _ in lst]
                mark = "✗ 字號同但行高不同 → " + ",".join(sorted(set(als)))
            else:
                mark = "· 站點無此字號"
        nm, ch = samples[key]
        print("%-7s %-8s %-6s %-24s %6d %4d  %-24s %s"
              % (fs, lh, fw, fam[:24], cnt, len(pages[key]), ("%s|%s" % (nm, ch))[:24], mark))
    print()
    print("站點 token 表：")
    for name, (fs, lh, fw) in sorted(tk.items()):
        print("   --%-14s %d %gpx/%gpx" % (name, fw, fs, lh))


if __name__ == "__main__":
    main()
