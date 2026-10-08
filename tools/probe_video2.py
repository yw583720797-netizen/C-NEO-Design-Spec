"""展开 banner 背景「视频」节点，找 videoRef 并尝试下载视频。"""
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


def p(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print(s)


def api(path, raw=False):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK, "User-Agent": "cneo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        p("HTTP", e.code, e.read(400).decode("utf-8", "ignore"))
        return None
    if raw:
        return b
    return json.loads(b.decode("utf-8"))


d = api(f"/files/{KEY}/nodes?ids={urllib.parse.quote('2433:9043')}&depth=4")
if not d:
    raise SystemExit(1)
node = d["nodes"]["2433:9043"]["document"]
VIDEO_REFS = []


def walk(n, depth=0):
    bb = n.get("absoluteBoundingBox") or {}
    p("  " * depth + f"[{n.get('type')}] {n.get('name')!r} {round(bb.get('width',0))}x{round(bb.get('height',0))}")
    for f in (n.get("fills") or []):
        if isinstance(f, dict):
            p("  " * depth + "   fill: " + json.dumps({k: v for k, v in f.items() if k != "gradientStops"},
                                                      ensure_ascii=False)[:300])
            if f.get("type") == "VIDEO" or f.get("videoRef"):
                VIDEO_REFS.append(f.get("videoRef"))
    for c in n.get("children") or []:
        walk(c, depth + 1)


walk(node)
p("VIDEO_REFS:", VIDEO_REFS)

for ref in VIDEO_REFS:
    if not ref:
        continue
    for path in (f"/files/{KEY}/videos/{ref}",):
        p("try", path)
        try:
            req = urllib.request.Request("https://api.figma.com/v1" + path,
                                         headers={"X-Figma-Token": TOK})
            with urllib.request.urlopen(req, timeout=240) as r:
                b = r.read()
            p("  ->", b[:400])
            try:
                j = json.loads(b.decode("utf-8"))
                url = ((j.get("meta") or {}).get("video") or {}).get("url") or j.get("url")
                p("  url:", str(url)[:200])
                if url:
                    rq = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
                    with urllib.request.urlopen(rq, timeout=600) as rr:
                        data = rr.read()
                        ct = rr.headers.get("Content-Type")
                    p("  downloaded", len(data), "bytes ct=", ct)
                    open(os.path.join(QA, "banner-video.mp4"), "wb").write(data)
                    p("  saved _qa/banner-video.mp4")
            except Exception as e:
                p("  parse err", repr(e)[:160])
        except urllib.error.HTTPError as e:
            p("  HTTP", e.code, e.read(300).decode("utf-8", "ignore"))

open(os.path.join(QA, "video_node2.txt"), "w", encoding="utf-8").write("\n".join(log))
