"""批量拉取所有内容页（FRAME）的完整节点树 + 图片资源映射。

用法:
  python fetch_frames.py list          # 只列出页面清单（名称 -> id）
  python fetch_frames.py fetch         # 拉全部（已存在则跳过）
  python fetch_frames.py fetch 6间距   # 只拉匹配的
  python fetch_frames.py images        # 拉 imageRef -> url 映射并下载原图
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
RAW = os.path.join(ROOT, ".figma", "raw")
FRAMES = os.path.join(RAW, "frames")
IMGDIR = os.path.join(ROOT, "site", "assets", "fig")
os.makedirs(FRAMES, exist_ok=True)
os.makedirs(IMGDIR, exist_ok=True)

# 需要跳过的顶层节点（组件集 / 辅助图形 / 重复画板）
SKIP_NAME = re.compile(r"^(菜单|top|分类卡片|Rectangle|image)", re.I)


def get(path, raw=False, retries=5):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK})
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read() if raw else json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read(300).decode("utf-8", "ignore")
            last = "HTTP %s %s" % (e.code, body)
            print("   ", last, flush=True)
            if e.code == 429:
                time.sleep(25 * (i + 1))
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(8 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:150]
            print("    retry:", last, flush=True)
            time.sleep(6)
    raise SystemExit("FAILED " + str(last))


def top_frames():
    """返回 [(name, id, w, h, x)]，来自两个 page 的 depth-2 缓存。"""
    out = []
    seen = {}
    for pid in ["0:1", "1054:552"]:
        p = os.path.join(RAW, "page_%s_d2.json" % pid.replace(":", "-"))
        if not os.path.exists(p):
            continue
        doc = list(json.load(open(p, encoding="utf-8"))["nodes"].values())[0]["document"]
        for n in doc.get("children", []):
            bb = n.get("absoluteBoundingBox") or {}
            w, h = bb.get("width") or 0, bb.get("height") or 0
            # 只要 1920 宽的正规模板页
            if abs(w - 1920) > 0.5 or h < 900:
                continue
            if SKIP_NAME.match(str(n.get("name", ""))):
                continue
            nm = str(n.get("name"))
            if nm in seen:
                continue
            seen[nm] = True
            out.append((nm, n["id"], w, h, bb.get("x")))
    out.sort(key=lambda t: (t[4] or 0))
    return out


def slug(name):
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", name).strip("_")


def cmd_list():
    for nm, nid, w, h, x in top_frames():
        tag = nid.replace(":", "-")
        cached = os.path.exists(os.path.join(FRAMES, tag + ".json"))
        print("%-10s %-42s %7d x %-7d  x=%-9s %s"
              % (nid, nm, w, h, x, "CACHED" if cached else ""))


def cmd_fetch(needles):
    todo = top_frames()
    if needles:
        todo = [t for t in todo if any(n in t[0] for n in needles)]
    print("待拉取 %d 个页面" % len(todo), flush=True)
    for nm, nid, w, h, x in todo:
        tag = nid.replace(":", "-")
        dst = os.path.join(FRAMES, tag + ".json")
        if os.path.exists(dst) and os.path.getsize(dst) > 5000:
            print("SKIP %-42s %s" % (nm, tag), flush=True)
            continue
        t0 = time.time()
        d = get("/files/%s/nodes?ids=%s&geometry=paths" % (KEY, urllib.parse.quote(nid)))
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        doc = list(d["nodes"].values())[0]["document"]
        stats = {}

        def walk(n):
            stats[n.get("type")] = stats.get(n.get("type"), 0) + 1
            for c in n.get("children", []):
                walk(c)

        walk(doc)
        print("OK   %-42s %s  %6.1fMB  %4.0fs  %s"
              % (nm, tag, os.path.getsize(dst) / 1048576, time.time() - t0,
                 json.dumps(stats, ensure_ascii=False, sort_keys=True)), flush=True)


def cmd_images():
    """拉取文件内所有 imageRef -> url，并下载到 site/assets/fig/"""
    d = get("/files/%s/images" % KEY)
    m = d.get("meta", {}).get("images", {})
    op = os.path.join(RAW, "image_refs.json")
    with open(op, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    print("imageRef 总数 =", len(m), "->", op, flush=True)
    # 只下载项目里真正被引用到的：由 build 阶段写入 want_images.json
    wantp = os.path.join(RAW, "want_images.json")
    want = json.load(open(wantp, encoding="utf-8")) if os.path.exists(wantp) else []
    if not want:
        print("（暂无 want_images.json，先跑 build 再用引用集合下载）", flush=True)
        return
    ok = miss = 0
    for ref in want:
        url = m.get(ref)
        name = os.path.join(IMGDIR, ref + ".png")
        if os.path.exists(name) and os.path.getsize(name) > 0:
            continue
        if not url:
            print("  NO URL", ref, flush=True)
            miss += 1
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cneo/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            ext = ".png"
            ct = r.headers.get("Content-Type") or ""
            if "jpeg" in ct or "jpg" in ct:
                ext = ".jpg"
            elif "webp" in ct:
                ext = ".webp"
            elif "gif" in ct:
                ext = ".gif"
            if ext != ".png":
                name = os.path.join(IMGDIR, ref + ext)
            open(name, "wb").write(data)
            ok += 1
        except Exception as e:
            print("  DL FAIL", ref, repr(e)[:90], flush=True)
            miss += 1
    print("下载完成 ok=%d miss=%d -> %s" % (ok, miss, IMGDIR), flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "list":
        cmd_list()
    elif args[0] == "fetch":
        cmd_fetch(args[1:])
    elif args[0] == "images":
        cmd_images()
    else:
        print(__doc__)
