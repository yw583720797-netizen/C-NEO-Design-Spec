"""取 banner 背景合成层的细节（坐标/渐变），并导出各层 PNG，检查原图是否动图。"""
import json
import os
import urllib.parse
import urllib.request
import urllib.error
import time

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
QA = os.path.join(ROOT, "_qa")
IMG = os.path.join(ROOT, "site", "assets", "img")
log = []


def p(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print(s)


def api(path, raw=False, retries=3):
    for i in range(retries):
        req = urllib.request.Request("https://api.figma.com/v1" + path,
                                     headers={"X-Figma-Token": TOK, "User-Agent": "cneo/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                b = r.read()
            return b if raw else json.loads(b.decode("utf-8"))
        except urllib.error.HTTPError as e:
            p("  HTTP", e.code, e.read(200).decode("utf-8", "ignore"))
            if e.code == 429:
                time.sleep(15 * (i + 1))
                continue
            return None
        except Exception as e:
            p("  err", repr(e)[:120])
            time.sleep(3)
    return None


d = api(f"/files/{KEY}/nodes?ids={urllib.parse.quote('2433:9043')}&depth=4")
frame = d["nodes"]["2433:9043"]["document"]
FY, FX = frame["absoluteBoundingBox"]["y"], frame["absoluteBoundingBox"]["x"]
p(f"FRAME 背景图 @({FX},{FY}) ")


def rel(n):
    bb = n.get("absoluteBoundingBox") or {}
    return (round(bb.get("x", 0) - FX, 2), round(bb.get("y", 0) - FY, 2),
            round(bb.get("width", 0), 2), round(bb.get("height", 0), 2))


TARGETS = []


def walk(n, depth=0):
    p("  " * depth + f"[{n.get('type')}] {n.get('name')!r} id={n.get('id')} rel={rel(n)}")
    for f in (n.get("fills") or []):
        if not isinstance(f, dict):
            continue
        if f.get("type") == "GRADIENT_LINEAR":
            stops = [(round(s["position"], 4),
                      "#%02X%02X%02X" % tuple(round(s["color"][k] * 255) for k in "rgb"),
                      round(s["color"].get("a", 1), 4)) for s in f.get("gradientStops", [])]
            p("  " * depth + f"   GRADIENT {stops} handles={f.get('gradientHandlePositions')} op={f.get('opacity')}")
        elif f.get("type") == "IMAGE":
            p("  " * depth + f"   IMAGE ref={f.get('imageRef')} scale={f.get('scaleMode')}")
    if n.get("type") == "RECTANGLE":
        TARGETS.append((n))
    for c in n.get("children") or []:
        walk(c, depth + 1)


walk(frame)

# 导出各层
for n in TARGETS:
    nid = n["id"]
    nm = n["name"][:28].replace("/", "_")
    for scale in (2,):
        q = urllib.parse.quote(nid)
        r = api(f"/images/{KEY}?ids={q}&format=png&scale={scale}")
        url = (r or {}).get("images", {}).get(nid)
        if not url:
            p("  NO_URL", nid, nm)
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
        with urllib.request.urlopen(req, timeout=300) as rr:
            data = rr.read()
        dst = os.path.join(QA, f"layer_{nid.replace(':','_')}.png")
        open(dst, "wb").write(data)
        p(f"  EXPORT {nm} {nid} -> {os.path.basename(dst)} {len(data)/1024:.0f}KB")

# 检查原图是否动图
r = api(f"/files/{KEY}/images")
imgs = ((r or {}).get("meta") or {}).get("images") or {}
for ref in ("90a3310283f02abc5f79e2e37eacfbd4e298de97",
            "77c9ff0d77afa25f8a9d57f06ce69295790b793b"):
    e = imgs.get(ref)
    p(f"ref {ref[:12]} entry={'YES' if e else 'NO'}")
    if e and e.get("url"):
        rq = urllib.request.Request(e["url"], headers={"User-Agent": "cneo/1.0"})
        with urllib.request.urlopen(rq, timeout=300) as rr:
            b = rr.read()
            ct = rr.headers.get("Content-Type")
        kind = "?"
        if b[:6] in (b"GIF87a", b"GIF89a"):
            kind = "GIF"
        elif b[:8] == b"\x89PNG\r\n\x1a\n":
            kind = "PNG" + ("(APNG)" if b"acTL" in b[:200000] else "(static)")
        elif b[:4] == b"RIFF" and b[8:12] == b"WEBP":
            kind = "WEBP" + ("(ANIM)" if b"ANIM" in b[:200000] else "(static)")
        p(f"   ct={ct} bytes={len(b)} => {kind}")
        if kind == "GIF":
            open(os.path.join(QA, ref[:12] + ".gif"), "wb").write(b)
            p("   saved gif")

open(os.path.join(QA, "banner_layers.txt"), "w", encoding="utf-8").write("\n".join(log))
