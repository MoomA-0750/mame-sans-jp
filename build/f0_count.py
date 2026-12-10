"""F0-2 の前段: 4 つの UFO から、字ごとの輪郭の生の数字を数えて TSV に出す（判定はしない）。

使い方: python build/f0_count.py <UFO のフォルダ> <出力 TSV>
列: glyph, unicodes, weight, n_components, components, n_contours, nodes_per_contour, seg_signature, n_anchors, anchors, width
- 部品（component）は分解せず、そのまま数える（輪郭は字そのものが持つものだけ）
- nodes_per_contour: 輪郭ごとの点の数（on・off curve の両方、UFO の point の数）を ";" でつなぐ
- seg_signature: 輪郭ごとの点の種類の並び（l=line, c=curve, q=qcurve, m=move, o=off curve）を ";" でつなぐ
"""
import sys
from pathlib import Path

import ufoLib2

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
CODE = {"line": "l", "curve": "c", "qcurve": "q", "move": "m", None: "o"}

src, out = Path(sys.argv[1]), Path(sys.argv[2])
fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo") for w in WEIGHTS}
order = fonts["Regular"].lib["public.glyphOrder"]
with open(out, "w") as f:
    f.write("glyph\tunicodes\tweight\tn_components\tcomponents\tn_contours\tnodes_per_contour\tseg_signature\tn_anchors\tanchors\twidth\n")
    for name in order:
        for w in WEIGHTS:
            font = fonts[w]
            if name not in font:
                f.write(f"{name}\t\t{w}\tMISSING\n")
                continue
            g = font[name]
            uni = ",".join(f"{u:04X}" for u in g.unicodes)
            comps = ",".join(c.baseGlyph for c in g.components)
            nodes = ";".join(str(len(c.points)) for c in g.contours)
            sig = ";".join("".join(CODE[p.type] for p in c.points) for c in g.contours)
            anchors = ",".join(sorted(a.name for a in g.anchors))
            f.write(f"{name}\t{uni}\t{w}\t{len(g.components)}\t{comps}\t{len(g.contours)}\t{nodes}\t{sig}\t{len(g.anchors)}\t{anchors}\t{g.width}\n")
