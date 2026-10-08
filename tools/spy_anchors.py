# -*- coding: utf-8 -*-
"""推導「側欄二級菜單子項 → 頁內小節標題」的對應表 → .figma/spy_anchors.json

滾動聯動（scroll spy）要回答一個問題：游標停在頁面某一處時，左側那排子項
（稿裡「級別=二级」的菜單項）該高亮哪一個。子項標籤來自 Figma 的菜單組件，
頁裡的小節標題是畫板正文，兩邊各自維護、難免對不上：

  · 全/半角括號、異體字：      解析(分詞)  vs  解析（分詞）
  · 繁簡混用：                  聯系        vs  聯繫
  · 標題多寫幾個字：            使用規范    vs  使用規則
  · 標題少寫幾個字：            整體規劃    vs  整體規則
  · 標題中間插字：              WEB-3D模型分級交付標准 vs WEB-3D平台模型分級交付標准
  · 兩條菜單項共用一個小節：    插畫設計 / 使用場景  vs  插画使用场景

所以不硬來：先把頁面產物解析成「絕對座標 + 字號」的文字節點表，把字號
>= 小節標題閾值的節點當作候選小節，再用「菜單子項順序 = 小節先後順序」
這一條鐵律做單調對齊（DP），分數 = 歸一化後的最長公共子序列比 + 包含關係 + 字號權重。
對不上的退化成 nil，運行時就用標籤原文去精確匹配。

用法:
  python spy_anchors.py --dump 1091-379      # 看某頁的絕對座標標題清單
  python spy_anchors.py --check              # 只報告，不寫檔
  python spy_anchors.py --write              # 寫 .figma/spy_anchors.json
"""
import io
import json
import os
import re
import sys
from difflib import SequenceMatcher

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
PAGES = os.path.join(ROOT, "site", "assets", "pages")
OUT = os.path.join(ROOT, ".figma", "spy_anchors.json")

# 小節標題的字號下限：正文 16/14px、小節子標題 20px、章節標題 24px。
HEAD_MIN_FS = 20.0
# 首選字號（稿裡的「章節標題」幾乎都是 24）——同分時優先它
PRIMARY_FS = 24.0

TAG_RE = re.compile(r"<(/?)([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*)>", re.S)
ATTR_RE = re.compile(r"([\w-]+)\s*=\s*\"([^\"]*)\"|([\w-]+)\s*=\s*'([^']*)'")
PXD = re.compile(r"^-?[\d.]+")
# 全角/異體 → 半角 的折疊表（只折疊「不影響語義」的標點與常見繁簡對）
FOLD = {
    "（": "(", "）": ")", "，": ",", "。": "", "、": "", "：": ":", "；": ";",
    "　": "", " ": "", "／": "/", "-": "", "_": "", "·": "", "“": "", "”": "",
    "／": "/", "–": "", "—": "", "…": "",
}
# 常見繁簡/異體（僅覆蓋本項目實際出現的差異）
VAR = {
    "聯": "联", "聯繫": "联系", "聯系": "联系", "繫": "系",
    "準": "准", "標准": "标准", "規范": "规范", "規範": "规范",
    "繪制": "绘制", "設置": "设置", "體": "体", "導": "导", "級": "级",
    "數據": "数据", "圖": "图", "錄": "录", "複": "复", "雜": "杂",
    "無": "无", "場": "场", "載": "载", "選": "选", "層": "层",
    "態": "态", "內": "内", "對": "对", "頁": "页", "顯": "显",
    "佈": "布", "適": "适", "應": "应", "約": "约", "構": "构",
    "藍": "蓝", "綠": "绿", "紅": "红", "黃": "黄", "電": "电",
    "縣": "县", "區": "区", "團": "团", "員": "员", "過": "过",
    "從": "从", "來": "来", "門": "门", "問": "问", "頭": "头",
    "點": "点", "邊": "边", "樣": "样", "級": "级", "細": "细",
    "縮": "缩", "擴": "扩", "議": "议", "總": "总", "計": "计",
    "時": "时", "間": "间", "開": "开", "關": "关", "於": "于",
    "當": "当", "為": "为", "與": "与", "產": "产", "品": "品",
    "說": "说", "明": "明", "確": "确", "誤": "误", "義": "义",
    "統": "统", "結": "结", "構": "构", "畫": "画", "聲": "声",
    "單": "单", "選": "选", "擇": "择", "佈局": "布局", "層級": "层级",
}


def fold(s):
    """把標籤/標題折疊成可比較的鍵：去空白與標點 + 常見繁簡歸一。"""
    s = s.strip()
    for k in sorted(VAR, key=len, reverse=True):
        s = s.replace(k, VAR[k])
    for k, v in FOLD.items():
        s = s.replace(k, v)
    return s.lower()


def px(v, default=0.0):
    m = PXD.match((v or "").strip())
    return float(m.group(0)) if m else default


def attrs_of(s):
    d = {}
    for m in ATTR_RE.finditer(s):
        if m.group(1) is not None:
            d[m.group(1)] = m.group(2)
        else:
            d[m.group(3)] = m.group(4)
    return d


def style_of(s):
    d = {}
    for part in (s or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def load_body(tag):
    p = os.path.join(PAGES, tag + ".js")
    raw = open(p, encoding="utf-8").read()
    i = raw.index("=", raw.index("CNEO_PAGES["))
    return json.loads(raw[i + 1:].rstrip().rstrip(";")).get("body", "")


def _skip_div(body, start):
    """從 start（.t 的內容起點）掃到下一個配對的 </div>，返回 (內容, 結束位置)。

    .t 是葉子文字節點，但不能假設它裡面沒有 <span> 之類的內聯標籤，
    所以這裡自己數一層 div 深度，避免把它的 </div> 當成父層的收尾。
    """
    depth = 0
    i = start
    while True:
        m = TAG_RE.search(body, i)
        if not m:
            return body[start:], len(body)
        if m.group(2).lower() == "div":
            if m.group(1):
                if depth == 0:
                    return body[start:m.start()], m.end()
                depth -= 1
            else:
                depth += 1
        i = m.end()


def parse(body):
    """產物 body → 文字節點清單（絕對座標，文件順序）。

    座標系：每個 <div class="g"> 都是 position:absolute，left/top 相對其父；
    逐層累加得到頁面座標（.page 內的原點，與設計稿 x/y 同一套）。
    """
    out = []
    stack = [(0.0, 0.0)]
    i = 0
    while True:
        m = TAG_RE.search(body, i)
        if not m:
            break
        i = m.end()
        closing, name, raw_attrs = m.group(1), m.group(2).lower(), m.group(3)
        if name != "div":
            continue
        if closing:
            if len(stack) > 1:
                stack.pop()
            continue
        a = attrs_of(raw_attrs)
        cls = (a.get("class") or "").split()
        st = style_of(a.get("style") or "")
        bx, by = stack[-1]
        x = bx + px(st.get("left"))
        y = by + px(st.get("top"))
        if "t" in cls:
            chunk, i = _skip_div(body, i)
            out.append({
                "text": re.sub(r"\s+", "", re.sub(r"<[^>]*>", "", chunk)),
                "raw": re.sub(r"<[^>]*>", "", chunk),
                "x": x, "y": y,
                "fs": px(st.get("font-size")),
                "color": st.get("color", ""),
                "weight": st.get("font-weight", ""),
            })
            continue
        # .g 承載座標；其他 div 不帶 left/top，壓同樣的偏移即可
        stack.append((x, y))
    return out


def headings(tag):
    ns = parse(load_body(tag))
    return [n for n in ns if n["fs"] >= HEAD_MIN_FS and n["text"]]


# 手寫頁（顏色系統）沒有產物：直接用 DOM 選擇器當錨點
COLOR_ANCHORS = {
    "設計原則": {"sel": ".principle"},
    "色板": {"sel": "#anchor-palette-top"},
}


def sim(label, text, fs=None):
    """標籤 ↔ 候選標題 的相似度（0~100）。折疊後完全相等直接 100。"""
    a, b = fold(label), fold(text)
    if not a or not b:
        return 0
    if a == b:
        s = 100
    else:
        s = SequenceMatcher(None, a, b).ratio() * 62
        if a in b or b in a:
            s += 20
        s += max(0, 6 - abs(len(a) - len(b))) * 2
    # 稿裡的「章節標題」固定是 24px；同名的正文/卡片標題多是 20px，給 24px 加分，
    # 讓對齊在「同一個詞既是小節標題也是卡片標題」時挑小節標題那一份。
    if fs is not None and fs >= PRIMARY_FS:
        s += 8
    return s


MIN_SIM = 42.0


def align(labels, cands):
    """單調對齊：菜單子項的順序 = 頁內小節的先後順序。

    labels 依菜單順序、cands 依 y 排序；用序列對齊（跳過任一邊都不罰分，
    得分 = 相似度），再做回溯。返回 {label: cand or None}。
    """
    n, m = len(labels), len(cands)
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best = max(dp[i - 1][j], dp[i][j - 1])
            s = sim(labels[i - 1], cands[j - 1]["text"], cands[j - 1]["fs"])
            if s >= MIN_SIM:
                best = max(best, dp[i - 1][j - 1] + s)
            dp[i][j] = best
    out, i, j = {}, n, m
    while i > 0 and j > 0:
        s = sim(labels[i - 1], cands[j - 1]["text"], cands[j - 1]["fs"])
        if s >= MIN_SIM and dp[i][j] == dp[i - 1][j - 1] + s:
            out[labels[i - 1]] = cands[j - 1]
            i, j = i - 1, j - 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            out.setdefault(labels[i - 1], None)
            i -= 1
        else:
            j -= 1
    for k in range(i):
        out.setdefault(labels[k], None)
    return out


def build(nav):
    """→ {tag: {label: anchor}}，anchor = {"t": 標題原文, "n": 第幾次出現} 或 {"sel": ...}

    對不上的子項退而求其次：借用「下一個」有錨點的子項的小節（沒有就借上一個）。
    這樣點它也能滾到正確位置，滾動聯動也不會出現「永遠不高亮」的死項。
    """
    res = {}
    borrow = []
    for tab in nav["tabs"]:
        for item in tab["items"]:
            kids = item.get("children") or []
            tag = item["page"]
            if not kids:
                continue
            if tag == "color":
                res[tag] = {k: COLOR_ANCHORS.get(k) for k in kids}
                borrow += [(tag, k) for k in kids if not COLOR_ANCHORS.get(k)]
                continue
            nodes = parse(load_body(tag))
            nth = {}
            for nd in nodes:                       # 按文件順序數同名出現次數
                nth[nd["text"]] = nth.get(nd["text"], 0) + 1
                nd["n"] = nth[nd["text"]] - 1
            cands = sorted([n for n in nodes if n["fs"] >= HEAD_MIN_FS and n["text"]],
                           key=lambda z: (z["y"], z["x"]))
            picked = align(kids, cands)
            res[tag] = {}
            for i, k in enumerate(kids):
                c = picked.get(k)
                if not c:                          # 借鄰近小節
                    for j in list(range(i + 1, len(kids))) + list(range(i - 1, -1, -1)):
                        if picked.get(kids[j]):
                            c = picked[kids[j]]
                            break
                    else:
                        c = None
                    if c:
                        borrow.append((tag, k, c["text"]))
                res[tag][k] = ({"t": c["text"], "n": c["n"], "y": c["y"]} if c else None)
    return res, borrow


def load_nav():
    raw = open(os.path.join(PAGES, "_nav.js"), encoding="utf-8").read()
    return json.loads(raw[raw.index("{"):raw.rindex("}") + 1])


def report(res, borrow):
    ok = miss = 0
    out_of_order = []
    print("")
    for tag, mp in res.items():
        print("=== %s" % tag)
        prev = None
        for label, a in mp.items():
            if not a:
                miss += 1
                print("   %-24s -> （無）   !! 未命中" % label)
                continue
            ok += 1
            y = a.get("y")
            tag2 = ""
            if y is not None:
                if prev is not None and y < prev - 0.5:
                    tag2 = "  << 座標回退"
                    out_of_order.append((tag, label, y, prev))
                prev = y if prev is None else max(prev, y)
                tag2 = ("  y=%g%s" % (y, tag2))
            print("   %-24s -> %-28s%s" % (label, a.get("t", a.get("sel")), tag2))
    print("\n子項 %d 個：命中 %d / 未命中 %d；借用鄰近小節 %d 個"
          % (ok + miss, ok, miss, len(borrow)))
    for b in borrow:
        print("   借用:", " / ".join(str(x) for x in b))
    if out_of_order:
        print("座標回退（順序可疑）：")
        for o in out_of_order:
            print("   -", o)
    return miss


def check():
    nav = load_nav()
    res, borrow = build(nav)
    report(res, borrow)
    return res


def dump(tag):
    print("### %s" % tag)
    for n in headings(tag):
        print("  y=%-8g x=%-7g fs=%-5g %s" % (n["y"], n["x"], n["fs"], n["text"][:52]))


def frame_texts(tag):
    """設計稿（畫板 JSON）裡的文字節點：[(折疊後文字, 原文字, 字號, y)]"""
    p = os.path.join(ROOT, ".figma", "raw", "frames", tag + ".json")
    if not os.path.exists(p):
        return None
    doc = list(json.load(open(p, encoding="utf-8"))["nodes"].values())[0]["document"]
    out = []

    def walk(n):
        if n.get("type") == "TEXT" and n.get("characters"):
            st = n.get("style") or {}
            bb = n.get("absoluteBoundingBox") or {}
            out.append((fold(n["characters"]), n["characters"],
                        st.get("fontSize") or 0, bb.get("y")))
        for c in n.get("children") or []:
            walk(c)

    walk(doc)
    return out


def cross(res):
    """把每個錨點拿回設計稿對帳：同一段文字在稿裡的字號與 y 是否吻合。

    產物是從畫板編譯出來的，座標系一致（都是畫板座標），所以 y 應該基本相等。
    這一關能抓出「對齊到了正文/卡片裡的同名字，而不是真正的小節標題」。
    """
    bad = []
    n = ok = 0
    for tag, mp in res.items():
        if tag == "color":
            continue
        ft = frame_texts(tag)
        if not ft:
            bad.append((tag, "-", "沒有畫板 JSON"))
            continue
        for label, a in mp.items():
            if not a or "y" not in a:
                continue
            n += 1
            key = fold(a["t"])
            hits = [x for x in ft if x[0] == key and x[2] >= HEAD_MIN_FS]
            if not hits:
                bad.append((tag, label, "稿裡找不到 fs>=%g 的「%s」" % (HEAD_MIN_FS, a["t"])))
                continue
            dy = min(abs((h[3] or 0) - a["y"]) for h in hits)
            if dy > 3:
                bad.append((tag, label, "y 不符：產物 %g / 稿 %s（差 %g）"
                            % (a["y"], [round(h[3], 1) for h in hits], dy)))
            else:
                ok += 1
    print("\n與設計稿對帳：%d/%d 條錨點的座標與字號都對得上" % (ok, n))
    for b in bad:
        print("   !! " + " / ".join(str(x) for x in b))
    return bad


def main():
    if "--dump" in sys.argv:
        i = sys.argv.index("--dump")
        for t in sys.argv[i + 1:]:
            dump(t)
        return
    res, borrow = build(load_nav())
    report(res, borrow)
    cross(res)
    if "--write" in sys.argv:
        json.dump(res, open(OUT, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, sort_keys=True)
        print("-> %s" % OUT)


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
