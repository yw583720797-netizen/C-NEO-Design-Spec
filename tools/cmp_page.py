# -*- coding: utf-8 -*-
"""对比两个页面产物 JS 的字段级差异（排查「重编结果与旧备份不一致」用）。

用法: python tools/_cmp_page.py site/assets/pages/425-445.js _qa/_newpages/425-445.js
"""
import json
import os
import re
import sys


def load(path):
    s = open(path, encoding="utf-8").read()
    tag = os.path.basename(path)[:-3]
    key = 'CNEO_PAGES["%s"]=' % tag
    i = s.index(key) + len(key)
    return json.loads(s[i: s.rindex("}") + 1])


def main():
    pa, pb = sys.argv[1], sys.argv[2]
    a, b = load(pa), load(pb)
    print("=" * 72)
    print("A = %s" % pa)
    print("B = %s" % pb)
    print("=" * 72)
    for k in sorted(set(a) | set(b)):
        if k == "html":
            continue
        if a.get(k) != b.get(k):
            print("  字段 %-10s" % k)
            print("     A = %r" % (a.get(k),))
            print("     B = %r" % (b.get(k),))
    ha, hb = a.get("html") or "", b.get("html") or ""
    print("html 长度   A=%d  B=%d  差=%d" % (len(ha), len(hb), len(ha) - len(hb)))
    for name, pat in [("<img", "<img"), ('div.t', 'class="t"'), ("font-family", "font-family:")]:
        print("  %-12s A=%-5d B=%-5d" % (name, ha.count(pat), hb.count(pat)))
    cp = r"(?<![\w-])color:\s*(?:#|rgb)"
    print("  %-12s A=%-5d B=%-5d" % ("文本色声明", len(re.findall(cp, ha)), len(re.findall(cp, hb))))


if __name__ == "__main__":
    main()
