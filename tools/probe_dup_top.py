# -*- coding: utf-8 -*-
"""列出页面上所有「TOP」元素的来源、定位方式与几何 —— 用来确认「回到顶部」是不是被渲染了两份。

背景：画板里那个 `top` 实例（组件 1656:46xx）被设计师贴在每张画板的
(1792, 947) = (1920-64-64, 1080-69-64)，也就是 **1080 高视口的右下角**。
真实产品里它是 `position:fixed`，站点外壳已经用 `.to-top` 实现了；
若编译器把画板里那份静态副本也渲染出来，页面上就会出现**两个 TOP**：
一个是外壳的（吸在视口右下角、真能回顶），
一个是画板的（跟着内容流、滚到固定位置才看见、点了没反应）。

用法: python probe_dup_top.py [tag]      # 默认 2-2
"""
import os
import re
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

PROBE = r"""
function runProbe(d) {
  var out = [];
  var all = d.querySelectorAll('*');
  for (var i = 0; i < all.length; i++) {
    var e = all[i];
    if (e.children.length) continue;
    if ((e.textContent || '').trim() !== 'TOP') continue;
    var box = e.closest('[class]') || e;
    var r = box.getBoundingClientRect();
    var cs = d.defaultView.getComputedStyle(box);
    var inShell = !!(box.closest && box.closest('.to-top')) || box.id === 'toTop'
                  || box.id === 'toTop' || box.className === 'to-top';
    out.push([
      'shell=' + inShell,
      'pos=' + cs.position,
      'z=' + cs.zIndex,
      'rect=(' + Math.round(r.left) + ',' + Math.round(r.top) + ' ' +
              Math.round(r.width) + 'x' + Math.round(r.height) + ')',
      'docY=' + Math.round(r.top + (d.defaultView.pageYOffset || 0)),
      'op=' + cs.opacity,
      'vis=' + cs.visibility,
      'class=[' + (box.className || '-') + ']',
      'id=[' + (box.id || '-') + ']',
      'chain=' + (function () {
        var s = [], p = box, k = 0;
        while (p && k < 4) { s.push(p.tagName + '.' + (p.className || p.id || '-')); p = p.parentElement; k++; }
        return s.join(' < ');
      })()
    ].join(' '));
  }
  document.title = 'RESULT::' + out.join(' ;; ') + '::END';
}
"""


def main():
    tag = "2-2"
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        tag = sys.argv[1]
    site = os.path.join(ROOT, "site", "index.html")
    url = "file:///" + site.replace("\\", "/") + "#/" + tag
    prof = os.path.join(ROOT, "_qa", "_archive_2026-10-08", "probe_top_profile")
    os.makedirs(prof, exist_ok=True)

    shell = os.path.join(ROOT, "_qa", "probe_dup_top.html")
    open(shell, "w", encoding="utf-8").write(
        "<!doctype html><meta charset=\"utf-8\">\n"
        "<style>html,body{margin:0}iframe{width:1920px;height:1080px;border:0}</style>\n"
        "<iframe id=\"f\" src=\"%s\"></iframe>\n"
        "<script>\n"
        "%s\n"
        "var f = document.getElementById('f');\n"
        "f.addEventListener('load', function () {\n"
        "  setTimeout(function () { runProbe(f.contentDocument); }, 2500);\n"
        "});\n"
        "</script>\n" % (url, PROBE))

    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--allow-file-access-from-files", "--user-data-dir=" + prof,
                        "--no-first-run", "--disable-extensions", "--hide-scrollbars",
                        "--virtual-time-budget=12000", "--window-size=1920,1080",
                        "--dump-dom", "file:///" + shell.replace("\\", "/")],
                       capture_output=True, text=True, timeout=180, encoding="utf-8",
                       errors="replace")
    dom = r.stdout or ""
    m = re.search(r"RESULT::(.*?)::END", dom, re.S)
    print("页签: %s      视窗: 1920x1080（与画板的视口锚定坐标同基准）" % tag)
    print()
    if not m:
        print("没拿到输出；DOM 片段：")
        print(dom[:1200])
        return
    items = [x.strip() for x in m.group(1).split(" ;; ") if x.strip()]
    print("找到 %d 个 TOP 元素：" % len(items))
    for i, it in enumerate(items, 1):
        print("  [%d] %s" % (i, it))
    print()
    sh = [x for x in items if "shell=true" in x]
    pg = [x for x in items if "shell=true" not in x]
    print("外壳固定按钮   = %d 个" % len(sh))
    print("内容里的副本   = %d 个" % len(pg))
    if len(pg):
        print()
        print(">>> 内容里那份就是多余的静态副本（跟着内容滚、点击无反应）。")


if __name__ == "__main__":
    main()
