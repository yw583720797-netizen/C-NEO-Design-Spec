import json
import os
import urllib.error
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
RAW = os.path.join(ROOT, ".figma", "raw")
PAGES = [("0:1", "Page 1"), ("1054:552", "banner图"), ("1523:913", "组件")]


def get(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read(300).decode("utf-8", "ignore"))
        raise


out_lines = ["# C-NEO Design 页面与画板清单\n"]
for pid, pname in PAGES:
    d = get(f"/files/{KEY}/nodes?ids={pid}&depth=2")
    with open(os.path.join(RAW, f"page_{pid.replace(':','-')}_d2.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    doc = list(d["nodes"].values())[0]["document"]
    kids = doc.get("children", [])
    print("=" * 78)
    print(f"PAGE {pid}  「{doc.get('name')}」  顶层节点 {len(kids)} 个")
    out_lines.append(f"\n## {doc.get('name')}  (`{pid}`) — 顶层 {len(kids)} 个\n")
    out_lines.append("| # | 类型 | 名称 | 尺寸 | 位置 |")
    out_lines.append("|---|---|---|---|---|")
    for i, k in enumerate(kids, 1):
        bb = k.get("absoluteBoundingBox") or {}
        n = len(k.get("children", []))
        w, h = bb.get("width"), bb.get("height")
        x, y = bb.get("x"), bb.get("y")
        print(f"{i:>3}. [{k.get('type'):<12}] {str(k.get('name'))[:52]:<54} {w}x{h} @({x},{y})")
        out_lines.append(f"| {i} | {k.get('type')} | {k.get('name')} | {w}×{h} | ({x},{y}) |")

open(os.path.join(ROOT, ".figma", "inventory.md"), "w", encoding="utf-8").write("\n".join(out_lines))
print("\nSAVED .figma/inventory.md")
