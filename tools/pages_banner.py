"""看各页 banner组合 实例用的是静态(02bg)还是动图(01bg)。"""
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


def api(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK, "User-Agent": "cneo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        log.append(f"HTTP {e.code} {path}")
        return None


IDS = ["1090:469", "1090:476", "1090:506", "1090:687", "1124:779", "1170:930",
       "1407:1706", "1090:490"]
d = api(f"/files/{KEY}/nodes?ids={urllib.parse.quote(','.join(IDS))}&depth=3")
if d:
    for nid in IDS:
        v = (d.get("nodes") or {}).get(nid)
        if not v:
            log.append(f"--- {nid}: (not returned)")
            continue
        n = v["document"]
        log.append(f"--- {nid} [{n.get('type')}] {n.get('name')!r}")
        txt = json.dumps(n, ensure_ascii=False)
        log.append(f"    含 视频 子帧: {'视频' in txt}   含 波浪: {'极简抽象流体波浪' in txt}"
                   f"   含 Rectangle 897: {'Rectangle 897' in txt}")
        # 列出背景图子树的层
        def walk(x, dep=0):
            nm = x.get("name", "")
            if any(k in nm for k in ("背景图", "视频", "bg", "遮罩", "波浪", "Rectangle 897")) or dep == 0:
                refs = [f.get("imageRef", "")[:8] for f in (x.get("fills") or [])
                        if isinstance(f, dict) and f.get("type") == "IMAGE"]
                log.append("     " + "  " * dep + f"[{x.get('type')}] {nm[:40]!r} refs={refs}")
            for c in x.get("children") or []:
                walk(c, dep + 1)
        walk(n)

open(os.path.join(QA, "pages_banner.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
