"""统计所有页面里 IMAGE 填充节点的情况，决定资源导出策略。

用法: python img_stats.py
"""
import json
import os
from collections import Counter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")

leaf = 0
withkids = 0
by_mode = Counter()
modes_leaf = Counter()
with_effects = 0
with_radius = 0
with_stroke = 0
nodes = []

for fn in sorted(os.listdir(FRAMES)):
    if not fn.endswith(".json"):
        continue
    tag = fn[:-5]
    d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]

    def walk(n):
        global leaf, withkids, with_effects, with_radius, with_stroke
        imgs = [f for f in (n.get("fills") or [])
                if isinstance(f, dict) and f.get("type") == "IMAGE"]
        if imgs:
            kids = n.get("children") or []
            mode = imgs[0].get("scaleMode")
            by_mode[mode] += 1
            if kids:
                withkids += 1
                nodes.append((tag, n["id"], n.get("type"), mode, "WITH_KIDS", len(kids)))
            else:
                leaf += 1
                modes_leaf[mode] += 1
            if n.get("effects"):
                with_effects += 1
            if n.get("cornerRadius") or n.get("rectangleCornerRadii"):
                with_radius += 1
            if node_strokes(n):
                with_stroke += 1
        for c in n.get("children", []):
            walk(c)

    def node_strokes(n):
        return [s for s in (n.get("strokes") or [])
                if isinstance(s, dict) and s.get("visible", True)]

    walk(doc)

lines = []
lines.append("IMAGE 填充节点：叶子 %d 个，带子节点 %d 个" % (leaf, withkids))
lines.append("scaleMode 全部: %s" % dict(by_mode))
lines.append("scaleMode 叶子: %s" % dict(modes_leaf))
lines.append("其中带 effects 的 %d，带圆角 %d，带描边 %d" % (with_effects, with_radius, with_stroke))
lines.append("")
lines.append("带子节点的 IMAGE 节点（前 40）：")
for r in nodes[:40]:
    lines.append("  %-12s %-22s %-12s %-6s kids=%d" % (r[0], r[1], r[2], r[3], r[5]))
txt = "\n".join(lines)
open(os.path.join(ROOT, "_qa", "img_stats.txt"), "w", encoding="utf-8").write(txt)
print(txt)
