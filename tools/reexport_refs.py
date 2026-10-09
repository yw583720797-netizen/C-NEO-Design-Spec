# -*- coding: utf-8 -*-
"""重新導出參考圖，用**自選且精確**的倍率（根治 `S = 寬/1920` 反推的系統偏差）。

背景（見 `calib_scale.py` 的檔頭）：舊 `export_refs.py` 固定問 scale=2，
Figma 對超大圖有尺寸上限／取整，回傳圖的**實際縮放比不等於 `寬/1920`**。
再用偏大的 S 截圖，長頁就會出現隨 y 線性增長的假位移。

實測：`/images?scale=1` 回傳的正是 `1920×15181`（與設計稿 1:1 完全一致），
說明 API 本身可靠 —— 可靠的用法是**自己指定倍率、並事後校驗回傳尺寸**。

策略：
  s = round(min(2.0, MAXH / designH), 4)      # 4 位小數：diff_page/qa_all 用 "%.4f"
  要求 s 使兩軸都 ≤ MAXH（16384 上限留餘量），且 4 位小數可被精確表達。
  下載後校驗 (W,H) ≈ (round(1920s), round(designH*s))，不符就縮小 s 重試。

用法:
  python reexport_refs.py [<tag> …] [--all] [--dry] [--out DIR]
  python reexport_refs.py --meta-only          # 不聯網，只按磁盤上的 PNG 重建 _meta.json
  預設把舊圖備份到 .figma/refs/pages_scale_old/，新圖寫回 .figma/refs/pages/。

**踩過的坑（重要）**：`_meta.json` 原本只在迴圈跑完後才落盤。有一次跑到最後
（34 張 PNG 全部寫完、時間戳都對）進程卻沒能走到那一步 —— 結果**圖是新的、
meta 是舊的**，而 `qa_all`/`diff_page` 是拿 meta 的 S 去截圖的：新圖 2060×16281
配上舊 S=1.0567，截出來 2029×16042，等比對差 1.5%，正是這一輪剛修掉的
「長頁 MAE 虛高」。所以現在：**每頁寫完立刻落盤 meta**，並且提供
`--meta-only` 從磁盤自愈（不聯網、秒回）。
"""
import io
import json
import math
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
KEY = "QoYmyWTteqHcPVSeld0tXE"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
REFS = os.path.join(ROOT, ".figma", "refs", "pages")
OLD = os.path.join(ROOT, ".figma", "refs", "pages_scale_old")
META = os.path.join(REFS, "_meta.json")
TOKF = os.path.join(ROOT, ".figma", "token.txt")

MAXH = 16384        # Figma 邊長上限（實測）
MAXPX = 1 << 25     # 33554432，實測的像素總量上限
# 余量只留「剛好不觸發上限」的程度：實測舊圖 3273x10251 / 2060x16284 /
# 2457x13655 的像素數全部**恰好卡在 2^25 之下**，說明上限就是 2^25。
# 留 0.1% 是為了抵消 Figma 自己算 scale 時的浮點誤差；再大就白丟分辨率 ——
# 分辨率會影響抗鋸齒噪聲底（同樣的內容，S 低 1.5% 會讓 1× CSS 的 MAE 抬高 ~30%）。
SAFE_H = 0.9995
SAFE_PX = 0.999
BACKOFF = 0.99      # 被上限截掉時的退讓步長（1%，別用 3%，會退過頭）
MAXS = 2.0

TOK = io.open(TOKF, encoding="utf-8").read().strip()


def design_box(tag):
    d = json.load(io.open(os.path.join(FRAMES, tag + ".json"), encoding="utf-8"))
    doc = list(d["nodes"].values())[0]["document"]
    b = doc["absoluteBoundingBox"]
    return float(b["width"]), float(b["height"])


def pick_scale(w, h):
    """挑一個**落在兩條上限之下**的最大倍率。

    關鍵：一旦超限，Figma 會把整張圖**均勻縮小**到上限內，回傳尺寸就不再等於
    `round(設計尺寸 × 請求倍率)` —— 實測請求 1.0790（2072×16380）卻回傳 2060×16287，
    等於實際只用 1.07286。舊 `export_refs.py` 再拿 `寬/1920` 反推 S，就必然偏大。
    只要請求的倍率夠小、不觸發上限，回傳圖的縮放比**恆等於請求值**，S 就是精確的。
    """
    import math
    s = MAXS
    s = min(s, SAFE_H * MAXH / h)
    s = min(s, math.sqrt(SAFE_PX * MAXPX / (w * h)))
    s = math.floor(s * 10000) / 10000.0      # 向下取到 4 位小數
    while s > 0.05:
        if round(w * s) <= MAXH and round(h * s) <= MAXH and round(w * s) * round(h * s) <= MAXPX:
            return s
        s = math.floor(s * BACKOFF * 10000) / 10000.0
    raise SystemExit("無法為 %.0fx%.0f 找到合適倍率" % (w, h))


def api(path, retries=4, timeout=180):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK})
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = "HTTP %s %s" % (e.code, e.read(200).decode("utf-8", "ignore"))
            print("      ", last, flush=True)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(8 * (i + 1))
                continue
            raise
        except Exception as e:
            last = repr(e)[:140]
            print("      ", last, flush=True)
            time.sleep(5)
    raise SystemExit("FAILED " + str(last))


def fetch(tag, s):
    nid = tag.replace("-", ":", 1)
    parts = tag.split("-")
    nid = parts[0] + ":" + parts[1]
    d = api("/images/%s?ids=%s&format=png&scale=%s"
            % (KEY, urllib.parse.quote(nid), ("%.4f" % s).rstrip("0").rstrip(".")))
    err = d.get("err")
    if err:
        raise SystemExit("API err: %s" % err)
    url = (d.get("images") or {}).get(nid)
    if not url:
        raise SystemExit("no url for %s: %s" % (nid, d))
    raw = urllib.request.urlopen(url, timeout=600).read()
    return raw


def dump_meta(meta):
    """把 meta 落盤。**每頁寫完就調一次** —— 別等迴圈跑完，
    見檔頭「踩過的坑」：新圖 + 舊 meta 會讓截圖倍率與參考圖不符。"""
    tmp = META + ".tmp"
    json.dump(meta, io.open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, META)


def meta_only(tags):
    """不聯網，只按磁盤上的 PNG 重建 _meta.json（用來自愈「圖新 meta 舊」）。"""
    from PIL import Image
    meta = {}
    if os.path.exists(META):
        meta = json.load(io.open(META, encoding="utf-8"))
    bad = 0
    print("%-13s %9s %7s %6s %6s %-11s %s" % ("tag", "desH", "s", "W", "H", "actual", "狀態"))
    print("-" * 72)
    for tag in tags:
        w, h = design_box(tag)
        s = pick_scale(w, h)
        p = os.path.join(REFS, tag + ".png")
        if not os.path.exists(p):
            print("%-13s  缺檔" % tag)
            bad += 1
            continue
        with Image.open(p) as im:
            gw, gh = im.size
        exact = abs(gw - round(w * s)) <= 1 and abs(gh - round(h * s)) <= 1
        st = "OK"
        if not exact:
            # 圖跟「讓它不觸上限的最大倍率」對不上 ⇒ 這張是**舊圖**（還沒按新倍率重導，
            # 或導到一半被中斷）。仍按高度反推一個自洽的 s 寫進 meta 以保證「S 與圖一致」
            # —— 但這頁的圖必須重跑 `reexport_refs.py <tag>` 才會回到最佳分辨率。
            s = round(gh / h, 4)
            ok2 = abs(gw - round(w * s)) <= 1
            st = "舊圖（需重導，已按高度反推）" if ok2 else "!! 兩軸不符"
            bad += 1
        meta.setdefault(tag, {})
        meta[tag].update({"w": gw, "h": gh, "S": s,
                          "designW": w, "designH": h, "exact": exact})
        print("%-13s %9.0f %7.4f %6d %6d %-11s %s" % (tag, h, s, gw, gh, "%dx%d" % (gw, gh), st))
    dump_meta(meta)
    print("\n-> 寫入 %s（%d 頁，異常 %d）" % (META, len(tags), bad))


def main():
    args = sys.argv[1:]
    # 帶值選項的值要從「頁面 tag」裏剔除，否則 --out <路徑> 會被當成一頁
    # （hotspot.py 踩過同一個坑：--sheet 的路徑被當 tag → KeyError）。
    VALUED = ("--out",)
    opts = {}
    for o in VALUED:
        if o in args:
            i = args.index(o)
            opts[o] = args[i + 1]
    pos = []
    skip = set()
    for o in VALUED:
        if o in args:
            i = args.index(o)
            skip.add(i); skip.add(i + 1)
    for i, a in enumerate(args):
        if i in skip:
            continue
        if a.startswith("--"):
            continue
        pos.append(a)
    dry = "--dry" in args
    outdir = opts.get("--out", REFS)
    if "--all" in args or not pos:
        tags = [f[:-5] for f in sorted(os.listdir(FRAMES)) if f.endswith(".json")]
    else:
        tags = pos
    os.makedirs(outdir, exist_ok=True)
    meta = {}
    if os.path.exists(META):
        meta = json.load(io.open(META, encoding="utf-8"))
        # 只在第一次備份 —— 否則第二次跑就把「真正的原始 meta」蓋成「第一次重導的結果」。
        bak = os.path.join(REFS, "_meta_before_scale.json")
        if not os.path.exists(bak):
            shutil.copy(META, bak)

    from PIL import Image
    print("%-13s %8s %6s %6s %5s %11s %9s" %
          ("tag", "desH", "s", "W", "H", "實際", "狀態"))
    print("-" * 66)
    plan = []
    for tag in tags:
        w, h = design_box(tag)
        s = pick_scale(w, h)
        plan.append((tag, w, h, s))
    if dry:
        for tag, w, h, s in plan:
            print("%-13s %8.0f %6.4f %6d %6d" % (tag, h, s, round(w * s), round(h * s)))
        return
    if "--meta-only" in args:
        meta_only([t for t, _, _, _ in plan])
        return
    okc = 0
    for tag, w, h, s in plan:
        ew, eh = round(w * s), round(h * s)
        dst = os.path.join(outdir, tag + ".png")
        done = False
        for attempt in range(6):
            tmp = "%s.tmp%d" % (dst, attempt)
            try:
                raw = fetch(tag, s)
                with io.open(tmp, "wb") as fh:
                    fh.write(raw)
                # 必須 with 開檔並立刻關閉：Windows 上 PIL 是惰性讀取的，
                # 檔案還開著時 os.replace 會 WinError 32（踩過）。
                with Image.open(tmp) as im:
                    gw, gh = im.size
                if abs(gw - ew) > 1 or abs(gh - eh) > 1:
                    print("%-13s %8.0f %6.4f %6d %6d %5dx%-5d 倍率未被採納，縮小重試"
                          % (tag, h, s, ew, eh, gw, gh), flush=True)
                    s = math.floor(s * BACKOFF * 10000) / 10000.0
                    ew, eh = round(w * s), round(h * s)
                    continue
                if os.path.exists(dst) and os.path.abspath(outdir) == os.path.abspath(REFS):
                    os.makedirs(OLD, exist_ok=True)
                    ob = os.path.join(OLD, tag + ".png")
                    if not os.path.exists(ob):
                        shutil.copy(dst, ob)
                os.replace(tmp, dst)
                meta.setdefault(tag, {})
                # designW 一定要一起寫：截圖的視窗尺寸用它（見 refscale.css_size）。
                # 漏寫會讓 qa_all 退回「參考圖寬/S 反推」= 1921 寬的視窗 → 全頁半像素糊。
                meta[tag].update({"w": gw, "h": gh, "S": s,
                                  "designW": w, "designH": h, "exact": True})
                # 立刻落盤：別等迴圈跑完（見檔頭）。
                if os.path.abspath(outdir) == os.path.abspath(REFS):
                    dump_meta(meta)
                print("%-13s %8.0f %6.4f %6d %6d %5dx%-5d OK"
                      % (tag, h, s, ew, eh, gw, gh), flush=True)
                okc += 1
                done = True
                break
            except SystemExit as e:
                print("%-13s  !! %s" % (tag, e), flush=True)
                time.sleep(5)
            except Exception as e:
                print("%-13s  !! %s" % (tag, repr(e)[:120]), flush=True)
                time.sleep(4)
        if not done:
            print("%-13s  FAILED" % tag, flush=True)
    if os.path.abspath(outdir) == os.path.abspath(REFS):
        json.dump(meta, io.open(META, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("\n-> 寫入 %s（%d 頁）" % (META, okc))
    else:
        print("\n-> 圖寫到 %s（未動 _meta.json）" % outdir)


if __name__ == "__main__":
    main()
