# -*- coding: utf-8 -*-
"""查看编译产物。用法: python show_page.py <tag> [preview_chars]"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
OUT = os.path.join(ROOT, "site", "assets", "pages")

tag = (sys.argv[1] if len(sys.argv) > 1 else "942-251").replace(":", "-")
n = int(sys.argv[2]) if len(sys.argv) > 2 else 1200
s = open(os.path.join(OUT, tag + ".js"), encoding="utf-8").read()
i = s.rindex("]=") + 2
d = json.loads(s[i:].rstrip().rstrip(";"))
lines = []
lines.append("keys: %s" % list(d.keys()))
lines.append("name=%s  %sx%s" % (d["name"], d["w"], d["h"]))
lines.append("title=%r  navActive=%r" % (d["title"], d["navActive"]))
lines.append("sub=%r" % (d["sub"] or "")[:120])
lines.append("icon=%s  box=(%s,%s,%s,%s)" % (d["icon"], d["icon_w"], d["icon_h"], d["icon_x"], d["icon_y"]))
lines.append("body len=%d" % len(d["body"]))
lines.append("")
lines.append(d["body"][:n])
txt = "\n".join(lines)
open(os.path.join(ROOT, "_qa", "page_js.txt"), "w", encoding="utf-8").write(txt)
print("-> _qa/page_js.txt")
