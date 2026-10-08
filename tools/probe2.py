import json
import urllib.request
import urllib.error

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEY = "QoYmyWTteqHcPVSeld0tXE"

targets = [
    f"https://www.figma.com/api/oembed?url=https%3A%2F%2Fwww.figma.com%2Fdesign%2F{KEY}%2FC-NEO-Design",
    f"https://api.figma.com/v1/files/{KEY}",
    f"https://www.figma.com/file/{KEY}/C-NEO-Design",
]

for t in targets:
    try:
        req = urllib.request.Request(t, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(1200).decode("utf-8", "ignore")
            print("OK", r.status, t)
            print("   HEADERS:", dict(list(r.headers.items())[:6]))
            print("   BODY:", body.replace("\n", " ")[:600])
    except urllib.error.HTTPError as e:
        print("HTTPERR", e.code, t)
        print("   BODY:", e.read(500).decode("utf-8", "ignore").replace("\n", " "))
    except Exception as e:
        print("ERR", repr(e), t)
    print("-" * 60)
