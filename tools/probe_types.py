"""导出代表性节点的原始结构，用于确定编译规则。

用法: python probe_types.py [tag]
"""
import json
import os
import sys

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
FRAMES = os.path.join(ROOT, ".figma", "raw", "frames")
RAW = os.path.join(ROOT, ".figma", "raw")


def load(tag):
    for base, pre in ((FRAMES, ""), (RAW, "tree_")):
        p = os.path.join(base, pre + tag + ".json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            return list(d["nodes"].values())[0]["document"]
    raise SystemExit("not found " + tag)


def collect(doc):
    out = {
        "vector_path": None, "vector_multi": None,
        "grad_radial": None, "grad_linear": None,
        "image_fill": None, "text_runs": None, "text_plain": None,
        "mask": None, "shadow": None, "blur": None, "bgblur": None,
        "ellipse_arc": None, "group": None,
    }

    def walk(n):
        t = n.get("type")
        if t == "VECTOR" and out["vector_path"] is None:
            out["vector_path"] = n
        if t == "VECTOR" and len(n.get("fillGeometry") or []) > 1 and out["vector_multi"] is None:
            out["vector_multi"] = n
        for f in n.get("fills") or []:
            if not isinstance(f, dict):
                continue
            if f.get("type") == "GRADIENT_RADIAL" and out["grad_radial"] is None:
                out["grad_radial"] = {"name": n.get("name"), "bb": n.get("absoluteBoundingBox"), "fill": f}
            if f.get("type") == "GRADIENT_LINEAR" and out["grad_linear"] is None:
                out["grad_linear"] = {"name": n.get("name"), "bb": n.get("absoluteBoundingBox"), "fill": f}
            if f.get("type") == "IMAGE" and out["image_fill"] is None:
                out["image_fill"] = {"name": n.get("name"), "bb": n.get("absoluteBoundingBox"), "fill": f}
        for e in n.get("effects") or []:
            if e.get("type") == "DROP_SHADOW" and out["shadow"] is None:
                out["shadow"] = {"name": n.get("name"), "effect": e}
            if e.get("type") == "LAYER_BLUR" and out["blur"] is None:
                out["blur"] = {"name": n.get("name"), "effect": e}
            if e.get("type") == "BACKGROUND_BLUR" and out["bgblur"] is None:
                out["bgblur"] = {"name": n.get("name"), "effect": e}
        if t == "TEXT":
            if n.get("styleOverrideTable") and out["text_runs"] is None:
                out["text_runs"] = n
            elif out["text_plain"] is None:
                out["text_plain"] = n
        if n.get("isMask") and out["mask"] is None:
            out["mask"] = n
        if t == "ELLIPSE" and out["ellipse_arc"] is None:
            out["ellipse_arc"] = n
        if t == "GROUP" and out["group"] is None:
            out["group"] = {"name": n.get("name"), "bb": n.get("absoluteBoundingBox"),
                            "keys": sorted(n.keys())}
        for c in n.get("children", []):
            walk(c)

    walk(doc)
    return out


def main():
    tags = sys.argv[1:] or ["1023-374"]
    lines = []
    for tag in tags:
        doc = load(tag)
        d = collect(doc)
        lines.append("################ %s ################" % tag)
        for k in ["vector_path", "vector_multi", "grad_radial", "grad_linear",
                  "image_fill", "text_runs", "text_plain", "mask", "shadow",
                  "blur", "bgblur", "ellipse_arc", "group"]:
            v = d.get(k)
            lines.append("\n===== %s =====" % k)
            if v is None:
                lines.append("  (none)")
                continue
            try:
                s = json.dumps(v, ensure_ascii=False, indent=1)
            except Exception:
                s = repr(v)
            if len(s) > 3600:
                s = s[:3600] + "\n  ...(截断)"
            lines.append(s)
    txt = "\n".join(lines)
    p = os.path.join(ROOT, "_qa", "probe_types.txt")
    open(p, "w", encoding="utf-8").write(txt)
    print("->", p, len(txt), "chars")


if __name__ == "__main__":
    main()
