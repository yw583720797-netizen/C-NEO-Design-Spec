"""1) 对比新旧 banner 背景图是否同一张；2) 采样顶部菜单文字/指示条颜色（参考图 vs 当前渲染）。"""
import os
import numpy as np
from PIL import Image

ROOT = r"C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
QA = os.path.join(ROOT, "_qa")
log = []


def norm(p, size=(1920, 564)):
    return Image.open(p).convert("RGB").resize(size, Image.LANCZOS)


a = norm(os.path.join(ROOT, "site", "assets", "img", "banner-bg.png"))
b = norm(os.path.join(QA, "layer_2433_9044.png"))
d = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16))
log.append(f"old bg vs new bg: meanDiff={d.mean():.2f} >32={100*(d.max(2)>32).mean():.2f}%")

w = Image.open(os.path.join(QA, "layer_2433_9047.png")).convert("RGBA")
log.append(f"wave layer: {w.size} {w.mode}")
wa = np.asarray(w)
alpha = wa[:, :, 3]
log.append(f"  alpha min/mean/max={alpha.min()}/{alpha.mean():.0f}/{alpha.max()}")
rgb = wa[:, :, :3].reshape(-1, 3)
log.append(f"  mean rgb={rgb.mean(0).round(0)}")
# 各 1/6 高度的平均色，看是否有渐变
h = wa.shape[0]
for i in range(6):
    seg = wa[i * h // 6:(i + 1) * h // 6]
    log.append(f"  band{i}: mean={seg[:,:,:3].reshape(-1,3).mean(0).round(0)} alpha={seg[:,:,3].mean():.0f}")

g = Image.open(os.path.join(QA, "layer_2433_9048.png")).convert("RGBA")
log.append(f"gradient layer 897: {g.size} alpha mean={np.asarray(g)[:,:,3].mean():.0f}")

# ---- 顶部菜单颜色 ----
ref = Image.open(os.path.join(ROOT, ".figma", "refs", "7颜色系统__1023-374@2x.png")).convert("RGB")
S = ref.size[0] / 1920.0
log.append(f"ref {ref.size} S={S:.5f}")
ref1 = ref.resize((1920, 6860), Image.LANCZOS)
cur = Image.open(os.path.join(ROOT, ".figma", "shots", "render.png")).convert("RGB")
log.append(f"cur {cur.size}")


def darkest(im, box):
    x0, y0, x1, y1 = box
    a2 = np.asarray(im.crop(box), np.int16)
    lum = a2.sum(2)
    idx = np.unravel_index(np.argmin(lum), lum.shape)
    return tuple(int(v) for v in a2[idx]), (x0 + idx[1], y0 + idx[0])


for label, box in (("設計", (975, 36, 1022, 68)), ("模式", (1115, 36, 1162, 68)),
                   ("組件", (1255, 36, 1302, 68)), ("資源", (1395, 36, 1442, 68))):
    r, rp = darkest(ref1, box)
    c, cp = darkest(cur, box)
    log.append(f"{label}: ref=#{r[0]:02X}{r[1]:02X}{r[2]:02X}@{rp}   cur=#{c[0]:02X}{c[1]:02X}{c[2]:02X}@{cp}")

# 指示条区域（tab 底部）
for label, box in [("下划线区 設計", (940, 74, 1060, 88))]:
    r = np.asarray(ref1.crop(box), np.int16)
    c = np.asarray(cur.crop(box), np.int16)
    rr, cc = r.reshape(-1, 3), c.reshape(-1, 3)
    log.append(f"{label}: ref darkest=#{rr[rr.sum(1).argmin()][0]:02X}{rr[rr.sum(1).argmin()][1]:02X}{rr[rr.sum(1).argmin()][2]:02X} "
               f"cur darkest=#{cc[cc.sum(1).argmin()][0]:02X}{cc[cc.sum(1).argmin()][1]:02X}{cc[cc.sum(1).argmin()][2]:02X} "
               f"ref mean={rr.mean(0).round(0)} cur mean={cc.mean(0).round(0)}")

# 搜索框 placeholder
for label, box in [("placeholder", (639, 38, 800, 66))]:
    r = np.asarray(ref1.crop(box), np.int16)
    c = np.asarray(cur.crop(box), np.int16)
    rr, cc = r.reshape(-1, 3), c.reshape(-1, 3)
    log.append(f"{label}: ref ink={100*(rr.max(1)<170).mean():.2f}%  cur ink={100*(cc.max(1)<170).mean():.2f}%")
    log.append(f"   ref darkest=#{rr[rr.sum(1).argmin()][0]:02X}{rr[rr.sum(1).argmin()][1]:02X}{rr[rr.sum(1).argmin()][2]:02X}"
               f"  cur darkest=#{cc[cc.sum(1).argmin()][0]:02X}{cc[cc.sum(1).argmin()][1]:02X}{cc[cc.sum(1).argmin()][2]:02X}")

open(os.path.join(QA, "banner_color_check.txt"), "w", encoding="utf-8").write("\n".join(log))
print("\n".join(log))
