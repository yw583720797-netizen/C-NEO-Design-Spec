# C-NEO 設計規範 · 1:1 HTML 復刻 — 項目長期約定

## 項目本體
- Figma 文件 key：`QoYmyWTteqHcPVSeld0tXE`（C-NEO Design）。token 在 `.figma/token.txt`。
- 站點：`site/index.html`（單頁 + hash 路由 `#/<route>`），34 個畫板對應 34 條路由。
- 畫板原始 JSON：`.figma/raw/frames/<tag>.json`；設計稿基準圖：`.figma/refs/pages/<tag>.png`
  （倍率見 `.figma/refs/pages/_meta.json` 的 `S`，各頁不同，比對時必須按 S 截圖，不能縮放）。
- 頁面數據：`site/assets/pages/<tag>.js`（`window.CNEO_PAGES`）+ `_index.json` + `_nav.js`
  （後兩者由 `tools/compile_pages.py` / `tools/build_nav.py` 生成，勿手改）。
- 無 git。改完關鍵源碼要同步備份到 `_backup/`。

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

## 硬約定（踩過坑的）
1. **動圖要查 `fills[].gifRef`**，只查 `imageRef` 會得到「稿裡沒有動圖」的錯誤結論。
2. **字體子集化必須保留 hinting**（`--hinting --no-desubroutinize`）。去掉 hinting 後
   13~14px 的 CJK 在 Chrome 下渲染偏粗，看起來就是「一級菜單字體太粗」。
3. **CSS 全局 `img{max-width:100%}` 會毀掉絕對定位圖片** → `.page .im { max-width: none }`。
4. **`isMask` 節點自身不繪製**，只裁切其後的兄弟（`kids[:mi]`）。
5. **要在 1:1 頁面上加鏈接，外層用 `display:contents`**，盒子模型零影響（實測 max diff 0）。
6. **QA 一律帶 `--force-prefers-reduced-motion`**；新增任何動效（含 GIF）都要在該模式下
   回退成靜態，否則截圖不可復現。
7. **判字重/字號是否還原，用「同解析度 MAE」**，別只看墨量總量。
8. 沙箱刪除操作不穩（回收站狀態常壞）→ QA 截圖用唯一文件名、不刪除。
9. **`display:contents` 的元素沒有盒子** —— 量它的 rect 恆為 0、outline 畫不出來。
   卡片鏈接要量位置得量內層 `.g`；要畫焦點環得掛到子元素上。
10. **hover 別用 `filter: brightness()` 壓暗卡片**：白卡 255 → 247，比頁面底色
    `#F9F9FB`(249,249,251) 還暗，看起來發髒。要「抬起」就用 `transform: translateY`
    ＋加深投影（投影掛卡面 `.s:first-child`，覆蓋 inline `box-shadow` 只能用 `!important`）。
11. **卡片幾何**：`.g` 384×510（頂部空 10px）＋ `.s` 384×500 圓角 26px。
    所以焦點環要是「相對卡面」對稱 —— 掛在 `.g` 上會得到上 16 / 下 6 的歪環。
12. **`--hide-scrollbars` 會改變 `innerWidth`**（1940 vs 1925），`.stage` 是 `margin:auto`
    居中 → 版面整體橫移 7.5px。截圖與探針兩步必須帶同一組視窗參數，否則用瀏覽器座標
    比對截圖像素永遠對不上。
13. **TEXT 節點的填充在節點頂層 `fills`，不在 `style` 裡**（只有 run 覆蓋在
    `styleOverrideTable[k].fills`）。只讀 `style.fills` 會讓**全部主體文字丟色**、
    退化成 body 的 `--c-ink-1`。統一走 `base_style(node)`。
    同類的還有 `textCase`（要輸出 `text-transform`）。
14. **`diff_page.py` 默认必须重新截图**，绝不能用「文件已存在就复用」——
    那会在改完代码后拿旧图比对，报出「零退化」的假结论（这次被骗过一轮）。
    清场用 `os.replace` 改名（沙箱删不掉），截不出文件要直接报错。
15. **沙箱会把文件写成一整片 NUL**（`425-445.js` 曾变成 44538 字节全 `\x00`；
    其 safe-delete 守衛本身也壞：`failed to read state ... is not valid JSON`）。
    所以**前後對比一律用影子站點**（`make_shadow_site.py` + `CNEO_SITE`），
    不要往真實 `site/` 裡覆蓋檔。改完任何產物都要掃一遍 NUL。
16. **`compile_pages.py` 只編部分頁面時，`order` 要沿用既有 `_index.json`**，
    不能用 `enumerate` 下標（單頁編譯會把該頁 order 硬寫成 0）。
17. **頁腳翻頁條＝畫板裡的 `Frame 1669`**（每頁最底 1200×30，子節點 `左`/`右`，
    槽位文字就是目標頁名）。32 頁都有，只有兩個孤兒幀沒有。
    **`visible=False` 的槽位不渲染、也不要鏈接** —— 稿用它表示「這條不出現」
    （4 個：`2597-9011.左`、`1160-910.左`、`1129-572.右`、`2-2.左`）。
    另注意 `Frame 1669` 這個名字在 `2-2` 用了兩次（外層是整頁內容容器），
    取節點時要認「子節點裡有 左/右」的那個，否則會吞掉整頁內容。
18. **產物是 JSON 字串**：`<` 寫成 `\u003c`、屬性引號是 `\"`，但 **`>` 是字面量**
    （編譯時只 `replace("<", "\\u003c")`）。寫正則/拆殼時別把 `>` 也當轉義。
19. **探針裡讀 `getComputedStyle` 要在動作之前**：點擊跳轉後元素已從 DOM 摘掉，
    對游離節點讀計算樣式會回**空字串**，看起來像「樣式沒生效」，實際是讀晚了。
20. **稿裡同一頁有幾種叫法**（設計總覽卡寫「WEB-3D模型規范」、nav label 寫
    「WEB-3D平台模型規范和分級交付標准」、title 又是另一版）。比對文案時要拿
    {title, nav label, nav name} 一起比，不能只比 title。
21. **側欄二級菜單的選中態是「一枚膠囊」不是整行鋪底**。Figma「菜單」組件（`1523:927`）
    `級別=二级` 變體：項 196×44，樹線 `Vector` 15.4×20.8 @x26.9 stroke `#E0E1E6`，
    `List` 150×36 @(+43, +4)，內層膠囊 **149×36 r11.4**。
    Active 文字 `#1B8C8B` + blur(40) 柔光（稿中 `Lights`）／hover `#646464`／Default `#8D8D8D`，
    三態字重都是 500。Default 沒有膠囊 —— 所以底色不能鋪滿 196×44。
    幾何原文見 `.figma/_menu.log`（`INSTANCE 菜单` / `VECTOR Vector` / `FRAME List`）。
22. **滾動聯動的基準線 `ANCHOR_GAP = 140`**：點擊定位與滾動判定共用同一條線
    （小節標題落到 viewport y=140 即算進入該節），「點一下」與「滾到這裡」才必然一致。
    滾到底要強制選中最後一節。**`queueSpy` 不能用 requestAnimationFrame** ——
    無頭/後台標籤頁裡 rAF 不一定被調度，高亮會永遠不更新；用 setTimeout 節流。
23. **`paintNav` 是全量 `innerHTML` 替換**，寫完必須把 `spy.active = -1` 作廢 ——
    否則 `render()` 裡「先上色 → 再 `paintNav` 重畫」的順序會讓選中態憑空消失
    （顏色系統那頁就是這樣初始一條都不選中）。
24. **`keepNavVisible` 不能用 `offsetTop`**：`.nav-sub` 也是定位元素，子項 offsetTop 是相對它
    而不是相對 `#navScroll`，跟 `sc.scrollTop` 比會算錯 → 選中項永遠拉不回視野。
    一律用 `getBoundingClientRect()` 算「相對側欄滾動視窗上沿」的距離。
25. **iframe 探針的 `contentDocument` 必須每次現取**（`function doc(){return f.contentDocument;}`）——
    導航後會換成新文檔，hold 住舊引用就永遠看到舊的 `about:blank`。
    另：無頭 + `--virtual-time-budget` 下 **scroll 事件與 rAF 都不派發**（實測次數 = 0），
    探針必須手動 `dispatchEvent(new Event('scroll'))`，否則測的是環境不是代碼。
26. **沒有舊快照時，怎麼證明「改動不外溢」**：造影子站點把改動**整塊關掉**
    （追加一條覆寫 CSS）再與基線逐像素比 —— 差異像素 max x 必須 < 側欄右界、
    內容區 max diff 必須 = 0。比去找歷史快照可靠（`ab_nav_scope.py`）。
27. **往 app.js 加函數前先 `grep 'function <名字>'`**。函數聲明會提升、**同名後者覆蓋前者**，
    撞名的那個從此靜靜地不執行：沒有異常、沒有日誌、行為只是「少做了一件事」
    （踩過：新寫的 `applyDeepLink` 被既有的同名 `?y=` 處理函數蓋掉）。
    同理，`app.js` 是「無重名」的 —— 改完順手數一遍重名：
    `python -c "import re,collections,io;s=io.open('site/assets/js/app.js',encoding='utf-8').read();
    n=re.findall(r'^\s*function\s+(\w+)',s,re.M);print([k for k,c in collections.Counter(n).items() if c>1])"`。
28. **平滑滾動別無條件用**：`scrollTo({behavior:'smooth'})` 靠動畫幀推進，
    無頭/後台標籤頁拿不到幀 → 完全不滾（`pageYOffset` 恆為 0），
    表現成「點了沒反應」。一律走 `scrollToY()`，`reduceMotion()` 命中時用 `'auto'` 直跳。
29. **跨頁子項深連結是獨立鏈路**（`goToSub` 記 `pendingSub` → 改 hash → 頁面加載回調補滾）。
    同步渲染的頁（顏色系統那頁）不走 `renderCompiled`，**必須單獨接上消費端**，
    否則只換 hash 不滾動。驗收工具：`check_sub_deeplink.py`（29/29）。
30. **Figma 的 `LAYER_BLUR` 不能直譯成 `box-shadow` 的模糊半徑**。`Lights`
    是 `RADIAL #8BCCC1→#3BA397` + `LAYER_BLUR 40` + `op .48`（節點大小≈項本身 195×54）；
    直接寫 `0 0 40px α.5` 會在膠囊邊緣就給 50% 不透明度、再往外糊 40px，
    整條側欄染成一片色霧 —— 用戶原話「投影太大了」。
    柔光值一律抽成 `--nav-glow`（tokens.css），用「近處微光 + 極淡外暈」兩層近似徑向感：
    `0 0 4px rgba(139,204,193,.38), 0 0 16px rgba(139,204,193,.16)`。
    要改就出對照圖（`nav_glow_tune.py`），別憑感覺調。
31. **後台動效（banner）三個坑**：
    ① **位移別用單一正弦** —— 極值處速度歸零，逐幀差量到過 0.0000，肉眼就是「停住不動」；
       改用**橢圓軌跡**（x 用 sin、y 用 cos，同頻）→ 速度恆 ≥ min(半軸)·2π/T > 0，且仍是整週期、無縫。
    ② **動效素材別走「圖片序列 → ffmpeg」**：寫 `f%04d.jpg` 再讓 ffmpeg 按序號讀，
       編碼出來會多一幀、內容整體錯位 → 每次循環跳一下（源幀明明無縫，webm 接縫卻變成相鄰步長的 3 倍）。
       直接把 RGB 原始像素餵 stdin（`-f rawvideo -pix_fmt rgb24`），順便省掉一次 JPEG 有損來回。
    ③ **替換層要「放得出來才算數」**：`has-motion` 這種「藏掉靜態底圖、改用影片」的開關，
       不能只看資料欄位；`play()` 被攔或 `error` 時必須撤掉退回靜態底圖，
       否則留下的是一張凍住的影片幀（表現＝「有些頁 banner 完全不動」）。
    量測工具：`check_banner_motion.py`（素材）+ `check_banner_runtime.py`（運行時）。
    **CSS 漂浮動畫**：`ease-in-out` 會在每個關鍵幀速度歸零 → 用 `linear` + 加密關鍵幀；
    週期別超過 ~15s（22s/±10px ≈ 0.5px/s，等於沒動）。

## 站點外殼要點
- `.stage` 用 `overflow: clip`（不是 hidden，否則 sticky 全失效）；寬度不足 1920 時用
  `zoom: var(--fit)` 整體等比縮小，不出橫向滾動條。
- 疊放次序：內容(0) < 遮罩(.veil, 30) < 側欄(.rail, 35) < 頂欄(.hdr, 40)。
- 字體族 `--ff: "C-NEO Sans"` 自托管子集；另有 `DingTalk JinBuTi`（banner 主標題）、
  `Alimama ShuHeiTi`（TOP 角標）。
- banner：`背景图` 組件 4 變體，**只有 `01bg` 含「視頻」動效層**（12 頁用 01bg）；
  這些頁播 `site/assets/img/banner-motion.{webm,mp4}`（由 `gen_banner_video.py` 合成：
  240 幀 @30fps / 8s 一循環，位移走橢圓軌跡、原始像素直餵 ffmpeg），
  其餘 22 頁用 `@keyframes bannerDrift 14s linear infinite`（±(14px,26px)、scale 1.012→1.05）。
- 兩種「孤兒幀」（`1377-1762`、`2433-9043`）沒有 `菜单/设计|菜单/模式` → `bare` 模式，
  整幀照稿渲染、隱藏站點外殼。
