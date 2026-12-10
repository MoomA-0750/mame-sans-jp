"""F0-4: A の方式の試作。選んだ字について、Regular から細い・太い原型を合成し、絵と黒さの差を出す。

使い方: python build/f0_proto.py <UFO のフォルダ> <字の名前の一覧（1 行 1 字）> <出力フォルダ> <元の静的版 ttf のフォルダ>
元（絵の下段・黒さの目標・食い違い）は、固定 commit から gftools builder で組んだ静的版 TTF から取る。
出力:
- proto_weights.png: 字ごとに 2 段。上段 = A の合成（100・250・400・550・700・800）、下段 = 元の静的版（100・400・700・800）
- proto_bold.png: 字ごとに 元の Bold と A の Bold、元の ExtraBold と A の ExtraBold を並べたもの
- proto_ink.tsv: 原型の太さ（100・700・800）での、元との黒さの差（%）と画素の食い違いの割合
A の合成の前に、Regular の開いた角（open corner）を消す。
中間の太さは、隣り合う原型（100・400・700・800 に置く）の間の直線の補間。
"""
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from fontTools.pens.freetypePen import FreeTypePen
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from erase_corners import erase_single_glyph  # noqa: E402
from synth_master import bounds, contours_of, draw_contours, ink, make  # noqa: E402

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
POS = {"Thin": 100, "Regular": 400, "Bold": 700, "ExtraBold": 800}
SHOW = [100, 250, 400, 550, 700, 800]
PX = 110  # 1 字の絵の大きさ


def render(contours, px=PX):
    pen = FreeTypePen(None)
    draw_contours(contours, pen)
    # 1 em を px の 0.8 倍にし、下は -320、上は 930 まで入れる（欧文の下がり・和文の上を切らない）
    s = px / 1250.0
    a = pen.array(width=px, height=px, transform=(s, 0, 0, s, 120 * s, 320 * s), contain=False, evenOdd=False)
    return a


def interp(masters, wght):
    ws = sorted(POS.values())
    for lo, hi in zip(ws, ws[1:]):
        if lo <= wght <= hi:
            break
    wl = next(k for k, v in POS.items() if v == lo)
    wh = next(k for k, v in POS.items() if v == hi)
    t = (wght - lo) / (hi - lo)
    return [[(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, ty) for (x0, y0, ty), (x1, y1, _) in zip(c0, c1)]
            for c0, c1 in zip(masters[wl], masters[wh])]


def ttf_contours(glyphset, name):
    """TTF の字を [(x, y, type)] の列にする（二次曲線のまま。描くのと黒さを測るのに使う）。"""
    from fontTools.pens.recordingPen import RecordingPointPen
    rec = RecordingPointPen()
    glyphset[name].drawPoints(rec)
    out, cur = [], None
    for op, args, kw in rec.value:
        if op == "beginPath":
            cur = []
        elif op == "addPoint":
            cur.append((args[0][0], args[0][1], args[1]))
        elif op == "endPath":
            out.append(cur)
    return out


class _Renamed:
    def __init__(self, gs, rename):
        self.gs, self.rename = gs, rename

    def __getitem__(self, name):
        return self.gs[self.rename[name]]


def to_img(a):
    return Image.fromarray((255 - np.clip(a, 0, 1) * 255).astype("uint8"), "L")


def main():
    src, names_path, out, refdir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    from fontTools.ttLib import TTFont
    refs = {w: TTFont(refdir / f"LINESeedJP-{w}.ttf") for w in WEIGHTS}
    # 静的版は字の名前が書き出し用の名前に変わっている。字の並びは UFO と同じなので位置で対応を取る
    rename = dict(zip(ufoLib2.Font.open(src / "LINESeedJP-Regular.ufo", lazy=True).lib["public.glyphOrder"],
                      refs["Regular"].getGlyphOrder()))
    refs = {w: _Renamed(f.getGlyphSet(), rename) for w, f in refs.items()}
    out.mkdir(parents=True, exist_ok=True)
    names = [l.split()[0] for l in names_path.read_text().splitlines() if l.strip() and not l.startswith("#")]
    fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    font = ImageFont.load_default(14)
    pad, lab = 8, 22
    W = lab * 5 + len(SHOW) * (PX + pad)
    rows_w = Image.new("L", (W, len(names) * (2 * PX + 3 * pad) + lab), 255)
    rows_b = Image.new("L", (lab * 5 + 4 * (PX + pad) + 2 * pad, len(names) * (PX + pad) + lab), 255)
    dw, db = ImageDraw.Draw(rows_w), ImageDraw.Draw(rows_b)
    for i, wg in enumerate(SHOW):
        dw.text((lab * 5 + i * (PX + pad) + PX // 3, 2), str(wg), fill=0, font=font)
    for i, t in enumerate(["orig 700", "A 700", "orig 800", "A 800"]):
        db.text((lab * 5 + i * (PX + pad) + (pad if i >= 2 else 0) + 20, 2), t, fill=0, font=font)
    tsv = ["glyph\tweight\tr\tink_orig\tink_A\tink_diff_pct\tpixel_mismatch_pct"]
    for j, n in enumerate(names):
        g = fonts["Regular"][n]
        erase_single_glyph(g)  # Regular の開いた角を消してから合成する
        reg = contours_of(g)
        masters = {"Regular": reg}
        for w in ["Thin", "Bold", "ExtraBold"]:
            oc = ttf_contours(refs[w], n)
            c, r, k = make(reg, bounds(oc), ink(oc), w)
            masters[w] = c
            ko = ink(oc)
            ao, aa = render(oc, 256) > 0.5, render(c, 256) > 0.5
            mism = (ao ^ aa).sum() / max(ao.sum(), 1) * 100
            tsv.append(f"{n}\t{POS[w]}\t{r:.3f}\t{ko:.4f}\t{k:.4f}\t{(k - ko) / ko * 100 if ko else 0:.2f}\t{mism:.1f}")
        y = lab + j * (2 * PX + 3 * pad)
        dw.text((2, y + PX // 2), n[:14], fill=0, font=font)
        dw.text((2, y + PX + pad + PX // 2), "orig", fill=0, font=font)
        for i, wg in enumerate(SHOW):
            x = lab * 5 + i * (PX + pad)
            rows_w.paste(to_img(render(interp(masters, wg))), (x, y))
            orig = next((k for k, v in POS.items() if v == wg), None)
            if orig:
                rows_w.paste(to_img(render(ttf_contours(refs[orig], n))), (x, y + PX + pad))
        y = lab + j * (PX + pad)
        db.text((2, y + PX // 2), n[:14], fill=0, font=font)
        for i, (w, kind) in enumerate([("Bold", "o"), ("Bold", "a"), ("ExtraBold", "o"), ("ExtraBold", "a")]):
            c = ttf_contours(refs[w], n) if kind == "o" else masters[w]
            rows_b.paste(to_img(render(c)), (lab * 5 + i * (PX + pad) + (pad if i >= 2 else 0), y))
    rows_w.save(out / "proto_weights.png")
    rows_b.save(out / "proto_bold.png")
    (out / "proto_ink.tsv").write_text("\n".join(tsv) + "\n")


if __name__ == "__main__":
    main()
