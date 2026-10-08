"""导出 视频 frame 合成图 + 拼一张对比条：旧 banner / 新 bg / 新合成。"""
import json
import os
import urllib.parse
import urllib.request
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
QA = os.path.join(ROOT, "_qa")
log = []


def api(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK, "User-Agent": "cneo/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


for nid, nm in (("2433:9045", "video_frame"), ("2433:9043", "bg_frame_composite")):
    d = api(f"/images/{KEY}?ids={urllib.parse.quote(nid)}&format=png&scale=1")
    url = d["images"].get(nid)
    if not url:
        log.append(f"NO_URL {nid}")
        continue
    req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    p = os.path.join(QA, nm + ".png")
    open(p, "wb").write(data)
    im = Image.open(p)
    log.append(f"{nm}: {im.size} {len(data)/1024:.0f}KB")

# 拼接对比
old = Image.open(os.path.join(ROOT, "site", "assets", "img", "banner-bg.png")).convert("RGB").resize((640, 188), Image.LANCZOS)
newbg = Image.open(os.path.join(QA, "layer_2433_9044.png")).convert("RGB").resize((640, 188), Image.LANCZOS)
vid = Image.open(os.path.join(QA, "video_frame.png")).convert("RGB").resize((640, 188), Image.LANCZOS)
pagecur = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB").crop((0, 0, 1920, 564)).resize((640, 188), Image.LANCZOS)

W, H = 640, 188
out = Image.new("RGB", (W * 2 + 12, H * 2 + 12), (255, 255, 255))
out.paste(old, (0, 0))
out.paste(newbg, (W + 12, 0))
out.paste(vid, (0, H + 12))
out.paste(pagecur, (W + 12, H + 12))
dst = os.path.join(QA, "banner_compare.png")
out.save(dst)
log.append("saved " + dst + "  (TL=旧banner图 TR=新bg BL=视频合成 BR=当前页面渲染)")

open(os.path.join(QA, "banner_compare.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
