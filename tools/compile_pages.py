# -*- coding: utf-8 -*-
"""把 Figma 页面节点树编译成可直接渲染的 HTML 片段。

设计要点
--------
* 坐标：一律用 absoluteBoundingBox，逐层换算成「相对父节点」的 CSS 坐标，保留嵌套以
  复现 clipsContent / 不透明度 / 遮罩等上下文语义。
* 形状：RECTANGLE / ELLIPSE 走 CSS；VECTOR / BOOLEAN_OPERATION 走内联 SVG
  （几何数据来自 geometry=paths 的 fillGeometry / strokeGeometry）。
* 文本：真实 HTML 文本 + characterStyleOverrides 拆 run，保留换行与连续空格。
* 图片：IMAGE 填充引用本地已下载的原图（imageRef）。
* 遮罩：isMask 节点用内联 SVG 生成 mask-image，作用其后同级兄弟。

用法:
  python compile_pages.py <tag> [...]
  python compile_pages.py all
"""
import json
import math
import os
import zlib
import re
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
RAW = os.path.join(ROOT, ".figma", "raw")
FIGS = os.path.join(ROOT, "site", "assets", "fig")
OUT = os.path.join(ROOT, "site", "assets", "pages")
os.makedirs(OUT, exist_ok=True)

# 由外壳（index.html）承担的节点，编译时跳过
SHELL_NAMES = {"菜单栏", "header", "遮罩", "banner组合"}

# 「回到頂部」也由外殼承擔（index.html 的 `.to-top`，position:fixed）。
# 畫板把它當**規格示意**貼在每一張畫板的 (1792, 947) ——
# 即 1920x1080 視口的右下角（x = 1920-64-64，y = 1080-69-64），
# 全站 30 張畫板座標一模一樣，因為 Figma 表達不了 fixed 定位，設計師只能
# 把它畫在「第一屏右下角」那個位置。照編的後果是頁面上出現**第二個 TOP**：
# 跟着內容流滾、滾到 doc y=947 才看見、點下去沒反應（外殼那個才是真的）。
# 判據用「名稱 top ＋ INSTANCE ＋ 64x64」，比只比名字穩。
SHELL_FIXED_TOP = ("top", 64.0, 64.0)

# 畫板 id -> 前端 hash 路由。顏色系統是手寫頁，畫板 id 是 1023-374 但路由是 color。
ROUTE = {"1023-374": "color"}

WEIGHT_MAP = {100: 400, 200: 400, 300: 400, 400: 400, 500: 500,
              600: 700, 700: 700, 800: 700, 900: 700}

# 正文字体：自托管子集优先，其后是各平台的思源/苹方/雅黑，最后兜底 sans-serif
FALLBACK = ("'C-NEO Sans','Source Han Sans CN','Noto Sans SC','PingFang SC',"
            "'Hiragino Sans GB','Microsoft YaHei',sans-serif")

warnings = []
img_missing = set()


STYLE_FIXES = os.path.join(ROOT, ".figma", "style_fixes.json")


def _apply_style_fixes(root):
    """套用 `.figma/style_fixes.json` 的「實例級意外覆蓋」還原（見該檔 _note）。

    Figma 的組件實例可以單獨覆蓋文字樣式，設計稿裡難免留下改到一半的殘留
    —— 同一個組件節點展開出來的十幾個實例裡，冒出一兩個字號/行距/顏色不同
    的。這種東西在 REST 回傳裡看不出來（每個實例都是完整的 style，沒有
    「這是覆蓋」的標記），只能靠「同頁同組件、多數派為預設」推出來。
    修正在這裡做而不是改 `.figma/raw/`：raw 是 Figma 快照，重跑
    fetch_frames.py 會被覆蓋，而這份表會一直被讀。
    查證工具：`tools/verify_style_fixes.py`（全站掃同頁同組件的樣式分歧）。
    """
    try:
        raw = json.load(open(STYLE_FIXES, encoding="utf-8"))
    except (OSError, ValueError):
        return root
    fixes = {k: v for k, v in raw.items() if not k.startswith("_")}
    if not fixes:
        return root
    hit = []

    def walk(n):
        f = fixes.get(n.get("id"))
        if f:
            hit.append(n.get("id"))
            st = n.setdefault("style", {})
            for k in ("fontSize", "lineHeightPx", "fontWeight"):
                if k in f:
                    st[k] = f[k]
            if f.get("color"):
                c = f["color"].lstrip("#")
                r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
                for fl in n.get("fills") or []:
                    if fl.get("type") == "SOLID":
                        fl["color"] = {"r": r, "g": g, "b": b, "a": 1.0}
                        fl.pop("boundVariables", None)
        for k in n.get("children") or []:
            walk(k)

    walk(root)
    missing = sorted(set(fixes) - set(hit))
    # 這張表是全站共用的，絕大多數頁面本來就不含被修的那些 id —— 只有
    # 「命中了一部分、另一部分沒中」才說明 id 可能寫錯了，那才值得報。
    if missing and hit:
        print("  [style_fixes] 未命中: %s" % ", ".join(missing))
    return root


def _shift_subtree(n, dx, dy):
    """整棵子樹平移（absoluteBoundingBox 是絕對座標，後代要跟著走）。"""
    bb = n.get("absoluteBoundingBox")
    if bb:
        bb["x"] = bb.get("x", 0) + dx
        bb["y"] = bb.get("y", 0) + dy
    for k in n.get("children") or []:
        _shift_subtree(k, dx, dy)


def _in_flow(k):
    """這個子節點是否參與父容器的 auto-layout 排隊。

    兩個排除條件缺一不可：
    - `visible:false` —— 隱藏子節點從流中移除、**不佔位**，但 REST 導出的
      absoluteBoundingBox 是「所有槽位都佔位」的靜態座標；
    - `layoutPositioning:"ABSOLUTE"` —— Figma 的「絕對定位」子節點。它雖然
      在 auto-layout 容器裡，卻**不參與排隊**、保留自己的 x/y。
      （1377-1762 的 `header` 實例就是這樣：`layoutMode=VERTICAL`、
      `itemSpacing=10`，但 5 個子節點裡 4 個是 ABSOLUTE（背景 / 頁籤 /
      功能 / 名字），只有 `Frame 1061` 在流裡。把 ABSOLUTE 的當成流的成員
      去排隊，整條頂欄就會被垂直堆疊下去、錯開 74px 起。）
    """
    return (k.get("visible", True) and k.get("absoluteBoundingBox")
            and k.get("layoutPositioning") != "ABSOLUTE")


def _apply_autolayout(root):
    """Figma auto-layout（layoutMode 非空）：**參與流**的子節點沿主軸依次排隊。
    哪些子節點算「參與流」由 `_in_flow()` 判定（隱藏的不佔位、ABSOLUTE 的不排隊）。

    REST API 導出的 absoluteBoundingBox 是靜態座標，直接拿去絕對定位，
    隱藏槽位之後的一切都會整體偏移。1377-1762 的側欄菜單就是這樣：`List` 是
    VERTICAL 且含 5 個隱藏槽位，11 個菜單項因此錯位 44px、展開的子項被扔到列表底部。

    這裡在內存裡按流式規則把子樹平移到位（原 JSON 不動），
    只在座標確實對不上時才平移。副軸（對齊 / 拉伸）暫不處理。
    """
    moved = [0]

    def walk(n):
        lm = n.get("layoutMode")
        kids = n.get("children") or []
        if lm in ("VERTICAL", "HORIZONTAL") and len(kids) > 1:
            vis = [k for k in kids if _in_flow(k)]
            nb = n.get("absoluteBoundingBox")
            if len(vis) > 1 and nb:
                axis = "y" if lm == "VERTICAL" else "x"
                size = "height" if lm == "VERTICAL" else "width"
                pad = n.get("paddingTop" if lm == "VERTICAL" else "paddingLeft") or 0
                gap = n.get("itemSpacing") or 0
                cur = nb.get(axis, 0) + pad
                for i, k in enumerate(vis):
                    kb = k["absoluteBoundingBox"]
                    if i:
                        cur += gap
                    d = cur - kb.get(axis, 0)
                    if abs(d) > 0.01:
                        if axis == "y":
                            _shift_subtree(k, 0.0, d)
                        else:
                            _shift_subtree(k, d, 0.0)
                        moved[0] += 1
                    cur += kb.get(size, 0) or 0
        for k in kids:
            walk(k)

    walk(root)
    return moved[0]


def load(tag):
    for base, pre in ((FRAMES, ""), (RAW, "tree_")):
        p = os.path.join(base, pre + tag + ".json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            doc = _apply_style_fixes(list(d["nodes"].values())[0]["document"])
            n = _apply_autolayout(doc)
            if n:
                sys.stderr.write("[autolayout] %s: 重排 %d 個子樹\n" % (tag, n))
            return doc
    raise SystemExit("not found " + tag)


# ---------------------------------------------------------------- 颜色 / 数值
def n2(v):
    """紧凑数字：去掉多余的 0。"""
    if v is None:
        return "0"
    s = ("%.3f" % float(v)).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def col(c, alpha_mul=1.0):
    if not c:
        return "transparent"
    r = int(round(255 * c.get("r", 0)))
    g = int(round(255 * c.get("g", 0)))
    b = int(round(255 * c.get("b", 0)))
    a = float(c.get("a", 1)) * alpha_mul
    if a >= 0.999:
        return "#%02X%02X%02X" % (r, g, b)
    return "rgba(%d,%d,%d,%s)" % (r, g, b, n2(round(a, 4)))


def hexonly(c):
    if not c:
        return "#000000"
    return "#%02X%02X%02X" % (int(round(255 * c.get("r", 0))),
                              int(round(255 * c.get("g", 0))),
                              int(round(255 * c.get("b", 0))))


def esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def attresc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ---------------------------------------------------------------- 渐变
def css_stops(stops, alpha_mul=1.0):
    out = []
    for s in stops or []:
        p = float(s.get("position", 0)) * 100
        out.append("%s %s%%" % (col(s.get("color"), alpha_mul), n2(round(p, 3))))
    return ", ".join(out)


def linear_gradient(f, w, h, alpha_mul=1.0):
    gp = f.get("gradientHandlePositions") or []
    if len(gp) < 2:
        return None
    dx = (gp[1]["x"] - gp[0]["x"]) * w
    dy = (gp[1]["y"] - gp[0]["y"]) * h
    ang = math.degrees(math.atan2(dx, -dy)) % 360
    return "linear-gradient(%sdeg, %s)" % (n2(round(ang, 3)), css_stops(f.get("gradientStops"), alpha_mul))


def radial_gradient(f, w, h, alpha_mul=1.0, name=""):
    gp = f.get("gradientHandlePositions") or []
    if len(gp) < 3:
        return None
    cx, cy = gp[0]["x"] * w, gp[0]["y"] * h
    a1 = ((gp[1]["x"] - gp[0]["x"]) * w, (gp[1]["y"] - gp[0]["y"]) * h)
    a2 = ((gp[2]["x"] - gp[0]["x"]) * w, (gp[2]["y"] - gp[0]["y"]) * h)
    l1 = math.hypot(*a1)
    l2 = math.hypot(*a2)
    vert1 = abs(a1[0]) < max(0.6, abs(a1[1]) * 0.03)
    horz1 = abs(a1[1]) < max(0.6, abs(a1[0]) * 0.03)
    if vert1:
        ry, rx = l1, l2
    elif horz1:
        rx, ry = l1, l2
    else:
        warnings.append("径向渐变轴向非正交，用近似: %s %s" % (name, f.get("gradientHandlePositions")))
        rx, ry = l1, l2
    # 圆形渐变（rx≈ry）用 circle 让 CSS 更稳
    if abs(rx - ry) < 0.5:
        head = "circle %spx at %spx %spx" % (n2(round(max(rx, ry), 3)), n2(round(cx, 3)), n2(round(cy, 3)))
    else:
        head = "ellipse %spx %spx at %spx %spx" % (n2(round(rx, 3)), n2(round(ry, 3)),
                                                   n2(round(cx, 3)), n2(round(cy, 3)))
    return "radial-gradient(%s, %s)" % (head, css_stops(f.get("gradientStops"), alpha_mul))


# ---------------------------------------------------------------- 图片
IMG_MAP = None


def img_map():
    """(imageRef,w,h,mode) -> 文件名。由 export_nodes.py 产出的 site/assets/fig/_map.json"""
    global IMG_MAP
    if IMG_MAP is None:
        p = os.path.join(FIGS, "_map.json")
        IMG_MAP = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return IMG_MAP


def node_image(node):
    """取节点最上层的 IMAGE 填充 → (本地 URL, imageRef, scaleMode)"""
    for f in reversed(node.get("fills") or []):
        if isinstance(f, dict) and f.get("type") == "IMAGE":
            bb = node.get("absoluteBoundingBox") or {}
            k = "%s|%.2f|%.2f|%s" % (f.get("imageRef"), bb.get("width") or 0,
                                     bb.get("height") or 0, f.get("scaleMode") or "FILL")
            e = img_map().get(k)
            if e:
                return "assets/fig/" + e["f"], f.get("imageRef"), f.get("scaleMode")
            img_missing.add(k)
            return None, f.get("imageRef"), f.get("scaleMode")
    return None, None, None


GIF_MAP = None


def gif_map():
    """gifRef -> 本地動圖。由 tools/fetch_gifs.py 產出 site/assets/gif/_map.json"""
    global GIF_MAP
    if GIF_MAP is None:
        p = os.path.join(os.path.dirname(FIGS), "gif", "_map.json")
        GIF_MAP = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return GIF_MAP


def node_gif(node):
    """節點若有 gifRef（Figma 裡這一層填充本來就是會動的圖），優先吐動圖 URL。

    稿中只導得到 imageRef 的靜態首幀，看起來就是「圖不會動」；gifRef 才是真檔。
    """
    for f in reversed(node.get("fills") or []):
        if isinstance(f, dict) and f.get("gifRef"):
            e = gif_map().get(f["gifRef"])
            if e:
                return "assets/gif/" + e["f"]
    return None


PAGER_MAP = None


def pager_map():
    """畫板 id -> {"左": 路由, "右": 路由}。

    稿中每頁底部的翻頁條（`Frame 1669`）只寫了目標頁的名字，沒有鏈接信息；
    由 tools/pager_routes.py 按文字反查路由後寫入 .figma/pager_routes.json。
    """
    global PAGER_MAP
    if PAGER_MAP is None:
        p = os.path.join(ROOT, ".figma", "pager_routes.json")
        PAGER_MAP = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return PAGER_MAP


# 當前頁裡要包成鏈接的翻頁條節點：節點 id -> (路由, 鏈接文案, 左右)
PAGER_NODES = {}


def frame_text(node):
    """把一棵子樹裡的 TEXT 字符按順序拼起來（翻頁條的「左 / 右」各只有一段）。"""
    got = []
    stack = [node]
    while stack:
        n = stack.pop(0)
        if n.get("type") == "TEXT":
            got.append(n.get("characters") or "")
        stack = list(n.get("children") or []) + stack
    return "".join(got).strip()


def collect_pager_nodes(doc, tag):
    """找出本頁 `Frame 1669` 下的「左 / 右」框，記下它們該跳去哪一頁。

    注意：`Frame 1669` 這個名字在 2-2 用過兩次（外層是整頁內容容器，
    翻頁條嵌在裡面），所以只認「子節點裡有 左/右」的那個，其餘照常往下走。
    """
    PAGER_NODES.clear()
    table = pager_map().get(tag) or {}
    if not table:
        return
    stack = [doc]
    while stack:
        n = stack.pop()
        kids = n.get("children") or []
        if str(n.get("name")) == "Frame 1669" and any(
                str(k.get("name")) in ("左", "右") for k in kids):
            for k in kids:
                side = str(k.get("name"))
                route = table.get(side)
                if route:
                    PAGER_NODES[str(k.get("id"))] = (route, frame_text(k), side)
            continue
        stack.extend(kids)


def img_url_at(ref, w, h, mode):
    """按 (ref,w,h,mode) 反查已导出的图片。"""
    e = img_map().get("%s|%.2f|%.2f|%s" % (ref, w or 0, h or 0, mode or "FILL"))
    if e:
        return "assets/fig/" + e["f"]
    img_missing.add("%s|%.2f|%.2f|%s" % (ref, w or 0, h or 0, mode or "FILL"))
    return None


def image_layer(f, w, h, alpha_mul=1.0):
    """导出图本身就是该节点该尺寸的渲染结果，所以按 100% 铺满即可。"""
    if f.get("gifRef"):
        e = gif_map().get(f["gifRef"])
        if e:
            return "url('assets/gif/%s')" % e["f"], "background-size:100% 100%;background-repeat:no-repeat;"
    url = img_url_at(f.get("imageRef"), w, h, f.get("scaleMode"))
    if not url:
        return None, ""
    return "url('%s')" % url, "background-size:100% 100%;background-repeat:no-repeat;"


# ---------------------------------------------------------------- 填充 / 描边 / 特效
def fill_style(node, w, h):
    """返回 (background-image, background-color, 其它背景属性)"""
    fills = [f for f in (node.get("fills") or []) if isinstance(f, dict) and f.get("visible", True)]
    node_op = node.get("opacity", 1) or 1
    if not fills:
        return None, None, ""
    # 自下而上叠加：先取最上方可用的
    bgimg = None
    bgcol = None
    extra = ""
    for f in fills:
        fo = f.get("opacity", 1) if f.get("opacity") is not None else 1
        am = fo
        t = f.get("type")
        if t == "SOLID":
            if bgcol is None:
                bgcol = col(f.get("color"), am)
        elif t == "GRADIENT_LINEAR":
            g = linear_gradient(f, w, h, am)
            if g and bgimg is None:
                bgimg = g
        elif t == "GRADIENT_RADIAL":
            g = radial_gradient(f, w, h, am, node.get("name", ""))
            if g and bgimg is None:
                bgimg = g
        elif t == "GRADIENT_ANGULAR":
            gp = f.get("gradientHandlePositions") or []
            ang = 0
            if len(gp) >= 2:
                ang = math.degrees(math.atan2((gp[1]["x"] - gp[0]["x"]) * w,
                                              -(gp[1]["y"] - gp[0]["y"]) * h)) % 360
            if bgimg is None:
                bgimg = "conic-gradient(from %sdeg at 50%% 50%%, %s)" % (n2(round(ang, 3)),
                                                                        css_stops(f.get("gradientStops"), am))
        elif t == "GRADIENT_DIAMOND":
            if bgimg is None:
                bgimg = "radial-gradient(closest-side, %s)" % css_stops(f.get("gradientStops"), am)
        elif t == "IMAGE":
            u, ex = image_layer(f, w, h, am)
            if u and bgimg is None:
                bgimg = u
                extra = ex
        elif t == "PATTERN":
            # Figma 的图案填充没有 CSS 等价物：改用 export_pattern.py
            # 预先导出的「该节点整块渲染图」，按 100% 铺满。
            u = img_url_at("pat:" + str(node.get("id")), w, h, "PATTERN")
            if u and bgimg is None:
                bgimg = "url('%s')" % u
                extra = "background-size:100% 100%;background-repeat:no-repeat;"
    return bgimg, bgcol, extra


def stroke_style(node):
    """返回 (border 或 ring 的 CSS, 额外尺寸修正)"""
    strokes = [s for s in (node.get("strokes") or []) if isinstance(s, dict) and s.get("visible", True)]
    if not strokes:
        return "", ""
    s = strokes[0]
    weight = node.get("strokeWeight")
    iw = node.get("individualStrokeWeights")
    if not weight and iw:
        weight = max(iw.values())
    weight = float(weight or 1)
    align = node.get("strokeAlign") or "INSIDE"
    if s.get("type") == "SOLID":
        c = col(s.get("color"), s.get("opacity", 1))
    elif s.get("type") == "GRADIENT_LINEAR":
        c = None
    else:
        c = None
    if c is None:
        return "", ""
    if align == "INSIDE":
        return "border:%spx solid %s;" % (n2(weight), c), ""
    if align == "OUTSIDE":
        return "outline:%spx solid %s;outline-offset:0;" % (n2(weight), c), ""
    # CENTER：一半在外一半在内
    half = weight / 2.0
    return ("box-shadow:0 0 0 %spx %s, inset 0 0 0 %spx %s;" % (n2(half), c, n2(half), c)), ""


def effect_styles(node, alpha_mul=1.0):
    shadows = []
    filters = []
    backdrops = []
    masks = []
    for e in node.get("effects") or []:
        if not isinstance(e, dict) or not e.get("visible", True):
            continue
        t = e.get("type")
        if t == "DROP_SHADOW":
            off = e.get("offset") or {}
            spread = e.get("spread", 0) or 0
            c = col(e.get("color"), 1)
            a = (e.get("color") or {}).get("a", 1)
            if a <= 0.001:
                continue
            shadows.append("%spx %spx %spx %spx %s"
                           % (n2(off.get("x", 0)), n2(off.get("y", 0)),
                              n2(e.get("radius", 0)), n2(spread), c))
        elif t == "INNER_SHADOW":
            off = e.get("offset") or {}
            shadows.append("inset %spx %spx %spx %spx %s"
                           % (n2(off.get("x", 0)), n2(off.get("y", 0)),
                              n2(e.get("radius", 0)), n2(e.get("spread", 0) or 0),
                              col(e.get("color"), 1)))
        elif t == "LAYER_BLUR":
            r = float(e.get("radius") or 0)
            if r > 0:
                filters.append("blur(%spx)" % n2(round(r / 2.0, 3)))
        elif t == "BACKGROUND_BLUR":
            r = float(e.get("radius") or e.get("startRadius") or 0)
            if r > 0:
                backdrops.append("blur(%spx) saturate(150%%)" % n2(round(r / 2.0, 3)))
        elif t == "GLASS":
            backdrops.append("blur(17px) saturate(150%)")
        elif t == "TEXTURE":
            pass
    css = ""
    if shadows:
        css += "box-shadow:%s;" % ",".join(shadows)
    if filters:
        css += "filter:%s;" % " ".join(filters)
    if backdrops:
        css += "-webkit-backdrop-filter:%s;backdrop-filter:%s;" % (" ".join(backdrops), " ".join(backdrops))
    return css, "".join(masks)


def radius_style(node):
    r = node.get("cornerRadius")
    rr = node.get("rectangleCornerRadii")
    if rr and any(abs(float(x)) > 0.01 for x in rr):
        return "border-radius:%s;" % " ".join(n2(x) for x in rr)
    if r and float(r) > 0.01:
        return "border-radius:%spx;" % n2(r)
    return ""


def lin_of(node):
    """節點 `relativeTransform` 的 (a,b,tx,c,d,ty)（行內序）；沒有則 None。

    rt = [[a, b, tx], [c, d, ty]] 的語義是「**本地座標 → 父層座標**」：
    x' = a·x + b·y + tx、y' = c·x + d·y + ty。所以 **平移 (tx, ty) 就是節點的局部原點
    在父層的位置** —— 這比 `box()` 的「absoluteBoundingBox 相減」可靠：AABB 是
    **旋轉後的外接矩形**，父層一旦帶變換，兩者就不再相等。
    """
    rt = node.get("relativeTransform")
    if not rt or len(rt) < 2:
        return None
    return (rt[0][0], rt[0][1], rt[0][2], rt[1][0], rt[1][1], rt[1][2])


def tf_lin(lm):
    """線性部分是否非單位 —— 即這一層真的有旋轉／翻轉／縮放。

    lm = (a, b, tx, c, d, ty)，線性部分是 a、b、c、d 四個（tx/ty 是平移，不算）。
    """
    if lm is None:
        return False
    eps = 1e-6
    return not (abs(lm[0] - 1) < eps and abs(lm[1]) < eps
                and abs(lm[3]) < eps and abs(lm[4] - 1) < eps)


def box(node, parent_org, local=False):
    """節點在**父層座標系**裡的盒子 (x, y, w, h)。

    local=False：`absoluteBoundingBox − 父層 absoluteBoundingBox`（絕對座標差）。
      只有整條祖先鏈都沒有變換時，它才等於局部座標。
    local=True ：`relativeTransform` 的平移 ＋ 本地 `size`。

    **為什麼要分兩路**：`.g` 容器是嵌套的，子節點的 `left/top` 是在父層的**局部**座標系
    裡解釋的。父層一旦旋轉（`编组 7` 是 -90°）或翻轉，絕對差就不再是局部座標 ——
    子節點會整體錯位（1083-354 的兩個 `编组 7`、各 15 條線，就是這樣被擺錯的）。
    """
    lm = lin_of(node)
    if local and lm is not None:
        sz = node.get("size") or {}
        # 注意索引：lin_of 回的是扁平三元組 (a, b, tx, c, d, ty) —— tx=2、ty=**5**。
        # 一度誤寫成 lm[3]（那是 c，線性部分的左下角），把 `top` 變成了 -1。
        return lm[2], lm[5], sz.get("x", 0), sz.get("y", 0)
    bb = node.get("absoluteBoundingBox")
    if not bb:
        return None
    x = bb.get("x", 0) - parent_org[0]
    y = bb.get("y", 0) - parent_org[1]
    w = bb.get("width", 0)
    h = bb.get("height", 0)
    return x, y, w, h


def pos_css(node, bx, local=False):
    x, y, w, h = bx
    css = "position:absolute;left:%spx;top:%spx;width:%spx;height:%spx;" % (
        n2(round(x, 3)), n2(round(y, 3)), n2(round(w, 3)), n2(round(h, 3)))
    lm = lin_of(node)
    if tf_lin(lm):
        # 自身帶旋轉／翻轉：`origin 0 0` + 線性部分，盒子用**本地尺寸**（`box(local=True)`）。
        # 台面的 `編組 7` 是 -90°，本地盒 420×480、AABB 卻是 480×420 ——
        # 用 AABB 當盒子再繞中心轉，只有 90° 的整數倍才僥倖對得上。
        css += "transform:matrix(%s,%s,%s,%s,0,0);transform-origin:0 0;" % (
            n2(lm[0]), n2(lm[3]), n2(lm[1]), n2(lm[4]))
        return css
    rot = node.get("rotation")
    if rot:
        # 兜底：沒有 relativeTransform 卻有 rotation。**REST 的 rotation 是弧度**
        # —— 舊碼直接寫成 `rotate(<弧度>deg)`，-1.5708deg ≈ 0，等於整條旋轉被吞掉。
        css += "transform:rotate(%sdeg);" % n2(round(math.degrees(float(rot)), 4))
    return css


# ---------------------------------------------------------------- SVG（矢量）
def _rt_matrix(node, bx):
    """Figma 的 relativeTransform → CSS transform（已含位移修正）。

    rt = [[a, b, tx], [c, d, ty]]，語義是 x' = a·x + b·y + tx、y' = c·x + d·y + ty；
    而 CSS 的 matrix(A,B,C,D,E,F) 是 x' = A·x + C·y + E —— **參數順序是轉置的**。
    元素按 AABB 左上角定位、以本地尺寸作寬高、origin 設在左上，
    所以 E/F 取「rt 的平移 − AABB 左上」。單位矩陣返回 None。

    先前只讀 `rotation` 且當成「度」用（Figma 給的是**弧度**，-1.571 實為 -90°），
    翻轉（rt 裏的 -1）更是完全讀不到 —— 菜單 chevron 因此畫反。
    """
    rt = node.get("relativeTransform")
    if not rt or len(rt) < 2 or not bx:
        return None
    r0 = list(rt[0]) + [0, 0, 0]
    r1 = list(rt[1]) + [0, 0, 0]
    a, b, tx = r0[0], r0[1], r0[2]
    c, d, ty = r1[0], r1[1], r1[2]
    if abs(a - 1) < 1e-6 and abs(b) < 1e-6 and abs(c) < 1e-6 and abs(d - 1) < 1e-6:
        return None
    return "transform:matrix(%s,%s,%s,%s,%s,%s);transform-origin:0 0;" % (
        n2(a), n2(c), n2(b), n2(d), n2(tx - bx[0]), n2(ty - bx[1]))


def svg_for(node, bx):
    x, y, w, h = bx
    fills = [f for f in (node.get("fills") or []) if isinstance(f, dict) and f.get("visible", True)]
    strokes = [s for s in (node.get("strokes") or []) if isinstance(s, dict) and s.get("visible", True)]
    fg = node.get("fillGeometry") or []
    sg = node.get("strokeGeometry") or []
    if not fg and not sg:
        return None
    sw = float(node.get("strokeWeight") or 1)
    fid = hexonly(fills[0].get("color")) if fills and fills[0].get("type") == "SOLID" else None
    fop = 1.0
    if fills and fills[0].get("type") == "SOLID":
        fop = (fills[0].get("color") or {}).get("a", 1)
    scol = None
    if strokes and strokes[0].get("type") == "SOLID":
        scol = hexonly(strokes[0].get("color"))
    defs = []
    # 漸變 id 要**跨進程穩定**：Python 的 hash() 對 str 按進程隨機加鹽
    # （PYTHONHASHSEED），用它生成的 id 每次重編都不一樣 —— 頁面本身沒改，
    # 產物卻整片變動，git 與前後對比全被污染。改用 crc32（決定性）。
    grad_id = "g%08x" % (zlib.crc32(str(node.get("id", "")).encode("utf-8")) & 0xffffffff)
    if fills and fills[0].get("type", "").startswith("GRADIENT"):
        f = fills[0]
        stops = "".join('<stop offset="%s" stop-color="%s" stop-opacity="%s"/>'
                        % (n2(s.get("position", 0)), hexonly(s.get("color")),
                           n2((s.get("color") or {}).get("a", 1)))
                        for s in f.get("gradientStops") or [])
        gp = f.get("gradientHandlePositions") or []
        if f["type"] == "GRADIENT_LINEAR" and len(gp) >= 2:
            defs.append('<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s">%s</linearGradient>'
                        % (grad_id, n2(gp[0]["x"] * w), n2(gp[0]["y"] * h),
                           n2(gp[1]["x"] * w), n2(gp[1]["y"] * h), stops))
        elif f["type"] == "GRADIENT_RADIAL" and len(gp) >= 3:
            a1 = ((gp[1]["x"] - gp[0]["x"]) * w, (gp[1]["y"] - gp[0]["y"]) * h)
            a2 = ((gp[2]["x"] - gp[0]["x"]) * w, (gp[2]["y"] - gp[0]["y"]) * h)
            m = "matrix(%s,%s,%s,%s,%s,%s)" % (
                n2(a2[0] / 100.0), n2(a2[1] / 100.0), n2(a1[0] / 100.0), n2(a1[1] / 100.0),
                n2(gp[0]["x"] * w), n2(gp[0]["y"] * h))
            defs.append('<radialGradient id="%s" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="100" gradientTransform="%s">%s</radialGradient>'
                        % (grad_id, m, stops))
        fid = "url(#%s)" % grad_id
    body = ""
    if fid:
        for g in fg:
            body += '<path d="%s" fill="%s" fill-rule="%s" %s/>' % (
                attresc(g.get("path", "")), fid,
                "evenodd" if str(g.get("windingRule", "")).upper() == "EVENODD" else "nonzero",
                ('fill-opacity="%s"' % n2(fop)) if fop < 0.999 else "")
    if sg:
        for g in sg:
            body += '<path d="%s" fill="%s" fill-rule="%s"/>' % (
                attresc(g.get("path", "")), scol or "currentColor",
                "evenodd" if str(g.get("windingRule", "")).upper() == "EVENODD" else "nonzero")
    elif strokes and fid:
        # 无 strokeGeometry 时用 fill 路径描边
        for g in fg:
            body += '<path d="%s" fill="none" stroke="%s" stroke-width="%s"/>' % (
                attresc(g.get("path", "")), scol or "none", n2(sw))
    if not body:
        return None
    d = ("<defs>%s</defs>" % "".join(defs)) if defs else ""
    style = pos_css(node, bx)
    tr = _rt_matrix(node, bx)
    if tr:
        sz = node.get("size") or {}
        if sz.get("x"):
            w, h = sz["x"], sz.get("y", h)
            # 盒子的寬高也要換成本地尺寸 —— pos_css 給的是 AABB（旋轉後已互換），
            # 拿它當盒子會把 SVG 非等比拉伸
            style = ("position:absolute;left:%spx;top:%spx;width:%spx;height:%spx;"
                     % (n2(bx[0]), n2(bx[1]), n2(w), n2(h)))
        style += tr
    return ('<svg class="v" style="%s" viewBox="0 0 %s %s" width="%s" height="%s" fill="none">%s%s</svg>'
            % (style, n2(w), n2(h), n2(w), n2(h), d, body))


# ---------------------------------------------------------------- 文本
def base_style(node):
    """文本的「基樣式」＝ node.style ＋ 節點頂層的 fills。

    Figma REST 的 TEXT 節點，填充存在**節點頂層** `fills`，不在 `style` 裡；
    run 級覆蓋才在 `styleOverrideTable[k].fills`。早先的實現只讀 style.fills，
    於是主體文字一律拿不到顏色、繼承 body 的 --c-ink-1(#202020)，
    表現為「所有正文一個色」——稿中佔比過半的三級灰 #8D8D8D（2719 處）
    與全部 teal 強調色都被抹平。查證工具：tools/text_color_audit.py。
    """
    st = dict(node.get("style") or {})
    if not st.get("fills"):
        st["fills"] = node.get("fills") or []
    return st


def text_runs(node):
    chars = node.get("characters") or ""
    chars = chars.replace("\u2028", "\n").replace("\u2029", "\n")
    base = base_style(node)
    ov = node.get("characterStyleOverrides") or []
    table = node.get("styleOverrideTable") or {}
    if not ov or not table:
        return [(chars, base)]
    runs = []
    i = 0
    n = len(chars)
    while i < n:
        k = ov[i] if i < len(ov) else 0
        j = i
        while j < n and (ov[j] if j < len(ov) else 0) == k:
            j += 1
        st = dict(base)
        if k:
            st.update(table.get(str(k)) or {})
        runs.append((chars[i:j], st))
        i = j
    return runs


def text_css(st, node):
    fam = st.get("fontFamily") or "Source Han Sans CN"
    # 注意：这些 CSS 会被塞进 HTML 的 style="..." 双引号属性里，
    # 因此字体名必须用单引号，否则会在第一个双引号处截断整个 style 属性。
    #
    # 字体必须优先走自托管子集「C-NEO Sans」：
    # 稿中字重是 400/500/700 三款真字体，而 Windows 上系统装的思源黑体只有一个
    # “Source Han Sans CN Normal”(w350)，直接写思源族名会被就近映射 + 合成粗体，
    # 让正文整体偏粗；换台没装思源的机器更会直接掉到微软雅黑。
    if fam.startswith("DingTalk"):
        f = "'DingTalk JinBuTi'," + FALLBACK
    elif fam.startswith("Alimama"):
        f = "'Alimama ShuHeiTi'," + FALLBACK
    else:
        f = FALLBACK
    w = WEIGHT_MAP.get(int(st.get("fontWeight") or 400), 400)
    fs = float(st.get("fontSize") or 14)
    lh = st.get("lineHeightPx")
    lhv = st.get("lineHeightUnit")
    if lh:
        line = "%spx" % n2(round(float(lh), 3))
    elif st.get("lineHeightPercentFontSize"):
        line = "%s%%" % n2(st["lineHeightPercentFontSize"])
    elif st.get("lineHeightPercent"):
        line = "%s%%" % n2(float(st["lineHeightPercent"]) / max(fs, 1) * 100)
    else:
        line = "normal"
    ls = st.get("letterSpacing") or 0
    unit = st.get("letterSpacingUnit") or "PIXELS"
    if unit == "PERCENT":
        ls = float(ls) / 100.0 * fs
    css = "font-family:%s;font-weight:%d;font-size:%spx;line-height:%s;" % (f, w, n2(fs), line)
    if abs(float(ls)) > 0.001:
        css += "letter-spacing:%spx;" % n2(round(float(ls), 4))
    # 稿裡有 33 處 textCase=UPPER（大多在 header 的「管理員」這種中文上，無視覺效果；
    # 真正有影響的是 1377-1762 的 "Smart Park Management Platform"）。之前完全沒輸出
    # text-transform，等於把稿面的大寫改寫丟了。TITLE 在 Figma 語義裡是 Each Word Capitalized。
    tc = str(st.get("textCase") or "ORIGINAL").upper()
    if tc != "ORIGINAL":
        tt = {"UPPER": "uppercase", "LOWER": "lowercase", "TITLE": "capitalize"}.get(tc)
        if tt:
            css += "text-transform:%s;" % tt
    return css


def text_fill(st):
    for f in st.get("fills") or []:
        if isinstance(f, dict) and f.get("type") == "SOLID":
            return col(f.get("color"), f.get("opacity", 1) if f.get("opacity") is not None else 1)
    return None


# ---------------------------------------------------------------- 列表（• 項目符號）
# Figma 的清單**不是文字內容的一部分**：REST 回傳的 characters 裡沒有「•」，
# 它只在節點上留 `lineTypes` / `lineIndentations` 兩個按「段」對齊的陣列，
# 項目符號是渲染期才畫出來的。編譯器早先完全沒讀這兩個欄位，於是：
#   · 全站 222 行清單的「•」全部消失；
#   · 正文少了那一段懸掛縮進，起點從 x=384.5 跑到 x=361.8，每行多吃 1~2 個字，
#     整段少一到兩行 —— **段落高度因此變矮，頁面下方所有內容整體上移**，
#     這才是 1384-869 / 1831-8683 這些頁 p32 偏高的真正原因（不是字體問題）。
# 幾何全部從稿面 PNG 反推（工具：tools/list_metrics.py），實測 3 個不同頁面的
# 節點完全一致：符號是 4.7×4.7 的實心圓 #202020，圓心在節點原點 +(11.75, 11.75)，
# 正文起點在節點左 +24.5。全項目只有 UNORDERED / 級別 1 / 字號 16 一種組合，
# 所以這裡不需要按字號縮放的通用公式。
LIST_INDENT = 24.5        # 正文相對節點左邊的縮進（css px）
LIST_BULLET_CX = 11.75    # 項目符號圓心相對節點左邊
LIST_BULLET_CY = 11.75    # 項目符號圓心相對該段首行頂部
LIST_BULLET_D = 4.7       # 項目符號直徑


def text_paras(node):
    """把節點按 `\\n` 切段，並把 run 級樣式分配進各段。

    返回 [(parts, lineType, indent)]，parts 是 [(文字, 樣式)]。
    段落數應等於 len(lineTypes)；對不上時按 NONE 處理（保守，不亂加符號）。
    """
    lt = node.get("lineTypes") or []
    li = node.get("lineIndentations") or []
    paras = [[]]
    for txt, st in text_runs(node):
        for k, seg in enumerate(txt.split("\n")):
            if k:
                paras.append([])
            if seg:
                paras[-1].append((seg, st))
    out = []
    for i, parts in enumerate(paras):
        t = lt[i] if i < len(lt) else "NONE"
        lv = li[i] if i < len(li) else 0
        out.append((parts, t or "NONE", lv))
    return out


def text_stroke_css(node):
    """TEXT 節點自帶的文字描邊（Figma 的 `strokes` + `strokeAlign`）。

    本站 32 個 48px 大標題（每頁的 H1）都是
    `strokeWeight=0.4 / strokeAlign=OUTSIDE / #333333` —— 這層描邊讓標題看起來
    比我們的產物**重約 15%**，是「乍看一樣、細節不足」裡最扎眼的一條。

    CSS 的 `-webkit-text-stroke` 是**居中**描邊，要換算：
      · OUTSIDE → 寬度 ×2，再 `paint-order:stroke fill`（填充蓋住內半邊，只露外半邊）
      · CENTER  → 寬度 ×1
      · INSIDE  → 寬度 ×2，再 `paint-order:fill stroke`（描邊蓋在填充上，只往內侵）
    標定見 `_qa/weightprobe5.html`：外描邊 0.4px 用 `0.8px #333 + paint-order:stroke fill`
    還原，墨量比 **1.007（DingTalk JinBuTi）/ 1.017（思源 Medium）**。
    """
    strokes = [s for s in (node.get("strokes") or [])
               if isinstance(s, dict) and s.get("visible", True)]
    if not strokes:
        return ""
    s = strokes[0]
    if s.get("type") != "SOLID":
        return ""
    w = node.get("strokeWeight")
    if not w:
        iw = node.get("individualStrokeWeights")
        w = max(iw.values()) if iw else 0
    w = float(w or 0)
    if w <= 0:
        return ""
    align = node.get("strokeAlign") or "OUTSIDE"
    if align == "CENTER":
        width, order = w, ""
    elif align == "INSIDE":
        width, order = w * 2.0, ";paint-order:fill stroke"
    else:
        width, order = w * 2.0, ";paint-order:stroke fill"
    return "-webkit-text-stroke:%spx %s%s;" % (
        n2(width), col(s.get("color"), s.get("opacity", 1)), order)


def text_node(node, bx):
    x, y, w, h = bx
    st0 = base_style(node)          # 基樣式必須帶上節點頂層 fills（見 base_style）
    css = pos_css(node, bx)
    css += text_css(st0, node)
    css += text_stroke_css(node)
    colr = text_fill(st0)
    if colr:
        css += "color:%s;" % colr
    al = st0.get("textAlignHorizontal") or "LEFT"
    css += "text-align:%s;" % {"LEFT": "left", "CENTER": "center", "RIGHT": "right",
                               "JUSTIFIED": "justify"}.get(al, "left")
    auto = st0.get("textAutoResize") or "NONE"
    ws = "pre-wrap" if auto in ("HEIGHT", "NONE") else "pre"
    css += "white-space:%s;word-break:normal;overflow:visible;" % ws
    va = st0.get("textAlignVertical") or "TOP"
    if va == "CENTER" or auto == "NONE":
        css += "display:flex;flex-direction:column;justify-content:%s;" % (
            {"TOP": "flex-start", "CENTER": "center", "BOTTOM": "flex-end"}.get(va, "flex-start"))
    letter = st0.get("letterSpacing") or 0
    lsu = st0.get("letterSpacingUnit") or "PIXELS"
    if lsu == "PERCENT":
        letter = float(letter) / 100.0 * float(st0.get("fontSize") or 14)
    def spans(pairs):
        parts = []
        for txt, st in pairs:
            need = []
            c2 = text_css(st, node)
            if c2 != text_css(st0, node):
                need.append(c2)
            cc = text_fill(st)
            if cc and cc != colr:
                need.append("color:%s;" % cc)
            body = attresc(txt)
            if need:
                parts.append('<span style="%s">%s</span>' % ("".join(need), body))
            else:
                parts.append(body)
        return "".join(parts)

    paras = text_paras(node)
    listed = any(t not in ("NONE", "") for _, t, _ in paras)
    if not listed:
        # 非清單走原路徑，輸出與加清單支持之前**逐字節相同**，杜絕無謂回歸
        inner = spans(text_runs(node))
    else:
        # 有清單段落時才拆成逐段 div：縮進靠 padding-left，
        # 「•」用絕對定位畫——絕對定位的參照是**內層 div 的 padding box**，
        # 它的左邊界就是節點左邊（不是縮進後的位置），所以 left 直接寫圓心 - 半徑。
        blocks = []
        for parts, t, lv in paras:
            if t in ("UNORDERED", "ORDERED"):
                mark = ('<span style="position:absolute;left:%spx;top:%spx;width:%spx;'
                        'height:%spx;border-radius:50%%;background:%s"></span>'
                        % (n2(LIST_BULLET_CX - LIST_BULLET_D / 2.0),
                           n2(LIST_BULLET_CY - LIST_BULLET_D / 2.0),
                           n2(LIST_BULLET_D), n2(LIST_BULLET_D), colr or "currentColor"))
                blocks.append('<div class="lp" style="padding-left:%spx;position:relative">%s%s</div>'
                              % (n2(LIST_INDENT), mark, spans(parts) or "&#8203;"))
            else:
                blocks.append('<div class="lp">%s</div>' % (spans(parts) or "&#8203;"))
        inner = "".join(blocks)
    return '<div class="t" style="%s">%s</div>' % (css, inner)


# ---------------------------------------------------------------- 通用节点
def should_skip(node):
    if node.get("visible") is False:
        return True
    if node.get("type") == "SLICE":
        return True
    return False


def is_shell_fixed_top(node):
    """画板里那个「回到顶部」**静态示意副本**（外殼已有 .to-top，见 SHELL_FIXED_TOP）。"""
    if str(node.get("name") or "").strip().lower() != SHELL_FIXED_TOP[0]:
        return False
    if node.get("type") != "INSTANCE":
        return False
    bb = node.get("absoluteBoundingBox") or {}
    return (round(bb.get("width") or 0, 1), round(bb.get("height") or 0, 1)) == \
           (SHELL_FIXED_TOP[1], SHELL_FIXED_TOP[2])


# ---------------------------------------------------------------- 總覽頁卡片跳轉
# 兩個「總覽」畫板（設計 2597-9011 / 模式 1160-910）排的是一堆「分類卡片」實例，
# 每張卡對應一個規範頁。稿裡卡片本身沒有鏈接信息，這裡按卡片標題建映射表。
# 標題取自卡片實例裡字號最大的那段文字（各實例的覆寫值，不是組件裡的佔位文案）。
CARD_ROUTES = {
    "2597-9011": {
        "设计原则": "2-2",
        "C-NEO UX設計准則": "248-84",
        "產品體驗一致性規范": "425-445",
        "框架": "722-813",
        "版式": "809-197",
        "间距": "942-251",
        "颜色系统": "color",
        "字体": "1080-282",
        "图标": "1083-354",
        "插画": "1091-379",
        "图表可视化": "1102-445",
        "动效": "1112-497",
        "模型通用规范": "1358-1091",
        "UE平台模型规范": "1384-869",
        "WEB-3D模型規范": "1453-1005",
        "加载": "1122-538",
    },
    "1160-910": {
        "信息传达": "1162-749",
        "导航": "1831-8683",
        "信息录入": "1853-4713",
        "表单": "1862-4810",
        "图表可视化": "1871-6048",
        "搜索": "1880-5334",
        "信息选择": "1902-12225",
        "表格": "1951-35862",
        "地图": "1957-36276",
        "适配": "1963-36551",
        "抽屉": "2086-36806",
        "信息反馈": "2089-36968",
        "图例": "2090-37176",
    },
}

# 當前正在編譯的畫板 id（emit 需要知道自己在哪一頁，才能決定卡片跳哪去）
CUR_TAG = [None]


def card_title(node):
    """卡片實例的標題＝子樹裡字號最大（≥24）的那段文字。"""
    best = (0, None)
    stack = [node]
    while stack:
        n = stack.pop()
        if n.get("type") == "TEXT":
            sz = (n.get("style") or {}).get("fontSize") or 0
            if sz >= 24 and sz > best[0]:
                best = (sz, (n.get("characters") or "").strip())
        stack.extend(n.get("children") or [])
    return best[1]


def card_route(node):
    """若該節點是總覽頁的分類卡片，回傳它該跳的路由。"""
    table = CARD_ROUTES.get(CUR_TAG[0])
    if not table or str(node.get("name")) != "分类卡片":
        return None
    return table.get(card_title(node))


def emit(node, parent_org, depth, html, local=False):
    """包一層：總覽頁的卡片、頁腳翻頁條整個變成可點鏈接。

    用 <a class="card-link"> / <a class="pager-link">（CSS 走 display:contents，
    不產生盒子），所以被包住的絕對定位完全不受影響，截圖仍與稿 1:1。

    local：見 `box()` —— 祖先鏈裡只要出現過變換，子孫的 `left/top` 就必須用
    `relativeTransform`（局部座標）而不是絕對 AABB 差。
    """
    n0 = len(html)
    _emit(node, parent_org, depth, html, local)
    if len(html) == n0 + 1:
        pg = PAGER_NODES.get(str(node.get("id")))
        if pg:
            route, label, side = pg
            html[n0] = ('<a class="pager-link" href="#/%s" data-route="%s" data-side="%s" '
                        'aria-label="%s">%s</a>'
                        % (route, route, side, attresc(label), html[n0]))
            return
        route = card_route(node)
        if route:
            t = attresc(card_title(node) or "")
            html[n0] = ('<a class="card-link" href="#/%s" data-route="%s" aria-label="%s">%s</a>'
                        % (route, route, t, html[n0]))


def _emit(node, parent_org, depth, html, local=False):
    if should_skip(node):
        return
    t = node.get("type")
    # 自身帶變換 ⇒ 自己與子孫都改用局部座標定位。
    klocal = local or tf_lin(lin_of(node))
    bx = box(node, parent_org, klocal)
    if not bx:
        return
    x, y, w, h = bx
    if w <= 0 or h <= 0:
        return

    if t == "TEXT":
        html.append(text_node(node, bx))
        return
    if t in ("VECTOR", "BOOLEAN_OPERATION", "STAR", "LINE", "REGULAR_POLYGON"):
        s = svg_for(node, bx)
        if s:
            html.append(s)
        else:
            warnings.append("矢量无几何数据，跳过: %s (%s)" % (node.get("name"), node.get("id")))
        return

    # 容器 / 矩形 / 椭圆
    css = pos_css(node, bx, klocal)
    op = node.get("opacity")
    if op is not None and float(op) < 0.999:
        css += "opacity:%s;" % n2(round(float(op), 4))

    # 叶子 + IMAGE 填充：直接输出 <img>（导出图已包含填充、圆角与裁剪结果）
    if not (node.get("children") or []) and t in ("RECTANGLE", "ELLIPSE", "FRAME", "INSTANCE"):
        g = node_gif(node)
        if g:
            # 真動圖：src 先給靜態首幀，app.js 在「允許動效」時才換成 GIF。
            # 這樣 prefers-reduced-motion（含 QA 的 --force-prefers-reduced-motion）
            # 下畫面仍是稿中那張靜止幀，截圖可復現。
            u, _r, _m = node_image(node)
            html.append('<img class="im is-anim" alt="" src="%s" data-gif="%s" style="%s">'
                        % (u or g, g, css))
            return
        u, ref, mode = node_image(node)
        if u:
            html.append('<img class="im" alt="" src="%s" style="%s">' % (u, css))
            return

    bgimg, bgcol, extra = fill_style(node, w, h)
    if bgimg:
        css += "background-image:%s;" % bgimg
    if bgcol:
        css += "background-color:%s;" % bgcol
    css += extra
    if t == "ELLIPSE":
        arc = node.get("arcData") or {}
        sa, ea, ir = (float(arc.get("startingAngle", 0)), float(arc.get("endingAngle", 2 * math.pi)),
                      float(arc.get("innerRadius", 0)))
        full = abs((ea - sa) % (2 * math.pi)) < 0.01 or abs(ea - sa) >= 2 * math.pi - 0.01
        if full and ir <= 0.001:
            css += "border-radius:50%;"
        else:
            css += "border-radius:50%;"
            warnings.append("椭圆非整圆（弧/环），已按整圆近似: %s" % node.get("name"))
    else:
        css += radius_style(node)
    st, _ = stroke_style(node)
    css += st
    ef, _ = effect_styles(node)
    css += ef

    kids = node.get("children") or []
    if not kids:
        html.append('<div class="s" style="%s"></div>' % css)
        return

    if node.get("clipsContent") and t in ("FRAME", "INSTANCE", "COMPONENT", "COMPONENT_SET", "GROUP"):
        css += "overflow:hidden;"

    inner = []
    # 遮罩：把 mask 之后的兄弟包进带 mask-image 的容器
    mask_idx = [i for i, k in enumerate(kids) if k.get("isMask")]
    if mask_idx:
        mi = mask_idx[0]
        mk = kids[mi]
        mbx = box(mk, (parent_org[0] + x, parent_org[1] + y), klocal)
        # mask 之前的兄弟正常繪製；mask 自身不繪製（它只負責裁切，畫出來會多一塊）
        for k in kids[:mi]:
            emit(k, (parent_org[0] + x, parent_org[1] + y), depth + 1, inner, klocal)
        # mask 之后的兄弟统一放进带 mask-image 的容器
        if mi + 1 < len(kids):
            masked = []
            for k in kids[mi + 1:]:
                emit(k, (parent_org[0] + x, parent_org[1] + y), depth + 1, masked, klocal)
            if mbx:
                mfg = mk.get("fillGeometry") or []
                paths = "".join('<path d="%s" fill="#fff" fill-rule="%s"/>'
                                % (attresc(g.get("path", "")),
                                   "evenodd" if str(g.get("windingRule", "")).upper() == "EVENODD" else "nonzero")
                                for g in mfg)
                if paths:
                    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="0 0 %s %s">%s</svg>'
                           % (n2(mbx[2]), n2(mbx[3]), n2(mbx[2]), n2(mbx[3]), paths))
                    from urllib.parse import quote
                    uri = "data:image/svg+xml;utf8," + quote(svg, safe="")
                    mc = ("position:absolute;left:0;top:0;width:%spx;height:%spx;"
                          "-webkit-mask-image:url('%s');-webkit-mask-repeat:no-repeat;"
                          "-webkit-mask-size:%spx %spx;-webkit-mask-position:%spx %spx;"
                          "mask-image:url('%s');mask-repeat:no-repeat;mask-size:%spx %spx;"
                          "mask-position:%spx %spx;"
                          % (n2(w), n2(h), uri, n2(mbx[2]), n2(mbx[3]), n2(mbx[0]), n2(mbx[1]),
                             uri, n2(mbx[2]), n2(mbx[3]), n2(mbx[0]), n2(mbx[1])))
                    inner.append('<div class="mkw" style="%s">%s</div>' % (mc, "".join(masked)))
        html.append('<div class="g" style="%s">%s</div>' % (css, "".join(inner)))
        return

    org = (parent_org[0] + x, parent_org[1] + y)
    for k in kids:
        emit(k, org, depth + 1, inner, klocal)
    if inner:
        html.append('<div class="g" style="%s">%s</div>' % (css, "".join(inner)))
    else:
        html.append('<div class="s" style="%s"></div>' % css)


# ---------------------------------------------------------------- 提取 banner 文案
def extract_banner(doc):
    res = {"title": None, "sub": None, "subLh": None, "icon": None, "w": 1920}
    for c in doc.get("children", []):
        if str(c.get("name")) != "banner组合":
            continue

        def walk(n, pname=""):
            for k in n.get("children", []):
                nm = str(k.get("name"))
                if k.get("type") == "TEXT" and k.get("visible", True):
                    txt = (k.get("characters") or "").replace("\u2028", "\n")
                    if nm == "主标题" and not res["title"]:
                        res["title"] = txt
                    elif nm == "副标题" and not res["sub"]:
                        res["sub"] = txt
                        # banner 副標題的行高：31 頁是 19/32，但 1080-282 與 809-197
                        # 是 19/28.5。差 3.5px 單行看不出，多行就整段累積位移
                        # （第 5 行差 16px）——hotspot 上密度最高的熱點就來自這裡。
                        res["subLh"] = (k.get("style") or {}).get("lineHeightPx")
                # banner 底图：背景图.bg（静态底）优先，取不到再看 视频.bg
                if k.get("type") == "RECTANGLE" and nm == "bg" and not res.get("bg"):
                    u, ref, mode = node_image(k)
                    if u:
                        bb = k.get("absoluteBoundingBox") or {}
                        res["bg"] = {"url": u, "ref": ref, "mode": mode,
                                     "w": bb.get("width"), "h": bb.get("height")}
                # banner 渐变遮罩
                if nm == "遮罩" and not res.get("veil"):
                    for f in k.get("fills") or []:
                        if isinstance(f, dict) and str(f.get("type", "")).startswith("GRADIENT"):
                            bb = k.get("absoluteBoundingBox") or {}
                            res["veil"] = {"type": f.get("type"),
                                           "css": linear_gradient(f, bb.get("width") or 1920,
                                                                  bb.get("height") or 564) if
                                           f.get("type") == "GRADIENT_LINEAR" else None,
                                           "opacity": k.get("opacity", 1),
                                           "w": bb.get("width"), "h": bb.get("height"),
                                           "x": bb.get("x"), "y": bb.get("y")}
                # 即夢生成的動效層（緩慢漂浮）
                if k.get("type") == "RECTANGLE" and nm.lower().startswith("jimeng") and not res.get("motion"):
                    u, ref, mode = node_image(k)
                    if u:
                        bb = k.get("absoluteBoundingBox") or {}
                        res["motion"] = {"url": u, "ref": ref, "mode": mode,
                                         "x": bb.get("x"), "y": bb.get("y"),
                                         "w": bb.get("width"), "h": bb.get("height")}
                # 视频帧内的渐变覆盖层：盖在「动效层」之上、「遮罩」之下，
                # 顶部偏白的竖向渐隐，用于压住动效层上缘。
                if (pname == "视频" and k.get("type") == "RECTANGLE"
                        and nm != "bg" and not res.get("overlay")):
                    for f in k.get("fills") or []:
                        if isinstance(f, dict) and str(f.get("type", "")).startswith("GRADIENT"):
                            bb = k.get("absoluteBoundingBox") or {}
                            res["overlay"] = {
                                "type": f.get("type"),
                                "css": linear_gradient(f, bb.get("width") or 1920,
                                                       bb.get("height") or 564)
                                if f.get("type") == "GRADIENT_LINEAR" else None,
                                "opacity": k.get("opacity", 1),
                                "w": bb.get("width"), "h": bb.get("height"),
                                "x": bb.get("x"), "y": bb.get("y")}
                if k.get("type") == "RECTANGLE" and nm == "icon":
                    u, ref, mode = node_image(k)
                    if u:
                        res["icon"] = u
                        bb = k.get("absoluteBoundingBox") or {}
                        res["icon_w"] = bb.get("width")
                        res["icon_h"] = bb.get("height")
                        res["icon_x"] = bb.get("x")
                        res["icon_y"] = bb.get("y")
                        res["icon_mode"] = mode
                walk(k, nm)

        walk(c)
        fo = doc.get("absoluteBoundingBox") or {}
        res["frame_x"] = fo.get("x", 0)
        res["frame_y"] = fo.get("y", 0)
    # 归一化：坐标改成相对页面
    if res.get("veil"):
        v = res["veil"]
        v["x"] = (v.get("x") or 0) - res.get("frame_x", 0)
        v["y"] = (v.get("y") or 0) - res.get("frame_y", 0)
    if res.get("motion"):
        m = res["motion"]
        m["x"] = (m.get("x") or 0) - res.get("frame_x", 0)
        m["y"] = (m.get("y") or 0) - res.get("frame_y", 0)
    if res.get("overlay"):
        o = res["overlay"]
        o["x"] = (o.get("x") or 0) - res.get("frame_x", 0)
        o["y"] = (o.get("y") or 0) - res.get("frame_y", 0)
    return res


def extract_nav_active(doc):
    """找出当前页在左导航里高亮的那一项文案。"""
    for c in doc.get("children", []):
        if str(c.get("name")) != "菜单栏":
            continue

        def walk(n, d=0):
            if d > 8:
                return None
            for k in n.get("children", []):
                if k.get("type") == "TEXT":
                    f = (k.get("fills") or [{}])[0]
                    if isinstance(f, dict) and f.get("type") == "SOLID":
                        cc = f.get("color") or {}
                        if (abs(cc.get("r", 0) - 0x1B / 255) < 0.02
                                and abs(cc.get("g", 0) - 0x8C / 255) < 0.02
                                and abs(cc.get("b", 0) - 0x8B / 255) < 0.02):
                            return k.get("characters")
                r = walk(k, d + 1)
                if r:
                    return r
            return None

        r = walk(c)
        if r:
            return r
    return None


def slug_of(name):
    return re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)


# 規範頁的判據：稿面裡引用 «菜單/設計» 或 «菜單/模式» 組件實例。
# 命中 → 用網站外殼（左側導航＋頂欄）並丟棄稿中自帶的 菜單欄/header；
# 未命中（如「背景圖」素材幀、產品示例頁）→ bare 模式，整幀照稿渲染，不套外殼。
def has_design_menu(doc):
    stack = [doc]
    while stack:
        n = stack.pop()
        if str(n.get("name")) in ("菜单/设计", "菜单/模式"):
            return True
        stack.extend(n.get("children") or [])
    return False


# tokens.css 的 --c-bg（頁面底色）。外殼的 .stage 就是用它打底，
# 所以 frame fill 等於它時不需要 .page 再畫一遍。
PAGE_BG_TOKEN = "#F9F9FB"


def page_bg(doc):
    """根 frame 自身的 SOLID 填充 —— 稿裡它是「頁面底色」，但編譯時一直沒被畫出來。

    `.stage` 的背景用的是 tokens.css 的 `--c-bg`，**剛好等於 32/34 頁的 frame fill**，
    所以那些頁看不出問題。剩下的兩頁不一樣，且都是 bare 頁：
      · 1377-1762  告警管理-告警規則配置   #E7EBEB  r=26
      · 2433-9043  背景圖                 #F8FEFD
    這些頁裡大量面板是「白 0.80 + 背景模糊」，必須**疊在 frame fill 上**才對；
    底襯錯了整體就偏亮 —— 1377-1762 因此全頁均勻 +8 級（設計 (246,248,248) 對
    實拍 (254,254,254)），頁面 MAE 8.71 差不多全是這一項貢獻的。

    只在「不等於 token」時輸出：.page 在外殼版式裡是**壓在 .banner 之上**的
    （.layout 在 DOM 次序上晚於 .banner、且都沒有 z-index），
    無條件上底色會把 banner 整塊蓋掉。
    """
    for f in (doc.get("fills") or []):
        if f.get("type") != "SOLID":
            continue
        c = f.get("color") or {}
        r = round(c.get("r", 0) * 255)
        g = round(c.get("g", 0) * 255)
        b = round(c.get("b", 0) * 255)
        hexs = "#%02X%02X%02X" % (r, g, b)
        op = f.get("opacity", 1)
        if hexs.upper() == PAGE_BG_TOKEN.upper() and op >= 0.999:
            return None
        css = hexs if op >= 0.999 else "rgba(%d,%d,%d,%s)" % (r, g, b, n2(op))
        return {"css": css, "radius": doc.get("cornerRadius")}
    return None


def compile_one(tag, order):
    doc = load(tag)
    CUR_TAG[0] = tag
    collect_pager_nodes(doc, tag)
    fo = doc.get("absoluteBoundingBox") or {}
    W = int(round(fo.get("width") or 1920))
    H = int(round(fo.get("height") or 0))
    org = (fo.get("x", 0), fo.get("y", 0))
    bare = not has_design_menu(doc)
    html = []
    for c in doc.get("children", []):
        if not bare and str(c.get("name")) in SHELL_NAMES:
            continue
        if not bare and is_shell_fixed_top(c):
            continue
        emit(c, org, 0, html)
    body = "".join(html)
    b = extract_banner(doc)
    nav_active = extract_nav_active(doc)
    data = {
        "id": tag,
        "slug": slug_of(str(doc.get("name"))),
        "name": doc.get("name"),
        "w": W,
        "h": H,
        "title": b.get("title") or doc.get("name"),
        "sub": b.get("sub") or "",
        # banner 副標題的行高（見 extract_banner 的註釋）；空 = 用 CSS token 的預設值
        "subLh": b.get("subLh"),
        "icon": b.get("icon"),
        "icon_w": b.get("icon_w"),
        "icon_h": b.get("icon_h"),
        "icon_x": (b.get("icon_x") - org[0]) if b.get("icon_x") is not None else None,
        "icon_y": (b.get("icon_y") - org[1]) if b.get("icon_y") is not None else None,
        "bg": b.get("bg"),
        "veil": b.get("veil"),
        "motion": b.get("motion"),
        # 有「視頻」動效層的頁面 → 播放 gen_banner_video.py 合成的循環影片
        "video": ("assets/img/banner-motion" if b.get("motion") else None),
        "overlay": b.get("overlay"),
        "navActive": nav_active,
        "order": order,
        "bare": bare,
        # 根 frame 的填充（只在不等於 --c-bg 時才非空；見 page_bg 的註釋）
        "pageBg": page_bg(doc),
        "body": body,
    }
    js = ("window.CNEO_PAGES=window.CNEO_PAGES||{};window.CNEO_PAGES[%s]=%s;\n"
          % (json.dumps(tag), json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
    js = js.replace("<", "\\u003c")
    p = os.path.join(OUT, tag.replace(":", "-") + ".js")
    open(p, "w", encoding="utf-8").write(js)
    return data, os.path.getsize(p)


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    if args[0] == "all":
        tags = [f[:-5] for f in sorted(os.listdir(FRAMES)) if f.endswith(".json")]
    else:
        tags = args
    index = []
    if args[0] != "all":
        # 單頁編譯時 order 不能用 enumerate 的下標（那會把該頁 order 硬寫成 0，
        # 破壞 _index.json 的排序；425-445 就曾被這樣寫成 order=0）。
        # 只編一部分時，沿用既有索引裡的 order。
        old_order = {}
        ip0 = os.path.join(OUT, "_index.json")
        if os.path.exists(ip0):
            try:
                old_order = {x["id"]: x.get("order") for x in json.load(open(ip0, encoding="utf-8"))}
            except (OSError, ValueError):
                old_order = {}
    for i, tag in enumerate(tags):
        if args[0] != "all" and old_order.get(tag) is not None:
            i = old_order[tag]
        try:
            d, size = compile_one(tag, i)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("FAIL", tag, repr(e)[:120])
            continue
        index.append({"id": d["id"], "name": d["name"], "title": d["title"],
                      "w": d["w"], "h": d["h"], "icon": d["icon"],
                      "route": ROUTE.get(d["id"], d["id"]),
                      "navActive": d["navActive"], "order": i})
        print("OK %-12s %-32s %5dx%-6d html=%6.0fKB  title=%s  nav=%s"
              % (tag, str(d["name"]), d["w"], d["h"], size / 1024, d["title"], d["navActive"]))
    ip = os.path.join(OUT, "_index.json")
    if os.path.exists(ip) and args[0] != "all":
        old = {x["id"]: x for x in json.load(open(ip, encoding="utf-8"))}
        for x in index:
            old[x["id"]] = x
        index = sorted(old.values(), key=lambda x: x["order"])
    json.dump(index, open(ip, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n索引 ->", ip, len(index), "页")
    if warnings:
        print("\n警告 %d 条（前 30）:" % len(warnings))
        for w in warnings[:30]:
            print("  -", w)
    if img_missing:
        print("\n缺失图片 %d 个:" % len(img_missing))
        for r in sorted(img_missing)[:40]:
            print("  ", r)


if __name__ == "__main__":
    main()
