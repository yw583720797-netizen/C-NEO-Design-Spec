# -*- coding: utf-8 -*-
"""导出 PATTERN（网格/图案）填充所在的整个节点为 2x PNG。

Figma 的 PATTERN 填充无法用 CSS 简单等价，最稳的做法是把「带该填充的那个节点」
整块导出成图片，编译期再用作 background-image（background-size:100% 100%）。

映射键: pat:<nodeId>|<w>|<h>|PATTERN

用法:
  python export_pattern.py           # 导出缺失项
  python export_pattern.py --list    # 只列出
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
OUT = os.path.join(ROOT, "site", "assets", "fig")
MAP = os.path.join(OUT, "_map.json")
SCALE = 2


def get(url, retries=5):
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOK})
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
    raise SystemExit("失败: " + str(last))


def fetch_bytes(url, retries=4):
    req = urllib.request.Request(url)
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except Exception as e:
            print("   img retry", repr(e)[:90], flush=True)
            time.sleep(5 * (i + 1))
    raise SystemExit("图片下载失败")


def targets():
    """返回 [{'nid','w','h','page'}]，同一 nodeId 去重。"""
    seen = {}
    for f in sorted(os.listdir(FRAMES)):
        if not f.endswith(".json"):
            continue
        d = json.load(open(os.path.join(FRAMES, f), encoding="utf-8"))
        for v in d["nodes"].values():
            stack = [v["document"]]
            while stack:
                n = stack.pop()
                for fl in n.get("fills") or []:
                    if isinstance(fl, dict) and fl.get("type") == "PATTERN":
                        bb = n.get("absoluteBoundingBox") or {}
                        if bb.get("width") and bb.get("height"):
                            seen[n["id"]] = {"nid": n["id"], "w": bb["width"],
                                             "h": bb["height"], "page": f[:-5]}
                stack.extend(n.get("children") or [])
    return list(seen.values())


def key_of(t):
    return "pat:%s|%.2f|%.2f|PATTERN" % (t["nid"], t["w"], t["h"])


def main():
    ts = targets()
    m = json.load(open(MAP, encoding="utf-8")) if os.path.exists(MAP) else {}
    todo = [t for t in ts if key_of(t) not in m]
    print("PATTERN 节点 %d 个，待导出 %d 个" % (len(ts), len(todo)))
    if "--list" in sys.argv:
        for t in ts:
            print("  ", key_of(t), t["page"], "已存在" if key_of(t) in m else "")
        return
    if not todo:
        return
    ids = ",".join(t["nid"] for t in todo)
    d = get("https://api.figma.com/v1/images/%s?ids=%s&format=png&scale=%d" % (KEY, ids, SCALE))
    urls = d.get("images") or {}
    for t in todo:
        u = urls.get(t["nid"])
        if not u:
            print("  未返回 URL:", t["nid"])
            continue
        b = fetch_bytes(u)
        name = "p%s.png" % t["nid"].replace(":", "")
        open(os.path.join(OUT, name), "wb").write(b)
        m[key_of(t)] = {"f": name, "nid": t["nid"], "w": t["w"], "h": t["h"],
                        "mode": "PATTERN", "ref": "pat:" + t["nid"], "bytes": len(b)}
        print("  OK %-12s %s %dx%d %.0fKB" % (t["nid"], name, t["w"], t["h"], len(b) / 1024))
    json.dump(m, open(MAP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("映射 ->", MAP, len(m), "条")


if __name__ == "__main__":
    main()
