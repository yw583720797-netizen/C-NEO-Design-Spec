"""按文档顺序导出所有 TEXT 全文（去重），用于精确文案还原"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TREE = os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")
doc = list(json.load(open(TREE, encoding="utf-8"))["nodes"].values())[0]["document"]
out = []


def walk(n):
    if n.get("type") == "TEXT":
        st = n.get("style") or {}
        bb = n.get("absoluteBoundingBox") or {}
        out.append(f"[{bb.get('x')},{bb.get('y')} {bb.get('width')}x{bb.get('height')}] {st.get('fontFamily')} {st.get('fontWeight')} {st.get('fontSize')}/{st.get('lineHeightPx')} {st.get('textAlignHorizontal')}\n    {json.dumps(n.get('characters',''), ensure_ascii=False)}")
    for c in n.get("children", []) or []:
        walk(c)


walk(doc)
open(os.path.join(ROOT, ".figma", "dumps", "_texts.log"), "w", encoding="utf-8").write("\n".join(out))
print("count", len(out))
