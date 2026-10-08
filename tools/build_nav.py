# -*- coding: utf-8 -*-
"""生成站点的导航结构 site/assets/pages/_nav.js。

映射关系来自 Figma 画板的实际排布与「激活態」：
  · 設計 頁籤：x 從 -2078 到 34128 的 18 個章節（側欄為組件「菜單/设计」）
  · 模式 頁籤：x 從 36248 到 63808 的 14 個章節（側欄為組件「菜單/模式」）
  · 組件 / 資源：本文件內沒有對應章節畫板（Figma 的「组件」畫布為空）
子項標籤取自 Figma「菜单栏」組件（與 1:1 視覺一致），點擊時在頁面內滾動到同名小節。
"""
import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
OUT = os.path.join(ROOT, "site", "assets", "pages", "_nav.js")
IDX = os.path.join(ROOT, "site", "assets", "pages", "_index.json")
# 「子項標籤 → 頁內小節標題」的對應表，由 tools/spy_anchors.py 推導。
# 稿裡兩邊各自維護，難免有全半角 / 繁簡 / 多字少字的差異（如「使用規范」vs
# 「使用規則」、「解析(分詞)」vs「解析（分詞）」）。運行時不做模糊匹配，
# 一律走這張表，滾動聯動與點擊定位都以它為準。改了頁面產物要重跑 spy_anchors.py。
ANCHORS = os.path.join(ROOT, ".figma", "spy_anchors.json")

# (標籤, 章節 tag, 子項標籤)
DESIGN = [
    ("總覽", "2597-9011", []),
    ("設計原則", "2-2", []),
    ("C-NEO UX設計准則", "248-84", ["產品氣質", "全局設計原則", "C-NEO 設計准則", "C-NEO 設計指南"]),
    ("產品體驗一致性規范", "425-445", ["通用視覺", "導航", "數據錄入", "數據展示", "反饋"]),
    ("框架", "722-813", ["柵格", "布局", "層級"]),
    ("板式", "809-197", ["通欄布局樣式", "多列布局樣式", "卡片布局樣式"]),
    ("間距", "942-251", ["間距規則", "間距尺度表", "間距類型"]),
    ("顏色系統", "color", ["設計原則", "色板"]),
    ("字體", "1080-282", ["設計原則", "字體設置", "設計用字", "回退邏輯", "無障礙"]),
    ("圖標", "1083-354", ["設計原則", "繪制規則", "尺寸", "圖標用色", "圖標展示"]),
    ("插畫", "1091-379", ["設計原則", "色彩規范", "插畫設計", "使用場景"]),
    ("圖表可視化", "1102-445", ["設計原則", "色彩原則", "布局樣式", "圖表總覽", "構成", "比較/趨勢", "聯系", "分布"]),
    ("動效", "1112-497", ["設計原則", "組件動效規則", "加載動效類型"]),
    ("模型通用規范", "1358-1091", ["設計原則", "基本要求", "幾何體規范", "材質與貼圖規范", "命名與層級規范", "性能優化指標"]),
    ("UE平台模型規范", "1384-869", ["設計原則", "UE模型規范", "UE平台模型分級交付標准", "L1體塊級", "L2外觀級", "L3標准級"]),
    ("WEB-3D模型規范", "1453-1005", ["設計原則", "WEB-3D模型執行規范", "WEB-3D模型分級交付標准", "L1體塊級", "L2外觀級", "L3標准級"]),
    ("加載", "1122-538", ["通用加載", "骨架屏加載", "加載策略"]),
    ("文案", "1129-572", ["通用原則", "專業准確", "簡潔易懂", "積極友好", "一致熟悉", "標點符號", "詞表", "數據格式"]),
]

# 「模式」頁籤 —— 子項標籤逐字取自 Figma 組件「菜單/模式」(1902:7825, 196×4408)
MODE = [
    ("總覽", "1160-910", []),
    ("信息傳達", "1162-749", ["通用原則", "提醒范圍", "Message", "置頂條", "新手引導/說明信息",
                          "上傳進度", "輔助信息/操作", "元素樣式", "特殊反饋", "錄入校驗",
                          "新建回顯", "模態彈窗/二次確認彈窗"]),
    ("導航", "1831-8683", ["通用原則", "功能導航原則", "功能導航的分類", "子產品的分類", "層級導航",
                        "當前頁面下鑽", "當前頁面刷新", "新開瀏覽器", "孤島頁面", "頁內導航", "側邊導航"]),
    ("信息錄入", "1853-4713", ["通用原則", "表單", "文本框細則", "類型", "錄入方式"]),
    ("表單", "1862-4810", ["應用場景", "通用原則", "過程和關鍵要素", "載體", "表單結構",
                        "錄入項規則", "校驗", "表單狀態流轉"]),
    ("圖表可視化", "1871-6048", ["色彩樣式", "比較類圖表", "佔比類圖表", "趨勢類圖表",
                            "流向類圖表", "地圖類圖表"]),
    ("搜索", "1880-5334", ["通用原則", "類型定義", "過程和關鍵要素", "激活搜索", "輸入關鍵字",
                        "解析(分詞)", "匹配", "結果呈現"]),
    ("信息選擇", "1902-12225", ["概覽", "篩選類型", "篩選布局", "高級篩選入口"]),
    ("表格", "1951-35862", ["應用場景", "構成", "整體規劃", "信息展示", "信息編輯"]),
    ("地圖", "1957-36276", ["使用場景", "構成", "默認視角", "全局操作", "動畫動效",
                        "地圖元素", "基本交互"]),
    ("適配", "1963-36551", ["適配原則", "適配方式", "典型頁面的適配方式",
                        "不同分辨率間距適配", "加載影響篩選規則"]),
    ("抽屜", "2086-36806", ["區別", "使用規范", "構成", "抽屜展開收起"]),
    ("信息反饋", "2089-36968", ["何時需要反饋", "使用場景", "易混淆組件對比", "其他反饋"]),
    ("圖例", "2090-37176", ["通用原則", "樣式說明", "適配規則", "圖例篩選規則"]),
]


def anchor_map():
    """讀 .figma/spy_anchors.json，只保留運行時要用的欄位（t/n 或 sel）。"""
    if not os.path.exists(ANCHORS):
        print("!! 找不到 %s（先用 tools/spy_anchors.py --write 生成）；"
              "本次不寫入 anchors" % os.path.relpath(ANCHORS, ROOT))
        return {}
    raw = json.load(open(ANCHORS, encoding="utf-8"))
    out = {}
    for tag, mp in raw.items():
        out[tag] = {}
        for label, a in (mp or {}).items():
            if not a:
                continue
            if "sel" in a:
                out[tag][label] = {"sel": a["sel"]}
            elif "t" in a:
                out[tag][label] = {"t": a["t"], "n": a.get("n", 0)}
    return out


def build(items, index, anchors):
    out = []
    for label, tag, kids in items:
        # 手寫頁（顏色系統）的 tag 是路由 color，索引裡的鍵是畫板 id，故用 route 反查
        info = index.get(tag)
        if not info:
            for x in index.values():
                if x.get("route") == tag:
                    info = x
                    break
        info = info or {}
        am = anchors.get(tag) or {}
        out.append({
            "id": tag,
            "label": label,
            "page": tag,
            "title": info.get("title"),
            "name": info.get("name"),
            "h": info.get("h"),
            "children": kids,
            "anchors": {k: am[k] for k in kids if k in am},
        })
    return out


def main():
    idx = {}
    if os.path.exists(IDX):
        for x in json.load(open(IDX, encoding="utf-8")):
            idx[x["id"]] = x
    anchors = anchor_map()
    data = {
        "tabs": [
            {"key": "設計", "items": build(DESIGN, idx, anchors)},
            {"key": "模式", "items": build(MODE, idx, anchors)},
            {"key": "組件", "items": [], "empty": "本設計稿的「組件」頁籤沒有對應的規範畫板。"},
            {"key": "資源", "items": [], "empty": "本設計稿的「資源」頁籤沒有對應的規範畫板。"},
        ],
        "default": "2597-9011",
    }
    # 附錄幀（away）：稿中存在、但菜單沒引用的畫板（如「背景圖」素材幀、
    # 「告警管理」產品示例頁）。它們不進導航，但保留直達路由，以 bare 模式整幀照稿渲染。
    refd = set()
    for t in data["tabs"]:
        for it in t["items"]:
            refd.add(it["id"])
            refd.add(it["page"])
    refd.add("color")          # 顏色系統走手寫版，對應畫板 1023-374
    away = [k for k in idx if k not in refd and k != "1023-374"]
    away.sort()
    data["away"] = away
    js = "/* 由 tools/build_nav.py 生成，勿手改。 */\nwindow.CNEO_NAV=%s;\n" % json.dumps(
        data, ensure_ascii=False, separators=(",", ":"))
    open(OUT, "w", encoding="utf-8").write(js)
    n = sum(len(t["items"]) for t in data["tabs"])
    print("-> %s  頁籤 %d 個，章節 %d 個，附錄幀 %d 個 %s"
          % (OUT, len(data["tabs"]), n, len(away), " ".join(away)))
    for t in data["tabs"]:
        print("   %s: %d 項  %s" % (t["key"], len(t["items"]),
                                   " ".join(i["label"] for i in t["items"])[:110]))


if __name__ == "__main__":
    main()
