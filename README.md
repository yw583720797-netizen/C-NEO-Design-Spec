# C-NEO Design 设计规范 · 1:1 HTML 还原站

把 Figma 文件「C-NEO Design」按 1:1 还原成原生 HTML / CSS / JS 的多页静态站：
34 个画板 + 1 个 `#/account` 账号页，hash 路由 `#/<画板 tag>`，无框架、无运行时依赖。

**在线站（GitHub Pages）**：<https://yw583720797-netizen.github.io/C-NEO-Design-Spec/>

> Pages 站由 `gh-pages` 分支提供（`site/` 的完整快照，含 `assets/fig/` 素材，已摘掉 `img-map.js`）；
> `main` 是源码分支。改完 `site/` 后重建：`python tools/ghpages_publish.py`

## 目录

| 目录 | 内容 |
| --- | --- |
| `site/` | 站点本体：`index.html` + `assets/{css,js,pages}`（页面数据已预编译） |
| `tools/` | 构建 / 导出 / 验收工具（Figma 导出、页面编译、QA 截图比对、单文件打包） |
| `deliverables/` | 交付证据图（像素对比、探针输出、画质对照） |
| `.workbuddy/memory/` | 项目约定（`CONVENTIONS.md`）、工具链（`TOOLCHAIN.md`）、决策日志 |

## 为什么 clone 下来缺图？

`site/assets/fig/`（约 145 MB 的 Figma 素材）不入库 —— 可由 `tools/export_images.py` 重新导出
（需要 `.figma/token.txt`，该凭据不入库）。`dist/` 下的离线单文件版同理，可
`python tools/build_bundle.py --scale 2` 重新生成。

## 本地查看

```sh
python -m http.server 8801 --directory site
# 打开 http://127.0.0.1:8801/
```

缺 `site/assets/fig/` 时文字、版面与交互仍在，图片为空。
