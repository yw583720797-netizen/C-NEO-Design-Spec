import json
import os

OUTDIR = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06\.figma"
meta = json.load(open(os.path.join(OUTDIR, "file_meta.json"), encoding="utf-8"))
cm = json.loads(meta["meta"]["client_meta"])
print(json.dumps(cm, ensure_ascii=False, indent=2)[:4000])
