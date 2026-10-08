import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
p = os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")
d = json.load(open(p, encoding="utf-8"))
doc = list(d["nodes"].values())[0]["document"]
bb = doc.get("absoluteBoundingBox")
print("FRAME", doc.get("name"), doc.get("id"), bb)
print("clip:", doc.get("clipsContent"), "fills:", doc.get("fills"))
print("background:", json.dumps(doc.get("backgroundColor"), ensure_ascii=False))
for c in doc.get("children", []):
    b = c.get("absoluteBoundingBox") or {}
    print(f"  {c.get('id'):>14} {c.get('type'):<11} {str(c.get('name'))[:26]:<28} ({b.get('x')},{b.get('y')}) {b.get('width')}x{b.get('height')}")
