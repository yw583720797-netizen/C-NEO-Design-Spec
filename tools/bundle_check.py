#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""單文件打包產物的**靜態體檢**（純字串掃描，秒級）。

體檢項（任一不過就以非 0 退出）：
  1. 骨架裡不存在 src/href="assets/…"（＝還有沒內聯的本地檔引用）
  2. 骨架裡不存在 http(s):// 的 src/href（＝還有外部依賴）
  3. 骨架裡不存在 <link>（CSS 都應已變 <style>）
  4. 沒有 U+FFFD 替換符（編碼沒壞）
  5. 至少有一個 <style> 與預期數量的 <script>
  6. 頁面 JS 全部預載（window.CNEO_PAGES 的鍵數 = 頁面檔數）
  7. 體積構成：base64 佔比 / 骨架佔比

「骨架」＝ 剝掉 <script> 內容後的 HTML。**必須剝**，否則腳本裡本來就該存在的
`assets/fig/…` 與 `'…src="assets/img/logo-mark.png"'` 會讓計數虛高。

  python tools/bundle_check.py dist/C-NEO-Design-Spec.html
"""
import os
import re
import sys

SCRIPT_RE = re.compile(r"<script[^>]*>[\s\S]*?</script>", re.I)
DATA_RE = re.compile(r"data:[a-zA-Z0-9/+.\-]+;base64,([A-Za-z0-9+/=]+)")


def main():
    if len(sys.argv) < 2:
        print("用法: python tools/bundle_check.py <bundle.html>")
        return 2
    p = sys.argv[1]
    if not os.path.exists(p):
        print("找不到 %s" % p)
        return 2
    s = open(p, encoding="utf-8").read()
    size = os.path.getsize(p)
    fails = []

    scripts = SCRIPT_RE.findall(s)
    skeleton = SCRIPT_RE.sub("", s)

    # 前綴用 (?<![\w-]) 是為了避開 `data-src="assets/css/…"` —— 那是我們自己標來源用的
    # data 屬性，不是真的要載入。
    n_assets_src = len(re.findall(r'(?<![\w-])src="assets/', skeleton))
    n_assets_href = len(re.findall(r'(?<![\w-])href="assets/', skeleton))
    n_http_src = len(re.findall(r'(?<![\w-])src="https?://', skeleton))
    n_http_href = len(re.findall(r'(?<![\w-])href="https?://', skeleton))
    n_link = len(re.findall(r"<link\b", skeleton, re.I))
    n_fffd = s.count("\ufffd")
    n_style = len(re.findall(r"<style\b", skeleton, re.I))

    print("產物 %s" % p)
    print("  體積 %.1f MB（字元 %.1f M）" % (size / 1e6, len(s) / 1e6))
    print()

    def chk(label, ok, detail=""):
        print("  [%s] %-42s %s" % ("OK " if ok else "FAIL", label, detail))
        if not ok:
            fails.append(label)

    chk('骨架無 src="assets/…"', n_assets_src == 0, "命中 %d" % n_assets_src)
    chk('骨架無 href="assets/…"', n_assets_href == 0, "命中 %d" % n_assets_href)
    chk("骨架無外部 src（http/https）", n_http_src == 0, "命中 %d" % n_http_src)
    chk("骨架無外部 href（http/https）", n_http_href == 0, "命中 %d" % n_http_href)
    chk("骨架無 <link>（CSS 已內聯）", n_link == 0, "命中 %d" % n_link)
    chk("無 U+FFFD 替換符", n_fffd == 0, "命中 %d" % n_fffd)
    chk("有 <style> 區塊", n_style >= 2, "%d 個" % n_style)
    chk("有 <script> 區塊", len(scripts) >= 5, "%d 個" % len(scripts))

    # 頁面預載：數 CNEO_PAGES["tag"] 的定義次數
    n_pages = len(set(re.findall(r'CNEO_PAGES\["([^"]+)"\]\s*=', "".join(scripts))))
    chk("頁面 JS 全預載（34 頁）", n_pages >= 34, "%d 頁" % n_pages)

    # 映射池
    n_uris = 0
    m = re.search(r"var A\s*=\s*\[", "".join(scripts))
    if m:
        seg = "".join(scripts)[m.end():]
        n_uris = seg.count('"data:')
    chk("有 data URI 池", n_uris > 0, "%d 條" % n_uris)

    # 體積構成
    b64 = sum(len(mm.group(1)) for mm in DATA_RE.finditer(s))
    print()
    print("  體積構成：base64 %.1f MB（%.0f%%）／其餘（骨架+腳本）%.1f MB"
          % (b64 / 1e6, 100.0 * b64 / len(s), (len(s) - b64) / 1e6))
    print("  data: URI 出現 %d 處；<script> %d 塊；<style> %d 塊"
          % (len(DATA_RE.findall(s)), len(scripts), n_style))

    print()
    if fails:
        print("✗ 未通過 %d 項：%s" % (len(fails), "、".join(fails)))
        return 1
    print("✓ 靜態體檢全部通過")
    return 0


if __name__ == "__main__":
    sys.exit(main())
