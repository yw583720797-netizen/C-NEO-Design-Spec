"""【已廢棄 · 勿再使用】整页参考图导出（用 `reexport_refs.py` 取代）。

為什麼廢棄：它固定問 `scale=2`，而 Figma 對超大圖有**邊長 16384 / 總像素 2^25**
兩條上限，超限就把整張圖**均勻縮小**；它再把「實際寬 / 1920」寫成 S，於是 S 必然
**偏大**（實測中位 +0.019%、最差 +0.081%）——截圖後內容比參考圖大 ε，長頁出現
`dy ≈ ε·y` 的假位移（0.019% × 15000px ≈ 2.8 css px，足以讓長頁 MAE 虛高 39%）。
`reexport_refs.py` 改成**自選倍率並事後校驗回傳尺寸**，倍率恆被 Figma 原樣採納。

用法: python export_refs.py [tag ...]      # ← 會污染 _meta.json，請改用 reexport_refs.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
os.makedirs(REFS, exist_ok=True)


def get(path, retries=5):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read(200).decode("utf-8", "ignore")
            last = "HTTP %s %s" % (e.code, body)
            print("   ", last, flush=True)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(20 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:120]
            time.sleep(6)
    raise SystemExit("FAILED " + str(last))


def main():
    tags = sys.argv[1:]
    if not tags:
        tags = [f[:-5] for f in sorted(os.listdir(FRAMES)) if f.endswith(".json")]
    meta = {}
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        meta = json.load(open(mp, encoding="utf-8"))
    for tag in tags:
        dst = os.path.join(REFS, tag + ".png")
        if os.path.exists(dst) and os.path.getsize(dst) > 2000:
            print("SKIP", tag, flush=True)
            continue
        nid = tag.replace("-", ":", 1)
        # 只把最后一个 - 还原成 :   （节点 id 形如 1023:374）
        parts = tag.split("-")
        nid = parts[0] + ":" + parts[1]
        url = None
        for scale in (2, 1):
            d = get("/images/%s?ids=%s&format=png&scale=%d"
                    % (KEY, urllib.parse.quote(nid), scale))
            url = (d.get("images") or {}).get(nid)
            if url:
                break
            print("   no url @%d  %s" % (scale, d.get("err")), flush=True)
        if not url:
            print("FAIL", tag, flush=True)
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
        open(dst, "wb").write(data)
        try:
            from PIL import Image
            im = Image.open(dst)
            S = im.size[0] / 1920.0
            meta[tag] = {"w": im.size[0], "h": im.size[1], "S": round(S, 6)}
            print("OK %-12s %5dx%-6d S=%.5f  %6.0fKB" % (tag, im.size[0], im.size[1], S, len(data) / 1024),
                  flush=True)
        except Exception as e:
            print("OK %-12s (PIL 不可用 %s)" % (tag, e), flush=True)
        json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n->", REFS)


if __name__ == "__main__":
    main()
