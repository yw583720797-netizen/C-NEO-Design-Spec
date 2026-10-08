# -*- coding: utf-8 -*-
"""由 `_miaoda/upload/_manifest.json` 生成上傳清單 `_list.tsv`。

格式是 `站內相對路徑 <TAB> 上傳集內相對路徑`，每行一條，餵給
`tools/miaoda_upload.sh`。

為什麼單獨做成一支：先前這步是臨時寫的 Python 片段（還把 5 個字體硬編碼在裡面），
換字體／加目錄就會漏。改成從 manifest 推導後，只要 `prep_miaoda_assets.py` 掃到的
都會被傳上去，不會再出現「這個檔案忘了加」。

用法: python tools/miaoda_list.py
"""
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UP = os.path.join(ROOT, "_miaoda", "upload")
MANIFEST = os.path.join(UP, "_manifest.json")
LIST = os.path.join(UP, "_list.tsv")


def main():
    if not os.path.exists(MANIFEST):
        print("缺少 %s —— 先跑 tools/prep_miaoda_assets.py" % MANIFEST)
        return 2

    man = json.load(io.open(MANIFEST, encoding="utf-8"))
    rows, missing = [], []
    for key in sorted(man):
        rel = man[key]["upload"]
        p = os.path.join(UP, rel)
        if not os.path.exists(p):
            missing.append(key)
            continue
        rows.append((key, "_miaoda/upload/" + rel))

    with io.open(LIST, "w", encoding="utf-8", newline="\n") as f:
        for k, p in rows:
            f.write("%s\t%s\n" % (k, p))

    buckets = {}
    for k, _ in rows:
        d = "/".join(k.split("/")[:2])
        buckets[d] = buckets.get(d, 0) + 1
    print("清單 %d 條 -> %s" % (len(rows), LIST))
    for d in sorted(buckets):
        print("   %-16s %d" % (d, buckets[d]))
    if missing:
        print("! manifest 有但檔案不存在 %d 條：%s" % (len(missing), missing[:6]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
