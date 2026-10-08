"""统计每个已抓取页面的节点数、类型分布、资源需求，并汇总需要下载的图片。"""
import json
import os
from collections import Counter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
RAW = os.path.join(ROOT, ".figma", "raw")

lines = []
tot = Counter()
refs = set()
rows = []
for fn in sorted(os.listdir(FRAMES)):
    if not fn.endswith(".json"):
        continue
    tag = fn[:-5]
    d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    c = Counter()
    gref = set()
    bb = doc.get("absoluteBoundingBox") or {}

    def walk(n):
        c[n.get("type")] += 1
        tot[n.get("type")] += 1
        for f in n.get("fills") or []:
            if isinstance(f, dict) and f.get("type") == "IMAGE" and f.get("imageRef"):
                gref.add(f["imageRef"])
        for ch in n.get("children", []):
            walk(ch)

    walk(doc)
    refs |= gref
    rows.append((tag, str(doc.get("name")), int(bb.get("width") or 0),
                 int(bb.get("height") or 0), sum(c.values()), len(gref), c))

rows.sort(key=lambda r: r[3])
for tag, name, w, h, n, ng, c in rows:
    lines.append("%-12s %-30s %4dx%-6d nodes=%-5d imgs=%-3d  %s"
                 % (tag, name, w, h, n, ng,
                    " ".join("%s:%d" % (k, v) for k, v in sorted(c.items(), key=lambda x: -x[1]))))
lines.append("")
lines.append("合计节点 %d，%s" % (sum(tot.values()),
                              " ".join("%s:%d" % (k, v) for k, v in sorted(tot.items(), key=lambda x: -x[1]))))
lines.append("需要下载的图片 imageRef 共 %d 个" % len(refs))

txt = "\n".join(lines)
open(os.path.join(ROOT, "_qa", "node_counts.txt"), "w", encoding="utf-8").write(txt)
json.dump(sorted(refs), open(os.path.join(RAW, "want_images.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(txt)
