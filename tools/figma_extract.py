"""
C-NEO Design (Figma) -> 结构化设计数据抽取
用法:
    set FIGMA_TOKEN=xxx   (或写入 .figma/token.txt)
    python figma_extract.py pages            # 只拉页面清单
    python figma_extract.py page <node_id>   # 拉某个页面的完整节点树
    python figma_extract.py vars             # 拉 design tokens / 变量
    python figma_extract.py styles           # 拉样式与组件清单
    python figma_extract.py images <page_node_id>   # 导出该页所有顶层画板 2x PNG
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

KEY = "QoYmyWTteqHcPVSeld0tXE"
ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
RAW = os.path.join(ROOT, ".figma", "raw")
API = "https://api.figma.com/v1"
os.makedirs(RAW, exist_ok=True)


def token():
    t = os.environ.get("FIGMA_TOKEN", "").strip()
    if not t:
        p = os.path.join(ROOT, ".figma", "token.txt")
        if os.path.exists(p):
            t = open(p, encoding="utf-8").read().strip()
    if not t:
        print("NO_TOKEN: 请设置 FIGMA_TOKEN 环境变量或写入 .figma/token.txt")
        sys.exit(2)
    return t


def api_get(path, params=None, retries=3):
    url = API + path
    if params:
        url += "?" + "&".join(f"{k}={urllib.parse.quote(str(v), safe=':,')}" for k, v in params.items())
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"X-Figma-Token": token(), "User-Agent": "cneo-extract/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read(400).decode("utf-8", "ignore")
            print(f"HTTP {e.code} on {path}: {body}")
            if e.code == 429:
                wait = 30 * (i + 1)
                print(f"  rate limited, sleep {wait}s")
                time.sleep(wait)
                continue
            raise
        except Exception as e:
            print(f"ERR try{i+1} {type(e).__name__}: {e}")
            time.sleep(5)
    raise SystemExit(f"FAILED: {path}")


def save(name, data):
    p = os.path.join(RAW, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print("SAVED", p, f"{os.path.getsize(p)/1024:.0f} KB")
    return p


def cmd_pages():
    d = api_get(f"/files/{KEY}", {"depth": 1})
    save("file_depth1.json", d)
    doc = d.get("document", {})
    print("\nFILE:", d.get("name"), "| lastModified", d.get("lastModified"), "| schema", d.get("schemaVersion"))
    print("TOP-LEVEL PAGES:", len(doc.get("children", [])))
    lines = ["# C-NEO Design 页面清单\n"]
    for p in doc.get("children", []):
        bb = p.get("absoluteBoundingBox") or {}
        n = len(p.get("children", []))
        print(f"  {p['id']:>10}  {p['name']}   frames={n}   {bb.get('width')}x{bb.get('height')} @({bb.get('x')},{bb.get('y')})")
        lines.append(f"- `{p['id']}` **{p['name']}** — 顶层画板 {n} 个，区域 {bb.get('width')}×{bb.get('height')}")
    st = d.get("styles", {})
    print("\nSTYLES:", len(st), "| COMPONENTS:", len(d.get("components", {})), "| COMPONENT SETS:", len(d.get("componentSets", {})))
    open(os.path.join(ROOT, ".figma", "inventory.md"), "w", encoding="utf-8").write("\n".join(lines))
    print("SAVED inventory.md")


def walk(node, out, depth=0, maxdepth=99):
    out.append(
        {
            "id": node.get("id"),
            "name": node.get("name"),
            "type": node.get("type"),
            "depth": depth,
            "bb": node.get("absoluteBoundingBox"),
            "visible": node.get("visible", True),
            "children": len(node.get("children", [])),
        }
    )
    if depth < maxdepth:
        for c in node.get("children", []):
            walk(c, out, depth + 1, maxdepth)


def cmd_page(node_id):
    d = api_get(f"/files/{KEY}/nodes", {"ids": node_id, "geometry": "paths"})
    save(f"node_{node_id.replace(':','-')}.json", d)
    nodes = d.get("nodes", {})
    for nid, wrap in nodes.items():
        doc = wrap.get("document", {})
        flat = []
        walk(doc, flat)
        print(f"\nNODE {nid} '{doc.get('name')}' total descendants: {len(flat)}")
        depth1 = [x for x in flat if x["depth"] == 1]
        print(f"顶层画板 {len(depth1)} 个:")
        for x in depth1[:200]:
            bb = x["bb"] or {}
            print(f"  {x['id']:>12}  {str(x['name'])[:44]:<46} {bb.get('width')}x{bb.get('height')}")
        save(f"flat_{node_id.replace(':','-')}.json", flat)


def cmd_vars():
    d = api_get(f"/files/{KEY}/variables/local")
    save("variables.json", d)
    meta = d.get("meta", {})
    cols = meta.get("variableCollections", {})
    vars_ = meta.get("variables", {})
    print(f"\n变量集合 {len(cols)} 个 / 变量 {len(vars_)} 个")
    for cid, c in cols.items():
        vs = [v for v in vars_.values() if v.get("variableCollectionId") == cid]
        print(f"  [{c.get('name')}] mode={[m['name'] for m in c.get('modes', [])]} 变量 {len(vs)}")
        for v in vs[:400]:
            vals = {m: v.get("valuesByMode", {}).get(m) for m in [m["modeId"] for m in c.get("modes", [])]}
            print(f"      {v.get('resolvedType'):<10} {v.get('name'):<44} {json.dumps(vals, ensure_ascii=False)[:130]}")


def cmd_styles():
    for ep, fn in [(f"/files/{KEY}/styles", "styles_meta.json"),
                   (f"/files/{KEY}/components", "components_meta.json"),
                   (f"/files/{KEY}/component_sets", "component_sets_meta.json")]:
        try:
            d = api_get(ep)
            save(fn, d)
            arr = d.get("meta", {})
            k = list(arr.keys())[0] if arr else None
            print(f"  {ep.split('/')[-1]}: {len(arr.get(k, [])) if k else 0} 项")
        except SystemExit as e:
            print("  skip", ep, e)


def cmd_images(page_node_id):
    """导出该页面下所有顶层画板为 2x PNG"""
    dn = api_get(f"/files/{KEY}/nodes", {"ids": page_node_id, "depth": 2})
    node = list(dn["nodes"].values())[0]["document"]
    frames = [c for c in node.get("children", []) if c.get("type") in ("FRAME", "COMPONENT", "COMPONENT_SET", "SECTION")]
    ids = [f["id"] for f in frames]
    print(f"待导出画板 {len(ids)} 个")
    outdir = os.path.join(ROOT, ".figma", "refs")
    os.makedirs(outdir, exist_ok=True)
    name_of = {f["id"]: f.get("name", f["id"]) for f in frames}
    done = 0
    for i in range(0, len(ids), 20):
        chunk = ids[i:i + 20]
        d = api_get(f"/images/{KEY}", {"ids": ",".join(chunk), "format": "png", "scale": 2})
        for nid, url in (d.get("images") or {}).items():
            if not url:
                print("  NO_URL", nid, name_of.get(nid))
                continue
            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(name_of.get(nid, nid)))[:60]
            p = os.path.join(outdir, f"{safe}__{nid.replace(':','-')}.png")
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "cneo-extract/1.0"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    open(p, "wb").write(r.read())
                done += 1
                print(f"  OK {done}/{len(ids)} {safe}")
            except Exception as e:
                print("  DL_ERR", nid, repr(e)[:120])
        time.sleep(0.5)
    print(f"完成 {done}/{len(ids)} -> {outdir}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        sys.exit(1)
    {"pages": cmd_pages, "vars": cmd_vars, "styles": cmd_styles}.get(a[0], lambda: None)()
    if a[0] == "page":
        cmd_page(a[1])
    elif a[0] == "images":
        cmd_images(a[1])
