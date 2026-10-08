# -*- coding: utf-8 -*-
"""校验全部 29 张卡片：.card-link > .g 的首个子元素是否为白色圆角卡面（.s / 26px）。"""
import re, os, json

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

bad = 0
for tag in ["2597-9011", "1160-910"]:
    s = open("site/assets/pages/%s.js" % tag, encoding="utf-8").read()
    start = re.search(r'CNEO_PAGES\["[^"]+"\]\s*=\s*', s).end()
    body = json.loads(s[start: s.rindex("}") + 1])["body"]
    print("=" * 72)
    print(tag)
    for i, mm in enumerate(re.finditer(r'<a class="card-link"[^>]*>', body)):
        seg = body[mm.start():]
        # 紧跟的 card group 及其首个元素
        g = re.search(r'^<a class="card-link"[^>]*><div class="g" style="([^"]*)"><div class="([a-z]+)" style="([^"]*)"', seg)
        route = re.search(r'data-route="([^"]*)"', mm.group(0)).group(1)
        if not g:
            print("  #%-2d %-12s  !! 结构不符" % (i, route)); bad += 1; continue
        gstyle, cls, fstyle = g.group(1), g.group(2), g.group(3)
        white = "#FFFFFF" in fstyle.upper()
        radius = re.search(r'border-radius:(\d+)px', fstyle)
        gw = re.search(r'width:(\d+)px', gstyle).group(1)
        gh = re.search(r'height:(\d+)px', gstyle).group(1)
        fw = re.search(r'width:(\d+)px', fstyle).group(1)
        ft = re.search(r'top:(\d+)px', fstyle).group(1)
        ok = (cls == "s") and white and radius and radius.group(1) == "26"
        if not ok:
            bad += 1
        print("  #%-2d %-12s cls=%s group=%sx%s face=%sx%s top=%s radius=%s white=%s  %s"
              % (i, route, cls, gw, gh, fw, re.search(r'height:(\d+)px', fstyle).group(1),
                 ft, radius.group(1) if radius else "-", white, "OK" if ok else "!! 异常"))
print("=" * 72)
print("异常卡片数 =", bad, "（0 表示 .card-link > .g > .s:first-child 可稳定选中卡面）")
