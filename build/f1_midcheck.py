"""中間の太さの点検: 当てはめた字を中間の太さで描き、輪郭の長さが両端の太さの間の直線より大きく膨らむ字を拾う。
ぎざつき（節がずれて輪郭が波打つ）があると、輪郭が長くなる。
使い方: python build/f1_midcheck.py <Variable ttf> <f0b.tsv> <出力.tsv> [山の比 既定1.12]"""
import sys
import numpy as np
import freetype
from fontTools.ttLib import TTFont
from scipy import ndimage

ttf, tsv, out = sys.argv[1:4]
HUMP = float(sys.argv[4]) if len(sys.argv) > 4 else 1.12
font = TTFont(ttf)
order = font.getGlyphOrder()
cmap = {v: k for k, v in font.getBestCmap().items()}
rows = [l.rstrip("\n").split("\t") for l in open(tsv)][1:]
names = [r[0] for r in rows if r[2] in ("fit", "hole", "cut+hole")]
# (両端, 中間...)。Regular(400)–Bold(700) と Bold(700)–ExtraBold(800) の二つの区間を見る
SEGS = [(400, 700, (475, 550, 625)), (700, 800, (725, 750, 775))]
face = freetype.Face(ttf)
face.set_pixel_sizes(0, 200)
K = np.ones((3, 3))

def perim(gid, w):
    face.set_var_design_coords([w])
    try:
        face.load_glyph(gid, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
    except freetype.FT_Exception:
        return None
    b = face.glyph.bitmap
    if b.width == 0:
        return None
    a = np.array(b.buffer, dtype=np.uint8).reshape(b.rows, b.pitch)[:, :b.width] > 127
    a = np.pad(a, 2)
    edge = a & ~ndimage.binary_erosion(a, structure=K)
    return int(edge.sum())

res = []
for n in names:
    if n not in order:
        continue
    gid = order.index(n)
    worst = (0, 0)
    for lo, hi, mids in SEGS:
        pl, ph = perim(gid, lo), perim(gid, hi)
        if not pl or not ph:
            continue
        for m in mids:
            pm = perim(gid, m)
            if not pm:
                continue
            exp = pl + (ph - pl) * (m - lo) / (hi - lo)
            r = pm / exp
            if r > worst[0]:
                worst = (r, m)
    if worst[0] > HUMP:
        res.append((worst[0], n, worst[1]))
res.sort(reverse=True)
with open(out, "w") as f:
    for r, n, m in res:
        f.write(f"{n}\t{chr(cmap[n]) if n in cmap else ''}\t{r:.3f}\t{m}\n")
print(len(names), "字を見て", len(res), "字が要確認")
