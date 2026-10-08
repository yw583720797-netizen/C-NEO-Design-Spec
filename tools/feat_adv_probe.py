# -*- coding: utf-8 -*-
"""找出「Chrome 把全角右括号压成半角」是哪条 OpenType 特性干的，并给出关掉它的写法。

已知：字体 hmtx 里 U+FF09 '）' 的 advance 是 16px，
但浏览器在「…版），」这种上下文里只给 8.016px（正好一半），
而 U+FF08 '（' 仍是 16.016 —— 不对称，说明是**上下文相关**的特性。
设计稿（Figma）不压，我们要 1:1，就得在 CSS 里把它关掉。

用法: python feat_adv_probe.py [--text "版），核心設備"]
"""
import os
import re
import socket
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
HTML = os.path.join(ROOT, "_qa", "feat_adv.html")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

VARIANTS = [
    ("baseline", ""),
    ("text-spacing-trim:space-all", "text-spacing-trim:space-all;"),
    ("text-spacing-trim:none", "text-spacing-trim:none;"),
    ("text-spacing-trim:trim-start", "text-spacing-trim:trim-start;"),
    ("text-autospace:no-autospace", "text-autospace:no-autospace;"),
    ("trim+autospace off", "text-spacing-trim:space-all;text-autospace:no-autospace;"),
    ("chws 0", 'font-feature-settings:"chws" 0;'),
    ("halt 0", 'font-feature-settings:"halt" 0;'),
    ("palt 0", 'font-feature-settings:"palt" 0;'),
    ("全部关掉", 'font-feature-settings:"chws" 0,"halt" 0,"palt" 0,"kern" 0;'),
    ("font-kerning:none", "font-kerning:none;"),
]


def main():
    text = "版），核心設備"
    if "--text" in sys.argv:
        text = sys.argv[sys.argv.index("--text") + 1]
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows = "".join(
        '<div class="r" data-n="%d" style="%s">%s</div>' % (i, css, esc)
        for i, (_n, css) in enumerate(VARIANTS))
    names = "|".join(n for n, _c in VARIANTS)
    html = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:'C-NEO Sans';font-weight:400;font-style:normal;
 src:url('../site/assets/fonts/SourceHanSansCN-400.woff2') format('woff2');font-display:block}
.r{font-weight:400;font-size:16px;line-height:24px;white-space:pre-wrap;color:#202020;
 font-family:'C-NEO Sans','Source Han Sans CN',sans-serif}
#out{font:12px/1.5 monospace;white-space:pre}
</style>
%s<pre id="out"></pre>
<script>
var NAMES=%s;
function adv(el){
  var t=el.firstChild,res=[];
  for(var i=0;i<t.length;i++){
    var r=document.createRange(); r.setStart(t,i); r.setEnd(t,i+1);
    res.push(Math.round(r.getBoundingClientRect().width*1000)/1000);
  }
  return res;
}
window.addEventListener('load',function(){ document.fonts.ready.then(function(){
  var out=[];
  document.querySelectorAll('.r').forEach(function(el,i){
    out.push(NAMES[i]+' = '+adv(el).join(','));
  });
  document.getElementById('out').textContent=out.join('\\n');
});});
</script>""" % (rows, __import__("json").dumps(names.split("|")))
    open(HTML, "w", encoding="utf-8").write(html)
    prof = os.path.join(ROOT, "_qa", "adv_profile")
    os.makedirs(prof, exist_ok=True)
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--allow-file-access-from-files", "--user-data-dir=" + prof,
                        "--no-first-run", "--disable-extensions",
                        "--virtual-time-budget=5000", "--window-size=1200,900",
                        "--dump-dom", "file:///" + HTML.replace("\\", "/")],
                       capture_output=True, text=True, timeout=120, encoding="utf-8",
                       errors="replace")
    m = re.search(r"<pre id=\"out\">(.*?)</pre>", r.stdout or "", re.S)
    if not m:
        print("没拿到输出"); print((r.stdout or "")[:600]); return
    body = m.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    print("测试文本：%r" % text)
    print("字符顺序：" + " ".join("%d=%s" % (i, c) for i, c in enumerate(text)))
    print()
    base = None
    for ln in body.strip().split("\n"):
        if " = " in ln:
            nm, vals = ln.split(" = ", 1)
            if base is None:
                base = vals
            tag = "  ← 与 baseline 不同" if vals != base and nm.strip() != "baseline" else ""
            print("  %-20s %s%s" % (nm.strip(), vals, tag))


if __name__ == "__main__":
    main()
