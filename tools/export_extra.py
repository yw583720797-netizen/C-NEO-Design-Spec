"""补导出：logo 图形（38x32 组合）"""
import json
import os
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUT = os.path.join(ROOT, "site", "assets", "img")
os.makedirs(OUT, exist_ok=True)

TARGETS = [
    ("logo-mark.png", "I1023:382;124:7", 2),   # logo frame 38x32
    ("icon-search.png", "I1023:382;145:360", 2),
    ("arrow-up.png", "I1656:4637;1656:4635", 2),
]


def get(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


for name, nid, scale in TARGETS:
    try:
        d = get(f"/images/{KEY}?ids={urllib.parse.quote(nid)}&format=png&scale={scale}")
        url = (d.get("images") or {}).get(nid)
        if not url:
            print("NO_URL", name, nid, d.get("err"))
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        open(os.path.join(OUT, name), "wb").write(data)
        print(f"OK {name} {len(data)/1024:.1f} KB")
    except Exception as e:
        print("ERR", name, repr(e)[:140])
