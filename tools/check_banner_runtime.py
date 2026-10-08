# -*- coding: utf-8 -*-
"""banner 動效的「真機運行時」體檢：同一頁在兩個時間點各截一張，看它到底動沒動。

靜態量影片（tools/check_banner_motion.py）只能說明素材本身，
不能說明頁面裡「有沒有在播」「動畫有沒有真的跑」。這裡的做法是：

  1. 用同一個頁面、同一個視窗參數，只在 --virtual-time-budget 上取兩個值（T1、T2）
     各截一張圖 —— 相當於「同一頁的兩個時刻」；
  2. 逐像素比對這兩張（只看 banner 區域），有差異才算真的在動，並換算成 px/s；
  3. 同時把運行時狀態讀回來：影片 paused / loop / currentTime / readyState /
     videoWidth、`.banner` 的 class、`.banner__bg` 的 animation-name / duration /
     play-state。

用法: python tools/check_banner_runtime.py [tag…]
輸出: _qa/banner_runtime.json + _qa/banner_runtime_<tag>.png（兩個時刻並排）
"""
import html as _html
import json
import os
import subprocess
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROBE = os.path.join(ROOT, "_qa", "probe_banner_rt.html")
JSON_OUT = os.path.join(ROOT, "_qa", "banner_runtime.json")

# 425-445 有「視頻」動效層（播影片）；248-84 沒有（走 CSS 漂浮）
PAGES = [("425-445", "有視頻"), ("248-84", "無視頻")]
T1, T2 = 2000, 9000        # 兩個虛擬時間點（ms）
WIN_W, WIN_H = 1940, 700

TMPL = r"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>banner rt</title>
<style>html,body{margin:0;background:#F9F9FB}
iframe{display:block;width:1940px;height:700px;border:0}
pre{position:absolute;left:8px;top:640px;z-index:9;font:11px/1.4 Consolas,monospace;
    background:#fff;padding:4px 6px;max-width:1400px;white-space:pre-wrap}</style></head>
<body>
<iframe id="f" src="../site/index.html#/__TAG__"></iframe>
<pre id="out">run</pre>
<script>
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
var f=document.getElementById('f'), W=f.contentWindow;
function doc(){return f.contentDocument;}
(async function(){
  for(var t=0;t<200;t++){ if(W.CNEO_NAV && doc().querySelector('#content .page')) break; await sleep(50); }
  await sleep(1200);
  var D=doc();
  var v=D.querySelector('#bannerMotion');
  var bg=D.querySelector('#bannerBg');
  var cs=bg?W.getComputedStyle(bg):{};
  var info={
    tag:'__TAG__',
    hash:W.location.hash,
    bannerClass:(D.querySelector('#banner')||{className:''}).className,
    bgDisplay:bg?cs.display:null,
    animName:cs.animationName||null, animDur:cs.animationDuration||null,
    animPlay:cs.animationPlayState||null, animIter:cs.animationIterationCount||null,
    bgTransform:cs.transform||null,
    reduceMotion:W.matchMedia('(prefers-reduced-motion: reduce)').matches,
    video:v?{paused:v.paused, loop:v.loop, muted:v.muted, autoplay:v.autoplay,
             readyState:v.readyState, networkState:v.networkState,
             duration:v.duration, currentTime:v.currentTime,
             videoWidth:v.videoWidth, videoHeight:v.videoHeight,
             display:W.getComputedStyle(v).display,
             src:(v.currentSrc||'').split('/').slice(-1)[0]}:null
  };
  document.getElementById('out').textContent='RT '+JSON.stringify(info);
  document.title='done';
})();
</script></body></html>
"""


def chrome(extra):
    persist = os.path.join(ROOT, "_qa", "chrome_profile")
    os.makedirs(persist, exist_ok=True)
    return [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            "--disable-extensions", "--autoplay-policy=no-user-gesture-required",
            "--user-data-dir=%s" % persist, "--no-first-run", "--no-default-browser-check",
            "--window-size=%d,%d" % (WIN_W, WIN_H)] + extra


def run(tag, budget, extra):
    open(PROBE, "w", encoding="utf-8").write(TMPL.replace("__TAG__", tag))
    return subprocess.run(chrome(["--virtual-time-budget=%d" % budget] + extra +
                                 ["file:///" + PROBE.replace("\\", "/")]),
                          capture_output=True, timeout=300)


def shot(tag, budget, out):
    r = run(tag, budget, ["--screenshot=%s" % out])
    return os.path.exists(out) and os.path.getsize(out) > 0


def state(tag, budget=T2):
    r = run(tag, budget, ["--dump-dom"])
    txt = r.stdout.decode("utf-8", "replace")
    k = txt.find("RT {")
    if k < 0:
        return None
    seg = _html.unescape(txt[k + 3:txt.find("</pre>", k)]).strip()
    try:
        return json.loads(seg)
    except ValueError:
        return {"raw": seg[:400]}


def main():
    tags = [a for a in sys.argv[1:] if not a.startswith("-")]
    pages = [(t, dict(PAGES).get(t, "")) for t in tags] or PAGES
    report = []
    for tag, kind in pages:
        a = os.path.join(ROOT, "_qa", "_rt_%s_a.png" % tag)
        b = os.path.join(ROOT, "_qa", "_rt_%s_b.png" % tag)
        ok = shot(tag, T1, a) and shot(tag, T2, b)
        st = state(tag)
        entry = {"tag": tag, "kind": kind, "t1": T1, "t2": T2, "state": st}
        if ok:
            from PIL import Image
            import numpy as np
            A = np.asarray(Image.open(a).convert("RGB"), dtype=np.float32)[0:564, 0:1920]
            B = np.asarray(Image.open(b).convert("RGB"), dtype=np.float32)[0:564, 0:1920]
            d = np.abs(A - B)
            entry["banner_diff_mean"] = round(float(d.mean()), 4)
            entry["banner_changed_px"] = int((d.max(axis=2) > 2).sum())
            def cen(X):
                g = X.mean(axis=2)
                m = np.clip(g - g.mean(), 0, None)
                ys, xs = np.indices(g.shape)
                s = m.sum()
                return float((ys * m).sum() / s), float((xs * m).sum() / s)
            ca, cb = cen(A), cen(B)
            dt = (T2 - T1) / 1000.0
            entry["centroid_dy"] = round(cb[0] - ca[0], 2)
            entry["centroid_dx"] = round(cb[1] - ca[1], 2)
            entry["centroid_px_s"] = round(((cb[0]-ca[0])**2 + (cb[1]-ca[1])**2) ** 0.5 / dt, 2)
            # 兩張並排（各縮一半）留檔
            sheet = Image.new("RGB", (960, 282 * 2 + 6), (249, 249, 251))
            sheet.paste(Image.open(a).convert("RGB").resize((960, 282)), (0, 0))
            sheet.paste(Image.open(b).convert("RGB").resize((960, 282)), (0, 288))
            sheet.save(os.path.join(ROOT, "_qa", "banner_runtime_%s.png" % tag))
        report.append(entry)
        s = entry.get("state") or {}
        v = s.get("video") or {}
        print("== %s（%s）" % (tag, kind))
        print("   reduce-motion=%s  .banner=%s  bg.display=%s"
              % (s.get("reduceMotion"), s.get("bannerClass"), s.get("bgDisplay")))
        print("   .banner__bg animation: %s %s %s ×%s"
              % (s.get("animName"), s.get("animDur"), s.get("animPlay"), s.get("animIter")))
        if v:
            print("   video: paused=%s loop=%s readyState=%s %s×%s dur=%.2fs t=%.2fs display=%s src=%s"
                  % (v.get("paused"), v.get("loop"), v.get("readyState"), v.get("videoWidth"),
                     v.get("videoHeight"), v.get("duration") or 0, v.get("currentTime") or 0,
                     v.get("display"), v.get("src")))
        if "banner_diff_mean" in entry:
            print("   T1=%dms 與 T2=%dms 兩張：平均差 %.4f，變化像素 %d，質心位移 (%.1f, %.1f) → %.2f px/s"
                  % (T1, T2, entry["banner_diff_mean"], entry["banner_changed_px"],
                     entry["centroid_dy"], entry["centroid_dx"], entry["centroid_px_s"]))
        else:
            print("   截圖失敗，無法比對")
    json.dump(report, open(JSON_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("-> %s" % os.path.relpath(JSON_OUT, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
