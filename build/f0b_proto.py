"""F0b の見本の絵: そろえた原型（元の 4 つの太さの形のまま）を補間して、中間の太さも描く。

使い方: python build/f0b_proto.py <UFO のフォルダ> <出力フォルダ> <見本の名前>=<文字列> ...
例: python build/f0b_proto.py build/work/ufo docs/f0b kana=あいう latin=Aag
出力: <見本の名前>.png。行 = 太さ（100〜800。100・400・700・800 は元の形そのもの、ほかは隣り合う原型の
直線の補間）、列 = 字。そろえられなかった字（当てはめに回す字）は、枠に × を描く。
"""
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.pens.pointPen import PointToSegmentPen
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from f0b_align import WEIGHTS, glyph_contours, segments_points  # noqa: E402
from f0b_topo import Fail, unify_or_fit  # noqa: E402

POS = {"Thin": 100, "Regular": 400, "Bold": 700, "ExtraBold": 800}
ROWS = [100, 200, 300, 400, 500, 600, 700, 750, 800]
PX = int(__import__("os").environ.get("F0B_PX", "64"))
PER_LINE = int(__import__("os").environ.get("F0B_PER_LINE", "24"))
FONT_JA = str(Path(__file__).parent / "work/ref/ttf/LINESeedJP-Regular.ttf")


def interp(masters, wght):
    ws = sorted(POS.values())
    for lo, hi in zip(ws, ws[1:]):
        if lo <= wght <= hi:
            break
    wl = next(k for k, v in POS.items() if v == lo)
    wh = next(k for k, v in POS.items() if v == hi)
    t = (wght - lo) / (hi - lo)
    return [[(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, ty) for (x0, y0, ty, _), (x1, y1, _, _) in zip(c0, c1)]
            for c0, c1 in zip(masters[wl], masters[wh])]


def render(contours, px=PX):
    pen = FreeTypePen(None)
    pp = PointToSegmentPen(pen)
    for c in contours:
        pp.beginPath()
        for x, y, t in c:
            pp.addPoint((x, y), segmentType=t)
        pp.endPath()
    s = px / 1250.0
    a = pen.array(width=px, height=px, transform=(s, 0, 0, s, 120 * s, 320 * s), contain=False, evenOdd=False)
    return Image.fromarray((255 - np.clip(a, 0, 1) * 255).astype("uint8"), "L")


_CACHE = None


def masters_of(fonts, name):
    """全字の実行の結果（環境変数 F0B_MASTERS に masters.jsonl）があればそれを使い、無い字はその場でそろえる。"""
    global _CACHE
    import json
    import os
    if _CACHE is None:
        _CACHE = {}
        p = os.environ.get("F0B_MASTERS")
        if p:
            for line in open(p):
                d = json.loads(line)
                _CACHE[d["glyph"]] = {w: [[tuple(q) for q in c] for c in d["masters"][w]] for w in WEIGHTS}
    if name in _CACHE:
        return _CACHE[name]
    cs = {w: glyph_contours(fonts[w][name]) for w in WEIGHTS}
    out, info = unify_or_fit(cs)
    return {w: [[(x, y, t, sm) for x, y, t, sm in segments_points(c)] for c in out[w]] for w in WEIGHTS}


def sheet(fonts, cmap, text, path):
    chars = [c for c in text if not c.isspace()]
    lines = [chars[i:i + PER_LINE] for i in range(0, len(chars), PER_LINE)]
    lab, pad = 56, 4
    head = 22
    block_h = head + len(ROWS) * (PX + pad) + 10
    img = Image.new("L", (lab + PER_LINE * (PX + pad), len(lines) * block_h), 255)
    d = ImageDraw.Draw(img)
    try:
        f_ja = ImageFont.truetype(FONT_JA, 14)
    except OSError:
        f_ja = ImageFont.load_default(14)
    fails = []
    for li, line in enumerate(lines):
        y0 = li * block_h
        for ri, wg in enumerate(ROWS):
            mark = "*" if wg in POS.values() else ""
            d.text((4, y0 + head + ri * (PX + pad) + PX // 2 - 8), f"{wg}{mark}", fill=0, font=f_ja)
        for ci, ch in enumerate(line):
            x = lab + ci * (PX + pad)
            d.text((x + PX // 2 - 7, y0 + 2), ch, fill=0, font=f_ja)
            name = cmap.get(ord(ch))
            try:
                m = masters_of(fonts, name)
            except Fail as e:
                m = None
                fails.append((ch, str(e)))
            for ri, wg in enumerate(ROWS):
                y = y0 + head + ri * (PX + pad)
                if m is None:
                    d.rectangle([x, y, x + PX - 1, y + PX - 1], outline=128)
                    d.line([x, y, x + PX - 1, y + PX - 1], fill=128)
                    d.line([x, y + PX - 1, x + PX - 1, y], fill=128)
                    continue
                img.paste(render(interp(m, wg)), (x, y))
    img.save(path)
    return fails


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    cmap = {}
    for g in fonts["Regular"]:
        for u in g.unicodes:
            cmap.setdefault(u, g.name)
    for arg in sys.argv[3:]:
        key, text = arg.split("=", 1)
        fails = sheet(fonts, cmap, text, out / f"{key}.png")
        print(key, "そろえられなかった字:", " ".join(f"{c}({e})" for c, e in fails) or "なし")


if __name__ == "__main__":
    main()
