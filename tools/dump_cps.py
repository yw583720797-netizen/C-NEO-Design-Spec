import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
doc = list(json.load(open(os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json"), encoding="utf-8"))["nodes"].values())[0]["document"]
out = []
targets = []


def walk(n):
    if n.get("type") == "TEXT":
        bb = n.get("absoluteBoundingBox") or {}
        if bb.get("width") == 1200 and bb.get("height") in (48, 24, 192):
            targets.append((bb.get("y"), n.get("characters", "")))
    for k in n.get("children", []) or []:
        walk(k)


walk(doc)
for y, c in sorted(targets):
    weird = [(i, hex(ord(ch)), ch) for i, ch in enumerate(c) if ord(ch) < 32 or ord(ch) in (0x2028, 0x2029, 0x00A0, 0x3000, 0xFEFF)]
    out.append(f"y={y} len={len(c)}")
    out.append("  cps: " + " ".join(f"{ord(ch):04X}" for ch in c))
    out.append("  特殊: " + str(weird))

open(os.path.join(ROOT, ".figma", "dumps", "_cps.log"), "w", encoding="utf-8").write("\n".join(out))
print("ok")
