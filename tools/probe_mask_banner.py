"""探查两件事：
1) 「7颜色系统/遮罩」节点的真实参数（渐变色标、BACKGROUND_BLUR 半径、混合模式、z 序）
2) banner 背景图 imageRef 的原始文件是否为动图（GIF/WebP/APNG）
"""
import json
import os
import struct
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUT = os.path.join(ROOT, "_qa")
os.makedirs(OUT, exist_ok=True)

log = []


def p(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print(s)


# ---------- 1. 走树找遮罩 ----------
tree = json.load(open(os.path.join(ROOT, ".figma", "raw", "tree_1023-374.json"), encoding="utf-8"))
root = tree["document"]["children"][0] if "document" in tree else tree["nodes"]


def walk(n, depth=0, path=""):
    nm = n.get("name", "")
    bb = n.get("absoluteBoundingBox") or {}
    here = path + "/" + nm
    if nm in ("遮罩",) and abs(bb.get("height", 0) - 100) < 0.5:
        p("=" * 70)
        p("FOUND", here, "id=", n.get("id"), "type=", n.get("type"))
        p("  box", bb.get("x"), bb.get("y"), bb.get("width"), bb.get("height"))
        p("  visible", n.get("visible"), "opacity", n.get("opacity"))
        p("  blendMode", n.get("blendMode"), "isMask", n.get("isMask"))
        p("  effects", json.dumps(n.get("effects"), ensure_ascii=False))
        p("  fills", json.dumps(n.get("fills"), ensure_ascii=False))
        p("  children", [c.get("name") for c in n.get("children", [])])
        for c in n.get("children", []):
            p("   -- child", c.get("name"), c.get("type"), json.dumps(c.get("effects"), ensure_ascii=False))
            p("      fills", json.dumps(c.get("fills"), ensure_ascii=False))
    for c in n.get("children", []) or []:
        walk(c, depth + 1, here)


if isinstance(root, dict) and "document" in tree:
    walk(tree["document"])
else:
    for v in tree["nodes"].values():
        walk(v["document"])

# ---------- 2. 找 banner bg 的 imageRef ----------
p("=" * 70)
REFS = []


def walk2(n):
    if n.get("fills"):
        for f in n["fills"]:
            if f.get("type") == "IMAGE" and f.get("imageRef"):
                bb = n.get("absoluteBoundingBox") or {}
                REFS.append((n.get("name"), f["imageRef"], f.get("scaleMode"),
                             round(bb.get("width", 0)), round(bb.get("height", 0))))


def walk_all(n):
    walk2(n)
    for c in n.get("children", []) or []:
        walk_all(c)


if "document" in tree:
    walk_all(tree["document"])
else:
    for v in tree["nodes"].values():
        walk_all(v["document"])

seen = {}
for nm, ref, sm, w, h in REFS:
    seen.setdefault(ref, (nm, sm, w, h))
for ref, (nm, sm, w, h) in seen.items():
    p(f"imageRef {ref}  {nm:<16} {w}x{h} {sm}")

# ---------- 3. 取原始图 ----------
d = None
for attempt in range(3):
    try:
        req = urllib.request.Request(
            f"https://api.figma.com/v1/files/{KEY}/images",
            headers={"X-Figma-Token": TOK})
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode("utf-8"))
        break
    except Exception as e:
        p("images endpoint retry:", repr(e)[:120])

if d:
    imgs = (d.get("meta") or {}).get("images") or {}
    p("images endpoint count:", len(imgs))
    target_ref = "19bf2dd80459e1c3e0a4"
    e = imgs.get(target_ref)
    p("banner ref entry:", json.dumps(e, ensure_ascii=False)[:400])
    if e and e.get("url"):
        url = e["url"]
        req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = r.read()
            ct = r.headers.get("Content-Type")
        p("content-type", ct, "bytes", len(data))
        p("magic", data[:12])
        kind = "?"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            frames = data.count(b"\x00\x21\xf9\x04")
            kind = "GIF  frames~=%d" % frames
        elif data[:8] == b"\x89PNG\r\n\x1a\n":
            kind = "PNG " + ("(APNG)" if b"acTL" in data[:4096] else "(static)")
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            kind = "WEBP " + ("(animated)" if b"ANIM" in data[:4096] else "(static)")
        p("kind", kind)
        ext = ".gif" if data[:6] in (b"GIF87a", b"GIF89a") else (
            ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".bin")
        open(os.path.join(OUT, "banner_original" + ext), "wb").write(data)
        p("saved ->", os.path.join(OUT, "banner_original" + ext))

# banner-icon 也一起看看
p("=" * 70)
for nm, ref in (("icon", "142080ea28b02b39221b"),):
    if d:
        e = ((d.get("meta") or {}).get("images") or {}).get(ref)
        p(nm, "entry:", json.dumps(e, ensure_ascii=False)[:300])
        if e and e.get("url"):
            req = urllib.request.Request(e["url"], headers={"User-Agent": "cneo/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
                ct = r.headers.get("Content-Type")
            p("  ct", ct, "bytes", len(data), "magic", data[:8])
            if data[:6] in (b"GIF87a", b"GIF89a"):
                p("  -> GIF!")
                open(os.path.join(OUT, "icon_original.gif"), "wb").write(data)

open(os.path.join(OUT, "probe_mask_banner.txt"), "w", encoding="utf-8").write("\n".join(log))
