"""展开 背景图 组件集的 4 个变体，看哪个变体含「视频/动效」子层，并抓其填充。"""
import json
import os
import urllib.parse
import urllib.request
import urllib.error

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
QA = os.path.join(ROOT, "_qa")
log = []


def api(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK, "User-Agent": "cneo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        log.append(f"HTTP {e.code} {path} {e.read(200).decode('utf-8','ignore')}")
        return None


IDS = ["1090:446", "1090:448", "1090:447", "1090:449", "1090:450"]
d = api(f"/files/{KEY}/nodes?ids={urllib.parse.quote(','.join(IDS))}&depth=4")
if d:
    for nid in IDS:
        v = (d.get("nodes") or {}).get(nid)
        if not v:
            log.append(f"{nid}: no node")
            continue
        n = v["document"]
        bb = n.get("absoluteBoundingBox") or {}

        def walk(x, dep=0):
            xb = x.get("absoluteBoundingBox") or {}
            log.append("   " * dep + f"[{x.get('type')}] {x.get('name')!r} "
                       f"{round(xb.get('width',0))}x{round(xb.get('height',0))} "
                       f"y={round(xb.get('y',0),1)}")
            for f in (x.get("fills") or []):
                if isinstance(f, dict):
                    extra = f.get("imageRef") or ""
                    if f.get("type") == "GRADIENT_LINEAR":
                        extra = "GRAD " + str([(round(s['position'], 3), '#%02X%02X%02X' % tuple(round(s['color'][k]*255) for k in 'rgb'), round(s['color'].get('a',1),2)) for s in f.get('gradientStops', [])])
                    log.append("   " * dep + f"     fill {f.get('type')} {extra}")
            for c in x.get("children") or []:
                walk(c, dep + 1)

        log.append(f"===== {nid} {n.get('name')!r} {bb.get('width')}x{bb.get('height')} =====")
        walk(n)

# 当前页 banner 的 bg 也顺带看看有没有兄弟层
d2 = api(f"/files/{KEY}/nodes?ids={urllib.parse.quote('1140:888')}&depth=3")
if d2:
    n = d2["nodes"]["1140:888"]["document"]
    log.append("===== 1140:888 banner组合 (当前页用的) =====")

    def walk2(x, dep=0):
        xb = x.get("absoluteBoundingBox") or {}
        log.append("   " * dep + f"[{x.get('type')}] {x.get('name')!r} "
                   f"{round(xb.get('width',0))}x{round(xb.get('height',0))} y={round(xb.get('y',0),1)}")
        for f in (x.get("fills") or []):
            if isinstance(f, dict) and f.get("imageRef"):
                log.append("   " * dep + f"     IMAGE {f['imageRef'][:16]}")
        for c in x.get("children") or []:
            walk2(c, dep + 1)

    walk2(n)

open(os.path.join(QA, "bgset.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
