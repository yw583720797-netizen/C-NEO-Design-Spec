"""从节点树提取左侧菜单的完整层级 + 文案 + 交互目标
用法: python menu_tree.py [树文件]
"""
import json
import os
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return list(d["nodes"].values())[0]["document"]


def find(node, name):
    if node.get("name") == name:
        return node
    for c in node.get("children", []) or []:
        r = find(c, name)
        if r:
            return r
    return None


def texts(n, acc):
    if n.get("type") == "TEXT":
        acc.append((n.get("characters", ""), n.get("absoluteBoundingBox") or {}))
    for c in n.get("children", []) or []:
        texts(c, acc)


def main():
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json")
    doc = load(p)
    bar = find(doc, "菜单栏")
    if not bar:
        print("no 菜单栏")
        return
    inner = None
    for c in bar.get("children", []):
        if c.get("name") == "菜单/设计":
            inner = c
    if not inner:
        print("no 菜单/设计")
        return

    out = []
    for grp in inner.get("children", []):
        bb = grp.get("absoluteBoundingBox") or {}
        out.append(f"[{grp.get('type')}] {grp.get('name')}   {bb.get('width')}x{bb.get('height')}  y={bb.get('y')}")
        t = []
        texts(grp, t)
        for s, tbb in t:
            out.append(f"      TEXT: {s!r}  @y={tbb.get('y')}")
        # 子项
        for sub in grp.get("children", []) or []:
            if sub.get("type") in ("FRAME", "INSTANCE"):
                st = []
                texts(sub, st)
                labels = [x[0] for x in st]
                if labels:
                    out.append(f"      -> {sub.get('name')}: {labels}")
    print("\n".join(out))


if __name__ == "__main__":
    main()
