"""正确遍历 banner图 页(depth2)，列出 背景图/图标 组件集的变体名与填充。"""
import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
p = os.path.join(ROOT, ".figma", "raw", "page_1054-552_d2.json")
d = json.load(open(p, encoding="utf-8"))
log = []


def collect(node, path=""):
    out = []
    for k, v in (node.get("nodes") or {}).items():
        doc = v.get("document") or {}
        out.append(doc)
    return out


docs = collect(d)
log.append("nodes keys: " + ", ".join((d.get("nodes") or {}).keys()))


def walk(n, depth=0, path=""):
    nm = n.get("name", "")
    here = path + "/" + nm
    t = n.get("type")
    mark = ""
    if t in ("COMPONENT_SET", "COMPONENT") or "banner" in nm.lower() or "背景图" in nm or "图标" in nm:
        mark = "  <<<"
    bb = n.get("absoluteBoundingBox") or {}
    log.append("  " * depth + f"[{t}] {nm!r} id={n.get('id')} "
               f"{round(bb.get('width',0))}x{round(bb.get('height',0))}{mark}")
    for c in n.get("children", []) or []:
        walk(c, depth + 1, here)


for doc in docs:
    walk(doc)

open(os.path.join(ROOT, "_qa", "banner_page_tree.txt"), "w", encoding="utf-8").write("\n".join(log))
print(len(log), "lines")
