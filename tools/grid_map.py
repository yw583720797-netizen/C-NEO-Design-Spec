# -*- coding: utf-8 -*-
"""列出總覽頁每張卡片的絕對座標，確認排版節奏（供截圖取樣用）。"""
import re, os, json

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

tag = "2597-9011"
s = open("site/assets/pages/%s.js" % tag, encoding="utf-8").read()
start = re.search(r'CNEO_PAGES\["[^"]+"\]\s*=\s*', s).end()
body = json.loads(s[start: s.rindex("}") + 1])["body"]

outer = re.search(r'<div class="g" style="position:absolute;left:(\d+)px;top:(\d+)px;width:(\d+)px;height:(\d+)px;">', body)
ox, oy, ow, oh = (int(v) for v in outer.groups())
print("卡片容器 .g : left=%d top=%d %dx%d" % (ox, oy, ow, oh))

rows = {}
for mm in re.finditer(r'<a class="card-link"[^>]*data-route="([^"]*)"[^>]*><div class="g" style="position:absolute;left:(\d+)px;top:(\d+)px;width:(\d+)px;height:(\d+)px;"', body):
    route, l, t, w, h = mm.group(1), *map(int, mm.groups()[1:])
    rows.setdefault(t, []).append((l, route))
for t in sorted(rows):
    print("top=%-5d 頁面絕對 y=%-5d : %s"
          % (t, oy + t, ", ".join("x=%-5d %s" % (ox + l, r) for l, r in rows[t])))
