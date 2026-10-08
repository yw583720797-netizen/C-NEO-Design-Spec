# -*- coding: utf-8 -*-
"""驗證「路由無法識別」頁：壞 hash 要報錯，好 hash 與空 hash 一律照舊。

背景：`currentRoute()` 以前對「不像路由的 hash」靜默落回預設頁，於是
`#/*TAG*/`（模板佔位符沒被替換）、`#425-445`（少一個斜線）這類網址會
**正常地渲染出顏色系統頁**——畫面正常、內容錯，最難查。修完之後要有一支
可重跑的探針把四種情形一次釘死，別靠肉眼。

用法: python tools/check_route_error.py
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
INDEX = os.path.join(ROOT, "site", "index.html")

# (說明, hash, 期望是否出現報錯頁)
CASES = [
    ("空 hash（首次進入）", "", False),
    ("合法路由", "#/1023-374", False),
    ("合法路由（預設頁）", "#/color", False),
    ("少了斜線", "#425-445", True),
    ("模板佔位符沒被替換", "#/*TAG*/", True),
    ("純錨點（非本站路由）", "#section-3", True),
]

BADGE = "路由無法識別"


def chrome():
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"):
        if os.path.exists(p):
            return p
    raise SystemExit("找不到 Chrome")


def dump(url):
    """**必須給唯一的 --user-data-dir**：本機常駐著 chrome.exe，不指定 profile
    目錄時新的 headless 實例會去附著既有實例、然後永遠不退出（踩過）。"""
    prof = tempfile.mkdtemp(prefix="cneo_route_")
    args = [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
            "--user-data-dir=" + prof,
            "--force-prefers-reduced-motion", "--virtual-time-budget=6000",
            "--window-size=1920,1200", "--dump-dom", url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return ""
    return r.stdout.decode("utf-8", "replace")


def main():
    base = "file:///" + INDEX.replace("\\", "/")
    bad = 0
    print("%-22s %-14s %-8s %-8s" % ("情形", "hash", "期望", "實得"))
    print("-" * 60)
    for label, h, want_err in CASES:
        dom = dump(base + h)
        if not dom:
            print("%-22s %-14s %-8s %s" % (label, h or "(空)", "報錯" if want_err else "正常",
                                           "✗ 沒拿到 DOM"))
            bad += 1
            continue
        got_err = BADGE in dom
        ok = (got_err == want_err)
        # 額外：報錯頁要把收到的 hash 原樣印出來，否則使用者還是不知道哪錯了
        shown = ""
        if got_err:
            m = re.search(r"收到的 hash 是 <code>([^<]*)</code>", dom)
            shown = m.group(1) if m else "(沒印出 hash)"
            if not m:
                ok = False
        print("%-22s %-14s %-8s %-8s %s" % (
            label, h or "(空)", "報錯" if want_err else "正常",
            "報錯" if got_err else "正常",
            ("✓" if ok else "✗") + (("  顯示 hash=%s" % shown) if got_err else "")))
        if not ok:
            bad += 1
    print()
    print("✓ 全部符合預期" if not bad else "✗ %d 項不符" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
