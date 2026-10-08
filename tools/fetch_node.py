"""按名称定位顶层画板 -> 拉完整节点树 + 导出 2x PNG 基准图
用法: python fetch_node.py 颜色系统        # 模糊匹配顶层节点名
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
RAW = os.path.join(ROOT, ".figma", "raw")
REFS = os.path.join(ROOT, ".figma", "refs")
os.makedirs(REFS, exist_ok=True)


def get(path, raw=False):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    last = None
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read() if raw else json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read(300).decode('utf-8','ignore')}"
            print("  ", last)
            if e.code == 429:
                time.sleep(20 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:150]
            print("  retry:", last)
            time.sleep(4)
    raise SystemExit("FAILED " + str(last))


def load_pages():
    nodes = {}
    for pid in ["0:1", "1054:552"]:
        p = os.path.join(RAW, f"page_{pid.replace(':','-')}_d2.json")
        d = json.load(open(p, encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        for k in doc.get("children", []):
            nodes[k["id"]] = k
    return nodes


def main():
    needle = sys.argv[1]
    nodes = load_pages()
    hits = [(nid, k) for nid, k in nodes.items() if needle in str(k.get("name", ""))]
    if not hits:
        print("no match for", needle)
        print("candidates:", ", ".join(str(k.get("name")) for k in nodes.values()))
        return
    print(f"匹配 {len(hits)} 个节点:")
    for nid, k in hits:
        bb = k.get("absoluteBoundingBox") or {}
        print(f"  {nid:>10}  [{k.get('type')}] {k.get('name')}  {bb.get('width')}x{bb.get('height')}")

    nid, k = hits[0]
    name = str(k.get("name"))
    print(f"\n==> 拉取完整节点树: {name} ({nid})")
    d = get(f"/files/{KEY}/nodes?ids={urllib.parse.quote(nid)}&geometry=paths")
    tag = nid.replace(":", "-")
    p = os.path.join(RAW, f"tree_{tag}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    print("SAVED", p, f"{os.path.getsize(p)/1024:.0f} KB")

    doc = list(d["nodes"].values())[0]["document"]
    stats = {}

    def walk(n, depth=0):
        stats[n.get("type")] = stats.get(n.get("type"), 0) + 1
        for c in n.get("children", []):
            walk(c, depth + 1)

    walk(doc)
    print("节点统计:", json.dumps(stats, ensure_ascii=False, sort_keys=True))

    for scale in (2, 1):
        try:
            img = get(f"/images/{KEY}?ids={urllib.parse.quote(nid)}&format=png&scale={scale}")
            url = (img.get("images") or {}).get(nid)
            if not url:
                print("  no url @", scale, img.get("err"))
                continue
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)[:50]
            outp = os.path.join(REFS, f"{safe}__{tag}@{scale}x.png")
            req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            open(outp, "wb").write(data)
            print(f"PNG @{scale}x saved: {outp}  {len(data)/1024:.0f} KB")
            break
        except SystemExit:
            print("  image export failed @", scale)


if __name__ == "__main__":
    main()
