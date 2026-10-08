# -*- coding: utf-8 -*-
"""一級菜單選中態「去掉徑向光暈」的前後對照圖。

`.nav-item.is-active::before` 原本是一層徑向漸層 + blur(10px) 的柔光
（照稿中 `Lights` 做的近似），用戶要求去掉。這張圖把兩版並排 2× 放大：
左邊是「把舊規則重新注入」的樣子，右邊是現在真實的站點。

用法: python tools/nav_active_ab.py [tag]
輸出: _qa/nav_active_ab.png
"""
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PROBE = os.path.join(ROOT, "_qa", "probe_nav_ab.html")
OUT = os.path.join(ROOT, "_qa", "nav_active_ab.png")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

TAG = "1162-749"
ZOOM = 2
CROP_W, CROP_H = 260, 150
BOX_W, BOX_H = CROP_W * ZOOM, CROP_H * ZOOM
PAD_X, PAD_Y, HEAD_H, GAP = 22, 18, 62, 16

# 舊版（被移除的那條規則），只用來做對照
CSS_BEFORE = (".nav-item.is-active::before{content:'';position:absolute;inset:0;"
              "border-radius:var(--r-item);"
              "background:radial-gradient(60% 90% at 50% 55%,rgba(139,204,193,.48) 0%,"
              "rgba(59,163,151,.32) 45%,rgba(59,163,151,0) 78%);"
              "filter:blur(10px);pointer-events:none;}")

TMPL = r"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>nav ab</title>
<style>
  *{box-sizing:border-box} html,body{margin:0;background:#F9F9FB}
  body{padding:__PADY__px __PADX__px;font-family:"Segoe UI","Microsoft YaHei",sans-serif}
  .head{height:__HEADH__px} h1{margin:0 0 4px;font-size:17px;color:#16211F}
  .sub{margin:0;font-size:12.5px;color:#6B7773;line-height:1.6}
  .row{display:flex;gap:__GAP__px;align-items:flex-start;height:__BOXH__px}
  .cap{flex:0 0 130px;padding-top:8px;font-size:12.5px;color:#1B8C8B;line-height:1.5}
  .cap b{display:block;font-size:13px;color:#16211F}
  .box{position:relative;flex:0 0 auto;width:__BOXW__px;height:__BOXH__px;overflow:hidden;
       border:1px solid #DDE3E1;border-radius:10px;background:#fff}
  .box iframe{position:absolute;left:0;width:1940px;height:1000px;border:0;
              transform:scale(__ZOOM__);transform-origin:0 0}
</style></head>
<body>
<div class="head"><h1>一級菜單選中態 · 去掉徑向光暈的前後對照</h1>
<p class="sub">2× 放大，裁切範圍相同。左：把舊的 <code>::before</code> 徑向漸層重新注入；右：現在的站點。</p></div>
<div class="row">
  <div class="cap"><b>舊</b>徑向漸層 + blur(10)</div>
  <div class="box"><iframe id="fa" src="../site/index.html"></iframe></div>
  <div class="cap"><b>現在</b>只剩純色底</div>
  <div class="box"><iframe id="fb" src="../site/index.html"></iframe></div>
</div>
<pre id="out">run</pre>
<script>
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function prep(f, inject){
  var W=f.contentWindow, D=function(){return f.contentDocument;};
  for(var t=0;t<120;t++){ if(W.CNEO_NAV && D().querySelector('#navScroll .nav-item')) break; await sleep(100); }
  W.location.hash='#/__TAG__';
  await sleep(800);
  if(inject){ var s=D().createElement('style'); s.textContent=inject; D().head.appendChild(s); }
  /* 打開目標分組並讓它的一級項處於選中態 */
  var grp=null;
  Array.prototype.forEach.call(D().querySelectorAll('#navScroll .nav-group'),function(g){
    if(g.dataset.page==='__TAG__') grp=g; });
  grp.classList.add('is-open');
  var it=grp.querySelector('.nav-item');
  it.classList.add('is-active');
  await sleep(150);
  var r=it.getBoundingClientRect();
  f.style.top=(-__ZOOM__*(r.top+r.height/2-__CROPH__/2))+'px';
  var cs=W.getComputedStyle(it);
  return {color:cs.color, bg:cs.backgroundColor, before:W.getComputedStyle(it,'::before').backgroundImage.slice(0,60)};
}
(async function(){
  var a=await prep(document.getElementById('fa'), __INJECT__);
  var b=await prep(document.getElementById('fb'), '');
  document.getElementById('out').textContent='AB '+JSON.stringify({before:a, after:b});
  document.title='done';
})();
</script></body></html>
"""


def main():
    if len(sys.argv) > 1:
        globals()["TAG"] = sys.argv[1]
    tpl = (TMPL.replace("__TAG__", TAG)
               .replace("__INJECT__", json.dumps(CSS_BEFORE))
               .replace("__PADX__", str(PAD_X)).replace("__PADY__", str(PAD_Y))
               .replace("__HEADH__", str(HEAD_H)).replace("__GAP__", str(GAP))
               .replace("__BOXW__", str(BOX_W)).replace("__BOXH__", str(BOX_H))
               .replace("__CROPH__", str(CROP_H)).replace("__ZOOM__", str(ZOOM)))
    open(PROBE, "w", encoding="utf-8").write(tpl)
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    base = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--force-prefers-reduced-motion", "--disable-extensions",
            "--user-data-dir=%s" % persist, "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=60000", "--window-size=%d,%d" % (PAD_X * 2 + 130 * 2 + BOX_W * 2 + GAP * 3, BOX_H + PAD_Y * 2 + HEAD_H + 20)]
    url = "file:///" + PROBE.replace("\\", "/")
    subprocess.run(base + ["--screenshot=%s" % OUT, url], capture_output=True, timeout=300)
    dom = subprocess.run(base + ["--dump-dom", url], capture_output=True, timeout=300)
    txt = dom.stdout.decode("utf-8", "replace")
    k = txt.find("AB {")
    print(txt[k:txt.find("</pre>", k)][:400] if k >= 0 else "(沒讀到狀態)")
    print("%-28s %s" % (os.path.relpath(OUT, ROOT),
                        "%d KB" % (os.path.getsize(OUT) // 1024) if os.path.exists(OUT) else "失敗"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
