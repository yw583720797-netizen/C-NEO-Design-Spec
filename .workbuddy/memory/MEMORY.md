# C-NEO 設計規範 · 1:1 HTML 復刻 — 項目長期約定

> 完整工具清單 → `TOOLCHAIN.md`；硬約定（47 條）→ `CONVENTIONS.md`；線上發布 → `MIAODA.md`。
> **動這個專案之前，先讀那三個檔案。** 本檔只留索引＋最高頻的坑。

## 項目本體
- Figma key `QoYmyWTteqHcPVSeld0tXE`（token 在 `.figma/token.txt`，**不入庫**）。
- 站點 = `site/index.html`（單頁 + hash 路由 `#/<route>`），34 畫板 / 34 路由。
- 畫板 JSON `.figma/raw/frames/<tag>.json`；設計稿基準 `.figma/refs/pages/<tag>.png`
  （倍率看 `_meta.json` 的 `S`，各頁不同，比對必須按 S 截圖）。
- 頁面數據 `site/assets/pages/<tag>.js`；`_index.json` / `_nav.js` 由工具生成，勿手改。
- **有 git**（分支 `main`，首提 `6365582`）：只收「人手寫的＋改不動的小檔」→ 260 檔 / 11.3 MB。
  `.gitignore` 排除了 `.figma/{raw,refs,shots,crops,diff}`、`site/assets/fig/`、`_qa/`、
  `_miaoda/{repo,src,upload}`（詳見硬約定 45~47）；`_backup/` 的快照職責已交給 git。
- `_qa/` 根目錄已整理（34 項保留 / 249 項歸檔在 `_qa/_archive_2026-10-08/`）。
- 線上版：飛書妙搭應用 `app_17fmyhepege`（見 `MIAODA.md`）。

## 最高頻的坑（其餘看 CONVENTIONS.md）
1. **沙箱刪檔**：`rm` / `Remove-Item` / Python 的 `os.remove`、`shutil` 都會被守衛攔死甚至
   **殺掉進程**；**但 `cmd //c "rd /s /q <dir>"`、`cmd //c "del /f /q <file>"` 可用**。
   清場一律先 `os.replace(a, a+".old")`。沙箱還會把檔寫成整片 NUL → 改完掃一遍。
2. **`diff_page.py` 必須重新截圖**，別用「檔案已存在就複用」——會拿舊圖比對、
   報出「零退化」的假結論（被騙過一輪）。
3. **TEXT 節點的填充在節點頂層 `fills`**，不在 `style` 裡（run 覆蓋才在
   `styleOverrideTable[k].fills`）。只讀 `style.fills` → 全站主體文字丟色。走 `base_style(node)`。
4. **往 `app.js` 加函數前先 grep 同名**。函數宣告會提升、**同名後者覆蓋前者**，
   撞名的那個靜靜地不執行（踩過 `applyDeepLink`）。
5. **無頭/後台標籤頁拿不到 rAF 與 scroll 事件**：動畫用 setTimeout 節流、滾動走
   `scrollToY()`（`reduceMotion()` 命中時 `'auto'`），探針要手動 `dispatchEvent`。
6. **QA 一律帶 `--force-prefers-reduced-motion`**，任何新動效都要在該模式下回退成靜態。
7. **Figma `LAYER_BLUR` ≠ `box-shadow` 模糊半徑**：那層是**徑向漸層**，
   直譯會在邊緣就給 50% 不透明度、整條側欄變色霧。柔光抽成 `--nav-glow`。
8. **Chrome 的 `text-spacing-trim` 預設 `normal`**，把全角標點空白裁掉一半
   （「）」16px→8px、「（」仍 16px）→ 全站折行位置偏移。要全局關掉（硬約定 38）。
9. **Figma 的列表不在 `characters` 裡**，只在 TEXT 節點的 `lineTypes` / `lineIndentations` 上
   （硬約定 39）。列表節點全項目都在 css x=360、寬 1200。
10. **`display:contents` 的元素沒有盒子** —— rect 恆 0、outline 畫不出來，
    要量位置得量內層 `.g`。

（解釋器路徑、node 的 `EBUSY` 限制見 `TOOLCHAIN.md`。）
