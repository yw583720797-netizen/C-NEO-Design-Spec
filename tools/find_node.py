"""在已抽取的节点树中查找文本节点，打印其样式与逐段覆盖
用法: python find_node.py <子串>
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TREE = os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")

KEYS = ("id", "name", "type", "characters", "style", "characterStyleOverrides",
        "styleOverrideTable", "absoluteBoundingBox", "lineTypes", "lineIndentations")


def walk(n, sub, out):
    if isinstance(n, dict):
        if n.get("type") == "TEXT" and sub in (n.get("characters") or ""):
            out.append(n)
        for v in n.values():
            walk(v, sub, out)
    elif isinstance(n, list):
        for v in n:
            walk(v, sub, out)


def main():
    sub = sys.argv[1]
    with open(TREE, "r", encoding="utf-8") as f:
        root = json.load(f)
    out = []
    walk(root, sub, out)
    print(f"命中 {len(out)} 个文本节点")
    for n in out:
        print("-" * 70)
        for k in KEYS:
            if k in n:
                print(f"  {k}: {json.dumps(n[k], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
