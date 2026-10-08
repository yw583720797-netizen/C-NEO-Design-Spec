"""在 /v1/files/{key}/images 的映射里按前缀找 banner 原图，并判断是否为动图。"""
import json
import os
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUT = os.path.join(ROOT, "_qa")

req = urllib.request.Request(f"https://api.figma.com/v1/files/{KEY}/images",
                             headers={"X-Figma-Token": TOK})
with urllib.request.urlopen(req, timeout=180) as r:
    d = json.loads(r.read().decode("utf-8"))
imgs = (d.get("meta") or {}).get("images") or {}
log = []
log.append("keys sample: " + ", ".join(list(imgs)[:3]))

WANT = {
    "19bf2dd80459e1c3e0a451d2d37011a335ba442c": "banner-bg",
    "142080ea28b02b39221b00da757dc1b19b583471": "banner-icon",
}


def probe(name, ref):
    hit = imgs.get(ref)
    if not hit:
        cand = [k for k in imgs if k.startswith(ref[:12])]
        log.append(f"{name}: exact miss, prefix candidates={cand[:3]}")
        if cand:
            hit = imgs[cand[0]]
    if not hit:
        log.append(f"{name}: NO ENTRY")
        return
    log.append(f"{name}: {json.dumps(hit, ensure_ascii=False)[:200]}")
    url = hit["url"] if isinstance(hit, dict) else hit
    if not url:
        return
    req2 = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
    with urllib.request.urlopen(req2, timeout=300) as r2:
        data = r2.read()
        ct = r2.headers.get("Content-Type")
    kind = "?"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        kind = "GIF"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        kind = "PNG" + ("(APNG)" if b"acTL" in data[:200000] else "(static)")
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind = "WEBP" + ("(ANIM)" if b"ANIM" in data[:200000] else "(static)")
    elif data[:4] == b"\x00\x00\x00\x18" or data[4:8] == b"ftyp":
        kind = "MP4"
    log.append(f"   ct={ct} bytes={len(data)} magic={data[:12]!r} => {kind}")
    ext = {"GIF": ".gif", "PNG": ".png", "WEBP": ".webp", "MP4": ".mp4"}.get(kind.split("(")[0], ".bin")
    dst = os.path.join(OUT, f"{name}{ext}")
    open(dst, "wb").write(data)
    log.append(f"   saved {dst}")


probe("banner-bg", "19bf2dd80459e1c3e0a451d2d37011a335ba442c")
probe("banner-icon", "142080ea28b02b39221b00da757dc1b19b583471")
open(os.path.join(OUT, "probe_ref.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
