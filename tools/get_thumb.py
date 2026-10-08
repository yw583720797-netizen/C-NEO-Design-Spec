import json
import os
import urllib.request

URL = "https://www.figma.com/file/QoYmyWTteqHcPVSeld0tXE/thumbnail?node-id=0-1&in-better-link-exp=true"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
OUT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma_thumbnail.png"

req = urllib.request.Request(URL, headers={"User-Agent": UA})
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        ctype = resp.headers.get("Content-Type")
        data = resp.read()
    print("STATUS ok CTYPE", ctype, "BYTES", len(data))
    with open(OUT, "wb") as f:
        f.write(data)
    print("SAVED", OUT)
except Exception as e:
    print("ERR", repr(e))
