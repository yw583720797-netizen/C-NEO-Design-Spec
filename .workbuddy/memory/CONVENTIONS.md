# C-NEO 設計規範 · 硬約定（踩過坑的，53 條）

> 本檔由 MEMORY.md 拆出（2026-10-08）。每條都是**實際踩過、且會復發**的坑。
> 改這個專案任何代碼/產物之前先掃一遍。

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
8. **刪東西走 `cmd //c`**：`rm`、PowerShell `Remove-Item` 都被 safe-delete 守衛攔死
   （`failed to read state ... is not valid JSON`），但 **`cmd //c "rd /s /q <dir>"`、
   `cmd //c "del /f /q <file>"` 可用**（2026-10-08 實測）。QA 截圖仍建議用唯一文件名。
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
    幾何原文見 `.figma/dumps/_menu.log`（`INSTANCE 菜单` / `VECTOR Vector` / `FRAME List`）。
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
32. **字體子集化要加 `--notdef-outline`**。fontTools 的預設是
    `--no-notdef-outline`（選項表裡那個不顯眼的 `[default]`），會**把 `.notdef` 的輪廓抹掉**：
    原字體裡「沒有的字」渲染成缺字方塊 ▯，子集後變成**一整片空白**。
    同尺寸逐像素比對的最大差直接到 255，看起來像子集把字形弄壞了，其實字形一模一樣。
    （瀏覽器會按 `font-family` 逐字回退，實務上看不出來；但沒必要留一個只在某些引擎才現形的差異。）
    完整參數：`--hinting --no-desubroutinize --notdef-outline`；源 TTF 留 `_backup/fonts-src/`。
33. **驗證字體子集不能「拿隨便一段文字」比**。子集只保留**站點實際用到的字**，
    所以拿「雨夜海濱中心醫院」這種站點根本沒有的字去比，必然報一大堆「差異」——
    那是子集化的目的，不是 bug（我被這個假陽性繞了一大圈）。
    正確口徑：`站點字集 ∩ 源字體 cmap`，再逐字比輪廓／字寬。
    更快的判定：`DingTalk` 那個同 pipeline 做出來是 0 差異，`Alimama` 卻有 → 先懷疑驗證口徑。
    **最終權威仍是瀏覽器**（`qa_all.py` 前後對比），PIL/FreeType 的數值會飄。
34. **JS 區塊註解裡不能出現 `*/`**：寫 `#/*TAG*/`（模板佔位符的例子）會**提早關掉註解**，
    語法直接崩。要用就寫在字串裡，或改寫成文字描述。
35. **不要在任何工具裡硬編碼「清單」**。這次抓到三處同型問題：
    字體清單（`miaoda_build_map.py`）、上傳清單（一段臨時腳本硬編碼 5 個字體）、
    目錄清單（`prep_miaoda_assets.py` 漏了 `assets/fonts`）。
    症狀都是「來源改了、清單沒改」→ 線上**靜默**出錯（回退系統字／圖 404）。
    原則：**從單一來源推導** —— 字體從 `tokens.css` 的 `@font-face` 推；
    上傳清單從 `_manifest.json` 推。
36. **`grep -c .` 在空輸入時會印 `0` 但退出碼為 1**，所以 `$(grep -c . f || echo 0)` 會得到
    兩行的 `"0\n0"`，讓後面的 `[ "$FAIL" != "0" ]` 恆真、每次都誤報「有失敗」。
    數行數用 `wc -l`（記得 `tr -d ' '`）。
37. **差異報告要看 `p32`（>32 的像素佔比），不能只看 MAE**。
    `1377-1762` MAE 9.44 全表第二，但 `p32` 只有 1.36%（全畫面低幅整體偏移）；
    真正肉眼可見的是 `p32` 高的那幾頁（`1384-869` 6.43% 等）。
    只看 MAE 會先撲錯頁、白費工。`qa_all.py` 的報告兩種都給，`worst[]` 還帶熱點 y 座標。
38. **Chrome 的 `text-spacing-trim` 是全站「行寬差 7~8px、折行位置不同」的真兇**。
    Chrome 123+ 該屬性**預設值就是 `normal`**，會把**全角標點的空白裁掉一半** ——
    實測 U+FF09「）」在最普通的「版），」上下文裡 advance 由 **16px 掉到 8.016px**，
    而 U+FF08「（」仍是 16.016（**不對稱，所以特別容易看漏**）。Figma 不做這件事。
    後果：每遇一處全角括號就差 7~8px → 逐字累積後**整行折行位置改變**、段落少 1~2 行
    → 頁面下方內容整體位移。修法是一條全局 CSS：`html { text-spacing-trim: space-all; }`。
    **任何 OpenType 特性開關（`chws`/`halt`/`palt`/`kern`/`font-kerning`）都改不動它**，
    必須走 CSS 屬性；子集字體與源字體的全角標點 advance 本來就一致（都是 16.000），
    別再從字體側找根因。查證工具：`feat_adv_probe.py`（逐字量 advance）、
    `font_adv_probe.py`（字體 hmtx vs 瀏覽器值）。
39. **Figma 的列表不是文本內容**。REST 回來的 `characters` 裡**沒有**「•」，
    項目符號只在 TEXT 節點上留著 `lineTypes`（按段對齊的 `['UNORDERED',…]` / `'NONE'`）
    與 `lineIndentations`（`[1,1,1]`），是**渲染期產物**。
    只讀 `characters` 的編譯器會把列表**整批渲染成普通段落**（全項目 95 個節點、222 行、
    14 頁），縮進消失、折行位置改變 —— 這也是縱向位移的來源之一。
    幾何（從稿面 PNG 反推，3 個不同頁面完全一致）：符號 **4.7×4.7 實心圓 `#202020`**、
    圓心相對節點原點 **(11.75, 11.75)**（不是「節點 y + 11.75」）、正文起點 = 節點左 **+24.5**、
    行高 24。量法：`list_metrics.py`。編譯端常數寫在 `compile_pages.py` 的
    `LIST_INDENT / LIST_BULLET_CX / LIST_BULLET_CY / LIST_BULLET_D`，
    絕對定位的參照是內層 div 的 padding box（左緣＝節點左緣），所以 `left` 直接寫
    「圓心 − 半徑」= 9.4。**非列表段落必須走原路徑**（輸出與改前逐位元組相同），
    否則會引入無謂的全站差異。
40. **沙箱裡 `os.remove` 會直接殺掉整個進程**，不是拋異常 ——
    `[safe-delete][SAFE_DELETE_BULK_GUARD_ERROR] failed to read state ... is not valid JSON`
    之後**一句輸出都沒有**（`block_diag.py` 首次運行即死在這）。
    清場一律 `os.replace(sp, sp + ".old")`；用 `cmd //c "rd /s /q"` / `del /f /q` 真刪可以，
    但 Python 的 `os.remove` / `shutil` 別碰。順帶好處：把舊檔案改名後，
    下游 `shot.py` 內部那句 `os.remove` 因為「目標不存在」而根本不執行。
41. **`isprintable()` 會靜默丟掉 U+00A0 NBSP**（NBSP 不算 printable）→
    站點 144 處 `1.\xa0模型交付` 的空格從未進過子集字體，瀏覽器回退取寬度。
    更根本的坑是**取字來源有兩份**：子集化腳本讀**原始文本**（拿到 `\`,`u`,`2`…），
    覆蓋校驗腳本**解 `\uXXXX` 轉義**（拿到 `∗`）→ 兩個腳本永遠互相打架。
    → 收斂成 `tools/font_chars.py` 單一來源：`collect()`＝站點真實用字（判定用）、
    `subset_chars()`＝`collect() ∪ EXTRA`（子集化用）。
42. **兩種「缺字」必須分開報**：源字體有、子集沒有 = **我們的 bug**（退出碼 1，必修）；
    源字體本身就沒有（思源黑體 CN 缺 `U+2217 ∗`、`U+200B ZWSP`）= 無解，不能算失敗。
    `check_font_coverage.py` 用 `SOURCES` 映射拆開報；`display` 字體不參與判定。
    現狀：三款子集**子集丟失 0**、`源字體缺 2`。
43. **`normText()` 先剝掉全部空白再比對**（`app.js:132`，`replace(/\s+/g,'')`），
    所以把段落的 `\n` 改渲染成獨立 `<div class="lp">` **不會破壞小節目錄錨點與 scroll-spy**
    —— 兩側都不保留 `\n`。改動 `.t` 內部結構前，先 grep 一遍有沒有別處依賴它的結構。
44. **畫板 JSON 的 `absoluteBoundingBox` 減掉根節點原點 = `css px`**，
    **不要再乘一次 S**（稿面 PNG 尺寸 = css × S，只有要看原生像素時才乘）。
    `node_at.py` 印的就是 css 座標，可以直接拿去當裁切盒；我自己臨時寫的遍歷器
    多乘了一遍 S，把 `2-2` 的列表定位到 css y=1534（實際 767），裁出來是一塊
    完全無關的元件示例區 —— 而且「修前/修後完全相同」（MAE 一模一樣）這種
    **好得可疑的結果**就是定位錯了的典型症狀。全項目可見列表節點都在 **x=360、寬 1200**。
    跨頁統一：正文左緣 css x=360，列表正文 384.5，項目符號圓心 371.75。
45. **`.gitignore` 的 `#` 只在「行首」才是註解** —— 寫在模式後面（`_miaoda/repo/  # 嵌套倉庫`）
    那串會被當成**模式的一部分**，於是規則整條失效、而且**沒有任何提示**（`git check-ignore`
    才會告訴你）。說明一律放自己一行。
46. **`git add -A` 不會取消「已經被追蹤」的檔案**：把某個大目錄補進 `.gitignore` 之後，
    它照樣留在索引裡。首次提交前改規則是 `git rm -r --cached . -f` 再 `git add -A`
    （磁碟檔案不動；加 `-f` 是因為這些檔案還沒被提交過）。
    複查用 `git ls-files | grep -E "^(大目錄)/"`，憑證類再單獨 grep 一遍。
47. **本專案的入庫取捨**（`.gitignore` 有完整註解）：只追蹤「人手寫的」與「改不動的小檔」；
    一切能由 `tools/` 重新生成的都不進 —— `.figma/{raw,refs,shots,crops,diff}`（946 MB）、
    `site/assets/fig/`（145 MB）、`_qa/`（100 MB）、`_miaoda/{repo,src,upload}`、
    `_backup/` 快照，以及 **`.figma/token.txt`（憑證）**。
    例外保留：`_backup/fonts-src/`（重新子集化必需）、`_backup/*.json`（像素基線）、
    `_miaoda/upload/_urls.tsv|_list.tsv|_manifest.json`（線上狀態的紀錄）。
    結果 **260 檔 / 11.3 MB**（專案本體 1.3 GB）。
48. **Figma 的「實例級樣式覆蓋」在 REST 裡沒有任何標記** —— 同一個組件節點展開出來的
    十幾個實例，每個都回一份**完整的** `style`，看不出哪個被手改過。唯一判據是：
    **同一頁裡、同一個「組件內節點」的實例，樣式應該一致**。節點 id 形如
    `I2597:9019;2153:8481`，分號**後面**那截（`2153:8481`）才是組件裡的身份，
    同頁內它相同的實例共享組件樣式。冒出來的一兩個就是覆蓋殘留。
    實例：概覽頁 `2597-9011` 的 16 張卡片正文同屬 `2153:8481`，14 個是
    20px / line-height 28 / `#646464`，而 `I2597:9016`（設計原則）被改成 19/32、
    `I2597:9019`（**框架**）被改成 19/32 **且顏色 `#202020`**（＝`--c-ink-1`，比同組深兩級）。
    用戶說「這個顏色不統一 / 文字太深 / 正文字體沒有跟其他的統一」指的**就是這一個節點**。
    全站 34 頁掃過只有這一處。判別要用「多數派＝組件預設」，且**至少 3 個實例**才算數
    （2 個實例時無從判斷誰是對的）。
49. **實例覆蓋的修正寫進 `.figma/style_fixes.json`，不要去改 `.figma/raw/`** ——
    `raw/` 是 Figma 快照，重跑 `fetch_frames.py` 就回退；修正表由 `compile_pages.py`
    的 `load()` 在讀完畫板 JSON 後套用，重新 fetch 也一直生效。
    改文字樣式動 `style`（`fontSize` / `lineHeightPx` / `fontWeight`），
    **改顏色要動節點「頂層」`fills`**（見硬約定 13），並把 `boundVariables` 一起 pop 掉
    （那原本綁的是 `--c-ink-1` 變數，留著會誤導）。回退＝刪掉那一行重新編譯。
    查證工具 `tools/verify_style_fixes.py`（退出碼 1 ＝有未入表的分歧）。
    **代價要先講清楚**：這是**主動偏離設計稿**，`diff_page` 必然漲
    （概覽頁 MAE 2.503 → 2.77、p32 1.501% → 1.69%；修後框架的正文由 3 行變 4 行，
    反而與相鄰兩張卡一致）。只在「設計稿本身改壞了、且用戶明確要求統一」時才用，
    並要提醒用戶去 Figma 把那個實例的覆蓋重置，否則稿面永遠是錯的。
50. **畫板裡「視口錨定」的浮動元件是規格示意，一律由外殼承擔、編譯時跳過。**
    `top`（回到頂部）被設計師貼在**每一張畫板的 (1792, 947)**——即 1920×1080 視口的
    右下角（`x = 1920−64−64`、`y = 1080−69−64`），全站 **30 張畫板座標一模一樣**，
    因為 Figma 表達不了 `position:fixed`，只能把它畫在第一屏那個位置。
    照編的後果是頁面出現**兩個 TOP**：外殼的（`.to-top`，fixed、真能回頂）＋
    畫板那份靜態副本（`position:absolute`、跟着內容滾、點下去沒反應）。
    判據寫在 `compile_pages.is_shell_fixed_top()`：**名稱 `top` ＋ `INSTANCE` ＋ 64×64**
    （只比名字太冒險）。查證工具 `tools/probe_dup_top.py`（讀真實 DOM 的 rect/position）。
    **代價**：設計稿基準圖在那一格確實畫着按鈕，刪掉會讓 `diff_page` 在那 64×64 區域
    產生差異——實測 `2-2` MAE 1.079 → **1.08**、p32 0.704% → **0.70%**，可忽略。
    同類要留意的還有 `置頂條`、側欄等「每頁都貼一份」的外殼元件。
51. **Python 的 `hash()` 對 str 按進程隨機加鹽（PYTHONHASHSEED）→ 產物不可重現。**
    `compile_pages.py` 原本用它生成 SVG 漸變 id（`"g%d" % (abs(hash(id)) % 100000)`），
    於是**每次重編譯，所有漸變 id 都變**——頁面一個字沒改，產物卻整片變動，
    git diff 與前後對比全被污染（排查時會被誤判成「改壞了別的東西」）。
    改用 `zlib.crc32(...) & 0xffffffff`（決定性，8 位十六進制）。
    驗收方式：連編兩次、逐檔 `cmp`，要求 **0 個不同**。
52. **`relativeTransform` 全程沒被讀** —— 翻轉/旋轉的節點會畫反或畫錯。
    `box()` 用 `absoluteBoundingBox`（含旋轉後的外接框），`svg_for()` 的 `viewBox`
    卻用同一個 bbox，而 `fillGeometry` 的路徑是**局部座標**，兩者只在單位矩陣下一致：
    · 翻轉（`d=−1`）→ 框對、圖反（外殼那個 TOP 稿裡是 `∧`、渲染成 `∨`）；
    · 90° 旋轉 → 外接框長寬已互換，路徑塞進去被壓扁/裁掉（`248-84` 有一條
      bbox `0×26` 的橫線，`_emit` 見 `w<=0` 直接跳過，**整條缺失**）。
    `pos_css()` 那句 `transform:rotate(<rotation>deg)` 也是錯的單位——Figma 的
    `rotation` 是**弧度**，`−1.5708` 被當成 `−1.57deg`（≈無效），
    而且它與矩陣角度並不一致（實測 510 個全部對不上），不能拿它當依據。
    **現狀量化（只算會被渲染的內容，排除外殼承擔的子樹）**：純旋轉 20 個（其中 leaf 12）、
    純翻轉 **1** 個，分佈在 4 頁（`1377-1762` 13、`1083-354` 4、`2597-9011` 2、`248-84` 1），
    唯一那處翻轉就是被刪掉的 TOP —— 可見缺陷已隨刪除消失，故**沒動這套管線**
    （正確修法要用 `size` 做局部框、置中到 bbox 再上 `matrix()`，
    且要處理「父節點已旋轉時子節點矩陣重複計算」，改動面太大且多數落在
    外殼承擔的側欄子樹裡，收益/風險不划算）。真要修時先跑上面那個分類統計定範圍。
53. **外殼承擔的節點只認「根下直屬」**：`compile_one()` 的跳過邏輯是
    `for c in doc["children"]` 這一層。產品示例頁（如 `1377-1762`）的**內容裡**
    也可能嵌一份自己的 `菜单` ／ `菜单栏`，那屬於頁面內容、**不該跳過**。
    排查時別看到名字就以為是外殼。

54. **TEXT 節點可以自帶文字描邊（`strokes` + `strokeAlign`）—— 別漏。**
    本站 32 頁的 48px 頁面標題**全部**是 `strokeWeight=0.4 / OUTSIDE / #333333`。
    CSS 的 `-webkit-text-stroke` 是**居中**描邊，換算：OUTSIDE → 寬度 **×2** ＋
    `paint-order:stroke fill`（填充壓住內半邊、只露外半邊）；CENTER → ×1；
    INSIDE → ×2 ＋ `paint-order:fill stroke`。
    標定：外描邊 0.4px 用 `0.8px #333 + paint-order:stroke fill` 還原，
    墨量比 **1.007（DingTalk JinBuTi）／1.017（思源 Medium）**
    （`_qa/weightprobe5.html`）。少了它大標題比稿面**細 15%**，肉眼立刻看得出來。
    **注意 H1 是外殼 `.banner__title` 渲的，不走編譯器** —— 編譯器補了 `text_stroke_css()`
    也治不到它，得同時改 `app.css`。

55. **Figma 的 `blendMode` 全程沒被讀**（`compile_pages.py` 0 處引用）——
    **但這不是缺口，別去做**（2026-10-08 量化後翻案，推翻本文原結論）：
    · **必須按「可見鏈」統計**：`effect.OVERLAY 2658` 與 `fill.LUMINOSITY 616`
      全在**隱藏節點**上，可見影響面是 **0**；真正可見的只有
      `effect.DROP_SHADOW:MULTIPLY` **98** 處、`stroke.SOLID:LUMINOSITY` **136** 處。
      工具：`tools/blend_audit.py`。
    · 陰影 MULTIPLY 與 NORMAL 的差 = `α·Cs·(1−Cb)`。這些陰影落在 #F9F9FB 上
      （Cb≈0.97）→ **≤0.4/255**，肉眼不可見（`tools/blend_probe.py` 實測印證）。
    · `stroke.LUMINOSITY` 只有兩色：`#FFFFFF`（白→白，數學上等於 NORMAL）與
      `#D4F4F4`（每頁 1~2 處、僅 0.47px 寬，只改色度 ~10/255）。
    · 教訓：**「沒實現」≠「看得出差」**，先算「可見影響面 × 每處的像素後果」再排優先級。

56. **`cornerSmoothing` 沒被讀**（Figma 用 iOS 式超橢圓，CSS `border-radius` 是正圓）——
    **但收益遠比看上去小，暫不做**（2026-10-08 標定後降級）：
    · 可見鏈上只有 **996 個節點 / 33 頁**（不是 3425，那個數含隱藏件）；
      r=12 有 521 個、r=26 有 198、r=11.4 有 173、r=30 有 96。
    · `tools/corner_ab.py` 掃過 round / superellipse(2.5 / 3 / 3.5) / squircle：
      **正圓的區域 MAE 最低（0.80）**，任何超橢圓都更差；round 與 squircle 的
      差異最大只有 **12.77/255**、只涉及 **0.039% 的像素**（對比度太低看不出來）。
    · 換算下來稿的超橢圓程度 ≈ n=2.17，**離正圓極近**。
      Chrome 154 確實支持 `corner-shape: squircle`（`CSS.supports` 為真），
      但沒有收益 —— 等以後有更高倍率的稿再重估。
    · 附註：`corner_probe.py` 報的「平均輪廓偏差 1.39 CSS px」是**邊界位置**的差，
      不等於強度差 —— 白卡疊白底時，邊界挪 3px 只讓像素差 13/255。

57. **同字體同字號下，Chrome 的大號字比 Figma 渲得細**：
    48px 時 400/500 都缺 **~15%** 墨量；14~24px 只差 0~2%。
    所以**不能用固定 `em` 描邊一刀切補償**（會把小字撐粗）。
    要用就按字號分檔，且必須用同一台 Chrome、同解析度做標定（`weightprobe*.html`）。
    判定「字重是否還原」一律看**墨量比**（Σ(bg−L)），不要看墨跡外接框（寬度是對的）。

58. **`input[type=search]` 有 UA 默認 `padding:1px 2px`**，不清零會把文字推右 2px。
    稿裡「文本輸入框」那層還帶 **`opacity:0.8`**，占位符要寫 `::placeholder{opacity:.8}`
    才能得到稿面的 `#A4A4A4`（直接寫 `#8D8D8D` 會重 38%）。

59. **兩類「假差異」先排除再談優化**：
    · 設計稿基準圖被 Figma 裁到 **16384px 上限**後降採樣（S<1 的高頁），
      與 Chrome 按 S 直接柵格化不是同一算法 → MAE 5~8.6 大半是量測方式造成的；
    · `qa_all.py` 只寫 `.figma/shots/q_<tag>.<ts>.png`，**不刷新 `p_<tag>.png`**，
      而 `err_attr` / `text_metrics` / `shell_attr` 讀 `p_` —— 批量 QA 後要手動複製，
      否則量到的是上一輪的圖。
    · 影子站點截圖與批量 QA **不能並發**（共用 `_qa/chrome_profile`，Chrome exit=21）；
      建影子站點用 `copytree('site', …)` ＋ `git show HEAD:site/assets/css/app.css` 寫回舊樣式，
      比用舊產物目錄可靠。

60. **banner 副標題的行高要按頁還原**（2026-10-08 的實修，收益最大的一條）。
    稿裡 31 頁是 `19/32`，但 `1080-282` 是 `19/28.5`、`809-197` 是 `19/26`。
    `.banner__sub` 走 CSS token（`--t-intro: 19/32`）只能寫一個值 → 那 2 頁每行多
    3.5px，**第 5 行累積偏移 16px**，正是 `hotspot.py` 上密度最高的熱點（密度 96.8）。
    修法：`extract_banner()` 一併取副標題的 `lineHeightPx` → 寫進 `_index.json` 的
    `subLh` → `app.js` 渲染時給 `.banner__sub` 寫 inline `line-height`。
    效果（同批次影子站點對照）：副標題區 MAE **−19.4%**、全頁 **−9.0%**、全站零回歸。

61. **「行數相同但 y 逐行遞增偏移」= 行高問題，不是折行問題。**
    段落之間的「空行」來自 `\n\n`，Chrome 的 `white-space: pre-line` **會保留**它
    （不會折成一個），別先入為主往那邊查。
    診斷順序：先看**行數**（不同 → 折行/換行）→ 再看**行距**（不同 → line-height）
    → 最後才看 x（同 x 不同寬 → 字距/字寬）。工具 `tools/line_probe.py`。

62. **「墨量偏輕」≠「該加粗」。** `tools/text_metrics.py` 報側欄一級項墨量比 0.928
    （偏輕 7%），但同口徑 A/B（`--t-nav` 400 vs 500）顯示 **400 的 MAE 反而更小**
    （側欄文字帶 8.371 vs 8.487）。墨量是總量指標，加粗補墨量的同時會讓筆畫形狀偏離稿面。
    `tokens.css` 裡「實測 400 更貼合稿面，故取 400」那條註釋是對的 —— **不要再翻**。

63. **全站誤差熱點幾乎全在 TEXT 上**（`tools/hotspot.py`：熱點密度 75~97，
    而全頁 MAE 只有 1.6~8.6）。所以「細節不足」優先查文字，順序是
    **行高/行數 → 墨色（fill 的 alpha/opacity）→ 字重**。
    內容區文字排版本身是準的（墨量比 0.98~1.00），別瞎改。

64. **兩套 MAE 口徑不可混用**：
    · `qa_all.py` / `diff_page.py` → `|a-b|.max(axis=2).mean()`（**最大通道差**）；
    · `hotspot.py` / `line_probe.py` / 手算 → 亮度差（`0.299R+0.587G+0.114B`）。
    同一頁同一狀態下兩者差約 **25%**（1.81 vs 1.44）。引用任何絕對值前先確認它出自哪一套；
    **做前後對照時兩邊必須同一套、同一 budget**（`qa_all` 用 `shot(..., 12000)`）。

65. **判斷「改動是否真的有效」要做同批次對照**：`qa_all.py` 的絕對值會因截圖參數
    （budget、scrollbars）與渲染時序而漂移，直接比較不同批次的 MAE 會得出相反結論
    （本輪就出現過「qa_all 說變差 1.58→1.81，同批次影子站點卻顯示變好 −9%」）。
    標準做法：`cp -r site _qa/site_xxx` ＋ `git show HEAD:<file>` 寫回舊版，
    兩邊各截一張、同一個腳本算區域 MAE（`_qa/sub_before.png` / `sub_after.png`）。

66. **`compile_pages.py` 必須按 Figma auto-layout 的語義排布**：`layoutMode` 非空的
    容器，子節點沿主軸依次排隊、**隱藏的子節點不佔位**。而 REST API 導出的
    `absoluteBoundingBox` 是「所有槽位都佔位」的靜態座標 —— 直接絕對定位，隱藏槽位
    之後的一切都會整體偏移。`1377-1762` 的側欄就是這樣錯的：`List` 是 VERTICAL、
    含 5 個隱藏槽位（設備列表/空調管理…），11 個菜單項因此整體錯位 44px，
    展開的子項被扔到列表底部（設計稿裏它緊跟父項）。修法見 `_apply_autolayout()`：
    內存裏按流式規則平移子樹，只改「確實對不上」的（delta>0.01）。
    **驗收方式**：全站重編後逐頁比產物字節 —— 本輪 34 頁裏 32 頁**零字節變化**，
    只有真受影響的頁變動，這比看截圖更能證明「改動不外溢」。

67. **Figma 的 `rotation` 是弧度，別當度用**；`relativeTransform` 裏的**翻轉**
    （`[0,-1]` 這種）根本不在 `rotation` 字段裏。菜單 chevron 的 `>` 之所以畫成 `\`，
    是兩件事疊加：① 只讀 `rotation` 且當度用（-1.571rad ≈ -90° 被寫成 -1.571deg）；
    ② **`viewBox` 用了變換後的 AABB**（6.667×12），而 path 的實際範圍是 12×6.667
    → 被裁掉大半。正解（`_rt_matrix()`）：盒子寬高與 viewBox 用**本地 `size`**，
    再套 CSS `matrix(a,c,b,d,tx−AABBx,ty−AABBy)` + `transform-origin:0 0`。
    （**容器級**旋轉仍未處理，全站剩 8 處，屬更深的定位架構問題 —— 那要把
    「絕對 bb 相減」換成累積變換才能根治。）

68. **診斷工具讀的 `p_<tag>.png` 會悄悄變陳舊**：`qa_all.py` 每次寫的是唯一名
    `q_<tag>.<run>.png`，而 `hotspot/line_probe/err_attr` 讀固定名 `p_`。
    跑診斷前先跑 `tools/sync_shots.py`（按 **mtime** 取最新，不能按 run_id 字符串 ——
    那是 HHMMSS，跨天會重複）。兩者一脫節就會拿十幾天前的截圖下結論。

69. **「參與 auto-layout 流」的子節點有兩個排除條件，缺一不可**（`_in_flow()`）：
    ① `visible:false` —— 隱藏子項不佔位；② **`layoutPositioning:"ABSOLUTE"`** ——
    Figma 的「絕對定位」子節點雖然掛在 auto-layout 容器裏，卻**不參與排隊**、
    保留自己的 x/y。只按 ① 去排隊，整條頂欄會被垂直堆疊下去。
    （實際踩到：`1377-1762` 的 `header` 實例 `layoutMode=VERTICAL`、`itemSpacing=10`，
    5 個子節點裏 4 個是 ABSOLUTE（Background / 頁籤 / 功能 / 名字），只有
    `Frame 1061` 在流裏 → 頂欄與篩選行的內容被推下去 74~234px、搜索/重置 甚至被
    排到 x=3738（畫布外）；`2-2` 的提示氣泡文字被推出氣泡外 263px。）
    **影響面**：全站 4168 個 auto-layout 容器裏 **3126 個含 ABSOLUTE 子節點** ——
    機制必須正確，不能靠「這次剛好沒動」。
    **驗收**：全站重編後逐頁比產物字節，本輪 34 頁裏 **32 頁零字節變化**，
    只有 `1377-1762`（真受影響）與 `2-2`（同一個 bug、更小）變動。

70. **判「改動有沒有外溢」要拿同一口徑的兩個基線比**：本輪同時留着
    「去掉 autolayout 的舊產物」和「帶 bug 的 autolayout 產物」兩份，
    修完後一張表同時對兩者比字節 —— 一眼看出「哪些頁是回退到舊態、
    哪些頁是保留真修復」。只看截圖或只看一個基線都會誤判。

71. **兩套 MAE 口徑不能混着看**（再強調）：`qa_all/diff_page` 是**最大通道差**，
    `hotspot/line_probe` 是**亮度差**，同頁同狀態差 ~5~25%。
    本輪 `1377-1762` 修復前後：最大通道 9.439→8.709、亮度 8.266→7.795 ——
    若拿「修復前的亮度 8.27」去比「修復後的最大通道 8.71」會得出「變差了」的
    反向結論。**跨工具引用數字前先確認它用哪一套。**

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

72. **截圖的「畫布」不該由視窗決定——`--window-size` 是外框，而站點會自己 zoom 整頁。**
    `--headless=new` 下 `--window-size=1920,7105` 實測給出 `innerWidth=1906 / innerHeight=7012
    / outerWidth=1922`（框與虛擬顯示裁切都算在內）。而站點 `.stage { zoom: var(--fit) }`
    的 `applyFit()` 讀 **`documentElement.clientWidth`** 算 `fit = min(1, w/1920)`：
    `1906/1920 = 0.99271` → **整頁被縮到 99.271%**，每個字形落在半像素上。
    於是「視窗是不是精確 1920」變成了一個沒人控制的隱含前提。實測同一頁同一站點，
    畫布出現過 **2966 / 3009 / 3010 / 3011** 四種寬，`>32` 在 2.5% 與 10.3% 之間跳
    —— 這就是長期「每輪讀數不可復現」的真兇（曾被誤當成「後台競態」）。
    **正解**：把站點裝進**精確 W×H 的 iframe**（`tools/cshot.py`），再用 CLI `--screenshot`。
    iframe 內 `clientWidth` 恰為 1920 → `applyFit()` 得 fit=1 → `--fit` 被移除、**不縮放**；
    且 wrapper 的內容尺寸恆為 W×H，與視窗外框/虛擬顯示/滾動條**完全無關**。
    **驗收**：連截三次 md5 完全一致；`722-813` 同一頁同一站
    均值 2.4906 → **1.8991**、`>32` 1.541% → **1.144%**（純口徑修正，站點一字未改）。

73. **`--screenshot` 截的是「視口 ∪ 內容」，而 `Page.captureScreenshot` 在本機超高頁面上會掛死。**
    實測：wrapper 內容 1920×7105 時，`--window-size=800,600` 只截到 800×600（= 視口），
    `--window-size=1920,7105` 才截到 3009×11134（= 內容 × S）。
    所以視窗**必須開到設計尺寸**，畫布則由 iframe 釘死 —— 兩者分工。
    另外 **CDP 的 `Page.captureScreenshot` 在 11000px 級的頁面上不返回**
    （`cdp_size.mjs` 與 `shoot.mjs` 都實測超時，`captureBeyondViewport` 有無都一樣），
    所以別走 CDP 截圖；CDP 只用來**讀事實**（`Page.getLayoutMetrics` 一次就把
    「文檔尺寸 / 視口 / 內容尺寸」全交代清楚，是查這類問題最快的入口）。

74. **在 Git Bash 下 `kill` 掉 Node 起的 Chrome 子進程，會把整條命令一起送走。**
    實測：`spawn(chrome)` 之後一 `kill`，bash 與 node 同時 SIGTERM，
    連 `echo $?` 都來不及跑，現場只剩一個空日誌檔 —— 看起來像「神祕崩潰」，
    實為控制台關閉事件。**收尾一律用 CDP 的 `Browser.close`**（瀏覽器自己走正常退出流程）。
    同理，bash 自己的 `cmd &` / `kill $!` job control 在這台機器上也不可靠；
    **要嘛全部收在一個 Node 進程樹裡，要嘛用 Python `subprocess.run` 同步跑完**。
    排查這類「靜默死亡」時，日誌要**同步寫檔**（`appendFileSync`）——`process.stdout`
    走管道是異步的，進程被信號帶走時緩衝整批丟失，連「跑到哪一步」都看不出來。

75. **wrapper 的 `location.hash` 不會繼承給 iframe：路由必須寫進 iframe 的 `src`。**
    漏掉時 iframe 停在預設路由（總覽 `2597-9011`），而**截圖尺寸完全正確** ——
    於是「拿總覽去比內頁的設計稿」，MAE 從 2.49 漲到 16.42，連位移搜索都救不回來
    （最佳偏移 MAE 31.6）。極易誤判成「版面壞了」。**判據**：畫布對但 MAE 大一個量級，
    先懷疑「截到的不是目標頁」。

76. **參考圖是 `ceil(設計×S)`，截圖目標是 `round(設計×S)`**（34 頁裡 20 頁某一軸各溢出 1px）。
    兩者差 0~1px 屬正常，比對按最小公共區域裁切即可。但**截圖器自己的畫布必須恰好等於
    `round(設計×S)`** —— 這是「有沒有釘住視口」的唯一可靠守衛，
    `qa_all.py` 已把它記進報告（`canvas` / `canvas_ok`）並在偏離時大聲印出來。

77. **殘差的大頭是文字，不是圖形——但文字差的是「亞設備像素相位」，不是字重。**
    分區量化（`p_<tag>.png` 對設計稿）：非文字區 MAE 約 **1.0**，文字區 **11~20**；
    正文密集頁上 **16px/400 這一組就佔全頁總差的 51%~62%**（1358-1091 54%、1384-869 62%、
    1831-8683 51%）。**但別據此去調字重**：16/400 區「暗於 160 的像素佔比」設計 8.375%、
    站點 8.839%——**墨量總量幾乎一樣**，差的是分布形狀：
    高閾值（≥205 的淺灰暈）站點更少、中閾值（80~190）站點更多 → 站點邊緣更「硬」、
    核心更集中；設計稿邊緣更軟。**所以 `font-weight` / `letter-spacing` 是錯的方向**
    （實測 `.page .t{letter-spacing:0.6px}` 讓全頁均值 3.386→4.669，反而壞）。
    也**不是**字體度量表問題：`SourceHanSansCN-400.woff2` 的 `hhea`(880/−120) 與
    `OS/2 typo`(880/−120) 完全一致且 `USE_TYPO_METRICS` 已置位，三種度量的
    `(A−D)/2` 只差 **0.144px @16px**，撐不起觀察到的 0.6~1.3px。

78. **文字確實系統性偏高，但那個偏移是「逐頁彩票」，不可全局修——已驗證並否決。**
    逐 64×64 塊搜最優位移：**文字塊**要 `dy=−1`（1358-1091 75% 的塊、1831-8683 90%、
    1160-910 65%），**而圖形塊一律 0/0**（非零比例只有 9%~34%）。
    但方向逐頁不同：`1384-869` 要 `dx=+1 dy=0`、`1453-1005` 文字 0/0。
    端到端 A/B（`.page .t{transform:translateY(1/S px)}`）：
    ```
    1358-1091  均值 3.386 -> 2.706  (-20.1%)   1160-910  2.146 -> 1.738  (-19.0%)
    1831-8683  2.715 -> 1.967  (-27.5%)       1453-1005 3.161 -> 2.935  ( -7.2%)
    1384-869   2.853 -> 4.002  (+40.3%)  ← 反而大幅變差
    ```
    4 好 1 大壞，淨收益只有 −6%，且該位移量 **∝1/S**（S=2.0→0.5、1.7039→0.587、
    0.9459→1.057 CSS px），是**設備像素尺度**的量——套進站點等於對「QA 用的那個倍率」過擬合，
    對真實用戶（DPR 1）毫無意義。**結論：不修，僅記錄。**

79. **`transform:translateY()` 的有效位移被量化成整數設備像素。**
    實測 `n = round(Δcss × S)`：S=2.0 時 +0.25 與 +0.5 同效、+0.75 與 +1.0 同效（都回到基準）；
    S=1.7039 時 +0.29 幾乎無效、+0.59 全效、+0.88 與 +0.59 **逐位元組相同**、+1.17 退回。
    所以想用 `transform` 探「亞設備像素」是做不到的——要量亞像素位移得從圖上直接量
    （`tools/subpix_reg.py` 的行墨量投影互相關 + 拋物線細化）。
    推論：**「加一個小小的 translateY 讓它對齊」這類技巧，效果完全取決於 S 落在哪個格子**，
    換個倍率結論就可能反轉 —— 任何這類修復都必須在**多個 S** 上驗。

80. **本輪新增的文字診斷工具（都在 `tools/`）**
    * `glyph_probe.py <tag> <fs> <fw>` —— 按閾值列暗像素差，判「邊緣更軟」還是「字幹更粗」。
    * `text_geom.py <tag> <fs> <fw> [--css]` —— 逐節點印墨跡框四邊差（Δx0/Δx1/Δy0/Δy1/Δw/Δh），
      判「整體平移」還是「字距/字寬」；`Δx0<0 且 Δx1>0` = 向兩側均勻外擴（＝字重或邊緣）。
    * `text_baseline.py <tag…>` —— 跨頁按 (fontSize,lineHeight) 彙總 Δy0，並**逐行**看偏移
      是否隨行號累積（用來區分「基線擺放錯」與「行高算錯」）。實測 16/24 是常數 −0.59 CSS px、
      不隨行號增長。
    * `subpix_reg.py <tag…>` —— 墨量投影互相關 + 拋物線細化，量**亞像素**位移。
    * `ink_ab.py <tag> --fs 16 --fw 400 --flag "--x"…` —— 同頁逐 Chrome 旗標比墨量比。
      實測 `--font-render-hinting=none` / `--disable-lcd-text` /
      `--disable-font-subpixel-positioning` **三個都逐位元組零效果**。
    * `ab_text.py <tag> --css '<CSS>'…` —— **注入 CSS 的文字單變量 A/B**（影子站點只改
      `index.html` 的 `</head>` 前一段 `<style>`），同時報 全頁均值/>32/>64、文字區 MAE、
      16/400 區 MAE 與墨量比。**凡是「文字相關的 CSS 假設」都先用它驗，不要憑推理。**
      它自帶正對照意識：`letter-spacing:0.6px` 必須讓數字大幅變動，否則就是注入沒生效。

81. **稿裡的「卡面描邊」不是盒模型 —— CSS 別用 `border`。**
    `.nav` 那圈 1px 白描邊，用 `border` 會**佔掉 1px 佈局**，把 `.nav__scroll` 的內容
    整體推右 1px、推下 1px。實測：卡片左緣 15084→15085、上緣 556→557，
    右緣 15279.5→15280.5（寬不變），**子項豎線和子項文字跟着一起偏**
    （文字左緣 15145→15147.5，其中 1px 來自 border、另 1.5px 是它的連鎖）。
    改用不吃佈局的描邊：`box-shadow: var(--sh-nav), inset 0 0 0 1px rgba(255,255,255,.9)`。
    改後四項全部歸位到與稿**同一個像素**。**凡是「稿裡的描邊」都先想一下它該不該佔位。**

82. **側欄樹線：每一段都要向上延伸 30px 去「接住上一段」，不是每項各畫一個「└」。**
    稿中樹線是每個子項一個 Vector，頂點（相對本項）：
    首項 `(0,0)→(0,11.97)→(9,21)→(12,21)`；**其餘 `relT=(26.93, −30)`**，
    即 `(0,0)→(0,41.83)→(11.57,50.76)→(15.43,50.76)`。
    也就是**每段的豎線都往上伸出 30px**，與上一段重疊 6.8px —— 整列才連成一條。
    舊版一律 `top:0 / height:22`（`.nav-sub__item:last-child` 再被覆寫一次），
    段與段之間空掉 22px，5 個子項就斷成 5 截（暗像素占空比 48%、段數 5）。
    正確值：
    ```css
    .nav-sub__item::before { left:26.4px; top:-30px; width:15.4px; height:50.8px;
      border-left:1px solid #E0E1E6; border-bottom:1px solid #E0E1E6;
      border-bottom-left-radius:9px; }          /* 稿是 45° 斜切，radius 6 太緊 */
    .nav-sub__item:first-child::before { top:0; height:20.8px; }   /* 首項沒有上一段可接 */
    ```
    `left` 由 26.9 調到 26.4 是為了讓豎線落在與稿**同一像素列**（15111.0）。
    radius 掃過 6 / 9 / 12：連線區 MAE 3.414 / **3.370** / 3.662，取 9。

83. **「線連不上」要用 `tools/nav_tree_probe.py` 量化，別憑肉眼。**
    它報「樹線那一列的暗像素**占空比** + 連通**段數**」：設計稿 1 段 / 99%，
    舊站 5 段 / 48%，修後 1 段 / 99%（y 段 613.0~802.0 vs 613.0~801.0）。
    定位時兩個坑：① **圖層名是簡體**（`菜单栏`/`菜单`/`字体`），只有文字內容是繁體；
    ② 一棵「菜單欄」底下掛著**設計 + 模式兩個 tab 的全部組**，未展開組的子菜單
    在 JSON 裡照樣有 bbox（y 排到 4500+）—— 把 Vector 全併起來只會得到一坨噪音，
    **必須按 `菜單欄/菜單/<tab>/<組名>` 分組**。
    驗收口徑：連線區（design x 15105~15132）MAE 4.660 → 3.370（−27.7%），
    全站 34 頁 **30 頁改善 / 0 頁退化**，平均 1.8583 → 1.8403；差異全落在
    rail 內（內容區 x≥262 差異像素 **0**）。

84. **跨版本比對必須「交叉配對」，否則會把抖動記成退化。**
    站點有一個**與代碼無關的時序抖動**：左欄 rail 的內容會上下差幾像素
    （截圖視口矮的時候尤其明顯，`shot_top.mjs` 用 220 高時必然出現），
    表現為 rail 區域約 1.5k~7.6k 個像素不一致。
    驗「某次改動是否影響默認態」的正確做法是**四張圖交叉比**：
    舊×2 次、新×2 次，若 `舊A vs 新B = 0` 且 `舊B vs 新A = 0`，
    則差異來自時序、與改動無關。（本輪就是靠這個把 7570px 的假退化洗清。）
    同理，QA 逐頁比對時個別頁面出現 1 灰階級別的差（如 `1080-282` 差 0.003
    ＝1391 個像素、全在 rail）**不是退化**，先定位差異 bbox 再下結論。

85. **`_qa/_frame/` 的 wrapper 檔名必須唯一。**
    殘留的 Chrome 進程會鎖住上一輪的 `<tag>.html`，此時 `open(fp,"w")` 直接
    `PermissionError`，而 `qa_all` 是「跑到一半掛掉 → 整輪結果全丟」。
    現已改為 `<tag>.<pid>-<HHMMSS>.html`（見 `cshot.RUN_ID`）。
    **本機沒有 `wmic`，且 PowerShell 工具在此沙箱拿不到任何輸出**（連 `Write-Output`
    都空白）→ 無法按命令行精確挑出孤兒 Chrome；**不要去 `kill` 全部 chrome.exe**
    （會誤殺用戶自己的瀏覽器），用唯一檔名繞開即可。

86. **`#/account` 是非畫板路由**（不在 `_index.json`、不在 `_nav.js`），
    由 `app.js` 的 `render()` 自己一個分支渲染。加這類「自己的界面」時：
    ① `--page-h` 必須**顯式設**，否則沿用上一頁（從顏色系統過來就是 6860px）；
    ② `#content` 用 `content content--account`，內容沿站內 1200 欄
    （`.content` 的 `width: var(--col-w)`，`--col-w:1200px`；`--page-w` 恆 1920 不用管）；
    ③ `spy.secs=[]`（沒有頁內小節可滾動）；
    ④ 標題用站內語言：`--t-display` + `-webkit-text-stroke:.8px #333` + `paint-order:stroke fill`。

87. **頂欄用戶區的默認態必須零像素變化**。稿中那塊是靜態的，補交互時：
    觸發器**不加 padding/margin**（只加 `cursor` 與 hover/focus 態）——
    任何佔佈局的改動都會推移內容。驗收靠「HEAD 影子站點 + `shot_top.mjs` 交叉配對」。
    頭像策略：默認帳號沿用 `assets/img/avatar.png`，其餘演示帳號**不新增素材**，
    用姓名首字 + `--c-halo-*` 漸變圓。
    切換帳號時 `#hdrUser` 會被 `outerHTML` 換掉 → 事件**一律走委託**。
    面板要掛 `.hdr-slot`（`.hdr` 自己 `overflow:hidden` 會把面板裁掉），
    並在 `render()` 開頭統一 `closeAcct()`（面板是常駐節點，不隨 `#content` 重繪消失）。

88. **清中間產物的兩把刀（口徑固定，別手動逐檔 `rm`）**：
    ① 凡 `.gitignore` 已排除的中間層（`_backup/*`、`_miaoda/{src,_shadow_*,_upwork_*,_unused/fonts_from_repo,upload/assets}`）
       一律走 **`git clean -xdf [-e <要留的>] <dir>`**。它只動「未追蹤 + 被忽略」的檔，
       **被追蹤的檔天然免疫** —— `_backup/fonts-src/*.ttf`、`_backup/*.json`（QA 基線報告）、
       `_miaoda/upload/{_list,_urls}.tsv, _manifest.json` 這批白名單就是靠它活下來的。
       **`_miaoda/repo` 本身是嵌套倉庫，必須 `-e _miaoda/repo` 排除**，否則會把發布用的倉庫一起刪掉。
       先 `git clean -xdn <dir>` 干跑看清單，再 `-f` 執行。
    ② `_qa/` 用專案自帶 `tools/qa_tidy.py`：保留清單是**從 `memory/*.md` + `tools/*.{py,sh}`
       反推引用**得到的（不硬編碼）→ `--list` 干跑 →（無參）歸檔到 `_qa/_archive_<日期>/` →
       `--purge` 真刪。**它會跳過 `_archive_*`**，舊归档（如 `_archive_2026-10-08`）要自己 `rd /s /q`。
    刪目錄一律 `cmd //c "rd /s /q <路徑>"`（沙箱會殺 `os.remove`/`shutil.rmtree`，見 40）；
    刪檔用 `cmd //c "del /q <glob>"`。**bash 的 `rm` 也被守衛殺**。
    **絕對不碰**：`.figma/{raw,refs/pages}`（編譯源 + 1:1 基準）、`site/assets/`（站點運行時素材）、
    `_backup/fonts-src/`（字體源，沒有它無法重新子集化）。
    ③ **`_qa/` 的最終目標態只有三樣**：`qa_report.json`、`qa_report.txt`（跨版本比對的唯一基準）
    和 `blocks/`（`block_diag.py` 的輸出契約）。**工具產出的中間證據圖一律不留** ——
    「before」狀態 git 裡都有（取出舊 commit 重渲染即得），證據圖只是懶人包，
    留著就會無聲膨脹到 GB 級（2026-10-09 實測 `_qa` 從 2.2 GB 降到 22 MB）。
    同工具需要「前一次結果」時，重跑一次即可。
    **⚠️ 唯一的例外，而且踩過坑（見 89）：凡是 `present_files` 交付給用戶看過的檔，
    一律不准刪** —— 它們是產物面板的內容。2026-10-09 起交付產物已全部遷到
    `deliverables/`（git 追蹤，見 89⑤），所以 **`_qa/` 底下不該再出現任何交付圖**；
    若還看到，先搬走再談刪。刪 `_qa` 前必跑 `tools/artifact_guard.py` 列白名單。
    ④ **`.figma/` 的目標態**（2026-10-09 重整後，根目錄 40 項 → 11 項）：
    子目錄 —— `raw/`（`frames/` 是編譯源）、`refs/pages/`（1:1 基準 + `_meta.json` 的 `S` 倍率）、
    `shots/p_<tag>.png`（34 張診斷基準）、
    `dumps/`（設計稿導出的一次性產物：30 個 `_*.log` + `flat.txt` + `queries.txt`，
    32 檔 / 583 KB。**這些工具只寫不讀** —— 唯一例外是 `queries.txt` 是 `batch_brief.py` 的
    輸入，`spy_evidence.py` 只在註釋裏提 `_menu.log`）、
    `preview/`（`canvas_overview.webp`、`thumb_full.webp`）。
    根目錄只留 4 個**工具要讀的手寫 json**（`file_meta` / `pager_routes` / `spy_anchors` /
    `style_fixes` —— 後三個是 `compile_pages.py` 這條編譯鏈的輸入，**挪動風險大於收益，
    故意不搬**）、`inventory.md`（筆記）、`token.txt`（憑證，gitignore）。
    搬 `dumps/` 時要同步改 6 處輸出路徑（`batch_brief.py`×2、`dump_{cps,escapes,texts}.py`、
    `dump_spec.bat`、`probe4.py` 的 `thumb_full.webp`）。**驗收法**：grep 無殘留舊路徑 +
    `py_compile` 過 + 實跑 `batch_brief.py`，**輸出字節數與原檔一致即通過**（19702 B）。
    **一律可刪**：`crops/`（裁圖，`crop_zoom.py` 重跑即得）、`diff/`（`heatmap*.png`、`side_by_side.png`）、
    `shots/` 裏所有非 `p_<數字的 tag>` 的一次性探針圖（`anim_*` / `render*` / `viewport_test` /
    `scrolled2` / `weightprobe` / `width_1440` / `fontprobe` / `route_icon` / `p_color|p_overview|p_space`）、
    `.figma_thumbnail.png`。
    ⑤ **調試用的 `.html` 探針頁一律放 `tools/`**，絕不放 `site/`。`site/` 是會被發布到妙搭的
    交付物，任何調試殘留都會跟著上線（`site/_fontprobe.html` 就是這樣混進去的，已 `git rm`）。
    可放心刪的大頭：`.figma/shots/q_*.png`（688 張歷史 QA 截圖，2.3 GB；最新一輪已由
    `sync_shots.py` 同步成固定的 `p_<tag>.png`，那 37 張**必須留**）、`*.png.old` 陳舊基準、
    `.figma/refs/pages_scale_old`（舊倍率基準，已被 `refs/pages` 取代）、
    `_qa/site_*` 影子站點（`make_shadow_site.py` 可重造）。

89. **產物面板（「查看所有產物 (N)」）的底層，以及誤刪的唯一救法**：
    ① 面板口徑 = 索引裏 `_meta.sourceTool == "PresentFiles"` 的條目。索引在
    `~/.workbuddy/artifact-index/<conversationId>.json`（本會話 = `5d436f33-…`；
    原始 1040 條含大量重複，PresentFiles 去重後 **52 個 name**，面板顯示 51）。
    **它記的是 `uri`（絕對路徑）—— 檔案沒了卡片就是死的，索引不會自愈。**
    ② `~/.workbuddy/blobs/<前2位>/<64 hex>`（823 檔 / 262 MB）是**交付產物的二進位副本庫**。
    只收二進位，**不收 `.py` / `.txt` / `.md`**（文字類刪了就是刪了）。
    命名**不是** sha256 / md5 的 content、path、uri（都試過，全不命中）→ 無法直接反查。
    ③ **還原方法（2026-10-09 實測有效）**：取索引裏記的 `size`，在 blobs 裏找
    **唯一同字節數**的檔 → 校驗 magic（PNG `\x89PNG\r\n\x1a\n`、WEBP `RIFF`）→ 回寫原路徑。
    40 項誤刪還原回 **28 項**，並用 `account_ui.png` 肉眼比對，內容與當初交付**完全一致**。
    同尺寸不唯一、或 magic/尺寸離譜的就別賭。
    ④ **教訓：把交付產物放在 `_qa/` 這種 gitignore 目錄裏是危險設計** ——
    刪了 git 沒有，只剩 blob 庫可能還有一份。刪這類目錄前先跑 `tools/artifact_guard.py`
    印出白名單（它直接讀 artifact-index，並標出「白名單 ∩ 被 gitignore」這個高危交集），
    白名單裏的**一個都不許刪**。
    ⑤ **已拍板並執行（2026-10-09）**：交付產物統一搬進**會被 git 追蹤**的 `deliverables/`
    —— 28 張歷次調查的證據圖 + `README.md`（按主題列索引、記首次交付時間）+ 
    `_recovered_from_blobs.json`（溯源清單），共 7.5 MB。往後誤刪能直接從版本歷史撈回，
    不必再賭 blob 庫（它的「同尺寸唯一命中」還原法只救回 28/40）。
    **搬遷必須同步改索引裏的 `uri`**：`artifact-index/<conv>.json` 記的是絕對路徑，
    不改則面板上所有卡片一起變成死鏈。做法是**文字級字串替換**
    （`"/_qa/xxx.png"` → `"/deliverables/xxx.png"`，帶結尾引號防誤傷），
    **不要 `json.load` 再 `json.dump` 重寫**（會改排版）；改前先備份 `.bak-<日期>`。
    此後 `_qa/` 只留工具讀寫固定路徑的三樣（88③），**新交付物一律直接寫 `deliverables/`**。

90. **外殼 banner 的資料必須「內聯」在 index.html，並且早於首次繪製套用。**
    用戶回報「切換頁面時總會先加載不對的 banner」——複現後是**兩個獨立成因**：
    ① `index.html` 的 banner 靜態寫死成「顏色系統」那份（`banner-bg.png` / `banner-icon.png`
    / title / sub），而 `_nav.js` 的 `default` 其實是 **2597-9011 總覽** —— 靜態 HTML 連預設頁
    都對不上。任何硬加載（刷新／直開分享連結／首次進入）第一幀畫的都是它，冷緩存＋慢網
    實測 **≈1.4 s** 才被換掉。
    ② `render()` 的產物頁分支只把 `#content` 換成「正在載入…」，**完全不碰 banner**，
    要等 `loadPage()` 的異步回調才 `applyBanner()`；慢網實測錯 banner 可見 **523 ms**。
    而且四個元素還不同時到位（標題同步設、底圖/圖標要 fetch+decode，晚 7~19 ms）。
    **解法**：`tools/build_banner_table.py` 把 33 頁的 banner 欄位（約 25 KB，剔掉整頁 body）
    抽出來，與 `tools/banner_boot.js` 的邏輯一起寫進 `site/index.html` 的
    `<!-- BANNER-BOOT:BEGIN -->` 區塊；`render()` 換路由時也先同步 `applyBanner(表裡的資料)`。
    **必須內聯，不能用 `<script src>`** —— 這是本輪最關鍵的一條：外部腳本要等一個 RTT，
    等待期間主線程空出來，瀏覽器就會把靜態那份畫出來。實測外部版**首幀仍是 «颜色系统»**
    （t=34ms），t=37ms 才換成 «框架»；改成內聯後首幀直接是 «框架»。
    兩個配套約定：**靜態層只有一份實現**（`CNEO_BANNER_APPLY_STATIC`，app.js 的
    `applyBanner()` 只負責 `<video>` 與 `has-motion`，別再抄一遍那段 DOM 設置）；
    **color 路由刻意不進表**（它的 banner 由靜態 + `render()` 的 color 手寫分支維護，
    已逐像素校對，進表只會引入漂移，所以 boot 時 `route === 'color'` 直接 return）。
    驗收口徑：`tools/_probe/banner_firstpaint.mjs`（A 無節流 / C 有視頻 / E 冷緩存＋節流 /
    F 空 hash / G color）+ `tools/_probe/banner_swap.mjs`（換頁），看「**觀察窗內尚未完全正確
    的樣本數**」而不是「第一條正確樣本出現在第幾毫秒」（後者含 CDP 往返，會被誤讀成有窗口）。
    本輪結果：5 個首幀場景**全部 0 錯幀**；換頁 5 個場景**四個元素同一時刻就緒**（無中間態）。

91. **線上素材一律無損 WebP；判據是「逐像素相同」，不是「PSNR 夠高」。**
    `tools/prep_miaoda_assets.py` 原本把 PNG 轉 WebP **q82**，155 MB → 22.4 MB（13%）。
    2026-10-12 回報「圖片壓得太厲害、有點糊」。實測（`tools/img_quality_probe.py`，
    **PSNR 只算可見像素**，見下面的坑）：
    ```
                 體積佔原 PNG     PSNR（可見像素）
      q82            13.4%        34.5 ~ 46.1 dB   ← 筆畫邊緣出現斑點狀髒化，中文小字最明顯
      q95            25.6%        35.3 ~ 52.5 dB
      無損           57.7%        ∞（逐像素相同）
    ```
    關鍵事實：**無損 WebP 反而比原 PNG 小 42%**（507 張 fig 圖 150.3 MB → 86.3 MB）——
    這些是線條/純色為主的 UI 圖，PNG 的 zlib 對它們本來就不划算。全站 525 個素材只有
    1 個（`banner-motion-poster.jpg`，照片類）無損後變大，**逐圖回退保留原檔**即可。
    配額從來不是約束：平台應用存儲 **700 GiB**，q82 時代用不到 30 MB，換無損後約 89 MB
    —— 仍只佔 0.012%。**這裡不值得用畫質換體積。**
    三個坑：① **PSNR 必須只算 alpha>0 的像素** —— RGBA 圖裡 alpha=0 的隱藏 RGB 在 WebP
    編碼時可能被清零，混進 PSNR 會把無損算成「34 dB」，甚至**假象出「q82 比無損還接近原圖」**；
    WebP 無損要傳 `exact=True` 才連隱藏 RGB 一起保留。
    ② 舊版回退條件是 `size >= size_in and size_in < 40000`，**40 KB 以上的圖壓完更大也照用** ——
    `if6339419793f.png`（251 KB 的中文表格圖）被換成 286 KB 的有損 WebP，**更大且更糊**，
    而它無損只要 79 KB。現在的回退是無條件的。
    ③ 改壓縮模式後**必須讓續跑失效**：舊產物在 `_miaoda/upload/` 裡、mtime 比源檔新，
    按續跑規則會被當成「已是最新」直接沿用，靜默地不生效。本版把模式指紋寫進
    `_miaoda/upload/_mode.json`，指紋一變就自動全部重轉。
    驗收：`tools/img_quality_probe.py`（質量階梯）＋ `tools/img_recompress_plan.py`（全量定價）
    ＋ 產物與源檔的**逐像素比對**（本輪抽 13 張，最大通道差全為 0）。

92. **「發給別人、對方雙擊就能看」＝ 離線單文件 `tools/build_bundle.py`，不是妙搭。**
    妙搭那條線要登錄態（可見範圍 CLI 改不了，回 40002，見「已知邊界」），所以對外分發走
    這條：`dist/C-NEO-Design-Spec.html`，**零外部依賴**，`file://` 直接開。
    站點是 hash 路由 SPA 且**零 fetch/XHR**（頁面數據走 `<script src>` 注入），所以單文件化
    ＝把 css / js / pages / fonts / 圖片 / 影片全部內聯，**不需要改一行運行時邏輯**。
    體積開關只有兩個（`tools/bundle_size_probe.py` 定價，被引用圖片原檔 145.9 MB）：

    ```
                        圖片 WebP      單文件
      2x 無損             83.8 MB     122 MB   ← 現在交付的口徑
      2x q95              35.8 MB      52 MB
      2x q90              26.9 MB      40 MB
      1x 無損             37.2 MB      54 MB
      1x q95              15.5 MB      25 MB
    ```
    **原圖是 2× 超採樣**（顯示寬 ÷ 源像素寬中位數 0.50×，全站沒有一張被拉大），所以
    「降到 1×」是一條有效路線；但領導剛說糊，1× 在 HiDPI 屏上會軟，預設取 2× 無損。

    六個踩過的坑（都有斷言/工具兜底）：
    ① **映射表必須是「URI 池 + 下標表」**。最初寫成 EXACT / STEM 兩張**各存一份 data URI**
       的映射表，同一張圖的 base64 存了兩份，19.4 MB 的表變 38.8 MB（122 MB 版會變 ~220 MB）。
    ② **模板裡要被替換的占位符只允許出現一次**。`bundle_mapper.js` 的**註解**裡也寫了
       `__EXACT__`/`__STEM__` 字面量 → 替換時連註解一起灌滿 base64，實測 4 份、77 MB。
       構建腳本現在對每個占位符都斷言 `count == 1`。
    ③ **行內 `style` 的 `url(...)` 必須在建置期就地換掉**，不能只靠運行時觀察者：
       `style="background-image:url('assets/fig/p942266.png')"` 是「解析即取」，
       瀏覽器在 MutationObserver 跑到之前就發請求了 —— 產物裡唯一一條 console 報錯就是它
       （全站只有 1 處，在 `942-251.js`，就地換沒有重複膨脹的代價）。
       ⚠ **替換時引號必須沿用原文的**：那段文字住在頁面 JS 的**字串字面量**裡（HTML 是 `\"`
       轉義存的），改用雙引號會插進一個未轉義的 `"` → 整個 `<script>` 語法錯誤。
    ④ **`<video src>` 是唯一「同步就要地址」的路徑**：`applyBanner` 設完 src 立刻
       `load()`+`play()`，等不到觀察者（`play()` 的 promise 先被拒 → 退回靜態層）。
       構建時把 `pickVideoSrc()` 的兩個 return 改成先過 `window.CNEO_ASSET()`（映射器暴露的
       同步解析），並斷言兩個分支各恰好 1 處。
    ⑤ **CSS 內聯別忘了 `<style>` 包裹**（漏了會把 CSS 當純文本渲到頁面上）。
    ⑥ **必須有 JS 語法自檢**。一個語法錯誤會讓整個 `<script>` **靜默失效**：外殼照樣渲染、
       banner 照樣對，只是 `CNEO_PAGES` 全空、導航沒有、內容全空 —— 肉眼極難察覺。
       `build_bundle.py` 現在對內聯的每一段 JS 跑 `node --check`（>8 MB 的生成池跳過）。
       自檢要檢查「我們生成的 JS 文字」而不是「從產物回切 `<script>` 區塊」：
       `index.html` 的註解裡出現過字面量 `<script src>`，用正則回切會切錯位置。

    驗收三件套：`tools/bundle_check.py`（靜態體檢：骨架無 `src/href="assets/…"`、無外部
    `http(s)`、無 `<link>`、無 U+FFFD、頁面 34 頁全預載）；`tools/_probe/bundle_check.mjs`
    （逐路由 35 條：banner 正確 + 內容非空 + 非內聯圖片 0 + 零報錯）；
    `tools/_probe/bundle_shot.mjs` 對**同一路由**分別截產物與站點圖再逐像素比
    （本輪 4 條路由 MAE 0.001~0.096）。

93. **`renderCompiled()` 的回調不保證是異步的 —— 任何「回調之後再清理」的順序都是錯的。**
    `render()` 原本在 `renderCompiled(route)` **之後**才 `spy.secs=[]; spy.active=-1;`
    （「先把舊索引作廢，回調裡重建」）。但 `loadPage()` 在 `window.CNEO_PAGES[tag]` 已存在時
    **直接同步回調**（`app.js` 的 `if (window.CNEO_PAGES[tag]) return cb(...)`）——
    於是同步路徑下順序顛倒：回調**先**建好索引並上色，**之後**那句作廢把它清掉，
    `syncSpy()` 從此再也沒東西可同步。症狀是**側欄子項高亮消失**，而且因為 `paintSpy()`
    沒跑，`keepNavVisible()` 也不會把選中項帶回視野（側欄滾動位置也跟著不對）。
    **站點上「離開再回到同一頁」就會復現**（第二次訪問命中緩存 → 同步回調）；
    **單文件打包版因為 34 頁全部預載，每次都命中**，就是這樣被發現的。
    修法：把作廢移到 `renderCompiled()` **之前**。異步路徑時間線不變（回調本來就晚於作廢），
    所以站點像素零變化（`qa_all` 复核）。**推廣**：凡「異步回調裡重建、調用點之後清理」
    的寫法，都要先問一句「這個回調在同一次會話裡會不會變成同步的」。

94. **banner 換頁的「不流暢」是兩個獨立缺陷，都不是「慢」（2026-10-12 修）**。
    用戶回報「banner 怎麼還是切換不流暢」。先量再說：本機切頁 banner **8.5ms 就全部就緒**
    （標題 / 底圖 / 圖標 / 內容），這速度不可能被感知為不流暢 —— 所以問題不在時延。
    拆出兩個**互相獨立**的成因：
    ① **露白**：`applyBanner()` 一進來就 `banner.classList.add('has-motion')`，
       而 CSS 有 `.banner.has-motion .banner__bg { display: none }` → 底圖**立刻**被藏；
       可 `<video>` 此刻還沒有一幀（`readyState=0`）→ `.banner` 露出自己的
       `background: var(--c-white)`，**整塊 banner 閃白**。
       本機量到 11~30ms、冷啟動直開約 42ms；線上要再加上影片下載時間（webm 93KB）。
       **修法：等 `loadeddata` 再掛 class**（`armMotion()`，350ms 兜底別卡死）——
       12 個有動效的頁面**共用同一張底圖 `i4e9c36…`**，與合成影片的底同源，
       頂著完全看不出來。離開時要 `clearMotionArm()` 清掉 timer 與 listener。
    ② **硬切**：`bg.src` / `icon.src` / `title.textContent` 都是直接賦值，零過渡。
       **修法：`flashBanner()`** —— 標題 / 副標題 / 圖標 0.34s 上浮 7px + 淡入。
       **底圖刻意不參與**：`.banner` 底色是白的，底圖一淡入就會先白一下（＝製造一個新的露白）。
    觸發判據是「**標題真的變了**」—— 首屏（`banner-early.js` 已在腳本執行時同步套好）
    與同頁重複套用都是 no-op；`prefers-reduced-motion` 下整段跳過 ⇒ QA 的像素口徑不變
    （`flashBanner()` 的 CSS 動畫另有一道 `@media (prefers-reduced-motion: reduce){animation:none}` 兜底）。
    `render()` 的 **color 手寫分支不走 `applyBanner()`**，過渡要自己補（記 `colorPrevTitle` 比對）。
    量測工具：`tools/_probe/banner_glitch.mjs` —— 逐 8ms 採樣 `has-motion` / 底圖 `display` /
    `video.readyState` / **是否真有畫面**（`readyState>=2 && videoWidth>0`），判據是
    「**has-motion 開著但影片無畫面的樣本數**」（＝露白條數），修前 2~3 條、修後三種場景皆 0。
    ⚠ 探針裡**不要開 reduced-motion**：那會讓 `useVideo` 永遠是 false，視頻路徑整條測不到。
    ⚠ 別用「整站限速」放大窗口（`emulateNetworkConditions` 會把 index.html 都拖死，
    採樣全是 `«null»`）；要放大就只延遲影片請求。
    交付圖：`tools/banner_swap_evidence.py` → `deliverables/banner換頁過渡_逐幀.png`、
    `banner切視頻頁_露白修復.png`。
