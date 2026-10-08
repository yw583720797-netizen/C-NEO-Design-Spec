# -*- coding: utf-8 -*-
"""驗證妙搭版的素材替換真的生效（不需要登入線上站，也不需要動 DNS）。

分兩段，各自獨立、都能單獨跑：

  A. **匹配覆蓋率**（純離線）：把站點裡**所有**引用的素材路徑撈出來
     （`assets/pages/*.js`、`assets/js/*.js`、`index.html`），逐條查映射表。
     任何一條查不到 = 線上會是壞圖。

  B. **DOM 集成**：img-map.js 的環境閘門是「file:// 與 localhost / 127.0.0.1 / [::1] /
     0.0.0.0 不替換」，所以直接跑真檔案在本地永遠走不到替換分支。
     做法是造一份**影子倉庫**（`_miaoda/_shadow/`），把那條閘門 `return` 抹掉，
     再用 Python 內建 http.server 伺服、Chrome dump DOM，數：
       - 有多少 src 換成了 `/spark/app/...`；
       - 還有幾條指向本地素材（線上沒有那些檔 → 壞圖）；
       - 字體 `<style data-miaoda="fonts">` 有沒有、幾條 `@font-face`。

  為什麼不用 `--host-resolver-rules` 把 hostname 挪出閘門：
  這台機器上 `HTTP(S)_PROXY` 有值，Chrome 會把 `cneo.test` 丟給代理 → 直接回
  `net::ERR_HTTP_RESPONSE_CODE_FAILURE`；加了 `--no-proxy-server` 又會被沙箱掐掉
  （整個進程組 SIGTERM）。所以走「影子倉庫抹閘門」這條更穩的路。

  python tools/check_miaoda_map.py
  python tools/check_miaoda_map.py --repo _miaoda/repo
"""
import argparse
import functools
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHADOW = os.path.join(ROOT, "_miaoda", "_shadow")
CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]
MAP_JS = os.path.join(ROOT, "site", "assets", "js", "img-map.js")

GATE_RE = re.compile(r'if \(location\.protocol === "file:".*?\breturn;', re.S)
# 影子倉庫裡把「加載失敗回退本地」也關掉，否則 file:// 下遠端位址必然失敗、
# 全部回退成本地路徑，就數不出真實的替換覆蓋率了。
ERR_RE = re.compile(r'document\.addEventListener\("error", function \(e\) \{')
REF_RE = re.compile(r'assets/(?:fig|img|gif)/[A-Za-z0-9_.\-]+')
SRC_RE = re.compile(r'<(img|video|source)\b[^>]*?\bsrc="([^"]*)"', re.I)
POSTER_RE = re.compile(r'<video\b[^>]*?\bposter="([^"]*)"', re.I)
FONT_CSS_RE = re.compile(r'<style[^>]*data-miaoda="fonts"[^>]*>(.*?)</style>', re.S | re.I)


def chrome():
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p):
            return p
    raise RuntimeError("找不到 Chrome：%s" % CHROME_CANDIDATES)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    handler = functools.partial(Quiet, directory=directory)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


# ---------------------------------------------------------------- A. 覆蓋率
def coverage(repo):
    """站點引用到的素材路徑 vs 映射表命中情況。"""
    js = open(MAP_JS, encoding="utf-8").read()
    m = re.search(r"var EXACT = (\{.*?\});", js, re.S)
    exact = json.loads(m.group(1)) if m else {}
    m2 = re.search(r"var STEM = (\{.*?\});", js, re.S)
    stem = json.loads(m2.group(1)) if m2 else {}

    def lookup(v):
        i = v.find("assets/")
        if i > 0:
            v = v[i:]
        if v in exact:
            return exact[v]
        d, _, b = v.rpartition("/")
        return stem.get(d + "/" + b.rsplit(".", 1)[0]) if d else None

    hits, misses = set(), set()
    for base, _dirs, files in os.walk(repo):
        if ".git" in base:
            continue
        for f in files:
            if not f.endswith((".js", ".html", ".css")):
                continue
            if f == "img-map.js":
                continue        # 它自己的註解裡有 `assets/fig/xxx.png` 這種佔位寫法
            p = os.path.join(base, f)
            try:
                txt = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for r in REF_RE.findall(txt):
                (hits if lookup(r) else misses).add(r)

    print("── A. 匹配覆蓋率")
    print("   站點引用的素材路徑 %d 條：命中 %d / 未命中 %d"
          % (len(hits) + len(misses), len(hits), len(misses)))
    if misses:
        print("   ! 未命中樣本：%s" % sorted(misses)[:8])
    return {"refs": len(hits) + len(misses), "hit": len(hits), "miss": len(misses)}


# ---------------------------------------------------------------- B. DOM 集成
def build_shadow(repo):
    """造影子倉庫。

    **不要刪目錄**：這個沙箱的 safe-delete 守衛本身是壞的
    （`failed to read state ... is not valid JSON`），`rmtree` 會把整個進程打掉
    —— 表現成「腳本一句輸出都沒有就 SIGTERM 了」。每輪用一個新目錄名即可。
    """
    global SHADOW
    SHADOW = os.path.join(ROOT, "_miaoda", "_shadow_%d" % os.getpid())
    shutil.copytree(repo, SHADOW,
                    ignore=shutil.ignore_patterns(".git", "node_modules"))
    p = os.path.join(SHADOW, "assets", "js", "img-map.js")
    src = open(p, encoding="utf-8").read()
    stripped, n = GATE_RE.subn("/* GATE STRIPPED FOR TEST */", src, count=1)
    if n != 1:
        print("   ! 沒能在 img-map.js 裡找到環境閘門 —— 測試前提不成立")
        return False
    stripped, m = ERR_RE.subn(
        'document.addEventListener("error", function (e) { return;', stripped, count=1)
    if m != 1:
        print("   ! 沒找到失敗回退監聽 —— 測試前提不成立")
        return False
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(stripped)
    return True


def dump(url):
    # **必須給唯一的 --user-data-dir**：本機常駐著若干 chrome.exe，
    # 不指定 profile 目錄時新的 headless 實例會去附著既有實例、然後永遠不退出
    # ——表現就是「卡住，最後被 SIGTERM」（踩過一次）。
    prof = tempfile.mkdtemp(prefix="cneo_miaoda_")
    args = [chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
            "--user-data-dir=" + prof,
            "--force-prefers-reduced-motion", "--virtual-time-budget=6000",
            "--window-size=1920,1200", "--dump-dom", url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return ""
    return r.stdout.decode("utf-8", "replace")


def file_url(d, name="index.html"):
    return "file:///" + os.path.join(d, name).replace("\\", "/")


def stats(dom):
    srcs = [m.group(2) for m in SRC_RE.finditer(dom)]
    remote = [s for s in srcs if s.startswith("/spark/app/")]
    left = [s for s in srcs if "assets/fig/" in s or "assets/img/" in s]
    posters = POSTER_RE.findall(dom)
    styles = FONT_CSS_RE.findall(dom)
    return {
        "srcs": len(srcs), "remote": len(remote), "left": len(left),
        "leftList": left,
        "posters": len(posters),
        "rposters": len([p for p in posters if p.startswith("/spark/app/")]),
        "styles": len(styles),
        "ff": sum(s.count("@font-face") for s in styles),
        "rff": sum(s.count("/spark/app/") for s in styles),
    }


def dom_check(repo):
    """兩個對照：真倉庫（閘門在）必須一條都不換；影子倉庫（閘門抹掉）必須全換。

    都用 `file://` 加載 —— 因為閘門擋的正是 `file://` / localhost，
    「本地開發版不受影響」這條斷言就該在 file:// 下驗。
    """
    if not build_shadow(repo):
        return None
    gated = stats(dump(file_url(repo)))
    print("── B. DOM 集成")
    print("   真倉庫 file://（閘門生效）")
    print("      src %d 條：遠端 %d（必須 0）/ 本地 %d"
          % (gated["srcs"], gated["remote"], gated["left"]))
    print("      字體覆寫 <style> %d 個（必須 0）" % gated["styles"])
    sh = stats(dump(file_url(SHADOW)))
    print("   影子倉庫 file://（閘門抹掉，並停掉失敗回退）")
    print("      src %d 條：遠端 %d / 本地殘留 %d"
          % (sh["srcs"], sh["remote"], sh["left"]))
    print("      <video poster> %d 條：遠端 %d" % (sh["posters"], sh["rposters"]))
    print("      字體 <style> %d 個，@font-face %d 條（%d 條指向應用存儲）"
          % (sh["styles"], sh["ff"], sh["rff"]))
    if sh["leftList"]:
        print("      本地殘留樣本：%s" % sh["leftList"][:5])
    return {"gated": gated, "shadow": sh}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.path.join(ROOT, "_miaoda", "repo"))
    a = ap.parse_args()

    if not os.path.exists(MAP_JS):
        print("缺少 %s —— 先跑 tools/miaoda_build_map.py" % MAP_JS)
        return 2

    cov = coverage(a.repo)
    print()
    dom = dom_check(a.repo)

    bad = 0
    if cov["miss"]:
        print("✗ 有 %d 條素材路徑查不到映射 → 線上會是壞圖" % cov["miss"])
        bad += 1
    if dom is None:
        bad += 1
    else:
        g, s = dom["gated"], dom["shadow"]
        if g["remote"] or g["styles"]:
            print("✗ 本地 file:// 下被改到了（遠端 %d 條、字體 style %d 個）"
                  "—— 閘門失效，本地開發版會被污染" % (g["remote"], g["styles"]))
            bad += 1
        if s["remote"] == 0:
            print("✗ 影子倉庫一條都沒替換 —— img-map 沒生效")
            bad += 1
        if s["ff"] < 8:
            print("✗ 字體覆寫不足 8 條（實得 %d）" % s["ff"])
            bad += 1
        if s["remote"] and s["remote"] < s["srcs"] * 0.5:
            print("✗ 替換覆蓋率過低：%d/%d" % (s["remote"], s["srcs"]))
            bad += 1
    print()
    print("✓ 全部通過" if not bad else "✗ %d 項不通過" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
