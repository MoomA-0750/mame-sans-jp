"""F0b: 原型の中の白い傷（元では画の内側なのに、原型では白い画素）を数える。

使い方: python build/f0b_holes.py <UFO のフォルダ> <masters.jsonl> <f0b.tsv> [--all]
既定は当てはめた字（f0b.tsv の fit が空でない字）だけ。--all で全字。出力: 字・太さ・傷の画素の数（多い順、1 以上）
原型の白い塊（つながった白い画素）のうち、元では 8 割以上が黒い所にある塊（= 元に無い白い点・すき間）の画素を数える。
縁から食い込む欠けも、元の外の白とつながらなければ数える（512 画素/em）
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from scipy.ndimage import label

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import render_points  # noqa: E402

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
src, mpath, tsv = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
rows = [l.split("\t") for l in tsv.read_text().splitlines()]
head = rows[0]
fit = {r[0]: r[head.index("fit")] for r in rows[1:]}
want = None if "--all" in sys.argv else {g for g, f in fit.items() if f}
fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
out = []
for line in open(mpath):
    d = json.loads(line)
    g = d["glyph"]
    if want is not None and g not in want:
        continue
    for w in WEIGHTS:
        orig = [[(p.x, p.y, p.type, p.smooth) for p in c] for c in fonts[w][g].contours]
        a = render_points(orig, px=512)
        b = render_points(d["masters"][w], px=512)
        lab, k = label(~b)
        n = 0
        if k > 1:
            cnt = np.bincount(lab.ravel(), minlength=k + 1)
            blk = np.bincount(lab.ravel(), weights=a.ravel().astype(float), minlength=k + 1)
            for i in range(1, k + 1):
                if blk[i] >= 0.8 * cnt[i]:
                    n += int(cnt[i])
        if n:
            out.append((n, g, w))
for n, g, w in sorted(out, reverse=True):
    print(f"{g}\t{w}\t{n}")
