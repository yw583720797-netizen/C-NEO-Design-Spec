#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 34 個頁面 JS 裡的 banner 元資料抽出來，內聯進 site/index.html 的啟動區塊。

為什麼要抽、要內聯（完整背景見 tools/banner_boot.js 的檔頭）：
  外殼 banner 的資料原本只存在於**頁面內容 JS**（含整頁 body、異步載入）裡，
  於是硬加載的第一幀是 `index.html` 靜態寫死的那份（顏色系統），換路由則要等
  頁面 JS 的回調才更新 banner。把外殼需要的欄位抽成約 25 KB 的小表、**內聯**在
  banner DOM 之後同步執行，就能讓第一幀與切頁都直接是對的。

  內聯而非 `<script src>`：外部腳本要等一個 RTT，等待期間瀏覽器有機會把靜態那份
  畫出來（實測首幀仍是 «颜色系统»，t=37ms 才換掉）。內聯後首幀即為目標頁。

產物：
  site/index.html 的 `<!-- BANNER-BOOT:BEGIN -->` … `<!-- BANNER-BOOT:END -->` 區塊
  （本工具**只**改這段，其餘 HTML 原樣保留）

  python tools/build_banner_table.py
  python tools/build_banner_table.py --check    # 只比對，不寫檔（CI / 提交前用）
  python tools/build_banner_table.py --dry-run  # 印出將寫入的區塊
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
PAGES = os.path.join(SITE, "assets", "pages")
BOOT_SRC = os.path.join(ROOT, "tools", "banner_boot.js")
INDEX = os.path.join(SITE, "index.html")

MARK_BEGIN = "<!-- BANNER-BOOT:BEGIN"
MARK_END = "<!-- BANNER-BOOT:END -->"
BLOCK_RE = re.compile(
    re.escape(MARK_BEGIN) + r".*?" + re.escape(MARK_END), re.S)

# 只留 applyBanner() / CNEO_BANNER_APPLY_STATIC 真正會讀的欄位；
# bg/veil/overlay/motion 砍掉 ref/mode 等 Figma 溯源欄位，能把這張表壓到 body 的百分之一。
SCALAR = ["title", "sub", "subLh", "icon", "icon_x", "icon_y", "icon_w", "icon_h",
          "video", "bare"]
BOX = {
    "bg": ["url"],
    "veil": ["x", "y", "w", "h", "opacity", "css"],
    "overlay": ["x", "y", "w", "h", "opacity", "css"],
    "motion": ["url", "x", "y", "w", "h"],
}


def parse_page(path):
    s = open(path, encoding="utf-8").read()
    i = s.index("=", s.index("CNEO_PAGES["))
    return json.loads(s[i + 1:].rstrip().rstrip(";"))


def slim(d):
    out = {}
    for k in SCALAR:
        v = d.get(k)
        if v not in (None, "", False):
            out[k] = v
    for k, keys in BOX.items():
        v = d.get(k)
        if isinstance(v, dict):
            got = {kk: v[kk] for kk in keys if kk in v and v[kk] is not None}
            if got:
                out[k] = got
    return out


def load_nav_default():
    s = open(os.path.join(PAGES, "_nav.js"), encoding="utf-8").read()
    d = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    return d.get("default")


def build_table():
    table, skipped = {}, []
    for fn in sorted(os.listdir(PAGES)):
        if not fn.endswith(".js") or fn.startswith("_"):
            continue
        tag = fn[:-3]
        try:
            d = parse_page(os.path.join(PAGES, fn))
        except Exception as e:                                  # noqa: BLE001
            print("  ! 解析失敗", fn, e)
            continue
        # 顏色系統（1023-374）刻意不進表：它的 banner 由 index.html 靜態提供、
        # 由 app.js 的 color 分支（手寫版、已逐像素校對）維護，進表反而引入漂移。
        if tag == "1023-374":
            skipped.append((tag, "color 路由走靜態 + 手寫分支"))
            continue
        rec = slim(d)
        if not rec:
            skipped.append((tag, "無 banner 欄位"))
            continue
        table[tag] = rec
    return table, skipped


def render_block(table, default):
    """組出要內聯的 <script> 區塊。"""
    tpl = open(BOOT_SRC, encoding="utf-8").read()
    data = json.dumps(table, ensure_ascii=False, separators=(",", ":"),
                      sort_keys=True)
    js = (tpl.replace("/*__BANNER_JSON__*/ null", data, 1)
             .replace("/*__BANNER_DEFAULT__*/ null", json.dumps(default), 1))
    for token in ("/*__BANNER_JSON__*/", "/*__BANNER_DEFAULT__*/"):
        if token in js:
            raise SystemExit("模板佔位符沒有被替換：" + token)
    # 內聯在 HTML 裡的 <script> 不能出現 `</` 開頭的字串（會被當成結束標籤）。
    # 模板目前沒用到，但加一層保險 —— 以後有人往模板裡寫 "</div>" 也不會炸。
    js = js.replace("</", "<\\/")
    return (
        MARK_BEGIN + " 由 tools/build_banner_table.py 生成，勿手改\n"
        "     內容 = tools/banner_boot.js（邏輯）+ 各頁 *_*.js 的 banner 欄位（資料）。\n"
        "     它是**內聯**而非 <script src>：外部腳本要等一個 RTT，等待期間瀏覽器\n"
        "     有機會把下面靜態寫死的那份 banner 畫出來。 -->\n"
        "<script>\n" + js.rstrip() + "\n</script>\n"
        + MARK_END)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只比對不寫檔")
    ap.add_argument("--dry-run", action="store_true", help="印出區塊內容")
    a = ap.parse_args()

    default = load_nav_default()
    table, skipped = build_table()
    block = render_block(table, default)

    html = open(INDEX, encoding="utf-8").read()
    if not BLOCK_RE.search(html):
        raise SystemExit(
            "index.html 裡找不到 " + MARK_BEGIN + " … " + MARK_END +
            " 區塊；先手動放一個空區塊再跑本工具。")
    new_html = BLOCK_RE.sub(lambda m: block, html, count=1)

    print(f"收錄 {len(table)} 頁；預設路由 {default}")
    for tag, why in skipped:
        print(f"  跳過 {tag}（{why}）")
    print(f"區塊 {len(block.encode('utf-8')) / 1024:.1f} KB；"
          f"index.html {len(html.encode('utf-8')) / 1024:.1f} KB → "
          f"{len(new_html.encode('utf-8')) / 1024:.1f} KB")

    if a.dry_run:
        print("\n" + "-" * 70)
        print(block[:1200] + "\n…\n" + block[-400:])
        return 0
    if a.check:
        same = (new_html == html)
        print("--check：", "一致" if same else "有差異（需要重跑）")
        return 0 if same else 1
    if new_html != html:
        with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_html)
        print("寫入 ->", os.path.relpath(INDEX, ROOT))
    else:
        print("無變化")
    return 0


if __name__ == "__main__":
    sys.exit(main())
