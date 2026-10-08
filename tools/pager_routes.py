# -*- coding: utf-8 -*-
"""推導每頁底部翻頁條（畫板裡的 `Frame 1669`）的「左 / 右」該跳到哪一頁。

稿中翻頁條本身**只寫了目標頁的名字**（例如表格頁的左邊寫「信息選擇」、右邊寫
「地圖」），沒有鏈接信息。所以這裡按文字反查路由：

  1. 用 `_nav.js` 的 label（繁體）與 `_index.json` 的 title（簡體）配對，
     自動推出「繁→簡」逐字映射表（difflib 對齊，只取等長替換塊）。
  2. 把 nav label / 總覽卡標題 / 頁面 title 全部歸一成鍵，得到 鍵→候選路由。
  3. 讀每頁 `Frame 1669` 的「左 / 右」文字，歸一後查表；同 tab 優先，
     精確匹配失敗則退化為包含匹配。
  4. 自檢：把結果串成鏈（P 的右 == R，則 R 的左必須 == P），打印斷鏈處。

產出 `.figma/pager_routes.json`：{page: {"左": route, "右": route}}，供
`tools/compile_pages.py` 讀取（與 `gif_map` 同一個模式）。

用法: python tools/pager_routes.py [--write]
"""
import difflib
import glob
import json
import os
import re
import sys
import unicodedata

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
PAGES = os.path.join(ROOT, "site", "assets", "pages")
OUT = os.path.join(ROOT, ".figma", "pager_routes.json")

# 稿裡翻頁條的父框名。32 頁都有，只有兩個「孤兒幀」沒有。
PAGER_FRAME = "Frame 1669"

# 樣本對推不出來的字，手工補。
#   準→准：翻頁條寫「分級交付標准」，頁面 title 是「分级交付标准」；而唯一含 準 的
#   nav label（248-84「C-NEO UX設計准則」）用的已經是簡體 准，配不出這條。
#   級→级：同上，UE / WEB-3D 兩頁的 nav label 是縮寫（「UE平台模型規范」），
#   與 title 長度不齊，difflib 只能給出「不等長替換」塊，逐字映射拿不到。
SUPPLEMENT_T2S = {"準": "准", "級": "级"}


# ----------------------------------------------------------------- 繁簡映射
def nav_and_titles():
    """回傳 (nav, route2title, route2file)。

    路由未必等於檔名：顏色系統那頁路由是 `color`，檔名是 `1023-374.js`，
    別名寫在 `_index.json` 的 `route` 欄位（與 app.js 的解析一致）。
    """
    s = open(os.path.join(PAGES, "_nav.js"), encoding="utf-8").read()
    nav = json.loads(s[s.index("{"): s.rindex("}") + 1])
    idx = json.load(open(os.path.join(PAGES, "_index.json"), encoding="utf-8"))
    titles, files = {}, {}
    for x in idx:
        r = x.get("route") or x["id"]
        titles[r] = x.get("title")
        files[r] = x["id"]
    return nav, titles, files


def build_t2s(pairs):
    """從 (繁體, 簡體) 樣本對推出逐字映射。

    只取 difflib 對齊後「等長替換」的塊，逐字對上；插入/刪除的塊跳過。
    """
    m = {}
    for trad, simp in pairs:
        if not trad or not simp:
            continue
        sm = difflib.SequenceMatcher(None, trad, simp)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "replace" and (i2 - i1) == (j2 - j1):
                for a, b in zip(trad[i1:i2], simp[j1:j2]):
                    if a != b:
                        m.setdefault(a, b)
    m.update(SUPPLEMENT_T2S)
    return m


def norm(s, t2s):
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", str(s))
    s = s.translate({ord(k): v for k, v in t2s.items() if ord(k) < 0x10000})
    s = s.upper()
    return re.sub(r"[\s·・\-_/（）()、，,。.：:]+", "", s)


# ----------------------------------------------------------------- 讀稿
def walk(node, out):
    out.append(node)
    for k in node.get("children") or []:
        walk(k, out)


def frame_pagers():
    """{page: {"左": 文字, "右": 文字}}。"""
    res = {}
    for p in sorted(glob.glob(os.path.join(FRAMES, "*.json"))):
        tag = os.path.basename(p)[:-5]
        d = json.load(open(p, encoding="utf-8"))
        doc = list(d["nodes"].values())[0]["document"]
        alln = []
        walk(doc, alln)
        # 可能有多個同名框（2-2 出現過嵌套），取子節點裡真的有「左/右」的那個
        for f in [n for n in alln if n.get("name") == PAGER_FRAME]:
            kids = {k.get("name"): k for k in f.get("children") or []}
            if "左" in kids or "右" in kids:
                def txt(node):
                    got = []
                    def w(m):
                        if m.get("type") == "TEXT":
                            got.append((m.get("characters") or "").strip())
                        for k in m.get("children") or []:
                            w(k)
                    w(node)
                    return "".join(got)
                row = {}
                for side in ("左", "右"):
                    if side in kids:
                        row[side] = txt(kids[side])
                        row[side + "_vis"] = kids[side].get("visible") is not False
                res[tag] = row
                break
    return res


# ----------------------------------------------------------------- 歸一索引
def build_index(nav, titles, t2s):
    """歸一鍵 -> {路由}。資料源：nav label / nav name / 頁面 title。"""
    index = {}
    tab_of = {}

    def add(key, route, tab):
        if not key:
            return
        index.setdefault(key, set()).add(route)
        tab_of.setdefault(route, tab)

    for t in nav["tabs"]:
        for it in t["items"]:
            route = it.get("page") or it["id"]
            add(norm(it.get("label"), t2s), route, t["key"])
            add(norm(titles.get(route), t2s), route, t["key"])
            # nav 的 name 帶序號前綴，去掉後也是個別名（簡體）
            nm = re.sub(r"^\d+", "", str(it.get("name") or ""))
            add(norm(nm, t2s), route, t["key"])
    return index, tab_of


def resolve(text, index, tab_of, prefer_tab):
    k = norm(text, t2s_global)
    if not k:
        return None, "空"
    if k in index:
        cands = index[k]
        same = [c for c in cands if tab_of.get(c) == prefer_tab]
        if len(same) == 1:
            return same[0], "精確(同tab)"
        if len(cands) == 1:
            return next(iter(cands)), "精確"
        return None, "精確但歧義:%s" % sorted(cands)
    # 退化：包含匹配
    hits = [r for key, rs in index.items() if (k in key or key in k) for r in rs]
    hits = sorted(set(hits))
    same = [c for c in hits if tab_of.get(c) == prefer_tab]
    if len(same) == 1:
        return same[0], "包含(同tab)"
    if len(hits) == 1:
        return hits[0], "包含"
    return None, "無匹配" if not hits else "包含但歧義:%s" % hits


t2s_global = {}


def main():
    global t2s_global
    nav, titles, files = nav_and_titles()   # files: route -> 檔名

    # 繁簡樣本對：同一頁的 nav label 與該頁 title
    pairs = []
    for t in nav["tabs"]:
        for it in t["items"]:
            route = it.get("page") or it["id"]
            pairs.append((it.get("label"), titles.get(route)))
    t2s = build_t2s([(a, b) for a, b in pairs if a and b])
    t2s_global = t2s
    print("=" * 74)
    print("A. 繁→簡 逐字映射（由 nav label 與頁面 title 自動推導，共 %d 條）" % len(t2s))
    print("=" * 74)
    print("   " + "  ".join("%s→%s" % (k, v) for k, v in sorted(t2s.items())))

    # 再加一組：檔名 -> 路由（編譯時按檔名找翻頁表）
    file2route = {v: k for k, v in files.items()}
    index, tab_of = build_index(nav, titles, t2s)
    print()
    print("歸一索引 %d 個鍵，覆蓋 %d 個路由" % (len(index), len(set(tab_of))))
    dup = {k: sorted(v) for k, v in index.items() if len(v) > 1}
    print("同鍵多路由（靠 tab 區分）:", dup or "無")

    pagers = frame_pagers()
    print()
    print("=" * 74)
    print("B. 逐頁解析（共 %d 頁有翻頁條）" % len(pagers))
    print("=" * 74)
    out = {}
    bad = []
    hidden = []
    for tag in sorted(pagers):
        route_self = file2route.get(tag, tag)
        tab = tab_of.get(route_self, "?")
        row = {}
        for side in ("左", "右"):
            txt = pagers[tag].get(side)
            if not txt:
                continue
            # 稿裡 visible=False 的槽位不渲染（設計師用它表示「這一條不出現」），
            # 所以也不該進鏈接表 —— 例：2597-9011 / 1160-910 的左、
            # 1129-572 的右、2-2 的左（那個槽位填的還是章節名「合理防呆」）。
            if not pagers[tag].get(side + "_vis", True):
                hidden.append((tag, side, txt))
                print("  %-14s[%-2s] %-4s %-30s -> （稿中隱藏，不鏈接）" % (tag, tab, side, txt))
                continue
            route, how = resolve(txt, index, tab_of, tab)
            print("  %-14s[%-2s] %-4s %-30s -> %-14s %s"
                  % (tag, tab, side, txt, route or "✗", how))
            if route:
                row[side] = route
            else:
                bad.append((tag, side, txt, how))
        out[tag] = row
    print()
    print("  可見槽位 %d 個 / 隱藏 %d 個" % (sum(len(v) for v in out.values()) + len(bad),
                                        len(hidden)))

    print()
    print("=" * 74)
    print("C. 鏈自檢（P 的右 == R  ⇒  R 的左必須指回 P）")
    print("=" * 74)
    breaks = []
    for tag, row in sorted(out.items()):
        nxt = row.get("右")                       # 是路由，未必等於檔名
        nxt_tag = files.get(nxt, nxt)
        if not nxt or nxt_tag not in out:
            continue
        me = file2route.get(tag, tag)
        back = out[nxt_tag].get("左")
        if back != me:
            breaks.append((me, nxt, back))
            print("  ✗ %-14s 右 → %-14s，但 %s 的左是 %s"
                  % (me, nxt, nxt, back if back else "（未解析）"))
    if not breaks:
        print("  全部閉合")
    else:
        print("  斷鏈 %d 處（稿中翻頁條自身的接線如此，照稿保留）" % len(breaks))

    print()
    print("失敗 %d 條 %s" % (len(bad), bad if bad else ""))
    if "--write" in sys.argv:
        json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False,
                  indent=1, sort_keys=True)
        print("已寫入", OUT)
    else:
        print("（加 --write 才會寫檔）")
    return out


if __name__ == "__main__":
    main()
