"""按节点导出所有 IMAGE 填充为 2x PNG（含 banner 底图/动效层/图标）。

同 (imageRef, 宽, 高, scaleMode) 的节点只导一次，结果去重复用。

用法:
  python export_nodes.py            # 导出全部缺失项
  python export_nodes.py --list     # 只统计
"""
import hashlib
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
OUT = os.path.join(ROOT, "site", "assets", "fig")
MAP = os.path.join(OUT, "_map.json")
os.makedirs(OUT, exist_ok=True)
SCALE = 2
BATCH = 50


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
                time.sleep(15 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:120]
            time.sleep(5)
    raise SystemExit("FAILED " + str(last))


def collect():
    """返回 {(ref,w,h,mode): (node_id, 出现次数)}"""
    items = {}
    for fn in sorted(os.listdir(FRAMES)):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(FRAMES, fn), encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]

        def walk(n):
            for f in n.get("fills") or []:
                if not isinstance(f, dict) or f.get("type") != "IMAGE":
                    continue
                bb = n.get("absoluteBoundingBox") or {}
                w = bb.get("width")
                h = bb.get("height")
                if not w or not h:
                    continue
                mode = f.get("scaleMode") or "FILL"
                k = "%s|%.2f|%.2f|%s" % (f.get("imageRef"), w, h, mode)
                if k in items:
                    items[k] = (items[k][0], items[k][1] + 1)
                else:
                    items[k] = (n["id"], 1)
            for c in n.get("children", []):
                walk(c)

        walk(doc)
    return items


def fkey(k):
    return hashlib.md5(k.encode("utf-8")).hexdigest()[:12]


def main():
    items = collect()
    existing = {}
    if os.path.exists(MAP):
        existing = json.load(open(MAP, encoding="utf-8"))
    todo = []
    for k, (nid, cnt) in items.items():
        fk = fkey(k)
        fn = "i%s.png" % fk
        if existing.get(k, {}).get("f") and os.path.exists(os.path.join(OUT, existing[k]["f"])):
            continue
        todo.append((k, nid, fn))
    print("去重后需要 %d 张，已有 %d 张，待导出 %d 张"
          % (len(items), len(items) - len(todo), len(todo)), flush=True)
    if "--list" in sys.argv:
        return
    if "--limit" in sys.argv:
        lim = int(sys.argv[sys.argv.index("--limit") + 1])
        todo = todo[:lim]
        print("本次只导 %d 张" % len(todo), flush=True)

    done = 0
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        ids = ",".join(c[1] for c in chunk)
        try:
            d = get("/images/%s?ids=%s&format=png&scale=%d"
                    % (KEY, urllib.parse.quote(ids, safe=",:;"), SCALE))
        except SystemExit as e:
            print("  批次失败，跳过：", str(e)[:120], flush=True)
            continue
        urls = d.get("images") or {}
        err = d.get("err")
        if err:
            print("   batch err:", str(err)[:150], flush=True)
        for k, nid, fn in chunk:
            u = urls.get(nid)
            if not u:
                print("   NO_URL", nid, k[:40], flush=True)
                continue
            dst = os.path.join(OUT, fn)
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "cneo/1.0"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    data = r.read()
                open(dst, "wb").write(data)
            except Exception as e:
                print("   DL FAIL", nid, repr(e)[:90], flush=True)
                continue
            ref, w, h, mode = k.split("|")
            existing[k] = {"f": fn, "nid": nid, "w": float(w), "h": float(h),
                           "mode": mode, "ref": ref, "bytes": len(data)}
            done += 1
        json.dump(existing, open(MAP, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("  批次 %d/%d 累计 %d 张" % (i // BATCH + 1, (len(todo) + BATCH - 1) // BATCH, done),
              flush=True)
        time.sleep(1.2)
    total = sum(v.get("bytes", 0) for v in existing.values())
    print("\n导出完成 %d 张，磁盘 %.1f MB" % (len(existing), total / 1048576), flush=True)


if __name__ == "__main__":
    main()
