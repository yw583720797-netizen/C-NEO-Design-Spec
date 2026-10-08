import json
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUTDIR = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma"

import os
os.makedirs(OUTDIR, exist_ok=True)

# 1. oEmbed full json
req = urllib.request.Request(
    f"https://www.figma.com/api/oembed?url=https%3A%2F%2Fwww.figma.com%2Fdesign%2F{KEY}%2FC-NEO-Design",
    headers={"User-Agent": UA},
)
with urllib.request.urlopen(req, timeout=25) as r:
    meta = json.loads(r.read().decode("utf-8"))
print(json.dumps(meta, ensure_ascii=False, indent=2))

thumb = meta.get("thumbnail_url")
if thumb:
    req2 = urllib.request.Request(thumb, headers={"User-Agent": UA})
    with urllib.request.urlopen(req2, timeout=30) as r2:
        ct = r2.headers.get("Content-Type")
        data = r2.read()
    ext = ".png" if "png" in (ct or "") else ".jpg"
    p = os.path.join(OUTDIR, "canvas_overview" + ext)
    with open(p, "wb") as f:
        f.write(data)
    print("THUMB_OK", ct, len(data), p)
