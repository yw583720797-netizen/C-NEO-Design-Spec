#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""產物守衛：列出「已經交付給用戶看過」的檔案，清理前必須先看這份白名單。

背景（硬約定 89）：WorkBuddy 的「查看所有產物 (N)」面板，口徑是
`~/.workbuddy/artifact-index/<conversationId>.json` 裏
`_meta.sourceTool == "PresentFiles"` 的條目，記的是**絕對路徑**。
檔案一旦沒了，卡片就是死的；而 `_qa/` 這類目錄被 gitignore，git 也救不回來。
2026-10-09 就是因為沒看白名單，把 40 個交付產物刪掉（事後從 blob 庫撈回 28 個）。

三步：
  1. 找索引 → 篩 PresentFiles → 去重（同名取最新一次）
  2. 標出每個檔的狀態，並**特別標出「白名單 ∩ 被 gitignore」這個高危交集**
     —— 這些檔既不會進 git，又落在 `git clean` / `rd /s /q` 的射程裏
  3. `--recover` 時，對已丟失的檔嘗試從 `~/.workbuddy/blobs/` 還原
     （唯一同字節數 + magic 校驗）

用法：
  python tools/artifact_guard.py                 # 只列白名單（清理前跑這個）
  python tools/artifact_guard.py --recover       # 嘗試還原丟失項
  python tools/artifact_guard.py --conversation <id>
"""
import collections
import glob
import json
import os
import struct
import subprocess
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
USER = os.path.join(os.path.expanduser("~"), ".workbuddy")
INDEX = os.path.join(USER, "artifact-index")
BLOBS = os.path.join(USER, "blobs")

MAGIC = {b"\x89PNG\r\n\x1a\n": "PNG", b"RIFF": "WEBP", b"GIF8": "GIF", b"\xff\xd8\xff": "JPEG"}


def pick_index(conv=None):
    """挑出屬於本倉庫的索引；多個命中時取 PresentFiles 最多的那個。"""
    best = None
    for f in sorted(glob.glob(os.path.join(INDEX, "*.json"))):
        if conv and conv not in os.path.basename(f):
            continue
        try:
            j = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hits = sum(1 for x in j.get("artifacts", [])
                   if urllib.parse.unquote(x.get("uri", "").replace("file:///", ""))
                   .replace("\\", "/").startswith(ROOT))
        if hits and (best is None or hits > best[1]):
            best = (f, hits, j)
    return best


def path_of(x):
    return urllib.parse.unquote(x.get("uri", "").replace("file:///", "")).replace("\\", "/")


def is_ignored(p):
    """回傳 git 是否忽略該路徑（忽略 = 不進版本歷史 = 刪了沒得救）。"""
    try:
        r = subprocess.run(["git", "check-ignore", "-q", p], cwd=ROOT)
        return r.returncode == 0
    except OSError:
        return False


def blob_index():
    by = collections.defaultdict(list)
    for f in glob.glob(os.path.join(BLOBS, "*", "*")):
        try:
            by[os.path.getsize(f)].append(f)
        except OSError:
            pass
    return by


def recover(name, want_size, dest, by):
    """唯一同字節數 + magic 校驗 → 回寫。回傳 (成功, 說明)。"""
    cand = by.get(want_size, [])
    if len(cand) != 1:
        return False, "blob 命中 %d 個（不唯一）" % len(cand)
    head = open(cand[0], "rb").read(8)
    kind = next((k for m, k in MAGIC.items() if head.startswith(m)), None)
    if kind is None:
        return False, "blob 不是已知二進位格式"
    if kind == "PNG":
        h = open(cand[0], "rb").read(24)
        w, hh = struct.unpack(">II", h[16:24])
        if not (50 <= w <= 20000 and 50 <= hh <= 40000):
            return False, "PNG 尺寸離譜 %dx%d" % (w, hh)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(cand[0], "rb") as src, open(dest, "wb") as dst:
        dst.write(src.read())
    return True, "%s %s" % (kind, os.path.relpath(dest, ROOT))


def main():
    args = sys.argv[1:]
    conv = args[args.index("--conversation") + 1] if "--conversation" in args else None
    hit = pick_index(conv)
    if not hit:
        raise SystemExit("找不到屬於 %s 的 artifact-index" % ROOT)
    idx, n, j = hit
    print("索引：%s（%d 條指向本倉庫）\n" % (os.path.basename(idx), n))

    seen = collections.OrderedDict()
    for x in j.get("artifacts", []):
        if (x.get("_meta") or {}).get("sourceTool") != "PresentFiles":
            continue
        if not path_of(x).startswith(ROOT):
            continue
        seen[x.get("name")] = x                    # 同名取最後一次（索引是追加的）

    by = blob_index() if "--recover" in args else None
    live, gone, risky = [], [], []
    for name, x in seen.items():
        p = path_of(x)
        if os.path.exists(p):
            live.append(name)
            if is_ignored(p):
                risky.append(name)
        else:
            gone.append((name, p, x.get("size")))

    print("交付白名單（PresentFiles）共 %d 項：仍在 %d / 已丟失 %d\n"
          % (len(seen), len(live), len(gone)))
    if risky:
        print("⚠ 高危 %d 項 —— 已交付、但所在目錄被 gitignore（刪了 git 也救不回）：" % len(risky))
        for nm in sorted(risky):
            print("   ⚠ %-34s %s" % (nm, os.path.relpath(path_of(seen[nm]), ROOT)))
        print()
    if gone:
        print("已丟失：")
        for nm, p, s in sorted(gone, key=lambda r: -(r[2] or 0)):
            line = "   ✗ %-34s %s" % (nm, os.path.relpath(p, ROOT))
            if "--recover" in args:
                ok, why = recover(nm, s, p, by)
                line += "   -> %s %s" % ("還原" if ok else "放棄", why)
            print(line)

    print("\n結論：刪 `_qa/`、`.figma/` 這類被 gitignore 的目錄前，"
          "上面 ⚠ 與 ▸ 的檔一個都不許刪。")


if __name__ == "__main__":
    main()
