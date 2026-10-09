import base64
import json
import os
import urllib.request
import urllib.error

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUTDIR = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma"
os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(os.path.join(OUTDIR, "preview"), exist_ok=True)
H = {"User-Agent": UA, "Accept": "*/*", "Referer": f"https://www.figma.com/file/{KEY}/C-NEO-Design"}

meta = json.load(open(os.path.join(OUTDIR, "file_meta.json"), encoding="utf-8"))
print("checkpoint_token decoded:")
print("   ", base64.b64decode(meta["meta"]["checkpoint_token"]).decode("utf-8", "ignore"))
print("library_key:", meta["meta"]["library_key"][:40], "...")
cm = json.loads(meta["meta"]["client_meta"])
print("thumbnail_size:", cm.get("thumbnail_size"), "bg:", cm.get("background_color"))
print("render_coords:", json.dumps(cm.get("render_coordinates", cm), ensure_ascii=False)[:300])
print("=" * 60)

# signed s3 thumbnail (full res)
tu = meta["meta"]["thumbnail_url"]
try:
    req = urllib.request.Request(tu, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        d = r.read()
    p = os.path.join(OUTDIR, "preview", "thumb_full.webp")
    open(p, "wb").write(d)
    print("FULL_THUMB bytes", len(d), r.headers.get("Content-Type"), p)
except Exception as e:
    print("FULL_THUMB ERR", repr(e)[:200])
print("=" * 60)

# candidate content endpoints (no token)
cands = [
    f"https://www.figma.com/api/files/{KEY}/file_bundle",
    f"https://www.figma.com/api/files/{KEY}/download",
    f"https://www.figma.com/api/files/{KEY}/save_local_copy",
    f"https://www.figma.com/api/files/{KEY}/versions",
    f"https://www.figma.com/api/files/{KEY}/pages",
    f"https://www.figma.com/api/files/{KEY}/nodes?ids=0:1",
    f"https://www.figma.com/api/files/{KEY}/nodes?ids=0%3A1",
    f"https://www.figma.com/api/libraries/{meta['meta']['library_key']}",
]
for t in cands:
    try:
        req = urllib.request.Request(t, headers=H)
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read(500).decode("utf-8", "ignore")
            print("OK", r.status, r.headers.get("Content-Type"), t.rsplit("/", 1)[-1][:40])
            print("   ", b.replace("\n", " ")[:320])
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, t.rsplit("/", 1)[-1][:40], "|", e.read(150).decode("utf-8", "ignore").replace("\n", " "))
    except Exception as e:
        print("ERR", repr(e)[:120], t.rsplit("/", 1)[-1][:40])
