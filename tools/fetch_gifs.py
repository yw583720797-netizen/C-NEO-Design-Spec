# -*- coding: utf-8 -*-
"""把設計稿裡真正的動圖（Figma 的 gifRef）抓到本地，供站點直接播放。

背景
----
Figma 對「動圖填充」會在 fills 裡同時給兩個 ref：
  imageRef → 靜態首幀 PNG（圖片服務只導得出這個）
  gifRef   → 原始 GIF 檔（只有它才是會動的）
以前的 scan_gifs.py 只查了 imageRef，所以結論是「稿裡沒有動圖」——是漏查。
全稿 gifRef 共 2 個，都在 12动效 (1112-497) 的「設計原則」三張卡片裡。

產出:
  site/assets/gif/<gifRef>.gif
  site/assets/gif/_map.json     {gifRef: {"f": 檔名, "w":…, "h":…, "frames":…, "bytes":…}}
"""
import collections
import json
import os
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
URLMAP = os.path.join(ROOT, ".figma", "raw", "images_url.json")
OUT = os.path.join(ROOT, "site", "assets", "gif")
os.makedirs(OUT, exist_ok=True)


def used_gifs():
    """掃描所有幀，收集 gifRef -> 用到它的節點資訊。"""
    out = collections.defaultdict(list)

    def walk(n, page):
        for f in n.get("fills") or []:
            if isinstance(f, dict) and f.get("gifRef"):
                bb = n.get("absoluteBoundingBox") or {}
                out[f["gifRef"]].append({
                    "page": page, "id": n.get("id"), "name": n.get("name"),
                    "imageRef": f.get("imageRef"),
                    "w": round(bb.get("width") or 0), "h": round(bb.get("height") or 0),
                    "mode": f.get("scaleMode") or "FILL",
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


def gif_frames(path):
    """幀數。優先問 Pillow（準），沒有 Pillow 就退化成「默認 1」。"""
    try:
        from PIL import Image, ImageSequence
    except ImportError:
        return None
    with Image.open(path) as im:
        return sum(1 for _ in ImageSequence.Iterator(im))


def main():
    refs = used_gifs()
    urls = json.load(open(URLMAP, encoding="utf-8"))
    print("gifRef 去重 %d 個" % len(refs), flush=True)
    mp = {}
    for i, (ref, nodes) in enumerate(sorted(refs.items())):
        u = urls.get(ref)
        if not u:
            print("  無 URL，跳過", ref, flush=True)
            continue
        dst = os.path.join(OUT, ref + ".gif")
        if not os.path.exists(dst):
            with urllib.request.urlopen(u, timeout=300) as r:
                data = r.read()
            open(dst, "wb").write(data)
        data = open(dst, "rb").read()
        sig = data[:6]
        if sig not in (b"GIF87a", b"GIF89a"):
            print("  不是 GIF！", ref, sig, flush=True)
            continue
        n0 = nodes[0]
        mp[ref] = {"f": os.path.basename(dst), "w": n0["w"], "h": n0["h"],
                   "mode": n0["mode"], "frames": gif_frames(dst),
                   "bytes": len(data), "pages": sorted({x["page"] for x in nodes})}
        print("  %s  %dx%d  %s 幀  %.0fKB  用於 %s"
              % (ref[:12], n0["w"], n0["h"], mp[ref]["frames"],
                 len(data) / 1024, ",".join(mp[ref]["pages"])), flush=True)
    json.dump(mp, open(os.path.join(OUT, "_map.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("動圖 %d 個 -> site/assets/gif/" % len(mp))


if __name__ == "__main__":
    main()
