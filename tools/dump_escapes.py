import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
doc = list(json.load(open(os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json"), encoding="utf-8"))["nodes"].values())[0]["document"]
out = []


def walk(n):
    if n.get("type") == "TEXT":
        bb = n.get("absoluteBoundingBox") or {}
        st = n.get("style") or {}
        c = n.get("characters", "")
        out.append(f"y={bb.get('y')} w={bb.get('width')} h={bb.get('height')} fs={st.get('fontSize')}/{st.get('lineHeightPx')}\n  {json.dumps(c, ensure_ascii=False)}\n  換行數={c.count(chr(10))}")
    for k in n.get("children", []) or []:
        walk(k)


walk(doc)
open(os.path.join(ROOT, ".figma", "dumps", "_escapes.log"), "w", encoding="utf-8").write("\n".join(out))
print("ok")
