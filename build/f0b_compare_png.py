"""F0b: 字ごとに 元・結果 1・結果 2… の原型を並べた絵を作る（1 行 1 字、太さは字ごとに指定）。

使い方: python build/f0b_compare_png.py <UFO のフォルダ> <出力の png> <字:太さ,...> <masters.jsonl>...
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import render_points  # noqa: E402

src, out, spec = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
cases = [s.split(":") for s in spec.split(",")]
want = {g for g, _ in cases}
sets = []
for p in sys.argv[4:]:
    d = {}
    for l in open(p):
        j = json.loads(l)
        if j["glyph"] in want:
            d[j["glyph"]] = j["masters"]
    sets.append(d)
fonts = {}
px, rows = 240, []
for g, w in cases:
    f = fonts.setdefault(w, ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo", lazy=True))
    o = [[(p.x, p.y, p.type, p.smooth) for p in c] for c in f[g].contours]
    ms = [render_points(o, px)] + [render_points(s[g][w], px) for s in sets]
    rows.append(np.hstack([np.pad(np.where(m, 0, 255).astype(np.uint8), 4, constant_values=180) for m in ms]))
Image.fromarray(np.vstack(rows)).save(out)
