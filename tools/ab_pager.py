# -*- coding: utf-8 -*-
"""證明「把翻頁條包成 <a>」對版面零影響。

做法：拿當前產物，把 `<a class="pager-link">…</a>` 外殼**機器拆掉**（只脫殼、
不動裡面任何一個字節），放進影子站點；然後同一頁各截一張圖逐像素比。
如果 box 模型真的零影響，兩張圖應該 **max diff = 0**。

為什麼非要這樣驗：`display:contents` 的論斷很容易「看起來對」——
卡片的鏈接上一次是這樣驗的（max diff 0），翻頁條也必須拿出同樣等級的證據，
而不是只說「display:contents 不產生盒子所以肯定沒問題」。

用法:
  python tools/ab_pager.py 1951-35862 2597-9011 ...
  python tools/ab_pager.py --all
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

import refscale          # 同目錄；倍率與 css 尺寸的唯一來源（見 refscale.py 檔頭）

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PY = sys.executable
SITE = os.path.join(ROOT, "site")
PAGES = os.path.join(SITE, "assets", "pages")
NOPG_PAGES = os.path.join(ROOT, "_qa", "pages_nopager")
SHADOW = os.path.join(ROOT, "_qa", "site_nopager")
OUT = os.path.join(ROOT, "_qa", "ab_pager")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")

# 產物是 JSON 字串 ⇒ 所有 `<` 寫成 \u003c（編譯時只轉義了 `<`，`>` 仍是字面量），
# 屬性引號是 \"
OPEN_TAG = '\\u003ca class=\\"pager-link\\"'
CLOSE_TAG = "\\u003c/a>"
DIV_OPEN = "\\u003cdiv"
DIV_SHUT = "\\u003c/div>"


def unwrap(text):
    """把所有 pager-link 外殼拆掉，回傳 (新文本, 拆掉幾個)。"""
    out = []
    i = 0
    n = 0
    while True:
        k = text.find(OPEN_TAG, i)
        if k < 0:
            out.append(text[i:])
            break
        out.append(text[i:k])
        # 開標籤的結尾（`>` 是字面量）
        j = text.index(">", k) + 1
        # 往後找配對的 </div>：count 回到 0 之後緊跟 </a>
        depth = 0
        p = j
        while True:
            a = text.find(DIV_OPEN, p)
            b = text.find(DIV_SHUT, p)
            if b < 0:
                raise SystemExit("拆殼失敗：找不到配對的 </div>")
            if 0 <= a < b:
                depth += 1
                p = a + len(DIV_OPEN)
            else:
                depth -= 1
                p = b + len(DIV_SHUT)
                if depth == 0:
                    break
        if not text.startswith(CLOSE_TAG, p):
            raise SystemExit("拆殼失敗：</div> 之後不是 </a>")
        out.append(text[j:p])                     # 只保留內層內容
        i = p + len(CLOSE_TAG)
        n += 1
    return "".join(out), n


def build_shadow():
    os.makedirs(NOPG_PAGES, exist_ok=True)
    total = pages = 0
    for f in sorted(os.listdir(PAGES)):
        if not f.endswith(".js"):
            continue
        s = open(os.path.join(PAGES, f), encoding="utf-8").read()
        t, n = unwrap(s)
        open(os.path.join(NOPG_PAGES, f), "w", encoding="utf-8").write(t)
        total += n
        pages += 1 if n else 0
    print("拆掉 %d 個翻頁鏈接外殼（涉及 %d 個頁面產物）" % (total, pages))
    if os.path.exists(SHADOW):
        shutil.move(SHADOW, SHADOW + ".prev")
    shutil.copytree(SITE, SHADOW)
    for f in sorted(os.listdir(NOPG_PAGES)):
        shutil.copy2(os.path.join(NOPG_PAGES, f),
                     os.path.join(SHADOW, "assets", "pages", f))
    print("影子站點（無翻頁鏈接）:", os.path.join(SHADOW, "index.html"))


def ref_info(tag):
    ref = Image.open(os.path.join(REFS, tag + ".png")).convert("RGB")
    S = None
    mp = os.path.join(REFS, "_meta.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        if tag in m and m[tag].get("S"):
            S = float(m[tag]["S"])
    if not S:
        S = ref.size[0] / 1920.0
    W, H = refscale.css_size(tag, ref, S)
    return ref, S, W, H


def shoot(tag, w, h, S, out, shadow):
    if os.path.exists(out):
        os.replace(out, out + ".old")
    env = dict(os.environ)
    if shadow:
        env["CNEO_SITE"] = os.path.join(SHADOW, "index.html")
    else:
        env.pop("CNEO_SITE", None)
    subprocess.run([PY, os.path.join(ROOT, "tools", "shot.py"),
                    tag, str(w), str(h), out, "%.4f" % S, "9000"],
                   cwd=ROOT, env=env, capture_output=True, timeout=300)
    return os.path.exists(out) and os.path.getsize(out) > 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    tags = (sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, ".figma", "raw", "frames"))
                   if f.endswith(".json")) if args[0] == "--all" else args)
    os.makedirs(OUT, exist_ok=True)
    build_shadow()
    print()
    worst = 0
    for tag in tags:
        ref, S, W, H = ref_info(tag)
        pn = os.path.join(OUT, "%s_nolink.png" % tag)
        pl = os.path.join(OUT, "%s_link.png" % tag)
        if not shoot(tag, W, H, S, pn, True) or not shoot(tag, W, H, S, pl, False):
            print("%-14s 截圖失敗" % tag)
            continue
        A = np.asarray(Image.open(pl).convert("RGB"), dtype=np.int16)
        B = np.asarray(Image.open(pn).convert("RGB"), dtype=np.int16)
        n = min(A.shape[0], B.shape[0])
        d = np.abs(A[:n] - B[:n]).max(axis=2)
        md = int(d.max())
        cnt = int((d > 0).sum())
        worst = max(worst, md)
        print("%-14s %dx%d  max diff = %-3d  有差異像素 = %-6d  %s"
              % (tag, A.shape[1], n, md, cnt, "零影響" if md == 0 else "★★ 有變化 ★★"))
    print()
    print("全部頁面最大差異 =", worst, "→", "包鏈接對版面零影響" if worst == 0 else "有頁面受影響")


if __name__ == "__main__":
    main()
