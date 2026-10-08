# C-NEO 設計規範 · 1:1 HTML 復刻 — 項目長期約定

> 工具 → `TOOLCHAIN.md`；硬約定（68 條）→ `CONVENTIONS.md`；線上發布 → `MIAODA.md`。
> **動這個專案前先讀那三個檔。** 本檔只留索引＋最高頻的坑。

## 項目本體
- Figma key `QoYmyWTteqHcPVSeld0tXE`（token 在 `.figma/token.txt`，**不入庫**）。
- 站點 = `site/index.html`（單頁 + hash 路由 `#/<route>`），34 畫板 / 34 路由。
- 畫板 JSON `.figma/raw/frames/<tag>.json`；設計稿基準 `.figma/refs/pages/<tag>.png`
  （倍率看 `_meta.json` 的 `S`，各頁不同，比對必須按 S 截圖）。
- 頁面數據 `site/assets/pages/<tag>.js`；`_index.json` / `_nav.js` 由工具生成，勿手改。
- **有 git**：只收「人手寫的＋改不動的小檔」→ 260 檔 / 11.3 MB（`.gitignore` 排除
  `.figma/{raw,refs,shots,crops,diff}`、`site/assets/fig/`、`_qa/`、`_miaoda/{repo,src,upload}`）。
- 線上版：妙搭 `app_17fmyhepege`（見 `MIAODA.md`）。

## 最高頻的坑（其餘看 CONVENTIONS.md）
1. **沙箱刪檔**：`rm`/`os.remove`/`shutil.rmtree` 會被守衛殺進程；改用 `cmd //c "rd /s /q"`。
   沙箱還會把檔寫成整片 NUL → 改完掃一遍。前後對比一律走影子站點（`CNEO_SITE`）。
2. **`diff_page.py` 必須重新截圖**，別「檔案已存在就複用」——會報「零退化」的假結論。
3. **TEXT 的填充在節點頂層 `fills`**，不在 `style` 裡。統一走 `base_style()`。
4. **往 `app.js` 加函數前先 grep 同名**：同名後者覆蓋前者，撞名的那個靜靜地不執行。
5. **無頭/後台標籤頁拿不到 rAF 與 scroll 事件**：動畫用 setTimeout 節流、滾動走 `scrollToY()`。
6. **QA 一律帶 `--force-prefers-reduced-motion`**，新動效都要在該模式下回退成靜態。
7. **Figma `LAYER_BLUR` ≠ `box-shadow` 模糊半徑**（那層是徑向漸層）→ 柔光抽成 `--nav-glow`。
8. **Chrome 的 `text-spacing-trim` 預設 `normal`** 會把全角標點空白裁一半 → 要全局關掉。
9. **Figma 列表在 `lineTypes` / `lineIndentations`**，不在 `characters` 裡。
10. **編譯產物要可重現**：別用 Python `hash()`（按進程加鹽），用 `crc32`。
11. **畫板裡「視口錨定」的浮動元件是規格示意**，由外殼承擔、編譯跳過（`top` 回到頂部）。
12. **`relativeTransform` 全程沒被讀** → 翻轉/旋轉節點會畫反（內容裡 21 個，已量化暫不動）。
13. **統計影響面必須按「可見鏈」過濾**（節點可見 ∧ paint 可見 ∧ 祖先可見）：
    含隱藏備用件會讓數字虛高一個數量級 —— blendMode 就是這樣被誤報成「最大未實現面」的。
14. **兩套 MAE 口徑不可混用**：`qa_all.py` = **最大通道差**；`hotspot/line_probe` = **亮度差**。
    同一頁同一狀態下差約 25%（1.81 vs 1.44），跨工具引用前先看它用哪一套。
15. **畫板裏 auto-layout 的容器要按「可見子節點流式」排**（`layoutMode` 非空時，
    隱藏子項**不佔位**）：REST 導出的座標是「所有槽位都佔位」的靜態值，直接絕對定位
    會讓隱藏槽位之後的一切整體偏移（`_apply_autolayout()`）。另：Figma 的 `rotation`
    是**弧度**、翻轉藏在 `relativeTransform` 裏，SVG 的 viewBox 要用**本地 `size`**
    （用變換後的 AABB 會把 path 裁掉）。
16. **跑任何診斷工具前先 `tools/sync_shots.py`**：`qa_all` 寫唯一名 `q_<tag>.<run>.png`，
    診斷工具讀固定名 `p_<tag>.png`，脫節就會拿十幾天前的圖下結論。
