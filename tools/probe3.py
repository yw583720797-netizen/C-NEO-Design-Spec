import json
import urllib.request
import urllib.error

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEY = "QoYmyWTteqHcPVSeld0tXE"
H = {"User-Agent": UA, "Accept": "application/json,text/html,*/*", "Referer": "https://embed.figma.com/"}

targets = [
    f"https://www.figma.com/api/files/{KEY}",
    f"https://www.figma.com/api/file/{KEY}",
    f"https://embed.figma.com/api/files/{KEY}",
    f"https://embed.figma.com/api/design/{KEY}",
    f"https://www.figma.com/file/{KEY}/file_bundle",
    f"https://www.figma.com/api/file/{KEY}/versions",
    f"https://www.figma.com/api/proto/{KEY}",
]

for t in targets:
    try:
        req = urllib.request.Request(t, headers=H)
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read(900).decode("utf-8", "ignore")
            print("OK", r.status, r.headers.get("Content-Type"), t)
            print("   ", body.replace("\n", " ")[:400])
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, t, "|", e.read(220).decode("utf-8", "ignore").replace("\n", " "))
    except Exception as e:
        print("ERR", t, repr(e)[:160])
    print("-" * 55)
