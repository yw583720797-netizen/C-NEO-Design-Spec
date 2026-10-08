"""扫描所有 raw JSON，找视频/动图节点；并检查 banner 原图属性。"""
import json
import os
from collections import Counter

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
RAW = os.path.join(ROOT, ".figma", "raw")
log = []

# 1) 直接文本扫描 VIDEO / gif
for fn in os.listdir(RAW):
    p = os.path.join(RAW, fn)
    s = open(p, encoding="utf-8", errors="replace").read()
    hits = Counter()
    for kw in ('"VIDEO"', "videoData", "gif", "GIF", "isAnimated", "animation", "smartAnimate"):
        c = s.count(kw)
        if c:
            hits[kw] = c
    log.append(f"{fn}: {dict(hits)}")

# 2) 节点类型统计 + 找 type=VIDEO 的节点
for fn in os.listdir(RAW):
    p = os.path.join(RAW, fn)
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        continue
    types = Counter()
    found = []

    def walk(n, path=""):
        t = n.get("type")
        types[t] += 1
        nm = n.get("name", "")
        if t in ("VIDEO",) or n.get("videoData"):
            found.append((path + "/" + nm, t, bool(n.get("videoData"))))
        for f in (n.get("fills") or []):
            if isinstance(f, dict) and f.get("type") in ("VIDEO",):
                found.append((path + "/" + nm + " [fill]", t, True))
        for c in n.get("children", []) or []:
            walk(c, path + "/" + nm)

    if "document" in d:
        walk(d["document"])
    elif "nodes" in d:
        for v in d["nodes"].values():
            walk(v.get("document", {}))
    log.append(f"{fn}: types={dict(types)}")
    for f in found[:20]:
        log.append("   VIDEO NODE " + str(f))

# 3) banner 原图属性
try:
    from PIL import Image
    im = Image.open(os.path.join(ROOT, "_qa", "banner-bg.png"))
    log.append(f"banner-bg original: {im.size} {im.mode} format={im.format}")
    log.append(f"  info={dict(list(im.info.items())[:8])}")
    raw = open(os.path.join(ROOT, "_qa", "banner-bg.png"), "rb").read(200)
    log.append(f"  head={raw[:60]!r}")
except Exception as e:
    log.append("banner-bg ERR " + repr(e))

open(os.path.join(ROOT, "_qa", "scan_media.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
