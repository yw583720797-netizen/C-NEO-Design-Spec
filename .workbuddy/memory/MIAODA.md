# C-NEO 設計規範 · 飛書妙搭（線上版）發布鏈路

> 2026-10-08 建立。**本地 `site/` 與線上版共用同一份頁面代碼**，差別只在
> 「素材從哪來」：本地走 `site/assets/fig/*.png`，線上走妙搭應用存儲。

## 應用

| 項 | 值 |
|---|---|
| 應用名 | C-NEO Design 設計規範 |
| app_id | `app_17fmyhepege` |
| **線上地址** | `https://cohlzhtweb.feishu.cn/page/VVejmLslDdBo3va6CS9cidWzned` |
| meta_token | `VVejmLslDdBo3va6CS9cidWzned`（`+get --app-id <token>` 可反查 app_id） |
| 類型 | `html`（創意模式；**開發態與發布態同一條鏈接**） |
| 倉庫分支 | `sprint/default`（發布從這條出，禁直推的是 `main`）。**`origin/main` 不是發布快照** —— 它是平台的 bootstrap 提交 `48a61c5 "init"`（作者 `force-devops-git@force.com`），整個分支只有 1 個檔 `README.md`。2026-10-09 實測 `git diff origin/main HEAD` 會說「44 files changed, 3216 insertions(+)」，那是假象，別拿它當「發布內容不對」的證據。 |
| 本地倉庫 | `_miaoda/repo/`（clone 自 miaoda-git.feishu.cn） |
| 源碼中間層 | `_miaoda/src/`（＝ `site/` 去掉素材） |
| 上傳集 | `_miaoda/upload/`（PNG/JPG → **無損 WebP**，2026-10-12 起；舊版是有損 q82，見硬約定 91） |
| 映射 | `site/assets/js/img-map.js`（自動生成，勿手改） |
| 首次發布 | 2026-10-08，commit `0eac4f4`，536 個檔 / 26.9MB 存儲 |
| 發布歷史 | `0eac4f4` → `633531f`（display 字體子集化）→ `4088803`（列表渲染＋全角標點修復，release `7694192572545830180`）→ `6dda324`（導航樹線連續＋卡面 inset 描邊、banner 行高按頁、pageBg、34 畫板重編譯，release `7694471495191710949`）→ `488e4cd`（新增切換帳號界面：頂欄下拉面板 + `#/account` 獨立頁，release `7694559050600074439`）→ `488e4cd` **重建發布**（release `7694561606982503626`，2026-10-09 15:31，為排查線上報錯而重發，內容相同）→ `a85b6e3`（外殼 banner 早於首次繪製套用，消掉首幀/切頁的錯 banner；素材改**無損** WebP。release `7695583953054649539`，2026-10-12 09:19）→ `03476f2`（側欄子項高亮索引的時序修復，release `7695611429655121113`，2026-10-12 11:05） |
| 最近發布 | 2026-10-12 11:05 `03476f2`，release `7695611429655121113`，status=finished、`error_logs=[]`、`commit_id`＝本地 HEAD。本次只動了一個檔 `assets/js/app.js`（12 insertions / 7 deletions），素材與 `img-map.js` **未變**（故跳過上傳與重建映射，只跑了 `check_miaoda_map.py` 複核：494/494、22/22、`@font-face` 8/8）。線上地址仍 302 跳登錄 —— 可見範圍未變，屬預期。 |

## 為什麼素材不進倉庫

平台規則明文：**圖片、字體、音視頻屬平台資源，不應提交到 git 倉庫、引用本地路徑
或以 base64 內聯**。所以：

- 507 張 `assets/fig/*.png`（150MB，**無損** WebP 壓成 86MB —— 逐像素相同、反而比 PNG 小 42%，
  見硬約定 91）、`assets/img/`、`assets/gif/`、
  `assets/fonts/`（5 個檔）全部傳到應用存儲；
- 倉庫裡只留 代碼（html/css/js/pages）—— **約 1.5MB**，字體目錄在倉庫裡是不存在的；
- 頁面照舊寫 `assets/fig/xxx.png`，由 `img-map.js` 在**運行時**換成 `download_url`。

`img-map.js` 要點：
- **環境閘門**：`file://` 或 hostname ∈ {localhost, 127.0.0.1, [::1], 0.0.0.0} → **不替換**。
  所以本地那套 1:1 像素校驗完全不受影響，兩邊共用一份頁面代碼。
- 匹配鍵＝**站內相對路徑**（`assets/fig/x`，去擴展名），所以 PNG→WebP 改名也能命中；
  查表先 exact（含擴展名）再 stem。
- **`<img>/<video>/<source>` 的 src/poster** ＋ **行內 style 的 `url(...)`**
  （稿裡有 1 處 `background-image:url('assets/fig/p942266.png')`）。
- **MutationObserver 立刻註冊**（腳本放 `<head>`）—— 解析階段插入的 `<img>` 會在
  微任務裡被換掉，通常早於網路回應，不必先吃一次 404。
- 字體：同步注入 `<style data-miaoda="fonts">`，8 條 `@font-face`（同名同字重），
  比 `tokens.css` 裡指向本地字體檔的宣告更靠後 → 生效。
- 加載失敗回退本地路徑（只回退一次，防死循環）。

## 三個工具（tools/）

```bash
# 1. 素材 → 上傳集（PNG/JPG→**無損** WebP；--fresh 才清目錄，默認續跑。改過壓縮模式會自動全部重轉）
python tools/prep_miaoda_assets.py            # 155MB → 90MB（無損；硬約定 91）
# 2. 上傳集 + 字體 → 應用存儲，出 key<TAB>download_url
bash   tools/miaoda_upload.sh --app-id app_17fmyhepege --conc 6
# 3. 生成 site/assets/js/img-map.js
python tools/miaoda_build_map.py
# 4. 驗證替換真的生效（不用登入線上站）
python tools/check_miaoda_map.py
```

**為什麼上傳是 shell 而不是 Node**：這個沙箱讓 Node 的 `child_process.spawn/spawnSync`
**一律 `EBUSY`**（連 spawn 它自己都失敗），所以「Node 腳本裡迴圈叫 CLI」走不通；
bash 沒這個限制。（`_miaoda/_unused/miaoda_upload.js.unused` 是第一版，留作記錄。）

CLI 入口：`C:/Users/Administrator/.workbuddy/binaries/node/cli-connector-packages/lark-cli`
（shell 包裝，比 `node run.js` 快且穩定）。**`--file` 只吃 cwd 下的相對路徑**，
傳絕對路徑會報錯 → 一律在專案根目錄執行。

## 發布

```bash
node "C:/Users/Administrator/.workbuddy/skills/publish-static-site-to-miaoda/scripts/miaoda-release.js" \
     --app-id app_17fmyhepege --dir _miaoda/repo
```

它做：必要時重建被刪的嵌套分支引用 → `git ls-remote` 判遠端 → push →
`+release-create` → 輪詢到終態 → 核驗 `commit_id == 本地 HEAD`。
`--dry` 只看差分。

手動等價：
```bash
git -C _miaoda/repo add -A
git -C _miaoda/repo commit -m "..."
git -C _miaoda/repo push origin refs/heads/sprint/default:refs/heads/sprint/default
lark-cli apps +release-create --app-id app_17fmyhepege --as user
lark-cli apps +release-get   --app-id app_17fmyhepege --release-id <id> --as user
```
**⚠ `miaoda-release.js` 在這個沙箱裡必然失敗**（2026-10-08 實測）：
它內部用 Node 的 `cp.spawnSync("git", …)`，而沙箱讓 Node 的
`child_process.spawn/spawnSync` **一律回 `EBUSY`**（`status=null, error.code=EBUSY`,
stdout 空）→ 腳本第一步就報「✗ 找不到任何提交，先在本地提交一次」，
**但其實 git 好好的、提交也在**（`git rev-parse --verify refs/heads/sprint/default` 正常）。
所以發布**只能走上面的手動三條**（`git push` → `+release-create` → `+release-get`）。
（同理，`miaoda_upload.sh` 才是 shell 而不是 Node —— 見下面那段。）

要點：
- 部署的是**遠端 `sprint/default` 上已 push 的代碼**，工作區未提交的不會進去。
- `publishing` 階段的 `commit_id` 還是**上一版**的，必須輪到 `finished` 再核驗。
- 返回結構是 `data` 下平鋪（`data.status` / `data.online_url` / `data.commit_id`），
  **不是** `data.release.*`。
- 憑證失效（401/403）：`lark-cli apps +git-credential-init --app-id <id> --as user`
  刷新後重試原命令，**不要**換路徑、不要把 token 拼進 remote URL。

## 線上頁面報錯怎麼判（2026-10-09 定版）

使用者回報線上頁面只吐一段 JSON、空白無內容時，**先分清是哪一種**：

```bash
T=VVejmLslDdBo3va6CS9cidWzned
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" "https://cohlzhtweb.feishu.cn/page/$T"
# 有效 token  → 302 到 accounts.feishu.cn 登錄頁，redirect_uri 指回本頁（正常）
curl -s "https://cohlzhtweb.feishu.cn/page/BOGUSTOKEN123"
# 無效 token  → HTTP 200 + {"lang_id":1033,"status_code":"k_ec_000015",
#                          "error_msg":"Invalid Request: app meta not found"}
```

**`k_ec_000015`（中文渲染成「無效請求: 未找到應用雲數據」）＝ 這次請求裡沒有能解析出來
的應用**，不是頁面代碼或編譯產物的問題。判定鏈：

1. 該碼只在 **token 解析不出來** 時出現（錯一個字、少一個字、憑空造一個，全都一樣）。
   所以看到它，先懷疑**鏈接被截斷/改寫**（內嵌 webview、聊天軟件的換行、企業零信任/代理），
   而不是懷疑代碼。用上面的 `curl` 拿真 token 跑一遍，**302 就說明服務端認得**。
2. **例外**：`lang_id` 兩種都回 1033，但**文案語言跟客戶端走** —— 瀏覽器（已登錄、zh）回中文，
   `curl`（無 locale）回英文。**同碼不同語言不是兩個問題**，別被誤導。
3. 服務端六項核驗（全綠才算「不是我們的問題」）：
   `+get`（is_published=true）、`+release-list`（finished ＋ `commit_id`＝本地 HEAD）、
   `+file-quota-get`（檔數沒掉）、`+export --meta-token <token>`（雲端數據在，能導出）、
   `+member-list`（協作者含本人）、`+log-list`（無 ERROR）。
4. 剩下的可能只能靠使用者配合：**登錄的賬號/租戶**（是否 cohl 租戶下的本人）、
   妙搭後台的**可用範圍**（`+access-scope-get` 對創意模式應用直接回 40002，改不了也查不到）。
5. 重建發布（`+release-create`）成本極低（14~30 秒），作為排除手段值得跑一次，但**它不會修
   這個碼** —— 別把「重發過」當成已經修好。

診斷成品：`deliverables/miaoda_page_error_diagnosis.png`。

### 復核：使用者「去飛書裡看沒問題，只是你給的鏈接有問題」（2026-10-09 15:40）

**先把「鏈接」這條線釘死，結論：我給的鏈接與官方 API 逐字符一致，服務端行為正常。**

```bash
# 拿官方 token 與自己貼出去的字串直接比較（別靠肉眼）
lark-cli apps +get --app-id app_17fmyhepege --as user --format json | grep meta_token
# → VVejmLslDdBo3va6CS9cidWzned（27 位），與我給的完全一致
# 對照組：另一個已發布應用 app_17ec183tstz「發版WEB · 產品發布中心」
#   兩者 /page/<token> 都回 302 —— 同一類應用、同一種鏈接形式
```

要點：
- **`+get` 不回 `is_published`（pretty 顯示 `<nil>`）**，別看到 `<nil>` 就以為「掉發布了」——
  **判斷發布狀態要用 `+list`**（那張表有 `is_published` 列，我們的是 `true`）。踩過。
- 無頭瀏覽器旁證（用完即刪，別忘了清 `_qa/live`）：
  `chrome --headless=new --dump-dom "<線上鏈接>"` → 落到的正是「飛書 - 登錄」頁，
  不是那串 JSON。**能用，但會生出 ~75 MB 的 chromeprof**，所以只當一次性核驗。
- 若使用者那邊拿到的是 `200 + k_ec_000015`，那**他實際請求的 URL 必然與這條不同**
  （截斷/改寫/少一字符）。定位只有一招：**讓他從飛書裡（能打開的地方）複製地址欄 URL，
  逐字符對比**，別再猜環境。
- 備選退路（不依賴妙搭任何環節）：整站打包成**單文件自包含 HTML**（圖/字體內聯）。
  代價：`site/assets/` 152 MB（`fig/` 145 MB / 507 張）base64 後會膨脹到 ~200 MB，
  要做得先壓圖（webp）。

**同一個 token，不同身份拿到不同結果 —— 這才是真兇。** 實測三種：

| 請求方 | 結果 |
|---|---|
| `curl`（**不帶任何身份**） | 302 → 飛書登錄頁（服務端先讓你登錄） |
| 使用者**在飛書裏**（帶 cohlzhtweb 身份） | 正常打開（他自己確認過「去飛書裏看沒問題」） |
| 使用者**在別的容器/瀏覽器**（身份對不上） | **200 + `k_ec_000015`「未找到應用雲數據」** |

也就是說 `k_ec_000015` 不全等於「鏈接寫錯」——**「當前請求的身份下解析不出這個應用」**
同樣會回它（創意模式應用的可見範圍是 `specific`/`tenant` 時，非本租戶身份＝查無此應用）。
所以使用者說「鏈接有問題」而鏈接本身逐字符正確，兩件事可以同時成立。

→ **判據**：先用 `curl` 拿真 token 跑，**302 就說明服務端認得這個應用**；若使用者那邊仍是
`k_ec_000015`，那不是鏈接錯，是**身份/可見範圍**問題，解法＝後台設互聯網公開（見下節）。

## 已知邊界（別踩）

- **可見範圍 CLI 查不到也改不了（`get` / `set` 都回 40002）**：
  ```
  +access-scope-get --app-id <id>            → 40002 創意模式應用不支持查詢可用範圍
  +access-scope-set --app-id <id> --scope tenant
                                             → 40002 創意模式應用不支持設置可用範圍
  ```
  ⚠️ **`--dry-run` 會過**（它只構造請求、不發），別把 dry-run 綠當成能寫 —— 實測執行照樣
  40002。**唯一可行的入口是妙搭後台網頁**：
  - 應用詳情：`https://miaoda.feishu.cn/miaoda/app/<app_id>`（`/app/<id>` 會跳到這裡）
  - 應用列表：`https://miaoda.feishu.cn/miaoda/apps`
  - 進去點「**發布 / 分享**」→ 發布範圍（企業內指定成員 / 企業內公開 / **互聯網公開**）
    ＋ 是否需登錄 → 複製訪問鏈接。

  CLI 的三檔語義（僅供理解後台那三個選項，不是能用 CLI 寫）：
  `specific`(Range) = 指定用戶/部門/群組 · `tenant`(Tenant) = 企業全員 ·
  `public`(All) = 互聯網公開，配 `require_login=false` 才是**真免登**。

  **對外分享（含公司外）= 後台設「互聯網公開 ＋ 無需登錄」**，這也是
  `k_ec_000015` 的一條正解：改公開後，請求不再需要按身份解析應用，
  「未找到應用雲數據」自然消失。**不要擅自放寬** —— 站點內容是公司設計資產。
- **線上地址未登錄會 302 到飛書登錄頁** —— 正常現象，也意味着**沒法用無頭瀏覽器做線上
  視覺驗收**。線上核驗只認 `+release-get`：`status=finished` ＋ `error_logs` 空 ＋
  `commit_id == git log -1`。
- **不要用 `apps +html-publish`**：那是舊版存量、無 Git 管理的應用的續傳通道，
  新建 html / 創意模式產物明文禁用。
- 應用存儲配額 700 GiB，已經用了不到 30MB，隨便傳。
- `apps +init` 的 npx 腳手架在本機**必失敗**（npm cache 清理撞上壞掉的 safe-delete 守衛），
  但 clone + checkout `sprint/default` 是成功的。html 類型本來就不需要 npm install，
  所以直接往倉庫根放文件即可；`.spark/meta.json` 手工寫 `{app_id, stack:"html"}` 即可。

## img-map 寫的時候踩過的兩個真 bug（都會復發）

1. **失敗回退 + MutationObserver 互相觸發 → 死循環**。
   遠端加載失敗 → `error` 回退本地（順手清了「已處理」標記）→ 觀察者看到 `src` 變了
   又換回遠端 → 再失敗……無限循環，**實測把 Chrome 卡死到超時**。
   修法：狀態機要有 **`"failed"` 這一態**，回退後再也不碰這個元素。
   （沒有 `--virtual-time-budget` 也照樣卡死，所以不是虛擬時間的問題。）

2. **「已換過」的守衛擋掉了頁面後續自己改的 `src`**。
   `app.js` 在渲染後會把 `#bannerBg.src` 指到當前頁自己的 banner 圖，
   而該元素早已被換過一次 → 守衛 `if (el.dataset.miaodaSwap === "1") return;` 直接放行
   → 線上那兩張圖仍是本地路徑（壞圖）。
   修法：**不要用「處理過」當守衛**，改成按「當前值能不能命中映射表」判斷 ——
   遠端位址查不到映射，天然冪等，也就自然允許後續改成本地素材時再換一次。
   （這個 bug 是驗收時靠「本地殘留 2 條」的數字抓出來的，肉眼看不出來。）

## 驗收怎麼做（`tools/check_miaoda_map.py` + `tools/check_asset_lossless.py`）

分三段，都不需要登入線上站：

- **A 匹配覆蓋率**：把 `assets/pages/*.js`、`assets/js/*.js`、`index.html` 裡所有
  `assets/(fig|img|gif)/…` 引用撈出來逐條查映射表。現狀 **494/494 命中**。
  （掃描要**跳過 `img-map.js` 自己** —— 它的註解裡有 `assets/fig/xxx.png` 這種佔位寫法。）
- **B DOM 集成**：造影子倉庫（`_miaoda/_shadow_<pid>/`），把環境閘門 `return` 抹掉，
  再用 `file://` 加載 dump DOM，數替換條數。現狀：
  - 真倉庫 `file://`（閘門生效）→ src 22 條**遠端 0**、字體 `<style>` **0 個**；
  - 影子倉庫 → src 22 條**遠端 22、本地殘留 0**，poster 1/1，`@font-face` **8/8**。
  - （2026-10-09 帳號界面上線後 src 由 20 → 22：新增的頭像 `<img>` 多出 2 條。）

- **C 素材逐像素**（2026-10-12 新增）：`tools/check_asset_lossless.py` 解碼上傳集的 WebP
  與 `site/assets/` 原檔逐像素比，**口徑是最大通道差必須為 0**（不設 PSNR 門檻）。
  它同時驗「上傳集有沒有漏／多」。現狀：**530 條映射 → 518 條逐像素相同、12 條原樣直傳
  （5 個字體 + 2 個 gif + 3 個 json + mp4/webm + 1 張無損反而更大的 jpg）、
  0 條有像素差異、0 條缺失**；相同那批 145.9 MB → 83.6 MB（57%）。
  這是回答「線上素材到底清不清楚」唯一可靠的辦法 —— 比 PSNR 更有意義，
  也比「看 `download_url` 的 md5」可靠（那條要應用身份，無 cookie 只會拿到登錄頁）。

**兩個環境坑**：
- Chrome 一定要給**唯一的 `--user-data-dir`**，否則新的 headless 會去附著本機常駐的
  chrome.exe、永遠不退出（表現成卡住→被 SIGTERM）。
- 原本想用 `--host-resolver-rules` 把 hostname 挪出閘門（`cneo.test` → 127.0.0.1），
  但本機 `HTTP(S)_PROXY` 有值、Chrome 會把 `cneo.test` 丟給代理 →
  `net::ERR_HTTP_RESPONSE_CODE_FAILURE`；加 `--no-proxy-server` 則會被沙箱掐掉。
  改用 `file://` + 影子倉庫最穩。

## 改完東西要重新發布的完整流程（2026-10-08 定版）

```bash
# 1) 素材（只有換圖／換字體才需要）
python tools/subset_display_fonts.py            # 只有換字體時；見硬約定 32
python tools/prep_miaoda_assets.py              # 續跑，不吃時間
python tools/miaoda_list.py                     # 由 manifest 生成 _list.tsv

# 2) 上傳（只有換素材才需要）
bash tools/miaoda_upload.sh --app-id app_17fmyhepege --conc 6
#    只補傳變動的幾條（快 10 倍，但要自己把 _urls_partial.tsv 併回 _urls.tsv）：
bash tools/miaoda_upload.sh --app-id app_17fmyhepege \
     --list _miaoda/upload/_list_new.tsv --out _miaoda/upload/_urls_partial.tsv --conc 2

# 3) 重建映射 + 免登入驗收
python tools/miaoda_build_map.py
python tools/check_miaoda_map.py

# 4) 同步進倉庫並發布
for d in css js pages; do cp -r "site/assets/$d/." "_miaoda/repo/assets/$d/"; done
cp site/index.html _miaoda/repo/index.html
cd _miaoda/repo && git add -A && git commit -m "..." \
  && git push origin refs/heads/sprint/default:refs/heads/sprint/default
# 回到專案根目錄：
lark-cli apps +release-create --app-id app_17fmyhepege --as user --format json
lark-cli apps +release-get --app-id app_17fmyhepege --release-id <id> --as user --format json
#   核對三條：status=finished / error_logs=[] / commit_id == 本地 HEAD
```

### 只改代碼、沒碰素材的短流程（2026-10-12 定版）

改了 `app.js` / `css` / `index.html` 而**沒換圖也沒換字體**時，第 1、2 步全跳過
（素材 object 沒變，`img-map.js` 也不會變），只跑：

```bash
python tools/check_miaoda_map.py                 # 發布前的門（本輪 494/494、22/22、@font-face 8/8）
diff -rq site/assets/css   _miaoda/repo/assets/css     # 先看清到底差異在哪，別盲推
diff -rq site/assets/js    _miaoda/repo/assets/js
diff -rq site/assets/pages _miaoda/repo/assets/pages
diff -q  site/index.html   _miaoda/repo/index.html
for d in css js pages; do cp -r "site/assets/$d/." "_miaoda/repo/assets/$d/"; done
cp site/index.html _miaoda/repo/index.html
cd _miaoda/repo && git add -A && git commit -F <訊息檔> \
  && git push origin refs/heads/sprint/default:refs/heads/sprint/default
cd - && lark-cli apps +release-create --app-id app_17fmyhepege --as user --format json
lark-cli apps +release-get --app-id app_17fmyhepege --release-id <id> --as user --format json
lark-cli apps +release-list --app-id app_17fmyhepege --as user --format json   # 確認本次是最新一條
```

**`+release-list` 與 `+release-get` 的分工**：`list` 只給 `release_id / status / created_at /
creator`，**沒有 `commit_id`**；要核對「這次發布對應哪個 commit」必須用 `get`。
想確認「我有沒有同步成功、最新一條是不是我這次」用 `list`（一次就能看到全歷史，
`has_more: false` 表示這就是全部）。`created_at` 是**毫秒**時戳。

`+release-create` 先回 `status: "publishing"`，要再 `+release-get` 輪詢到 `finished`
（本輪約 6~12 s）。**commit 訊息用 `-F <檔>`**：bash 裡 `-m $'...'` 之外的寫法容易把
`@`、`#` 之類吃進去（08 那次踩過）。

**`_urls.tsv` 只有 `--out` 指到它時才會被整檔覆寫** —— 增量上傳務必先
`cp _urls.tsv _urls_prev.tsv`，跑完再合併（同 key 以新為準、廢棄的字體檔要**主動刪條目**）。

## 字體：3.49 MB → 205 KB（2026-10-08）

平台規則明文「字體屬平台資源，不應提交 git」→ 字體走應用存儲、css 走倉庫。
原本兩個 display 字體是**未壓縮 TTF 直傳**（DingTalk 2.08 MB + Alimama 1.33 MB）。
`tools/subset_display_fonts.py` 按站點實際用字（1596 字）子集化 → 126 KB + 79 KB。
驗收：全站 34 頁前後逐像素比對 **33/34 完全一致**（剩下那頁差 1e-5）。
**坑見硬約定 32 / 33**（`--notdef-outline`、驗證要用站點字集）。

### 重傳字體的連鎖（2026-10-08 補記，漏了線上就是舊字）
**「改了本地字體」不等於「線上換了字」** —— 線上字體走應用存儲，本地 `site/assets/fonts/`
只是來源。而且**重傳會產生新的 object id，`download_url` 跟著變**（不是同 key 同地址）：
```
assets/fonts/SourceHanSansCN-400.woff2
  舊 …/bucket_aadky4mnlcgaw/1878454598004971.woff2
  新 …/bucket_aadky4mnlcgaw/1878464660032634.woff2
```
所以「換字體」的完整流程是：
1. `python tools/prep_miaoda_assets.py`（續跑，會把新字體直拷進上傳集；輸出會印「直拷 N」）；
2. 自建一份只含變動項的 list（`key <TAB> 上傳集內路徑`），
   `bash tools/miaoda_upload.sh --app-id … --list <清單> --out <局部 urls> --conc 2`；
3. **合併回 `_urls.tsv`** —— 先 `cp _urls.tsv _urls_prev.tsv`。
   **上传输出文件第二行开头可能带 BOM**（`\ufeff`），naive 按 `\t` 拆會把 BOM 併進 key、
   下一輪匹配不上 → 一律用 `encoding='utf-8-sig'` 讀、並 `assert` key 裡沒有 `\ufeff`；
4. `python tools/miaoda_build_map.py`（`img-map.js` 會被改 → **它是要提交的代碼**）；
5. `python tools/check_miaoda_map.py` 免登入驗收（現狀：覆蓋 494/494、遠端 22/22、`@font-face` 8/8）；
6. 再走下面的同步＋發布。

判定「本地字體是否已經上線」的快速法：`md5sum` 比 `site/assets/fonts/X.woff2`
與 `_miaoda/upload/assets/fonts/X.woff2` —— 不一致就是還沒同步進上傳集。

## 素材：q82 有損 → 無損（2026-10-12）

使用者回報「圖片壓縮得太厲害、有點糊」。成因、量測與三個坑見**硬約定 91**，
這裡只留操作要點：

```bash
python tools/prep_miaoda_assets.py    # 預設**無損**；模式指紋寫進 _miaoda/upload/_mode.json
                                      # 指紋一變自動全部重轉（否則續跑會沿用舊的有損產物，靜默不生效）
python tools/miaoda_list.py
bash tools/miaoda_upload.sh --app-id app_17fmyhepege --conc 6   # 530/530 成功
python tools/miaoda_build_map.py      # img-map.js 1059 條映射全指向新 object
python tools/check_miaoda_map.py      # 覆蓋 494/494、遠端 22/22、@font-face 8/8
```

體積：**155.3 MB → 90.1 MB**（無損，逐像素相同，反而比原 PNG 小 42%）；舊的 q82 是 23.6 MB。
配額 700 GiB，換無損後佔用仍僅 0.013% —— 這條線上不該用畫質換體積。

**想驗證「線上真的換了圖」不要用 curl 那條 `download_url`**：`/spark/app/.../storage/object/...`
需要**應用身份**，無 cookie 只會拿到 4 KB 的飛書登錄頁（四條 URL 全是 4 KB 且 md5 各不相同，
很容易誤判成「內容不一致」）。可靠辦法是比對 `img-map.js` **前後版本的 object id 更換率** ——
重傳必然產生新 id，100% 更換、且新 object 已逐像素驗過等於原檔，即可斷定線上生效。

## 兜底路線：離線單文件版（2026-10-12）

**存在的理由**：線上地址要**登錄**才打得開（`k_ec_000015` 那條線的結論），而「可見範圍」
CLI 改不了（40002），只能等使用者在後台點。在那之前，對外分享走這條：
**一個 HTML、零外部依賴、雙擊即開、可直接發給別人**。

⚠️ **這條路線與妙搭的「不許 base64 內聯」規則不衝突，因為它根本不進妙搭倉庫。**
`dist/` 已在 `.gitignore` 裡，**永遠不要**把它或任何 base64 版塞進 `_miaoda/repo/`
（那會違平台規則，且 122 MB 的單檔會把 clone/push 拖死）。

```bash
# 產物：dist/C-NEO-Design-Spec.html（2× 無損，122.2 MB）
python tools/build_bundle.py                      # 默認 2× 無損；掃引用 → 並行編碼 → 組裝
python tools/build_bundle.py --scale 1 --quality q90 --out dist/x.html   # 要小就降到 1× q90（40 MB）

# 驗收三件套（缺一不可）
python tools/bundle_check.py dist/C-NEO-Design-Spec.html            # 靜態體檢（10 項）
node tools/_probe/bundle_check.mjs file:///.../dist/C-NEO-Design-Spec.html _qa/bundle 9333   # 35 條路由逐條回歸
node tools/_probe/bundle_shot.mjs  file:///.../dist/C-NEO-Design-Spec.html _qa/bundle 9334   # 截圖為證
python tools/bundle_evidence.py                    # 與站點並排 + 差異熱力圖（交付圖）
```

**五檔定價**（被引用圖片原檔 145.9 MB；工具 `tools/bundle_size_probe.py` 全量重算）：

| 檔位 | 圖片 WebP | 單文件 |
|---|---|---|
| **2× 無損（交付）** | **83.8 MB** | **122 MB** |
| 2× q95 | 35.8 MB | 52 MB |
| 2× q90 | 26.9 MB | 40 MB |
| 1× 無損 | 37.2 MB | 54 MB |
| 1× q95 | 15.5 MB | 25 MB |

**為什麼取 2× 無損**：站點源圖全是 2× 超採樣（顯示寬 ÷ 源像素寬中位數 0.50×，全站無一張被拉大），
2× 屏正好 1:1 用上源像素；降到 1× 在 HiDPI 上會軟。而本項目的既有結論是
**「這條線上不該用畫質換體積」**（硬約定 91）—— 單文件是唯一真正在乎體積的場景，
但 122 MB 在微信/郵件裡仍可傳，就沒必要犧牲畫質。

**六個坑**（全部踩過）見**硬約定 92**；本次順帶修掉的站點自身 bug（`renderCompiled()` 回調
在資料已緩存時是同步的）見**硬約定 93**。

**驗收結論（本輪）**：靜態 10 項全 OK、35/35 路由零報錯、非內聯圖片 0、
首屏 5 場景錯幀 0、與站點原版 4 路由像素 **MAE ≤ 0.096**。

