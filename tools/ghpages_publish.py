#!/usr/bin/env python3
"""把 site/ 發布到 GitHub Pages（gh-pages 分支）。

做四件事：
  1. 複製 site/（含被 .gitignore 排除的 ~145 MB assets/fig）到臨時目錄
  2. **摘掉 index.html 裡的 img-map.js** —— 它會在非 localhost 域把素材改寫成
     妙搭遠端存儲（需應用身份，Pages 站會斷圖）；Pages 站要走倉庫內本地素材
  3. 寫 .nojekyll（別讓 Jekyll 處理 152 MB 靜態檔）
  4. 在臨時目錄 git init / commit，強制推到 gh-pages

gh-pages 是「產物分支」，內容 = site/ 的快照（含素材）。main 仍是原始碼。
換站點內容後重跑本腳本即可。

用法：
  python tools/ghpages_publish.py             # 重建並推送
  python tools/ghpages_publish.py --dry-run   # 只建臨時目錄、不推
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
DEFAULT_REMOTE = "https://github.com/yw583720797-netizen/C-NEO-Design-Spec.git"

PAT = re.compile(
    r"<!-- 妙搭應用存儲的素材映射.*?<script src=\"assets/js/img-map\.js\"></script>",
    re.S,
)
REPLACEMENT = (
    "<!-- GitHub Pages 版：不載入 img-map.js —— 它會把素材地址改寫成妙搭遠端存儲（需登入）。\n"
    "     Pages 站直接用倉庫內的本地素材（assets/fig/…）。原始檔見 main 分支 site/index.html。 -->"
)


def run(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        sys.stderr.write("FAILED: %s\n%s\n%s\n" % (" ".join(args), p.stdout[-1500:], p.stderr[-1500:]))
        raise SystemExit(1)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只建臨時目錄，不 commit/push")
    ap.add_argument("--message", default="", help="commit message（預設帶時間戳）")
    args = ap.parse_args()

    if not os.path.isfile(os.path.join(SITE, "index.html")):
        raise SystemExit("找不到 site/index.html: %s" % SITE)

    # 1) 複製 site/ → 臨時目錄
    tmp = tempfile.mkdtemp(prefix="cneo_ghpages_")
    shutil.copytree(SITE, tmp, dirs_exist_ok=True)
    print("copy  : %s" % tmp)

    # 2) 摘掉 img-map.js（並把那段註解換成 Pages 版說明）
    idx = os.path.join(tmp, "index.html")
    s = open(idx, encoding="utf-8").read()
    n = len(PAT.findall(s))
    if n != 1:
        raise SystemExit("index.html 裡的 img-map 引用塊預期 1 處，實際 %d 處 —— 版面變了，先更新 ghpages_publish.py 的 PAT" % n)
    s = PAT.sub(REPLACEMENT, s)
    if '<script src="assets/js/img-map.js">' in s:
        raise SystemExit("替換後仍有 img-map <script>，中止")
    open(idx, "w", encoding="utf-8", newline="\n").write(s)
    print("patch : index.html 已摘掉 img-map.js")

    # 3) .nojekyll
    open(os.path.join(tmp, ".nojekyll"), "w").write("")

    # 4) git init → commit → push --force
    remote = run(["git", "-C", ROOT, "remote", "get-url", "origin"], check=False).stdout.strip() or DEFAULT_REMOTE
    name = run(["git", "-C", ROOT, "config", "user.name"], check=False).stdout.strip() or "cneo"
    email = run(["git", "-C", ROOT, "config", "user.email"], check=False).stdout.strip() or "cneo@example.com"

    run(["git", "init", "-q", "-b", "gh-pages"], cwd=tmp)
    run(["git", "-C", tmp, "config", "user.name", name])
    run(["git", "-C", tmp, "config", "user.email", email])
    run(["git", "-C", tmp, "config", "http.postBuffer", "524288000"])
    run(["git", "-C", tmp, "add", "-A"])

    msg = args.message or ("site: GitHub Pages 版（site/ 全量含素材，摘掉 img-map.js）" if not args.dry_run else "dry-run")
    run(["git", "-C", tmp, "commit", "-q", "-m", msg])
    if args.dry_run:
        print("dry-run: 已就緒但未推送 -> %s" % tmp)
        print("         %s" % run(["git", "-C", tmp, "log", "--oneline", "-1"]).stdout.strip())
        return

    run(["git", "-C", tmp, "remote", "add", "origin", remote])
    p = run(["git", "-C", tmp, "push", "--force", "origin", "gh-pages"], check=False)
    if p.returncode != 0:
        sys.stderr.write(p.stderr[-1500:])
        raise SystemExit("push 失敗（重試一次）")
    print("push  : %s -> gh-pages" % remote)
    print("head  : %s" % run(["git", "-C", tmp, "rev-parse", "HEAD"]).stdout.strip())
    print("done  : %s @ %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), tmp))


if __name__ == "__main__":
    main()
