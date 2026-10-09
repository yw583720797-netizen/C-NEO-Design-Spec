# -*- coding: utf-8 -*-
"""比較兩份 `_qa/qa_report.json`（前 / 後），出逐頁改善表。

驗收任何「號稱更接近設計稿」的改動都用它 —— 比起只看平均值，逐頁 delta 才能
一眼看出「整體變好但某頁變差」的挹注。

用法:
  python tools/qa_cmp.py <before.json> <after.json> [--top 40]
"""
import io
import json
import sys


def load(p):
    return {r["tag"]: r for r in json.load(io.open(p, encoding="utf-8"))}


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    a = load(sys.argv[1])
    b = load(sys.argv[2])
    top = 40
    if "--top" in sys.argv:
        top = int(sys.argv[sys.argv.index("--top") + 1])
    tags = sorted(set(a) | set(b))
    print("%-12s %-28s %-28s %s" % ("tag", "before 均值/>32%", "after 均值/>32%", "Δ均值  Δ>32pp"))
    print("-" * 84)
    rows = []
    for t in tags:
        ra, rb = a.get(t), b.get(t)
        if not ra or not rb:
            print("%-12s %s" % (t, "只在一邊出現"))
            continue
        dm = rb["mean"] - ra["mean"]
        dp = rb["p32"] - ra["p32"]
        rows.append((dm, t, ra, rb, dp))
    rows.sort()
    for dm, t, ra, rb, dp in rows:
        flag = "  ← 改善" if dm < -0.005 else ("  ← 退步!" if dm > 0.005 else "")
        if abs(dm) > 0.005 or flag:
            print("%-12s %7.2f /%6.2f%%            %7.2f /%6.2f%%            %+6.2f  %+6.2f%s"
                  % (t, ra["mean"], ra["p32"], rb["mean"], rb["p32"], dm, dp, flag))
    both = [r for r in rows if r[2] and r[3]]
    if both:
        ma = sum(r[2]["mean"] for r in both) / len(both)
        mb = sum(r[3]["mean"] for r in both) / len(both)
        pa = sum(r[2]["p32"] for r in both) / len(both)
        pb = sum(r[3]["p32"] for r in both) / len(both)
        qa = sum(r[2]["p64"] for r in both) / len(both)
        qb = sum(r[3]["p64"] for r in both) / len(both)
        print("-" * 84)
        print("全站平均(%d 頁)  均值 %.4f -> %.4f (%+.2f%%)   >32 %.4f%% -> %.4f%%   >64 %.4f%% -> %.4f%%"
              % (len(both), ma, mb, 100.0 * (mb - ma) / ma, pa, pb, qa, qb))
        worse = [r[1] for r in rows if r[0] > 0.5]
        if worse:
            print("退步 >0.5 的頁面: %s" % " ".join(worse))
        else:
            print("沒有任何一頁退步超過 0.5。")


if __name__ == "__main__":
    main()
