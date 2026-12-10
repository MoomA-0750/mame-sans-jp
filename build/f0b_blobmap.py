"""F0b: 崩れる区間を絵にする。1 字 3 行（3 つの区間）、左から 両側の原型の重ね（A 赤・B 青）、中間、はみ出し（赤）・抜け（青）。
使い方: python build/f0b_blobmap.py <masters.jsonl> <出力.png> <字の名前>..."""
import sys, json, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion
from f0b_run import render_points
from f0b_align import WEIGHTS
src, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
M = {}
for l in open(src):
    d = json.loads(l)
    if d['glyph'] in names: M[d['glyph']] = d['masters']
PX = 300
rows = []
for n in names:
    m = M[n]
    for wa, wb in zip(WEIGHTS, WEIGHTS[1:]):
        mid = [[[(p[0]+q[0])/2, (p[1]+q[1])/2, p[2], p[3]] for p, q in zip(c, d)] for c, d in zip(m[wa], m[wb])]
        A, B, I = render_points(m[wa], PX), render_points(m[wb], PX), render_points(mid, PX)
        r = max(1, round(PX/128))
        ex = I & ~binary_dilation(A | B, iterations=r)
        mi = ~I & binary_erosion(A & B, iterations=r)
        t1 = np.full((PX, PX, 3), 255, 'uint8'); t1[A] = (255, 150, 150); t1[B & ~A] = (150, 150, 255); t1[A & B] = (90, 90, 90)
        t2 = np.where(I, 0, 255).astype('uint8'); t2 = np.stack([t2]*3, -1)
        t3 = t2.copy(); t3[ex] = (255, 0, 0); t3[mi] = (0, 120, 255)
        row = np.concatenate([t1, t2, t3], 1)
        row[:, -1] = 0
        rows.append(row)
        print(n, wa, wb, int(ex.sum()+mi.sum()))
Image.fromarray(np.concatenate(rows, 0)).save(out)
