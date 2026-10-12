# C-NEO 設計規範 · 工具鏈清單（tools/）

> 本檔由 MEMORY.md 拆出（2026-10-08），因為 MEMORY.md 超過注入上限。
> 動這個專案的工具/產物前先讀這裡。

## 工具鏈（tools/）
- `compile_pages.py <tag…|all>`：畫板 JSON → HTML 片段。外殼（菜单栏/header/遮罩/banner组合）
  由 index.html 承擔，編譯時跳過。
- `build_nav.py`：生成 `_nav.js`（設計 18 項 / 模式 14 項 / 組件、資源為空）。
- `subset_font.py`：思源黑體 CN 子集化 → `site/assets/fonts/SourceHanSansCN-{400,500,700}.woff2`。
- `fetch_gifs.py`：抓稿中真動圖（`gifRef`）→ `site/assets/gif/`。
- `shot.py <tag> <W> <H> <out> [scale] [budget]`：Chrome headless 截圖。
- `diff_page.py <tag>`：與設計稿同解析度逐像素比對（平均絕對差 / >32 佔比 / 最差條帶）。
- `qa_all.py`：批量跑 diff 並增量合併 `_qa/qa_report.json`。
- `hover_preview.py <out.png> [tag] [W] [H] [top] [cssfile]`：**hover/focus 態可視化**。
  把 app.css 指定小節抽出來，機器具換 `:hover→.is-hover`、`:focus-visible→.is-focus`
  注入真實站點 iframe，再給頭幾個元素分別打上狀態類 → 一張圖看到三態。
  順帶輸出焦點項的 `.g` 真實盒模型到 `<out>.rect.json`。cssfile 參數可載入舊版樣式出對照圖。
  **換區塊不必改腳本**，用環境變數：
  `CNEO_SECTION_START='九、頁腳翻頁條鏈接' CNEO_SECTION_END='十、未還原章節佔位' CNEO_LINK_SEL='a.pager-link'`。
- `pager_routes.py [--write]`：推導頁腳翻頁條（`Frame 1669` 的 `左/右`）該跳去哪一頁 →
  `.figma/pager_routes.json`。用 nav label 與 page title 配對**自動推繁→簡逐字映射**，
  再按文字反查路由（同 tab 優先、精確→包含退化），並列出 `visible=False` 的隱藏槽位、
  跑鏈自檢。**加頁/改頁名後要重跑它再重編譯。**
- `verify_links.py`：**鏈接體檢（通用）**——全站 `card-link` + `pager-link` 的路由是否有效、
  **文案是否真的指向目標頁**（按 {title, nav label, nav name} 一起比）、覆蓋數、NUL、order。
  加任何鏈接後都先跑它。
- `ab_pager.py <tag…|--all>`：證明「包 `<a>` 對版面零影響」——把產物裡的 `<a …>` 外殼
  機器拆掉造影子站點，同頁各截一張逐像素比（門檻是 **max diff = 0**）。
- `pager_evidence.py [tag]`：出翻頁條證據圖 `_qa/pager_evidence.png`（設計稿/實拍/懸停焦點態
  三行；裁切位置由畫板 JSON 的 `Frame 1669` 座標 × 倍率算出，不靠目測）。
- `ring_metric.py`：量化焦點環與卡面的上下左右留邊（環是 2px 細線，用「整行/整列 teal
  像素數 > 150」精準挑邊，卡面內圖標湊不出整行整列，天然被排除）。
- `inspect_cards.py`：校驗全部卡片 `.card-link > .g > .s:first-child` 是否都是白色圓角卡面。
- `grid_map.py`：列出總覽頁每張卡的絕對座標（確認 384 寬 / 列距 408 / 行距 542 的節奏）。
- `text_color_audit.py`：設計稿 TEXT 節點顏色分布（按 visible 拆「可見/隱藏」）＋產物側對比。
- `text_color_match.py`：按**文本內容**把稿與產物逐條配對、比對顏色，出混淆矩陣。
  可帶 `CNEO_PAGES_DIR=<舊產物目錄>` 對任意歷史產物跑（做前後對照用）。
- `make_shadow_site.py`：把 `site/` 複製成 `_qa/site_before/` 並換入指定舊產物 → **前後對比用**。
- `ab_pages.py <tag…|--all>`：修復前/後同頁各截一張、各自與設計稿算 MAE，出改善表。
- `color_fix_evidence.py`：出「正文顏色」證據圖 `_qa/color_fix_evidence.png`
  （上半逐條配對柱狀圖、下半實拍局部）。
- `cmp_page.py <a.js> <b.js>`：兩個頁面產物的欄位級差異（排查重編結果與舊備份不一致）。
- `spy_anchors.py [--write]`：推導「側欄二級菜單子項 → 頁內小節標題」→ `.figma/spy_anchors.json`
  （29 頁 157 條，全命中）。做法：全半角/繁簡歸一 → 相似度 → **DP 單調對齊**
  （菜單順序 = 小節先後順序）→ 對不上的借鄰項 → 再與畫板 JSON 對帳 y/fs。
  **加頁、改頁名後要重跑它，再跑 `build_nav.py`**（anchors 欄位寫進 `_nav.js`）。
- `verify_spy.py`：純精確匹配的基線審計（157 條裡只乾淨命中 142）——用來說明模糊對齊為何必要。
- `spy_probe.py [--routes a,b,…]`：**真機滾動聯動探針**。iframe 載真站，逐頁逐子項四條斷言
  （點擊後選中 / 標題剛過分界線 / 標題未到分界線 / 下滾 300px）＋滾到底＋選中項是否在側欄可視區。
  現狀 **29 頁 / 157 小節全部符合**。能滾到位就嚴格斷言，被頁首頁尾夾住或相鄰小節距 < 300px
  時改按實際落點幾何對帳（環境限制不是代碼 bug）。
- `spy_evidence.py [tag]` → `_qa/spy_evidence.png`：一頁三個滾動位置同框截圖（紅虛線=分界線），
  每格的「線上小節標題」與「側欄選中項」由實測 DOM 現算；第一格是組件規格 1:1 重繪＋實測膠囊數值。
- `check_sub_deeplink.py [--routes a,b] [--deep]`：**跨頁子項深連結探針**（29/29）。
  分組默認折疊，得先用搜索框展開目標分組才點得到；起點必須與目標**同頁籤**
  （側欄一次只畫當前頁籤）。斷言：hash 對、側欄選中項與被點項**指向同一小節**、頁面真的滾了。
- `ab_nav_scope.py [tag…]`：**證明局部改動不外溢**（沒有舊快照時的最佳辦法）——影子站點分別注入
  `.nav-sub{display:none}` / `.nav-sub__item::after{display:none}`，與基線逐像素比，
  要求差異像素 max x < 側欄右界、內容區（x≥300）max diff = 0。
- `nav_glow_tune.py [tag]`：**柔光調參圖**。候選 `--nav-glow` 逐個注入真實站點，同一項 2× 放大並排，
  並以「無投影」那格為基準做逐像素差，量「光暈像素 / 膠囊外像素 / 平均亮度差」再回填進圖。
  圖上紅框＝膠囊邊界，按同一組幾何現算（紅框沒套住膠囊即圖本身錯了）。→ `_qa/nav_glow_compare.png`。
- `check_banner_motion.py [--file x]`：**banner 動效影片體檢**。解碼後量「動沒動、循環斷沒斷」。
  接縫跟**全片最大步長**比（≤1.15 倍才算 OK，別跟中位數比，會誤報）；
  卡不卡看**連續**靜止幀數（≤2 幀）。→ `_qa/banner_motion.json` + 抽樣幀拼圖。
- `check_banner_runtime.py [tag…]`：讀真機運行時狀態（video 的 paused/loop/readyState/duration、
  `.banner` 的 class、`.banner__bg` 的 animation 三件套）。
  **`--virtual-time-budget` 下動畫與媒體不推進**，兩時刻截圖必然一樣 → 只用來讀狀態。
- `nav_active_ab.py [tag]`：一級選中態「去徑向光暈」前後對照圖（左：注入舊規則；右：現站）。
- `shot.py` 支援 `CNEO_SITE=<index.html>`：改截影子站點，真實 `site/` 只讀。
- 備份：`_backup/pages_before_colorfix`（顏色修復前）、`_backup/pages_after`（當前快照）、
  `_backup/tools/` + `_backup/css/` + `_backup/js/`（關鍵源碼、每次大改後同步）。
- 跑 `diff_page.py` / `ab_pages.py` / `ab_nav_scope.py` 要用**裝了 PIL+numpy 的解釋器**：
  `C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe`
  （默認的 managed python 沒有這兩個包）。

## 飛書妙搭發布鏈（詳見 MIAODA.md）
- `prep_miaoda_assets.py`：素材 → `_miaoda/upload/`（PNG/JPG→WebP q82）。
  `DIRS` = fig / img / gif / **fonts**（fonts 也走存儲，平台規則不讓進 git）。
  默認**續跑**；只有 `--fresh` 才清目錄（這個沙箱刪除通道會壞，別讓它擋在中間）。
- `miaoda_list.py`：由 `_manifest.json` 生成 `_list.tsv`（key <TAB> 上傳集內路徑）。
  取代之前那段硬編碼 5 個字體的臨時腳本。
- `miaoda_upload.sh --app-id <id> [--conc 6] [--list X] [--out Y]`：
  批量傳到應用存儲 → `_urls.tsv`。**必須是 shell** —— 沙箱讓 Node 的
  `child_process.spawn` 一律 `EBUSY`。加 `--out` 後可只傳變動的幾條再自己合併。
- `miaoda_build_map.py`：`_urls.tsv` → `site/assets/js/img-map.js`（運行時替換器＋字體注入）。
  字體清單**從 `tokens.css` 的 `@font-face` 推導**，不要再硬編碼。
- `check_miaoda_map.py`：**不需要登入**就能驗證替換生效 —— 造影子倉庫把環境閘門
  `return` 抹掉，用 `file://` + Chrome dump DOM 數遠端 src 條數；
  真倉庫 `file://` 則必須一條都不換。
- **發布**：`git push origin refs/heads/sprint/default:refs/heads/sprint/default`
  → `apps +release-create` → `apps +release-get` 核對三條
  （`status=finished` / `error_logs=[]` / `commit_id == 本地 HEAD`）。

## 字體／路由（2026-10-08 新增）
- `subset_display_fonts.py`：把 display 字體按**站點實際用字**子集化並轉 woff2。
  `--out-dir` 可先寫到別處試。參數見硬約定 32。實測 3.49 MB → 205 KB（省 94%）。
- `check_route_error.py`：驗「hash 不成路由要報錯、空 hash 與合法路由照舊」，
  6 種情形一次釘死（含「報錯頁有沒有把 hash 印出來」）。
- `qa_all.py` / `diff_page.py`：尺寸與參考圖不一致時**不再靜默按最小公共區比對**
  （差 >2px 直接失敗／記進報告並印出）。報告多一個 `size_delta` 欄位。

## 錯塊定位與排版診斷（2026-10-08 新增）
- `block_diag.py <tag…|--all> [--blocks N] [--cached]`：**錯塊定位器**。自動挑最差條帶
  （按 40css px 條帶的 p32 排序、塊間不重疊），塊內再按列均值滑窗找最差橫向窗口，
  出「REF / RENDER / DIFF×4」三層**原生解析度**對照圖 + 全頁縮略熱力圖 →
  `_qa/blocks/<tag>_{overview,b1..bN}.png`。
  **`ensure_shot()` 裡別用 `os.remove`**（見硬約定 40），清場用 `os.replace(...,+".old")`。
- `node_at.py <tag> <y0> <y1> [--all]`：**某 css y 區間裡有哪些節點**。默認只看 TEXT，
  `--all` 看全部；輸出節點名、類型、css 座標、字號/行高/字距/字體、文本前 150 字。
  用來把「某 y 有一條錯帶」直接翻譯成「是這幾個節點」。
- `text_rows.py <tag> [--thr N]`：**逐行墨跡左右邊界**（css），設計稿與實拍並排 + `dy/dxL/dxR`。
  用於區分「換行容量差」與「整體位移」——修標點/列表之後就是靠它看到
  「8 行每一行左右邊界都改成恆定的 +1.6px」，而不是隨行漂移。
  **`--thr` 要按文字顏色調**：深色文字（#535353）在 `<190` 下會被抗鋸齒切碎，
  要 `--thr 235`。量寬度時**裁剪盒要內縮 2px**，否則會把相鄰元素墨跡算進來。
- `list_metrics.py <tag…>`：從稿面 PNG 反推 Figma 列表的縮進/符號幾何（按空隙分簇）。
  3 頁一致：正文縮進 +24.78、符號中心 +11.97（→ 編譯常數 24.5 / 11.75）。
- `font_chars.py`：**唯一取字來源**。`collect(site)`＝站點真實用字（覆蓋判定用，不含 EXTRA）；
  `subset_chars(site)`＝`collect() ∪ EXTRA`（子集化用）；`unescape()` 處理 `\uXXXX`。
  `subset_font.py` 與 `check_font_coverage.py` 都 import 它，別再各寫一份。
- `feat_adv_probe.py [--text X]`：**破案工具**。在真實瀏覽器裡逐字量 advance
  （用 `--dump-dom` 把 JS 量到的值帶回），把候選 CSS 屬性/OpenType 特性各渲一行對比。
  揪出 `text-spacing-trim` 就是它（只有 `space-all` 把「）」從 8 改回 16）。
- `font_adv_probe.py`：逐字量 advance 並同時比對 `C-NEO Sans` 與系統思源名，
  用於發現「瀏覽器把某字寬改了」（第 23 字 `'）'` 瀏覽器 8.016 / 字體 hmtx 16.000）。
- `feat_probe.py`：受控實驗頁（同一段前綴、同字體、多特性開關各一行）——
  用來反證「沒有任何 OpenType 開關能改變那 7px」。**左側標籤要裁掉**（x≥395）再量墨跡。
- `ba_figure.py <tag> <css_x> <css_y> <css_w> <css_h> <before.png> <after.png> [out.png]`：
  **修復前/後對照圖**（同一裁切盒、原生解析度，不縮放）。五行：設計稿 / 修前 / 修後 /
  前-稿差分×6 / 後-稿差分×6，並畫一條全高紅虛線＝正文左緣（`CNEO_LEFT_CSS=360`）。
  裁切盒用 **css 座標**（同 `node_at.py`，內部乘 S）。印出該盒內的 MAE 前後對比。
  輸出 `_qa/ba_<tag>_list.png`。實例：`2-2` 該盒 MAE 11.25 → 4.47，`1358-1091` 23.77 → 17.88。
- `qa_tidy.py [--list|--purge]`：**整理 `_qa/` 根目錄**。保留清單**從記憶文件與 `tools/*`
  推導**（硬約定 35），支援 `<tag>` 通配寫法；`*_profile`（Chrome user-data-dir）一律歸檔。
  默認搬到 `_qa/_archive_<日期>/`（可逆）；`--purge` 才真刪（`cmd //c "rd /s /q"`，見硬約定 40）。
  2026-10-08 結果：保留 34 項 / 歸檔 249 項（76 MB、920 檔）。
- `verify_style_fixes.py [--all] [--fixes F]`：**掃「同頁同組件實例」的文字樣式分歧**，
  並對帳 `.figma/style_fixes.json`。Figma 的實例覆蓋在 REST 裡沒有標記，這是唯一能
  自動揪出「設計稿改到一半的殘留」的判據（見硬約定 48）。默認只報 ≥3 個實例的組
  （2 個實例時多數派不可靠），`--all` 全報。退出碼 1 ＝有未入表的分歧，可接 CI。
  它只報告、不改任何東西；`compile_pages.py` 的 `load()` 才是套用修正的地方。
- `compile_pages.py` 的 `load()` 新增 `_apply_style_fixes()`：讀
  `.figma/style_fixes.json` 還原實例覆蓋（硬約定 49）。**只在「命中了一部分、
  另一部分沒中」時才印警告**——這張表是全站共用的，絕大多數頁面本來就不含那些 id，
  以前的寫法會在 33 頁上誤報「未命中」。
- `probe_dup_top.py [tag]`：**列出頁面上所有「TOP」元素的來源與幾何**。
  用 iframe 載真實站點、`--dump-dom` 把探針結果從 `<title>` 帶回來，逐個印出
  `shell=/pos=/z=/rect=/docY=/class=/chain=`。用來確認「回到頂部」是不是被渲染了兩份
  （外殼 `.to-top` 是 `fixed`；畫板那份靜態副本是 `absolute` 且掛在 `DIV.page` 下）。
  結論必須是「外殼 1 個 / 內容 0 個」。見硬約定 50。
- **編譯器決定性自檢**（改完 `compile_pages.py` 值得跑一次）：
  `compile_pages.py all` 兩次 + 逐檔 `cmp`，要求 0 個不同。見硬約定 51。

## git（2026-10-08 起）
- 分支 `main`，首個提交 `6365582`；`.gitignore` 有完整取捨註解（見硬約定 45~47）。
- 只看「這次改了什麼」：`git status --short`；**大目錄是否漏入庫**複查：
  `git ls-files | grep -E "^(site/assets/fig/|\.figma/(raw|refs|shots)/|_qa/)"`（要空）。
- 入庫 **260 檔 / 11.3 MB**（專案本體 1.3 GB）。`_backup/` 的快照職責已交給 git。
- 妙搭那份是**另一個**倉庫（`_miaoda/repo`，分支 `sprint/default`），兩者互不相干；
  發布流程見 `MIAODA.md`。

## 殘差歸因 / 細節量測（2026-10-08 新增，全部只讀 `site/`）
回答「和設計稿的出入還能優化嗎、差在哪」用這一組，別再只看一個總 MAE。

```bash
PY=C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Scripts/python.exe
$PY tools/shell_attr.py --all --json _qa/shell_attr.json   # 外殼(頂欄/側欄) vs 內容 分帳
$PY tools/err_attr.py --noshell <tag…>                     # 內容區誤差按 文字/圖標/圖片/純色 歸因
$PY tools/text_metrics.py <tag>                            # 逐 TEXT 節點：Δcx Δcy Δw Δh 墨量比（按字號字重分組）
$PY tools/text_residual.py <tag> --R 4 --sheet out.png     # 亞像素位移搜索 + 三聯圖
$PY tools/corner_probe.py <tag> --rmin 10 --sheet out.png  # 圓角輪廓偏差（次像素）
$PY tools/scale_fair.py <tag…>                             # 原始/σ1/σ2/1× 四檔尺度，辨真假差異
$PY tools/audit_unread_props.py                            # 編譯鏈沒讀的屬性各影響多少節點
$PY tools/detail_evidence.py                               # 出「設計稿/修復前/修復後」證據圖
```

判讀要點：
- **看「誤差密度」（Σ|diff| / 掩膜像素數），不是面積占比** —— 密度才能跨區域比大小。
  本站現狀：純色區 0.05~0.5、圖片區 5~15、**文字區 3~23**。
- `shell_attr` 在 1:1 頁（S=2）上，**外殼誤差密度是內容區的 2~10 倍**（頂欄 ~4.6 vs 內容 0.45）。
- `text_metrics` 讀 `.figma/shots/p_<tag>.png`；`qa_all.py` 只寫 `q_*`，**跑完要手動複製**。
- 字重是否還原：看**墨量比**（目標 1.00±0.03）。墨跡外接框寬度對不上才是字距/字號問題。

## 誤差定位 / 排版診斷（2026-10-08 第二輪，全部只讀 `site/`）
第一輪那一組（`err_attr` / `shell_attr` / `text_metrics`…）回答的是「差在哪一類區域」；
這一組回答**「這一頁上具體哪幾塊最不像、為什麼」**——「乍看一樣、細節不足」用它。

```bash
PY=C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Scripts/python.exe
$PY tools/hotspot.py <tag…|--all> --top 8 [--sheet [out.png]] [--json out.json]
#  滑窗絕對差積分 → top-N 熱點 → 回畫板 JSON 查該座標上的節點名/尺寸。
#  --sheet 出「設計稿 | 實拍」並排圖；單頁時可指定輸出路徑，多頁走 _qa/hotspot_<tag>.png。
#  注意 (cx,cy) 是**窗口中心**不是節點原點；節點的 x/y 看行尾的 nw×nh 和 JSON。
#  站內現狀：熱點幾乎全是 TEXT，密度 75~97（全頁 MAE 才 1.6~8.6）。
#  **密度 >100 通常是「整塊錯位」而不是字重差異** —— 先去裁圖並排看一眼。

$PY tools/line_probe.py <tag> [--name 副标题] [--image out.png]
#  逐行比對一個 TEXT 節點：行數、每行的 y 帶 + 墨跡 x0..x1 + Δ。
#  **診斷排版差異的順序：行數 → 行距(y) → x/寬度。**
#  --image 出「設計稿 | 實拍 | 差異(×4 反相)」三聯 + 行高參考線。

$PY tools/font_audit.py [--tag X]
#  設計稿全部 TEXT 的 (字號, 行高, 字重, 字族) 組合按次數排序，並與 tokens.css 的
#  `--t-*` 表逐條對照，直接指出「字號同但行高不同」。查「外殼文字是不是寫錯了」用這個。

$PY tools/blend_audit.py [--detail] [--json out.json]
#  混合模式影響面審計：**按可見鏈拆分**（節點可見 ∧ paint 可見 ∧ 祖先可見）。
#  含隱藏件會虛高一個數量級 —— overlay 2658 可見數其實是 0。

$PY tools/blend_probe.py <tag…>
#  量 blendMode 的實際像素後果：陰影環帶的 |Δ亮度| 與理論值 α·Cs·(1−Cb)；
#  描邊另量**色度**(R−B) —— LUMINOSITY 換掉的是色度，用亮度量會漏報。

$PY tools/corner_ab.py <tag> --vals "round,superellipse(3),squircle"
#  超橢圓圓角標定：造影子站點、逐檔注入 corner-shape、量圓角輪廓偏差。
#  注意 bash 要把含括號的值**整體加引號**，否則報 syntax error near `(`。

$PY tools/corner_view.py <tag> [--n 4] [--zoom 5]
#  用 |round − squircle| 的差異圖找「看得見的角」再放大四聯 ——
#  直接挑圓角節點會挑到白卡疊白底、對比度不足看不出來。

$PY tools/sync_shots.py [tag…]
#  **跑任何診斷工具前先跑這個。** 把最新的 `q_<tag>.<run>.png`（qa_all 的產物，
#  帶唯一 run_id）同步成診斷工具讀的 `p_<tag>.png`。排序按 **mtime 而不是
#  run_id 字符串** —— run_id 是 HHMMSS，跨天會重複（`164435` 名義上比 `163422`
#  大，日期卻更早），按字符串排會選到舊圖。踩過的坑：`hotspot.py` 拿 17 天前的
#  `p_1377-1762.png` 去比，把「已經改過的外殼渲染」報成錯位。
```

判讀要點：
- **口徑**：本組工具與手算用**亮度差**；`qa_all.py` / `diff_page.py` 用**最大通道差**。
  同頁差 ~25%，不可混引。
- **改動是否有效**要看同批次影子站點對照，別比不同批次的 `qa_all` 絕對值。
- 每頁 `qa_all` 後 `.figma/shots/p_<tag>.png` **不會自動更新** —— 跑診斷前先
  `tools/sync_shots.py`，否則讀到的可能是十幾天前的截圖。

## 截圖口徑（2026-10-08 第三輪 · 本輪最要緊的一項）

- **`tools/cshot.py`（新）＝ 唯一可信的截圖入口**。把站點裝進**精確 W×H 的 iframe**
  再走 CLI `--screenshot`，畫布恆等於 `round(設計×S)`，**可復現**（連截三次 md5 一致）。
  用法：
  ```
  python tools/cshot.py <tag> <out.png> [scale] [budget]         # 從 _meta.json 自動取 S/尺寸
  python tools/cshot.py <tag> <W> <H> <out.png> [scale] [budget] # 明確指定
  ```
  `CNEO_SITE=<影子站點>` 照樣生效（影子站點走 iframe，注入的 app.css / pageBg 全透明）。
- **`tools/shot.py` 已改為委託 `cshot`**（`shot()` → `cshot.cshot()`），
  所以 8 個走 CLI 的工具（`diff_page` / `ab_pages` / `ab_pager` / `ab_pagebg` /
  `ab_nav_scope` / `block_diag` / `text_rows` / `corner_ab`）**零改動即受益**。
  舊的「直接 `--window-size` 截站點」保留為 `shot_direct()`，
  要出前後對照就設 **`CNEO_SHOT_DIRECT=1`**（**勿用於正式讀數**）。
- **`tools/_probe/cdp_size.mjs`（新）＝ 查「實際佈局尺寸」的探針**。
  用 CDP 的 `Page.getLayoutMetrics` + `Runtime.evaluate` 一次印出
  `innerWidth/outerWidth/devicePixelRatio/documentElement.scrollWidth/cssContentSize/
  contentSize/--fit/--page-w`。**任何「截圖尺寸不對」的問題先跑它。**
  `CDP_OVERRIDE=1` 會加 `Emulation.setDeviceMetricsOverride` 做對照。
  **注意**：它對**頂層**頁面有效；wrapper 要在**真實窗口**下跑（別加 override）。
- **`tools/shoot.mjs`（新，未接入主鏈）＝ Node 自管 Chrome 的批量截圖器**。
  已打通「一個實例跑一批 + 釘死視口 + 等字體/圖片就緒」，但
  **CDP `Page.captureScreenshot` 在本機 11000px 級頁面上不返回**，故未採用；
  留著是為了那套「等 `document.fonts.ready` + 圖片全解碼」的等待邏輯與
  「不收尾用 kill、改用 `Browser.close`」的範式。
- **`qa_all.py` 新增畫布守衛**：每頁比對 `畫布 == round(設計×S)`，
  寫進報告的 `canvas` / `canvas_ok`，偏離就大聲印出來並在彙總裡列名單。
  **看報告先看這一項** —— 它一紅，後面所有數字都不能用。
- 排查時序：`cdp_size.mjs` 量事實 → `cshot.py` 重截 → `qa_all.py` 出讀數。

## 文字殘差診斷工具（2026-10-09 第四輪）

本輪把殘差拆到「文字 vs 圖形」之後新增的一組**文字專用**工具。共同前提：
**文字類假設一律先用它們在同頁做單變量對照，不要憑推理下結論** ——
文字區 MAE 的頁間散佈很大（1358-1091 12.3 / 1384-869 11.5 / 1831-8683 14.1），
跨頁比數字會把要測的那點差異蓋掉。

- **`tools/ab_text.py <tag> --css '<CSS>' [--css '<CSS2>']…`（主力）**
  影子站點複製真實 `site/`，只在 `index.html` 的 `</head>` 前插一段 `<style>`（其餘位元組不動），
  再走 `shot.py` 截圖，同時報四組數：全頁 `均值/>32%/>64%`（與 `qa_all` 同口徑）、
  **文字區 MAE**（只統計 Figma TEXT 節點外框）、**16/400 區 MAE 與墨量比中位數**。
  先建基準，之後每條印相對基準的 Δ。用法要點：不傳 `--css`（或傳 `''`）就是基準；
  **務必帶一條正對照**（例 `--css '.page .t{letter-spacing:0.6px}'`），它必須讓數字大幅變動，
  否則表示注入沒生效（曾因 `.prev` 目錄殘留導致注入靜默失效）。
  影子站點 `_qa/site_abtext`，上一次的會被 Windows 原生 `rd /s /q` 清成 `.prev`。

- **`tools/text_geom.py <tag> <fs> <fw> [--n N] [--css]`**
  逐節點印墨跡外接框的四邊差 `Δx0 Δx1 Δy0 Δy1 Δw Δh`（native 或 CSS px）。
  判讀：`Δx0≈Δx1≠0 ∧ Δw≈0` = 整體平移；`Δx0<0 ∧ Δx1>0` = 向兩側均勻外擴（字重/邊緣）；
  `Δw` 隨行長單調 = 字距/字寬。文末自動算 `相關(設計行寬, Δw)` 給出傾向。

- **`tools/glyph_probe.py <tag> <fs> <fw> [n]`**
  對同一文字區掃一串閾值，列「設計暗像素 − 站點暗像素」。
  **高閾值也多** = 字幹更粗；**只有低閾值多、高閾值持平** = 邊緣更軟。
  實測 16/400：暗於 160 的佔比 設計 8.375% / 站點 8.839% → **總量幾乎相同**，
  差的是分布 —— 這是「不是字重問題」的決定性證據。

- **`tools/text_baseline.py <tag…> [--min N]`**
  跨頁按 `(fontSize, lineHeight)` 彙總首行墨跡帶的 `Δy0`（CSS px），並**逐行**列出第 i 行的
  偏移 —— 用來區分「基線擺放錯（常數）」與「行高算錯（隨行號累積）」。
  實測 16/24：中位 −0.59 CSS px、**不隨行號增長**（0:−0.69 1:−0.59 … 8:0.00）。
  ※ 讀 `p_<tag>.png`，必須先 `sync_shots.py`。

- **`tools/subpix_reg.py <tag…> [--fs 16 --fw 400] [--minh 10]`**
  把節點的墨量垂直投影做互相關、再用拋物線擬合峰值 ±1，量**亞像素**位移。
  **為什麼不能用 `transform` 探**：有效位移被量化成整數設備像素 `round(Δcss×S)`
  （S=2.0 時 +0.25 與 +0.5 同效、+0.75 與 +1.0 同效；S=1.7039 時 +0.29 無效、
  +0.59 全效、+0.88 與 +0.59 逐位元組相同）。

- **`tools/ink_ab.py <tag> [--fs 16 --fw 400] --flag "--x"…`**
  同頁、逐 Chrome 旗標比墨量比中位數。實測 `--font-render-hinting=none`、
  `--disable-lcd-text`、`--disable-font-subpixel-positioning` **三者都逐位元組零效果**。

- **`tools/nav_tree_probe.py <tag…> [--group 字体] [--shot x.png] [--all]`**
  量**側欄樹線有沒有接上**：報「樹線那一列的暗像素占空比 + 連通段數 + 每段 y 範圍」。
  稿 1 段/99%，舊站 5 段/48%，修後 1 段/99%。定位自動：按
  `菜單欄/菜單/<tab>/<組名>` 從 `frames/<tag>.json` 取該組樹線 Vector 的 bbox。
  **兩個坑**：圖層名是**簡體**（`菜单栏`/`菜单`/`字体`）；一棵菜單欄底下掛著
  設計+模式兩個 tab 的**全部**組（未展開組也有 bbox）→ 必須按組切，不能全併。
  站點圖讀 `p_<tag>.png`（先跑 `sync_shots.py`），或用 `--shot` 指定。

- **`tools/_probe/probe_linebox.mjs <siteUrl> <W> <H> <scale> [port]`**
  逐 `.t` 印出「元素盒」與「首行行盒（`Range.getClientRects`）」的 CSS px 與**小數**設備 px，
  用來分辨「行盒放錯」還是「基線柵格化差」。實測 16/24 的行盒頂在設備 px 上是**小數**
  （2366.717），且 `lineTop − elemTop` 恰等於半行距 → 盒模型無誤。
  **注意它要導航頂層 `site/index.html#/<route>`**：wrapper 的 `.t` 在 iframe 裡，
  在 wrapper 上跑會一個都撈不到。

- **`tools/_probe/shot_top.mjs <siteFileUrl> <outPng> [w] [h] [port]`**
  設好 `Emulation.setDeviceMetricsOverride` → 導航 `#/color` → 截「視口頂部帶」。
  用途：**默認態像素回歸**（改動前後頂欄是否被碰過）。預設 1920×220、4.5s 等待。
  **坑**：高度只有 220 時，左欄 rail 的滾動落點不穩 → 會有兩種渲染狀態
  （差異固定落在 rail，約 7.6k px）。**必須交叉配對判讀**（見 CONVENTIONS 84），
  只比一對會把抖動誤記成退化。只看頂欄帶（y0~100）時六種配對都是 0。
  Chrome 由外部啟動（沙箱裡 Node 的 `spawn` 會 EBUSY），腳本只連 CDP。

- **`tools/_probe/shot_acct.mjs <siteFileUrl> <outDir> [port]`**
  帳號界面的**交互截圖 + 狀態斷言**：面板開合與 `aria-expanded`、面板 rect、
  切換帳號後頂欄名字/角色、**開著面板換路由是否自動收起**、
  `#/account` 的路由/標題/`#content` 類名/`banner` 顯示/頁高、
  以及**真的 `Page.reload` 之後 `localStorage['cneo.account']` 與頂欄是否還記得**。
  同時存 `acct_closed_bar.png` / `acct_open_panel.png` / `acct_open_switched.png` / `acct_page.png`。
  同樣由外部啟動 Chrome，收尾用 CDP `Browser.close`（不要 `kill`）。

## 清理中間產物（口徑見 CONVENTIONS 88）

```bash
# 1) .gitignore 已排除的中間層 —— git clean 只動未追蹤/被忽略的檔，追蹤檔天然免疫
git clean -xdn _backup                      # 干跑
git clean -xdf  _backup
git clean -xdf  -e _miaoda/repo _miaoda     # repo 是嵌套倉庫，必須排除

# 2) _qa/ —— 專案自帶工具，保留清單由「記憶 + 工具的 _qa/ 引用」反推
python tools/qa_tidy.py --list              # 干跑
python tools/qa_tidy.py                     # 歸檔到 _qa/_archive_<日期>/
python tools/qa_tidy.py --purge             # 真刪（走 cmd //c rd /s /q）
cmd //c "rd /s /q _qa\_archive_2026-10-08"  # 舊歸档要自己刪，工具會跳過 _archive_*

# 3) 大頭但零風險
cd .figma/shots && cmd //c "del /q q_*.png" && cmd //c "del /q *.old"
cmd //c "rd /s /q .figma\refs\pages_scale_old"
cmd //c "rd /s /q .figma\crops"
cmd //c "rd /s /q .figma\diff"
cmd //c "del /q .figma_thumbnail.png"
cmd //c "rd /s /q tools\__pycache__"
git gc --quiet                              # 收緊 .git
```

**不要碰**：`.figma/{raw,refs/pages}`、`site/assets/`、`_backup/fonts-src/`、
`.figma/shots/p_<tag>.png`（34 張，診斷工具的固定讀取基準；**刪 shots 時務必按名逐個刪，
別用 `p_*.png` 通配**，會把基準一起掃掉）。`_qa/blocks/`（`block_diag.py` 輸出契約）也要留。
**`_qa/` 的目標態只有三樣**：`qa_report.json`、`qa_report.txt`、`blocks/`（見 CONVENTIONS 88③）。
其餘證據圖一律不留；要留檔就先把清單 `ls` 出來貼進當日日誌再刪。
**`.figma/` 目標態**（2026-10-09 重整，根 40 項 → 11 項）：子目錄 `raw/` + `refs/pages/` +
`shots/p_<tag>.png` + `dumps/`（一次性 `_*.log`/`flat.txt`/`queries.txt`）+ `preview/`（2 張 webp）；
根只留 4 個工具讀的手寫 json + `inventory.md` + `token.txt`（見 88④）。
搬 `dumps/` 要同步改 6 處輸出路徑（`batch_brief.py`×2、`dump_{cps,escapes,texts}.py`、
`dump_spec.bat`、`probe4.py` 的 `thumb_full.webp`）。
**`site/` 只放交付物**：調試用 html 探針頁一律放 `tools/`（見 88⑤）。

### 交付產物住哪兒

```
deliverables/            # git 追蹤 —— 歷次調查裡 present_files 交付過的圖
  README.md              # 按主題（導航/帳號/動效/定位/文字/…）列的索引表
  _recovered_from_blobs.json
  *.png                  # 28 張，命名 <主題>_<畫板或場景>_<用途>.png
```

新交付物**直接寫這裡**，不要再丟 `_qa/`（gitignore，刪了 git 救不回，見 CONVENTIONS 89）。
工具讀寫固定路徑的產物例外，仍留 `_qa/`：`qa_report.json` / `qa_report.txt` / `blocks/`。
搬移既有交付物後**必須同步改 `artifact-index/<conv>.json` 裡的 `uri`**，否則面板卡片全變死鏈
（文字級替換 + 先備份；見 89⑤）。

- **`tools/artifact_guard.py`** —— **清理前必跑**。讀 `~/.workbuddy/artifact-index/<conv>.json`，
  篩出 `_meta.sourceTool == "PresentFiles"` 的交付白名單，列出仍在/已丟失，並**標出
  「白名單 ∩ 被 gitignore」的高危交集**（這些檔刪了 git 救不回，只能指望 blob 庫）。
  `--recover` 走「索引裡的 `size` → `~/.workbuddy/blobs/` 裡唯一同字節數 → magic 校驗」還原。
  `--conversation <id>` 指定索引。原理見 CONVENTIONS 89。
  2026-10-09：40 項誤刪還原回 28 項，`account_ui.png` 肉眼比對內容一致。

## banner 首幀 / 素材畫質（2026-10-12 新增）

| 工具 | 用途 |
|---|---|
| `tools/build_banner_table.py` | 抽 33 頁的 banner 欄位（約 25 KB）→ 內聯進 `site/index.html` 的 `<!-- BANNER-BOOT:BEGIN -->` 區塊。**改設計稿後要重跑**；`--check` 只比對（提交前用），`--dry-run` 印出區塊。硬約定 90。 |
| `tools/banner_boot.js` | **建置輸入**（不是站點運行時檔）：boot 邏輯模板（含 `CNEO_BANNER_APPLY_STATIC`）+ 兩個佔位符，由上面那支讀取並替換。 |
| `tools/_probe/banner_firstpaint.mjs` | 首幀 banner 逐幀採樣（`Page.addScriptToEvaluateOnNewDocument` 注入，早於任何頁面腳本）。場景：A 無節流 / C 有視頻 / E 冷緩存＋節流 400ms·120KB/s / F 空 hash（預設頁）/ G color / D 禁 JS 對照。看「**錯 banner 可見窗口**」這一行。 |
| `tools/_probe/banner_swap.mjs` | 換路由時的 banner 時序：逐元素（標題/底圖/圖標/視頻/內容）就緒時刻。判據是「**尚未完全正確的樣本數**」＋「四個元素是否同一時刻就緒」。 |
| `tools/_probe/banner_glitch.mjs` | **換頁「視覺中間態」探針**（流暢度問題）。逐 8ms 採樣 `has-motion` / 底圖 `display` / `video.readyState` / **是否真有畫面**，判據是「**has-motion 開著但影片無畫面的樣本數**」（＝露白條數）。三種場景（冷啟動直開有視頻頁 / 無視頻→有視頻 / 有視頻→無視頻）。`--shots` 逐幀截 banner 區域存 jpg（給交付圖用）。⚠ **不要開 reduced-motion**（那會讓 `useVideo` 永遠 false，視頻路徑整條測不到）；⚠ **不要用整站限速**放大窗口（index.html 會被拖死，採樣全是 `«null»`）。 |
| `tools/banner_swap_evidence.py` | **交付圖**：讀 `_qa/banner_shots/` 的逐幀 jpg，出「切頁過渡逐幀膠片條＋標題行放大」與「露白窗口修復前後時序對比」兩張。 |
| `tools/img_quality_probe.py` | PNG→WebP 各檔位的體積/PSNR 階梯 + 全站圖片的**顯示倍率**盤點。`--usage` 只跑倍率。**PSNR 只算可見像素**（見硬約定 91 的坑①）。 |
| `tools/img_recompress_plan.py` | 全量算「每張原檔 vs 無損 WebP」的體積，`_miaoda/img_plan.json` + 分目錄匯總；用來給重壓方案定價（並找出「壓完反而更大」的少數）。 |
| `tools/check_asset_lossless.py` | **素材有沒有被二次壓縮的逐像素判據**：讀 `_miaoda/upload/_list.tsv` 的映射，解碼上傳集的 WebP 與 `site/assets/` 原檔逐像素比。口徑是**最大通道差必須為 0**（不設 PSNR 門檻）。同時驗「上傳集有沒有漏／多」。 |

兩個跑法（都已驗證）：

```bash
# banner：驗「第一幀就是對的」與「換頁沒有中間態」
python tools/build_banner_table.py --check          # 提交前確認 boot 區塊是最新的
# 起 http server + 無頭 Chrome(唯一 --user-data-dir) 後：
node tools/_probe/banner_firstpaint.mjs http://127.0.0.1:8801/index.html <outDir> <cdpPort>
node tools/_probe/banner_swap.mjs       http://127.0.0.1:8804/index.html <outDir> <cdpPort>
node tools/_probe/banner_glitch.mjs     http://127.0.0.1:8806/index.html <outDir> <cdpPort> [--shots]
python tools/banner_swap_evidence.py    # 交付圖（讀 _qa/banner_shots/shot_swap_to_video）

# 素材畫質：定價 → 重壓 → 逐像素驗收
python tools/img_quality_probe.py                   # 質量階梯 + 顯示倍率
python tools/img_recompress_plan.py --method 6      # 全量無損體積（並行，約 40s）
python tools/prep_miaoda_assets.py                  # 重建上傳集（模式變更會自動全量重轉）
```

**顯示倍率的口徑**：本輪量到全站 445 張被引用圖片的「顯示寬 ÷ 源像素寬」中位數 **0.50×**
——即**源圖全是 2× 超採樣，沒有一張被拉大**。所以「糊」不是分辨率不足，而是編碼質量；
也**不要**為了省體積去降採樣（2× 屏正好 1:1 用上源像素）。

## 離線單文件打包（2026-10-12 新增）

背景與定價見 **MIAODA.md「兜底路線：離線單文件版」**，六個坑見**硬約定 92**。

| 工具 | 用途 |
|---|---|
| `tools/build_bundle.py` | **構建器**。掃 `site/` 的引用 → 並行編碼成 `data:` URI → 組裝單檔 HTML。`--scale`（1/2）`--quality`（無損 / q95 / q90…）`--jobs` `--out` `--no-video`。內含兩處**構建期斷言**（佔位符必須只出現一次；`node --check` 逐段驗 JS），斷言失敗直接 `sys.exit` 不產出。 |
| `tools/bundle_mapper.js` | **構建輸入**（不是站點運行時檔）：`window.CNEO_ASSET(path)` 的運行時映射器 + `MutationObserver` 兜底改寫 `src/poster/inline-style`。三張表的佔位符**只在三行 `var` 上各出現一次**（註釋裡寫字面量會讓替換把它們也灌滿 base64）。 |
| `tools/bundle_check.py` | **靜態體檢**（不開瀏覽器）：骨架無 `src/href="assets/…"`、無外部 `http(s)`、無 `<link>`、無 U+FFFD、`<style>` ≥ 2、頁面預載 ≥ 34、有 URI 池。退出碼 0/1/2。正則帶 `(?<![\w-])` 前綴，否則會命中自己寫的 `data-src="assets/css/…"`。 |
| `tools/bundle_size_probe.py` | **定價**：掃引用集 → 量 6 個檔位的「圖片 WebP / 單文件」體積。拿不準就選檔位、或改完壓縮模式後重跑。 |
| `tools/_probe/bundle_check.mjs` | **逐路由無頭回歸**。路由表以 `window.CNEO_NAV` 為準（32 項）＋ `away` 2 ＋ `account` 1 ＝ 35；逐條統計 `banner / loading / contentLen / imgs / notInlined / emptySrc / errN`，抓 `Runtime.exceptionThrown` ＋ `Log.entryAdded(error)`。輸出 `bundle_check.json`。 |
| `tools/_probe/bundle_shot.mjs` | **截圖為證**：`file://` → `bundle_<route>.png`，`http(s)://` → `site_<route>.png`。全程 reduce-motion 凍結動畫。 |
| `tools/bundle_evidence.py` | **交付圖**：讀 `_qa/bundle/{bundle,site}_<route>.png`，出「並排 + 差異熱力圖（×12）」與「規格＋驗收」兩張。 |

```bash
python tools/build_bundle.py
python tools/bundle_check.py dist/C-NEO-Design-Spec.html
node tools/_probe/bundle_check.mjs <file://或http://> _qa/bundle 9333
node tools/_probe/bundle_shot.mjs  <file://或http://> _qa/bundle 9334
python tools/bundle_evidence.py            # 默認讀 _qa/bundle
```

**兩個相鄰 Chrome 要各起獨立 profile/port**：探針跑完會把瀏覽器實例帶走，
同一條命令裡連跑兩個探針必報 `CDP port not ready` —— 分兩條命令、各起一次。

**截圖比對的前提是「同一輪」**：`bundle_shot.mjs` 必須在同一命令輪內先後截兩邊，
否則兩張圖來自不同輪次，MAE 會混進噪聲。`bundle_evidence.py` 已加尺寸一致性斷言。

