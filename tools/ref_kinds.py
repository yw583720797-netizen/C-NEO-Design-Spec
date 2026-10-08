"""检查所有 banner 相关 imageRef 的原始文件类型，找真正的动图。"""
import json
import os
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
QA = os.path.join(ROOT, "_qa")
log = []

REFS = {
    "02bg 底图(当前页)": "19bf2dd80459e1c3e0a451d2d37011a335ba442c",
    "01bg 底图": "90a3310283f02abc5f79e2e37eacfbd4e298de97",
    "2433 波浪": "77c9ff0d77afa25f8a9d57f06ce69295790b793b",
    "01bg 波浪": "7b397ed390e5c1f9e1c5656c114fbc24e5c1f43f",
    "03bg 层1": "381f9b2ea8552533ac94b6c0122d52ff6a27965f",
    "03bg 层2": "669a6c09837015a71e398da5ed924688de9dfd73",
    "04bg 层1": "d53d823148c01a6f504b0cb7c1d49df19a997dca",
    "04bg 层2(627高)": "c2b5e8e4d13043b01f7495d36461540fcd13dbdc",
    "icon 颜色系统": "142080ea28b02b39221b00da757dc1b19b583471",
    "principle": "b38822ae0b9d0c993e6239ab9be287dc26dcf45b",
}

req = urllib.request.Request(f"https://api.figma.com/v1/files/{KEY}/images",
                             headers={"X-Figma-Token": TOK})
with urllib.request.urlopen(req, timeout=240) as r:
    imgs = (json.loads(r.read().decode("utf-8")).get("meta") or {}).get("images") or {}
log.append(f"total refs {len(imgs)}")

for name, ref in REFS.items():
    e = imgs.get(ref)
    url = e.get("url") if isinstance(e, dict) else e
    if not url:
        log.append(f"{name:22s} {ref[:12]}  NO ENTRY")
        continue
    rq = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
    with urllib.request.urlopen(rq, timeout=300) as rr:
        b = rr.read()
        ct = rr.headers.get("Content-Type")
    kind = "?"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        kind = "GIF"
        frames = b.count(b"\x00\x21\xf9\x04")
        kind += f" (frames~{frames})"
        open(os.path.join(QA, f"anim_{ref[:8]}.gif"), "wb").write(b)
    elif b[:8] == b"\x89PNG\r\n\x1a\n":
        kind = "PNG" + ("(APNG)" if b"acTL" in b[:200000] else "(static)")
    elif b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        kind = "WEBP" + ("(ANIM)" if b"ANIM" in b[:200000] else "(static)")
    log.append(f"{name:22s} {ref[:12]} ct={ct:12s} {len(b)/1024:8.0f}KB  {kind}")

open(os.path.join(QA, "ref_kinds.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
