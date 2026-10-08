"""导出颜色系统页所需的全部位图资源 -> site/assets/img/
用法: python export_images.py
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUT = os.path.join(ROOT, "site", "assets", "img")
os.makedirs(OUT, exist_ok=True)

# (输出文件名, figma node id, 期望尺寸)
TARGETS = [
    ("banner-bg.png",      "I1140:888;1090:569;1090:439", (1920, 564)),
    ("banner-icon.png",    "I1140:888;1124:907;1124:733", (600, 500)),
    ("principle.png",      "1023:388",                    (1200, 480)),
    ("basic-card.png",     "1023:505",                    (1200, 338)),
    ("basic-graphic.png",  "1046:398",                    (1200, 710)),
    ("palette-table-1.png", "1023:515",                   (1200, 1316)),
    ("palette-table-2.png", "1068:282",                   (1200, 1316)),
    ("avatar.png",         "I1023:382;2285:16089",        (32, 32)),
    ("logo.png",           "I1023:382;124:12",            (26, 32)),
    # 分类色版卡片底图 (Frame 20 区段的另一处 image)
    ("category-bg.png",    "I1140:888;1090:569;1090:439", None),
]


def get(path, retries=4):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read(300).decode('utf-8', 'ignore')}"
            print("   ", last)
            if e.code == 429:
                time.sleep(20 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:150]
            print("   retry:", last)
            time.sleep(4)
    raise SystemExit("FAILED " + str(last))


def main():
    seen = {}
    for name, nid, size in TARGETS:
        if nid in seen:
            # 复用已下载的
            src = os.path.join(OUT, seen[nid])
            dst = os.path.join(OUT, name)
            if not os.path.exists(dst):
                open(dst, "wb").write(open(src, "rb").read())
                print("COPY", name, "<-", seen[nid])
            continue

        for scale in (2, 1):
            try:
                d = get(f"/images/{KEY}?ids={urllib.parse.quote(nid)}&format=png&scale={scale}")
                url = (d.get("images") or {}).get(nid)
                if not url:
                    print("  NO_URL", name, nid, d.get("err"))
                    break
                req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    data = r.read()
                p = os.path.join(OUT, name)
                open(p, "wb").write(data)
                print(f"OK  {name:<22} @{scale}x  {len(data)/1024:8.1f} KB   ({nid})")
                seen[nid] = name
                break
            except SystemExit:
                print("  fail @", scale, name)
            time.sleep(0.4)
    print("\n-> ", OUT)
    for f in sorted(os.listdir(OUT)):
        print("   ", f, f"{os.path.getsize(os.path.join(OUT, f))/1024:.1f} KB")


if __name__ == "__main__":
    main()
