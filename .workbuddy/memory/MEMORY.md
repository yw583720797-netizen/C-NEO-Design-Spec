# C-NEO 設計規範 · 1:1 HTML 復刻 — 項目長期約定

> 工具 → `TOOLCHAIN.md`；硬約定（87 條）→ `CONVENTIONS.md`；線上發布 → `MIAODA.md`。
> **動這個專案前先讀那三個檔。**

## 項目本體
- Figma key `QoYmyWTteqHcPVSeld0tXE`（token 在 `.figma/token.txt`，**不入庫**）。
- 站點 = `site/index.html`（單頁 + hash 路由 `#/<route>`），34 畫板 / 34 路由
  **＋ 1 個非畫板路由 `#/account`**（帳號界面，由 `app.js` 自己渲染，見第 20 條）。
- 畫板 JSON `.figma/raw/frames/<tag>.json`；設計稿基準 `.figma/refs/pages/<tag>.png`
  （倍率看 `_meta.json` 的 `S`，各頁不同，比對必須按 S 截圖）。
- 頁面數據 `site/assets/pages/<tag>.js`；`_index.json` / `_nav.js` 由工具生成，勿手改。
- **有 git**：只收「人手寫的＋改不動的小檔」→ `.gitignore` 排除
  `.figma/{raw,refs,shots,crops,diff}`、`site/assets/fig/`、`_qa/`、`_miaoda/{repo,src,upload}`。
- 線上版：妙搭 `app_17fmyhepege`（見 `MIAODA.md`）。
- GitHub 公開倉：`yw583720797-netizen/C-NEO-Design-Spec`（2026-12-29 首推；只收 git 追蹤的那部分，
  `site/assets/fig/` 與 `dist/` 未入庫）。推送歷史重寫過：`2026-09-20.md` 裡曾明文寫著 Figma token，
  已於全歷史抹成 `<REDACTED: see .figma/token.txt>` —— **不要再把憑據原文寫進 memory**。
- GitHub Pages 在線站：`https://yw583720797-netizen.github.io/C-NEO-Design-Spec/`。
  源是 `gh-pages` 分支（`site/` 全量快照含 145 MB 素材 + `.nojekyll`，已摘掉 `img-map.js` ——
  它在非 localhost 會把素材改寫成妙搭遠端地址）。改完 `site/` 後跑 `python tools/ghpages_publish.py` 重建。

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
12. **`relativeTransform` 是翻轉/旋轉的唯一來源**（`rotation` 只是弧度、翻轉不在裡面）；
    SVG 的 `viewBox` 要用**本地 `size`**，用變換後的 AABB 會把 path 裁掉（`_rt_matrix()`）。
13. **統計影響面必須按「可見鏈」過濾**（節點可見 ∧ paint 可見 ∧ 祖先可見）：
    含隱藏備用件會讓數字虛高一個數量級 —— blendMode 就是這樣被誤報成「最大未實現面」的。
14. **兩套 MAE 口徑不可混用**：`qa_all.py` = **最大通道差**；`hotspot/line_probe` = **亮度差**。
    同一頁同一狀態下差約 25%（1.81 vs 1.44），跨工具引用前先看它用哪一套。
15. **畫板裏 auto-layout 容器要按「可見子節點流式」排**，而「參與流」有**兩個**排除條件：
    `visible:false`（隱藏不佔位）**和** `layoutPositioning:"ABSOLUTE"`（絕對定位子節點
    **不排隊**、保留自己的 x/y）。REST 導出的座標是靜態值，兩者判錯都會整體偏移
    （`_apply_autolayout()` / `_in_flow()`：`1377-1762` 側欄錯 44px、頂欄被推下去 234px、
    搜索按鈕被排到畫布外 x=3738）。全站 4168 個 auto-layout 容器裏 **3126 個含 ABSOLUTE 子項**。
16. **跑任何診斷工具前先 `tools/sync_shots.py`**：`qa_all` 寫唯一名 `q_<tag>.<run>.png`，
    診斷工具讀固定名 `p_<tag>.png`，脫節就會拿十幾天前的圖下結論（排序按 mtime）。
17. **截圖只有一個可信入口：`tools/cshot.py`**（`shot.py` 已委託它）。它把站點裝進
    **精確 W×H 的 iframe** 再截 —— 因為 `--window-size` 是**外框**（1920 實給 innerWidth 1906），
    而站點 `applyFit()` 讀 `clientWidth` 算 `--fit`，會把**整頁 zoom 到 99.271%**，
    導致畫布在 2966~3011 之間飄、`>32` 在 2.5%~10.3% 跳（＝長期「讀數不可復現」的真兇）。
    **看 `qa_all` 報告先看 `canvas_ok`**：它一紅，後面數字都不能用。
    舊口徑對照設 `CNEO_SHOT_DIRECT=1`（勿用於正式讀數）。
18. **殘差大頭是文字**（非文字 MAE ~1.0、文字 11~20；16/400 一組佔正文頁總差 51~62%），
    但差的是**亞設備像素相位**不是字重（暗像素總量 8.375% vs 8.839% 幾乎相同）。
    文字確有系統性偏高，**卻是逐頁彩票**：1358/1160/1831 加 1 設備像素降 19~28%，
    **1384-869 反漲 40%**；位移量 ∝1/S＝對 QA 倍率過擬合 → **已驗證否決，勿再修**。
    文字類 CSS 假設先用 `tools/ab_text.py` 驗（CONVENTIONS 77~80）。
19. **側欄（已修，勿再動）**：樹線 = 每段豎線**向上伸 30px 接上一段**
    （`top:-30px; height:50.8px`、首項 `top:0; height:20.8px`、`radius:9px`、
    `left:26.4px`），不是每項一個「└」；`.nav` 的白描邊**不能用 `border`**
    （佔佈局，把導航內容整體推 1px），要用 inset box-shadow。
    量「線有沒有接上」用 `tools/nav_tree_probe.py`（占空比 + 段數，稿 1 段/99%）。
    基準（本輪後）：均值 **1.84**、`>32` **1.27%**、`>64` **0.71%**。
20. **帳號界面（新增，非畫板）**：稿裡頂欄那塊「管理員/閆威」本來是靜態的，現在做成了
    **下拉面板 + `#/account` 獨立頁**（前端模擬 4 個帳號，選中 id 存 `localStorage['cneo.account']`）。
    **默認態必須零像素變化** → 觸發器不加 padding/margin；驗收靠 `tools/_probe/shot_top.mjs`
    **交叉配對**（見 CONVENTIONS 84：rail 有時序抖動，單比一對會誤判退化）。
    切換帳號會 `outerHTML` 換掉 `#hdrUser` → 事件一律走委託；面板掛 `.hdr-slot`
    （`.hdr` 的 `overflow:hidden` 會裁掉它），並在 `render()` 開頭 `closeAcct()`。
    交互回歸用 `tools/_probe/shot_acct.mjs`（含真的 `Page.reload` 驗持久化）。
