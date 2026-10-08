# -*- coding: utf-8 -*-
"""在真实浏览器里逐字量 advance —— 判断「字宽到底是字体说了算，还是被替换/回退改掉了」。

页面里的 JS 用 Range 取每个字符的 client rect，把结果写进 DOM，
再用 chrome --dump-dom 把数值带回来。比截图量墨迹精确到亚像素。

用法: python font_adv_probe.py [--text "…"]
"""
import json
import os
import re
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
HTML = os.path.join(ROOT, "_qa", "adv_probe.html")
PY = sys.executable
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

DEFAULT = "1.\u00a0模型交付：FBX格式（兼容UE最新穩定版），核心設備/室內構件面數無上限，啟用Nanite技術"


def main():
    text = DEFAULT
    if "--text" in sys.argv:
        text = sys.argv[sys.argv.index("--text") + 1]
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:'C-NEO Sans';font-weight:400;font-style:normal;
 src:url('../site/assets/fonts/SourceHanSansCN-400.woff2') format('woff2');font-display:block}
.base{font-weight:400;font-size:16px;line-height:24px;white-space:pre-wrap;color:#202020;
 font-family:'C-NEO Sans','Source Han Sans CN',sans-serif}
.sys{font-family:'Source Han Sans CN',sans-serif}
#out{font:12px/1.4 monospace;white-space:pre}
</style>
<div id="a" class="base">%s</div>
<div id="b" class="base sys">%s</div>
<pre id="out"></pre>
<script>
function adv(el){
  var t=el.firstChild, res=[];
  for(var i=0;i<t.length;i++){
    var r=document.createRange(); r.setStart(t,i); r.setEnd(t,i+1);
    var b=r.getBoundingClientRect();
    res.push([t.data[i], Math.round(b.left*1000)/1000, Math.round(b.width*1000)/1000]);
  }
  return res;
}
function fmt(a){ return a.map(function(x){return x[0]+':'+x[1]+'|'+x[2];}).join('  '); }
window.addEventListener('load', function(){
  document.fonts.ready.then(function(){
    var A=adv(document.getElementById('a')), B=adv(document.getElementById('b'));
    var lines=[];
    var used=[];
    for(var i=0;i<A.length;i++){ used.push(A[i][0]+'='+A[i][2]); }
    lines.push('SRC=' + (document.getElementById('a').textContent===document.getElementById('b').textContent));
    lines.push('SUBSET_ADV ' + used.join(' '));
    var used2=[];
    for(var i=0;i<B.length;i++){ used2.push(B[i][0]+'='+B[i][2]); }
    lines.push('SYSTEM_ADV ' + used2.join(' '));
    document.getElementById('out').textContent = lines.join('\\n');
  });
});
</script>""" % (esc, esc)
    open(HTML, "w", encoding="utf-8").write(html)
    prof = os.path.join(ROOT, "_qa", "adv_profile")
    os.makedirs(prof, exist_ok=True)
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--allow-file-access-from-files",
                        "--user-data-dir=" + prof, "--no-first-run", "--disable-extensions",
                        "--virtual-time-budget=5000", "--window-size=1400,900",
                        "--dump-dom", "file:///" + HTML.replace("\\", "/")],
                       capture_output=True, text=True, timeout=120, encoding="utf-8",
                       errors="replace")
    dom = r.stdout or ""
    m = re.search(r"<pre id=\"out\">(.*?)</pre>", dom, re.S)
    if not m:
        print("没拿到输出；DOM 片段：")
        print(dom[:800])
        return
    body = m.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    lines = body.split("\n")
    print("文本：%r  (%d 字)" % (text, len(text)))
    print()
    sub = sys_ = None
    for ln in lines:
        if ln.startswith("SUBSET_ADV"):
            sub = ln.split(" ", 1)[1].split()
        elif ln.startswith("SYSTEM_ADV"):
            sys_ = ln.split(" ", 1)[1].split()
    for i, tok in enumerate(sub or []):
        ch, a = tok.rsplit("=", 1)
        b = sys_[i].rsplit("=", 1)[1] if sys_ and i < len(sys_) else "?"
        flag = "" if a == b else "   ← 两边不同"
        print("  %2d %-4r  C-NEO Sans=%-8s 系统思源=%-8s%s" % (i, ch, a, b, flag))


if __name__ == "__main__":
    main()
