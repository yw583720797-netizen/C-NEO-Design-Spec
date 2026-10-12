# 交付产物归档 · deliverables/

这里放**历次调查中 `present_files` 交付过的证据图**（36 张图，目录合计 9.7 MB）。
目录会被 git 追踪 —— 以前它们住在 `_qa/`（被 gitignore），2026-10-09 一次清理误删了 30 个，
只能靠 `~/.workbuddy/blobs/` 的副本按「同字节数唯一命中」捞回 28 个，所以搬到这里根治。

| 主题 | 文件 | 体积 | 首次交付 | 内容 |
|---|---|---|---|---|
| 交互 | `hover_before_after.png` | 355 KB | 09-22 09:18 | hover 态前后对比 |
| 分页 | `pager_evidence.png` | 33 KB | 09-22 11:52 | 分页器证据 |
| 分页 | `pager_hover.png` | 126 KB | 09-22 11:51 | 分页器 hover 态 |
| 动效 | `banner_motion_speed.png` | 455 KB | 10-09 10:32 | banner 动效速度诊断：全画面最大差异 2.2%，峰值 11~17 px/s |
| 动效 | `motion_cards_design.png` | 33 KB | 09-22 08:55 | 稿中动效卡片 |
| 动效 | `motion_live_cards.png` | 30 KB | 09-22 09:03 | 实装动效卡片 |
| 图标 | `frame_icon_sat_sim.png` | 99 KB | 10-08 15:32 | 图标饱和度模拟 |
| 字体 | `font_subset_before_after.png` | 17 KB | 10-08 14:50 | 字体子集化前后（display 6 字） |
| 定位 | `absfix_2-2_zoom.png` | 53 KB | 10-08 17:14 | absolute 定位修复放大对照 · 画板 2-2 |
| 定位 | `absfix_final_evidence.png` | 215 KB | 10-08 17:14 | absolute 定位修复最终证据（ABSOLUTE 子节点不参与 auto-layout 排队） |
| 导航 | `nav_active_ab.png` | 116 KB | 10-08 12:00 | 导航激活态 A/B 对比 |
| 导航 | `nav_glow_compare.png` | 416 KB | 10-08 11:43 | 侧栏柔光 --nav-glow（Figma LAYER_BLUR 不能用 box-shadow 代替） |
| 导航 | `nav_tree_fix.png` | 155 KB | 10-09 09:18 | 侧栏二级菜单树线修复：每段竖线上伸 30px 接上一段，占空比 48%→99% |
| 导航 | `spy_evidence.png` | 230 KB | 10-08 11:18 | scroll spy 章节高亮证据 |
| 形状 | `corner_smoothing_sheet.png` | 31 KB | 10-08 16:01 | 圆角平滑对照 |
| 文字 | `stylefix_2597_compare.png` | 480 KB | 10-08 15:38 | 2597 样式修复对比 |
| 文字 | `text_residual_sheet.png` | 1.10 MB | 10-08 15:58 | 文字残差总表：16/400 一组占正文页总差 51~62% |
| 残差 | `ba_1358-1091_list.png` | 372 KB | 10-08 15:20 | before/after 清单 · 画板 1358-1091 |
| 残差 | `ba_2-2_list.png` | 223 KB | 10-08 15:19 | before/after 清单 · 画板 2-2 |
| 残差 | `hotspot_1080-282.png` | 962 KB | 10-08 16:28 | 残差热点定位 · 画板 1080-282 |
| 版式 | `detail_gaps_evidence.png` | 444 KB | 10-08 16:15 | 细节缺口清单证据 |
| 版式 | `duptop_2-2_compare.png` | 56 KB | 10-08 15:49 | 顶栏重复问题对比 |
| 视口 | `scrolled2.png` | 284 KB | 09-20 17:09 | 滚动后视口截图 |
| 视口 | `width_1440.png` | 450 KB | 09-20 17:13 | 1440 宽视口截图 |
| 账号 | `account_ui.png` | 434 KB | 10-09 14:27 | 切换账号界面四态合图（顶栏默认 / 下拉面板 / 切换后 / #-account 独立页） |
| 账号 | `acct_page.png` | 179 KB | 10-09 10:40 | #/account 独立页（--page-h 1180px） |
| 路由 | `route_error_bad.png` | 78 KB | 10-08 14:50 | 路由异常态记录 |
| 颜色 | `color_fix_evidence.png` | 222 KB | 09-22 09:47 | 颜色系统修复证据 |
| 发布 | `miaoda_page_error_diagnosis.png` | 295 KB | 10-09 15:31 | 妙搭线上页报错 `k_ec_000015` 诊断对照：token 能否解析决定返回 302 还是该错误；服务端六项核验 |
| banner | `banner_firstpaint_wrong_vs_right.png` | 719 KB | 10-10 14:52 | 换页/首屏「先显示错的 banner」取证：同一条 `#/722-813`，禁用 JS 时是「颜色系统」、JS 跑完才是「框架」 |
| banner | `banner_首帧与切页_修复验证.png` | 185 KB | 10-12 09:21 | **修复验证**：两个独立成因 + 五个首开场景错帧全为 0 + 换路由四个元素同一时刻就绪 |
| 素材 | `素材画质_q82对比无损_局部放大.png` | 130 KB | 10-12 09:21 | 线上素材 q82 有损 vs 无损 WebP：中文小字笔画被块状量化脏化的 3× 放大对照 + 体积/PSNR 数据 |
| 离线版 | `離線單文件版_產物與原站像素對比.png` | 224 KB | 10-12 11:00 | 打包产物（`file://`，素材走 `data:` URI）vs 站点原版同路由同视口并排 + 差异热力图（×12）+ 四路由逐像素统计（MAE ≤ 0.096） |
| 离线版 | `離線單文件版_打包規格與驗收.png` | 116 KB | 10-12 11:00 | 五档画质/体积定价表（本次交付 2× 无损 122 MB）+ 七项验收全绿 + 顺带修掉的站点 bug |
| banner | `banner換頁過渡_逐幀.png` | 376 KB | 10-12 12:05 | 切页过渡逐帧胶片条（切页前 / 过渡中 4 帧 / 过渡后）+ 标题行 1.8× 放大对照：修复前是整块硬切，修复后标题由 7px 下方浮起并淡入 |
| banner | `banner切視頻頁_露白修復.png` | 77 KB | 10-12 12:05 | 切到有视频动效层的 12 页时 banner 露出白底的成因，修复前 / 修复后时序对比（露白 17ms → 0ms）|

## 这里不放什么

- **工具读写固定路径的产物**（留在 `_qa/`）：`qa_report.json` / `qa_report.txt`（`qa_all.py` 的基准输出）、
  `blocks/`（`block_diag.py` 的输出契约）。挪了工具就跑不动。
- **站点运行时素材**：`site/assets/`（152 MB，1:1 站点的图片与字体）。
- **设计基准**：`.figma/raw/frames`（编译源）、`.figma/refs/pages`（1:1 比对基准）、`.figma/shots/p_<tag>.png`（诊断基准）。
- **`_recovered_from_blobs.json`**：2026-10-09 从 blob 副本库还原这批图时的清单（含 sha256 前缀），留作溯源。

## 规矩

1. **凡是 `present_files` 交付过的文件，一律不准删**（清理前先跑 `python tools/artifact_guard.py`）。
2. 新的交付物直接写到 `deliverables/`，不要再往 `_qa/` 里丢。
3. 命名保持 `<主题>_<画板或场景>_<用途>.png`，`ls` 排序后同主题天然聚在一起。
