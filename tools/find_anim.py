"""在 raw JSON 里定位「动图/動畫」等关键词的上下文，找 banner 动图的来源。"""
import json
import os
import re

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
RAW = os.path.join(ROOT, ".figma", "raw")
KW = ["动图", "動圖", "動畫", "动画", "banner图", "GIF", "gif"]
log = []

for fn in sorted(os.listdir(RAW)):
    p = os.path.join(RAW, fn)
    s = open(p, encoding="utf-8", errors="replace").read()
    for kw in KW:
        for m in re.finditer(re.escape(kw), s):
            a = max(0, m.start() - 220)
            b = min(len(s), m.end() + 120)
            log.append(f"--- {fn} [{kw}] @{m.start()} ---")
            log.append(s[a:b].replace("\\n", " "))
            log.append("")

# 单独看 banner图 页的组件集变体名
try:
    d = json.load(open(os.path.join(RAW, "page_1054-552_d2.json"), encoding="utf-8"))

    def walk(n, path=""):
        nm = n.get("name", "")
        here = path + "/" + nm
        if n.get("type") in ("COMPONENT_SET", "COMPONENT") and ("背景图" in nm or "图标" in nm or "banner" in nm.lower()):
            log.append(f"=== {n.get('type')} {here} id={n.get('id')} kids={len(n.get('children') or [])}")
            for c in (n.get("children") or [])[:30]:
                bb = c.get("absoluteBoundingBox") or {}
                log.append(f"     - {c.get('name')!r} {c.get('type')} "
                           f"{round(bb.get('width',0))}x{round(bb.get('height',0))} "
                           f"fills={[f.get('type') for f in (c.get('fills') or []) if isinstance(f,dict)]}")
        for c in n.get("children", []) or []:
            walk(c, here)

    walk(d["document"] if "document" in d else {})
except Exception as e:
    log.append("banner图 walk ERR " + repr(e))

open(os.path.join(ROOT, "_qa", "find_anim.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log[:120]))
