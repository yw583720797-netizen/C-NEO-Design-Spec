import json
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
KEY = "QoYmyWTteqHcPVSeld0tXE"
OUT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma\file_meta.json"

req = urllib.request.Request(f"https://www.figma.com/api/files/{KEY}", headers={"User-Agent": UA})
with urllib.request.urlopen(req, timeout=25) as r:
    data = json.loads(r.read().decode("utf-8"))

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

def walk(o, path="", depth=0):
    if depth > 4:
        return
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                walk(v, path + "/" + k, depth + 1)
            else:
                s = str(v)
                print(("  " * depth) + f"{path}/{k} = {s[:160]}")
    elif isinstance(o, list):
        print(("  " * depth) + f"{path}[] len={len(o)}")
        if o:
            walk(o[0], path + "[0]", depth + 1)

walk(data)
