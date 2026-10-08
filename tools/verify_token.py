import json
import os
import urllib.error
import urllib.request

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
TOK = open(os.path.join(ROOT, ".figma", "token.txt"), encoding="utf-8").read().strip()
KEY = "QoYmyWTteqHcPVSeld0tXE"

print("token prefix:", TOK[:5], "len", len(TOK))


def get(path):
    req = urllib.request.Request("https://api.figma.com/v1" + path, headers={"X-Figma-Token": TOK})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, e.read(300).decode("utf-8", "ignore")
    except Exception as e:
        return None, repr(e)


st, me = get("/me")
print("GET /me ->", st)
if isinstance(me, dict):
    print("   user:", me.get("email"), "| handle:", me.get("handle"), "| id:", me.get("id"))
else:
    print("   ", me)

st, f = get(f"/files/{KEY}?depth=1")
print("GET /files ->", st)
if isinstance(f, dict):
    doc = f.get("document", {})
    print("   name:", f.get("name"), "| lastModified:", f.get("lastModified"), "| schema:", f.get("schemaVersion"))
    print("   pages:", len(doc.get("children", [])), "| styles:", len(f.get("styles", {})), "| components:", len(f.get("components", {})))
else:
    print("   ", f)
