"""导出每个内容页的整页参考图（用于 1:1 像素校验）。

Figma 导出的图片尺寸不一定等于 2×，因此同时记录真实缩放比 S = 实际宽 / 1920。

用法: python export_refs.py [tag ...]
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
