"""取出 banner 背景「视频」节点的填充信息，并尝试拿到视频源。"""
import json
import os
import urllib.parse
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"
QA = os.path.join(ROOT, "_qa")
log = []


def p(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print(s)


def get(path, raw=False):
    req = urllib.request.Request("https://api.figma.com/v1" + path,
                                 headers={"X-Figma-Token": TOK})
    with urllib.request.urlopen(req, timeout=180) as r:
        b = r.read()
    return b if raw else json.loads(b.decode("utf-8"))


# 1) 本地 depth2 JSON 里找 2433:9045
s = open(os.path.join(ROOT, ".figma", "raw", "page_1054-552_d2.json"), encoding="utf-8").read()
i = s.find('"id": "2433:9045"')
p("--- local 2433:9045 ---")
p(s[max(0, i - 200): i + 900] if i >= 0 else "NOT FOUND locally")

# 2) 拉取节点
for ids in ("2433:9043", "2433:9045"):
    try:
        d = get("/nodes/" + urllib.parse.quote(KEY) + "?ids=" + urllib.parse.quote(ids) + "&geometry=paths")
        n = d["nodes"][ids]["document"]
        p("=" * 60)
        p("NODE", ids, n.get("name"), n.get("type"),
          (n.get("absoluteBoundingBox") or {}).get("width"), "x",
          (n.get("absoluteBoundingBox") or {}).get("height"))
        p("fills:", json.dumps(n.get("fills"), ensure_ascii=False)[:900])
        p("effects:", json.dumps(n.get("effects"), ensure_ascii=False)[:400])
        for c in n.get("children") or []:
            p("  child:", c.get("id"), c.get("name"), c.get("type"),
              json.dumps(c.get("fills"), ensure_ascii=False)[:400])
    except Exception as e:
        p("ERR nodes", ids, repr(e)[:200])

# 3) 视频端点
for ref in ("2433:9045",):
    pass
try:
    d = get("/nodes/" + urllib.parse.quote(KEY) + "?ids=2433%3A9045")
    txt = json.dumps(d, ensure_ascii=False)
    for kw in ("videoRef", "VIDEO", "videoThumbnail", "videoData"):
        p(f"local-json contains {kw}:", kw in txt)
except Exception as e:
    p("err", e)

open(os.path.join(QA, "video_node.txt"), "w", encoding="utf-8").write("\n".join(log))
