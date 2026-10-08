import json
import os

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
d = json.load(open(os.path.join(ROOT, ".figma/raw/tree_1023-374.json"), encoding="utf-8"))
doc = list(d["nodes"].values())[0]["document"]

vecs, imgs, inter, vars_ = [], [], [], []


def w(n, path=""):
    p = path + "/" + str(n.get("name"))[:26]
    g = n.get("fillGeometry") or []
    sg = n.get("strokeGeometry") or []
    if n.get("type") == "VECTOR" and (g or sg):
        vecs.append((n, p))
    for f in n.get("fills") or []:
        if f.get("type") == "IMAGE":
            imgs.append((n, p, f.get("imageRef", "")[:20], f.get("scaleMode")))
    for it in n.get("interactions") or []:
        inter.append((p, n.get("id"), it))
    for k, v in (n.get("boundVariables") or {}).items():
        vars_.append((p, k, v))
    for c in n.get("children", []):
        w(c, p)


w(doc)
print(f"VECTOR with geometry: {len(vecs)}")
for n, p in vecs[:4]:
    bb = n.get("absoluteBoundingBox") or {}
    g = n.get("fillGeometry") or []
    seg = g[0].get("path", "") if g else ""
    print(f"  {p}")
    print(f"     {bb.get('width')}x{bb.get('height')}  winding={g[0].get('windingRule') if g else None}")
    print(f"     path[:260]={seg[:260]}")
    st = n.get("strokes") or []
    if st and n.get("strokeWeight"):
        sg2 = n.get("strokeGeometry") or []
        print(f"     strokeWeight={n.get('strokeWeight')} cap={n.get('strokeCap')} join={n.get('strokeJoin')} strokeGeo={len(sg2)}")

print(f"\nIMAGE fills: {len(imgs)}")
for n, p, ref, sm in imgs:
    bb = n.get("absoluteBoundingBox") or {}
    print(f"  {p}  {bb.get('width')}x{bb.get('height')} ref={ref} scale={sm} id={n.get('id')}")

print(f"\nINTERACTIONS: {len(inter)}")
for p, nid, it in inter[:30]:
    print(f"  {p} ({nid}) {json.dumps(it, ensure_ascii=False)[:150]}")

print(f"\nBOUND VARIABLES: {len(vars_)}")
for p, k, v in vars_[:10]:
    print(f"  {p} {k} -> {json.dumps(v, ensure_ascii=False)[:100]}")
