import json
import re
import sys
import urllib.request

URL = "https://www.figma.com/design/QoYmyWTteqHcPVSeld0tXE/C-NEO-Design?node-id=0-1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        status = resp.status
        html = resp.read().decode("utf-8", "ignore")
except Exception as e:  # noqa
    print("ERR", repr(e))
    sys.exit(0)

print("STATUS", status, "LEN", len(html))
for pat in [r"<title>([^<]*)</title>", r'<meta[^>]*property="(og:[^"]*)"[^>]*content="([^"]*)"', r'<meta[^>]*name="(twitter:[^"]*)"[^>]*content="([^"]*)"']:
    for m in re.findall(pat, html):
        print("META", m)

# look for signs of auth wall / file id echo
for key in ["login", "Sign in", "file_key", "QoYmyWTteqHcPVSeld0tXE", "initialState", "Not found", "does not exist"]:
    print("HAS", key, key in html)

with open(r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma_probe.html", "w", encoding="utf-8") as f:
    f.write(html)
print("SAVED")
