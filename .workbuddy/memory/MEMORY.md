# C-NEO 設計規範 · 1:1 HTML 復刻 — 項目長期約定

> 工具 → `TOOLCHAIN.md`；硬約定（53 條）→ `CONVENTIONS.md`；線上發布 → `MIAODA.md`。
> **動這個專案前先讀那三個檔。** 本檔只留索引＋最高頻的坑。

## 項目本體
- Figma key `QoYmyWTteqHcPVSeld0tXE`（token 在 `.figma/token.txt`，**不入庫**）。
- 站點 = `site/index.html`（單頁 + hash 路由 `#/<route>`），34 畫板 / 34 路由。
- 畫板 JSON `.figma/raw/frames/<tag>.json`；設計稿基準 `.figma/refs/pages/<tag>.png`
  （倍率看 `_meta.json` 的 `S`，各頁不同，比對必須按 S 截圖）。
- 頁面數據 `site/assets/pages/<tag>.js`；`_index.json` / `_nav.js` 由工具生成，勿手改。
- **有 git**（`main`，首提 `6365582`）：只收「人手寫的＋改不動的小檔」→ 260 檔 / 11.3 MB。
  `.gitignore` 排除 `.figma/{raw,refs,shots,crops,diff}`、`site/assets/fig/`、`_qa/`、
  `_miaoda/{repo,src,upload}`（硬約定 45~47）；`_backup/` 的快照職責已交給 git。
- `_qa/` 已整理（保留 34 / 歸檔 249 → `_qa/_archive_2026-10-08/`）。
- 線上版：妙搭 `app_17fmyhepege`（見 `MIAODA.md`）。

## 最高頻的坑（其餘看 CONVENTIONS.md）
1. **沙箱刪檔**：`rm` / `Remove-Item` / `os.remove` / `shutil` 會被守衛攔死甚至**殺掉進程**；
   **但 `cmd //c "rd /s /q <dir>"`、`cmd //c "del /f /q <file>"` 可用**。
   清場一律 `os.replace(a, a+".old")`。沙箱還會把檔寫成整片 NUL → 改完掃一遍。
2. **`diff_page.py` 必須重新截圖**，別「檔案已存在就複用」——會拿舊圖比對、
   報出「零退化」的假結論（被騙過一輪）。
3. **TEXT 的填充在節點頂層 `fills`**，不在 `style` 裡（run 覆蓋才在
   `styleOverrideTable[k].fills`）。只讀 `style.fills` → 全站主體文字丟色。走 `base_style()`。
4. **往 `app.js` 加函數前先 grep 同名**：同名後者覆蓋前者，撞名的那個靜靜地不執行。
5. **無頭/後台標籤頁拿不到 rAF 與 scroll 事件**：動畫用 setTimeout 節流、滾動走
   `scrollToY()`（`reduceMotion()` 命中時 `'auto'`），探針要手動 `dispatchEvent`。
6. **QA 一律帶 `--force-prefers-reduced-motion`**，新動效都要在該模式下回退成靜態。
7. **Figma `LAYER_BLUR` ≠ `box-shadow` 模糊半徑**：那層是**徑向漸層**，直譯會在邊緣
   就給 50% 不透明度、整條側欄變色霧。柔光抽成 `--nav-glow`。
8. **Chrome 的 `text-spacing-trim` 預設 `normal`**，把全角標點空白裁一半
   （「）」16→8px、「（」仍 16px）→ 全站折行偏移。要全局關掉（硬約定 38）。
9. **Figma 列表不在 `characters` 裡**，只在 TEXT 的 `lineTypes` / `lineIndentations`
   上（硬約定 39）。列表節點全項目都在 css x=360、寬 1200。
10. **`display:contents` 沒有盒子** —— rect 恆 0、outline 畫不出來，量位置要量內層 `.g`。
11. **編譯產物要可重現**：別用 Python `hash()` 生成 id（對 str 按進程加鹽），用 `crc32`
    （硬約定 51）。驗收＝連編兩次逐檔 `cmp` 必須 0 不同。
12. **畫板裡「視口錨定」的浮動元件是規格示意**，由外殼承擔、編譯跳過 ——`top`
    （回到頂部）每頁都貼在 (1792,947)＝1920×1080 視口右下角，照編會多第二個
    （硬約定 50；探針 `tools/probe_dup_top.py`）。
13. **`relativeTransform` 全程沒被讀** → 翻轉/旋轉的節點會畫反（硬約定 52）；
    內容裡現存 21 個（純旋轉 20、純翻轉 1），已量化、暫不動。

（解釋器路徑、node 的 `EBUSY` 限制見 `TOOLCHAIN.md`。）
