"""读取字体文件的家族名/子家族名/字重，用于确定 CSS font-family 名称
用法: python fontname.py <字体文件路径...>
"""
import sys

from fontTools.ttLib import TTFont, TTCollection

NAMES = {1: "Family", 2: "Subfamily", 4: "Full", 6: "PostScript", 16: "TypoFamily", 17: "TypoSubfamily"}


def report(path):
    print("=" * 70)
    print(path)
    try:
        tt = TTFont(path, fontNumber=0, lazy=True)
    except Exception as e:  # noqa: BLE001
        print("  打开失败:", e)
        return
    name = tt["name"]
    for nid, label in NAMES.items():
        for rec in name.names:
            if rec.nameID == nid:
                try:
                    s = rec.toUnicode()
                except Exception:  # noqa: BLE001
                    continue
                print(f"  {label:>12} [{rec.platformID}/{rec.langID}]: {s}")
    os2 = tt.get("OS/2")
    if os2 is not None:
        print(f"  usWeightClass: {os2.usWeightClass}")
    head = tt.get("head")
    if head is not None:
        print(f"  unitsPerEm: {head.unitsPerEm}  macStyle: {head.macStyle}")
    tt.close()


def main():
    for p in sys.argv[1:]:
        if p.lower().endswith(".ttc"):
            c = TTCollection(p, lazy=True)
            print("=" * 70)
            print(f"{p}  (TTC, {len(c.fonts)} faces)")
            for i, f in enumerate(c.fonts):
                n = f["name"]
                fam = sub = ""
                for rec in n.names:
                    if rec.nameID == 1 and not fam:
                        fam = rec.toUnicode()
                    if rec.nameID == 2 and not sub:
                        sub = rec.toUnicode()
                print(f"  [{i}] {fam} / {sub}")
            c.close()
        else:
            report(p)


if __name__ == "__main__":
    main()
