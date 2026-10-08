# -*- coding: utf-8 -*-
"""扫描设计稿里所有图片填充，识别哪些原图是 GIF 动图，并下载为本地动图资源。

输出:
  .figma/raw/gifs.json      {imageRef: {url, nodeIds, w, h, frames, bytes}}
  site/assets/gif/<ref>.gif 动图文件
"""
import json
import os
import sys
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
URLMAP = os.path.join(ROOT, ".figma", "raw", "images_url.json")
OUT = os.path.join(ROOT, ".figma", "raw", "gifs.json")
GIFDIR = os.path.join(ROOT, "site", "assets", "gif")
os.makedirs(GIFDIR, exist_ok=True)


def used_refs():
    """扫描所有帧，收集 imageRef -> [节点信息]"""
    import collections
    out = collections.defaultdict(list)

    def walk(n, page):
        for f in n.get("fills") or []:
            if isinstance(f, dict) and f.get("type") == "IMAGE" and f.get("imageRef"):
                bb = n.get("absoluteBoundingBox") or {}
                out[f["imageRef"]].append({
                    "page": page, "id": n.get("id"), "name": n.get("name"),
                    "w": round(bb.get("width") or 0), "h": round(bb.get("height") or 0),
                    "visible": n.get("visible", True),
                })
        for c in n.get("children") or []:
            walk(c, page)

    for f in sorted(os.listdir(FRAMES)):
        if not f.endswith(".json"):
            continue
        d = json.load(open(os.path.join(FRAMES, f), encoding="utf-8"))
        for v in d["nodes"].values():
            walk(v["document"], f[:-5])
    return out


def probe(url):
    """读取头部字节判断是不是 GIF"""
    try:
        req = urllib.request.Request(url, headers={"Range": "bytes=0-15"})
        with urllib.request.urlopen(req, timeout=60) as r:
            head = r.read(16)
        return head
    except Exception as e:
        return b"ERR:" + repr(e)[:60].encode()


def gif_frames(data):
    """粗略统计 GIF 帧数（数 image descriptor 0x2C）"""
    n = 0
    i = 13
    # 跳过全局色表
    if data[10] & 0x80:
        i += 3 * (2 ** ((data[10] & 0x07) + 1))
    while i < len(data) - 1:
        b = data[i]
        if b == 0x2C:
            n += 1
            i += 10
            if i - 1 < len(data) and data[i - 1] & 0x80:
                i += 3 * (2 ** ((data[i - 1] & 0x07) + 1))
            # 跳过 LZW 数据子块
            while i < len(data) and data[i]:
                i += data[i] + 1
            i += 1
        elif b == 0x21:
            i += 2
            while i < len(data) and data[i]:
                i += data[i] + 1
            i += 1
        elif b == 0x3B:
            break
        else:
            i += 1
    return n


def main():
    refs = used_refs()
    urls = json.load(open(URLMAP, encoding="utf-8"))
    print("帧内引用图片 %d 个（不同 ref）" % len(refs), flush=True)
    hits = {}
    miss = 0
    for i, (ref, nodes) in enumerate(sorted(refs.items())):
        u = urls.get(ref)
        if not u:
            miss += 1
            continue
        head = probe(u)
        if head[:6] in (b"GIF87a", b"GIF89a"):
            hits[ref] = {"url": u, "nodes": nodes, "sig": head[:6].decode("ascii", "ignore")}
        if (i + 1) % 50 == 0:
            print("  probed %d/%d  gif=%d" % (i + 1, len(refs), len(hits)), flush=True)
    print("GIF 命中 %d 个（无 url %d）" % (len(hits), miss), flush=True)

    # 下载 GIF 并统计帧数
    for ref, info in hits.items():
        p = os.path.join(GIFDIR, ref + ".gif")
        if not os.path.exists(p):
            try:
                with urllib.request.urlopen(info["url"], timeout=300) as r:
                    data = r.read()
                open(p, "wb").write(data)
            except Exception as e:
                print("  下载失败", ref, repr(e)[:80], flush=True)
                continue
        data = open(p, "rb").read()
        info["bytes"] = len(data)
        info["frames"] = gif_frames(data)
        info["file"] = os.path.basename(p)
        info["w"] = info["nodes"][0]["w"]
        info["h"] = info["nodes"][0]["h"]
    json.dump({k: v for k, v in hits.items() if v.get("frames")},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    real = [v for v in hits.values() if v.get("frames", 0) > 1]
    print("真动图（>1 帧）: %d" % len(real), flush=True)
    for ref, v in sorted(hits.items(), key=lambda x: -x[1].get("frames", 0))[:20]:
        print("  %-42s frames=%-4s %sx%s %6.1fKB used by %d nodes" % (
            ref[:40], v.get("frames"), v.get("w"), v.get("h"),
            (v.get("bytes") or 0) / 1024, len(v["nodes"])), flush=True)


if __name__ == "__main__":
    main()
