# -*- coding: utf-8 -*-
"""站点用字集合 —— 字体子集化与覆盖校验的**唯一来源**。

以前这套逻辑在 subset_font.py 和 check_font_coverage.py 里各写了一份，
两份还不一样，于是互相打架、各自都发现不了问题：

  · subset_font 用 `c.isprintable()` 过滤 —— **U+00A0(NBSP) 不算 printable**，
    被静默丢掉。而站点里 `1.\\xa0模型交付` 这种写法有 144 处，
    浏览器取不到 NBSP 就回退到系统字体量宽度，整行宽度偏掉、折行位置跟着变，
    正文少一到两行。覆盖检查用同一套过滤，所以也看不见。
  · subset_font 直接读文件原始文本，**不解 `\\uXXXX` 转义**；
    覆盖检查解转义。于是 `∗`(U+2217) 这种以转义写在 .js 里的字符，
    检查报「缺」、子集却压根没试着收进去。

现在的规则：只排除真正的控制字符（C0 + DEL + C1），其余一律保留。
"""
import glob
import os
import re

# C0(0x00-0x1F) + DEL(0x7F) + C1(0x80-0x9F)。
# 注意上界取 0xA0 的**开区间**：U+00A0 NBSP 必须留下。
_CTRL = {chr(i) for i in range(0x00, 0x20)} | {chr(0x7F)} | {chr(i) for i in range(0x80, 0xA0)}

_ESC = re.compile(r"\\u([0-9a-fA-F]{4})")

# 稿面/樣式表裡出現頻率高的標點與符號，作為子集化的**錦上添花**。
# 注意它不參與「覆蓋判定」——這裡有些符號（✔✕✗‣ 等）思源黑體 CN 本來就沒有，
# 拿它去算缺口會永遠報錯。判定只看站點真實用字（collect）。
EXTRA = (
    "　、。〃々「」『』（）〔〕【】《》〈〉—–…‥·※！＂＃＄％＆＇＊＋，－．／"
    "０１２３４５６７８９：；＜＝＞？＠ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
    "［＼］＾＿｀ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ｛｜｝～"
    "•‣▪◦→←↑↓↔✓✔✕✗×＋－％‰°©®™’‘“”…∗≤≥∞"
    "\u00a0\u2028\u2029"
)


def unescape(s):
    """把 \\uXXXX 还原成真字符（页面数据里的非 ASCII 有相当一部分是这么存的）。"""
    return _ESC.sub(lambda m: chr(int(m.group(1), 16)), s)


def collect(site_dir, patterns=("**/*.html", "**/*.js", "**/*.css")):
    """**站點真實用字**。覆蓋判定以它為準，不含 EXTRA。"""
    chars = set()
    files = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(site_dir, pat), recursive=True))
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            chars.update(unescape(fh.read()))
    chars.update(chr(i) for i in range(0x20, 0x7F))     # ASCII 可見
    return {c for c in chars if c not in _CTRL}


def subset_chars(site_dir):
    """子集化用字集 = 站點真實用字 + EXTRA（源字體沒有的字，fontTools 會自動略過）。"""
    return collect(site_dir) | {c for c in EXTRA if c not in _CTRL}


def text(site_dir):
    return "".join(sorted(collect(site_dir)))
