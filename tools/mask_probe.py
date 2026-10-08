# -*- coding: utf-8 -*-
"""在编译后的页面数据里，检查某个遮罩容器（mkw）的内容与几何。

用法: python mask_probe.py <tag> <mask_w>   # 例如 1162-749 601
"""
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"


def main():
    tag = sys.argv[1]
    mw = sys.argv[2]
    s = open("%s/site/assets/pages/%s.js" % (ROOT, tag), encoding="utf-8").read()
    pat = 'mkw\\" style=\\"position:absolute;left:0;top:0;width:%spx' % mw
    i = s.find(pat)
    if i < 0:
        print("未找到 width=%spx 的遮罩容器" % mw)
        return
    seg = s[i:i + 3000]
    # 容器样式
    st = seg[seg.find('style=\\"') + 8:]
    st = st[:st.find('\\">')]
    st = st.replace('\\"', '"')
    for part in st.split(";"):
        if "mask-" in part or part.startswith("width") or part.startswith("height"):
            if "url(" in part:
                continue
            print("  STYLE", part)
    m = re.search(r"mask-size:([\d.]+)px ([\d.]+)px;mask-position:([-\d.]+)px ([-\d.]+)px", st)
    print("  mask-size =", m.groups()[:2] if m else None,
          " mask-position =", m.groups()[2:] if m else None)
    body = seg[seg.find('\\">') + 3:]
    for mm in re.finditer(r'class=\\"(s|g)\\" style=\\"([^\\]{0,240})', body):
        print("  <%s> %s" % (mm.group(1), mm.group(2)[:230]))


if __name__ == "__main__":
    main()
