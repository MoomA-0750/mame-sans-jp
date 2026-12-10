"""F0-4 の補足: A の全部の字を合成し、崩れた字を数える。

使い方: python build/f0_scan.py <UFO のフォルダ> <f0_judge.tsv> <元の静的版 ttf のフォルダ> <出力 TSV>
崩れの判定（合成した太さごと）:
- flip: 輪郭の向き（符号付き面積の符号）が Regular と逆になった（穴が潰れて裏返った等）
- self_x: 輪郭が自分自身と交わる（skia-pathops で輪郭 1 つを simplify すると形が変わる。とげ・こぶ）
- mism: 元の静的版と重ねたときの食い違う画素の割合（元の塗りに対して、%）
"""
import csv
import sys
from pathlib import Path

import pathops
import ufoLib2
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).parent))
from f0_proto import _Renamed, render, ttf_contours  # noqa: E402
from synth import signed_area  # noqa: E402
from synth_master import bounds, contours_of, draw_contours, ink, make  # noqa: E402

W = ["Thin", "Bold", "ExtraBold"]


def self_intersects(contour):
    p = pathops.Path()
    draw_contours([contour], p.getPen())
    a = abs(signed_area([(x, y) for x, y, _ in contour]))
    q = pathops.Path(p)
    q.simplify(fix_winding=True)
    return abs(abs(q.area) - abs(p.area)) > max(4.0, 0.002 * a)


def main():
    src, judge, refdir, out = map(Path, sys.argv[1:5])
    reg = ufoLib2.Font.open(src / "LINESeedJP-Regular.ufo", lazy=True)
    refs = {w: TTFont(refdir / f"LINESeedJP-{w}.ttf") for w in W}
    rename = dict(zip(reg.lib["public.glyphOrder"], refs["Bold"].getGlyphOrder()))
    refs = {w: _Renamed(f.getGlyphSet(), rename) for w, f in refs.items()}
    rows = [r for r in csv.DictReader(open(judge), delimiter="\t") if r["class"] == "A"]
    with open(out, "w") as f:
        f.write("glyph\tcategory\tweight\tr\tflip\tself_x\tmism\n")
        for i, r in enumerate(rows):
            n = r["glyph"]
            rc = contours_of(reg[n])
            if not rc:
                continue
            for w in W:
                oc = ttf_contours(refs[w], n)
                c, rr, _ = make(rc, bounds(oc), ink(oc, 96), w, iters=9) if oc else (rc, 0, 0)
                flip = sum(1 for a, b in zip(rc, c)
                           if (signed_area([(x, y) for x, y, _ in a]) >= 0) != (signed_area([(x, y) for x, y, _ in b]) >= 0))
                sx = sum(1 for (a, b) in zip(rc, c) if self_intersects(b) and not self_intersects(a))
                ao, aa = render(oc, 128) > 0.5, render(c, 128) > 0.5
                mism = (ao ^ aa).sum() / max(ao.sum(), 1) * 100
                f.write(f"{n}\t{r['category']}\t{w}\t{rr:.2f}\t{flip}\t{sx}\t{mism:.1f}\n")
            if i % 500 == 0:
                print(i, len(rows), flush=True)
                f.flush()


if __name__ == "__main__":
    main()
