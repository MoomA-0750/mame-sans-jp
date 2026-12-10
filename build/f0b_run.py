"""F0b: A の字すべてについて、元の 4 つの太さの形のまま点の構造をそろえ、結果と数字を書き出す。

使い方: python build/f0b_run.py <UFO のフォルダ> <判定の TSV> <出力フォルダ> [--jobs 8] [--glyphs 字の一覧]
出力:
- masters.jsonl: 1 行 1 字 {"glyph": 名前, "masters": {太さ: [[ [x, y, 種類, smooth], ... ], ...]}}
- f0b.tsv: 字ごとの結果
  - status: fit（ある太さだけ切れず、ほかの 3 つでそろえてからその太さを当てはめで作った。fit の列に理由）/ aligned（輪郭の数・つながり方が同じで、点を足しただけ）/ cut（塊を切った）/ hole（閉じた穴を点に縮めて足した）/
    cut+hole / fail:理由（当てはめに回す）
  - template: 手本にした太さ、points: 1 つの太さの点の数（元の Regular → そろえたあと）
  - mism_*: 元との食い違う画素の割合（%、元の塗りに対して。1 em = 512 画素で描く）。座標は整数に丸めたもの
  - blob: 中間の太さの崩れの目安（blob_score。両側の原型のどちらからも離れた塗り・抜けの画素の数。256 画素/em）
  - slits: 穴を幅 0 の切れ目で外の輪へつないだ数
  - cand: 使った作り方の候補の番号（CANDIDATES）
  - ip: そろえた 4 つの原型に fontTools の interpolatable を回して残った問題（kink など）
"""
import json
import os
import multiprocessing as mp
import sys
import traceback
from pathlib import Path

import numpy as np
import ufoLib2
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.pens.pointPen import PointToSegmentPen

sys.path.insert(0, str(Path(__file__).parent))
from f0b_align import REF, WEIGHTS, glyph_contours, segments_points  # noqa: E402
from f0b_topo import Fail, unify_or_fit  # noqa: E402

PX = 512
BLOB_OK = 60  # 崩れの目安がこれ以下なら、ほかの候補を試さない（見て確かめた所では 60 以下は崩れなし）
# 作り方の候補（f0b_topo.unify_glyph の opts）。0 が既定。slit: 穴を切れ目でつなぐか（False なら点に縮める）、
# src_first: 切るときの手本を隣の太さ（nb）と手本の太さ（T）のどちらから試すか、pref: 手本の太さの選び方
CANDIDATES = [
    {},
    {"slit": False},
    {"src_first": "T"},
    {"pref": ["Thin", "Regular", "Bold", "ExtraBold"]},
    {"pref": ["Bold", "Regular", "Thin", "ExtraBold"]},
    {"slit": False, "src_first": "T"},
    # 最後の手: 崩れる太さを、隣の太さの点を元の輪郭へ寄せる当てはめで作る（食い違いが FIT_MISM_MAX % 以下のときだけ）
    {"force_fit": ["Bold"]},
    {"force_fit": ["ExtraBold"]},
    {"force_fit": ["Thin"]},
    {"force_fit": ["Bold", "ExtraBold"]},
]
FIT_MISM_MAX = float(os.environ.get("F0B_FIT_MISM_MAX", "3.0"))
_fonts = None


def _init(src):
    global _fonts
    _fonts = {w: ufoLib2.Font.open(Path(src) / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}


def to_points(cl, rnd=True):
    out = []
    for segs in cl:
        pts = segments_points(segs)
        if rnd:
            pts = [(int(round(x)), int(round(y)), t, sm) for x, y, t, sm in pts]
        out.append([list(p) for p in pts])
    return out


def render_points(cl, px=PX):
    pen = FreeTypePen(None)
    pp = PointToSegmentPen(pen)
    for c in cl:
        pp.beginPath()
        for x, y, t, sm in c:
            pp.addPoint((x, y), segmentType=t)
        pp.endPath()
    s = px / 1250
    return pen.array(width=px, height=px, transform=(s, 0, 0, s, 120 * s, 320 * s), contain=False, evenOdd=False) > 0.5


class _G:
    def __init__(self, cl):
        self.cl = cl

    def drawPoints(self, pp):
        for c in self.cl:
            pp.beginPath()
            for x, y, t, sm in c:
                pp.addPoint((x, y), segmentType=t)
            pp.endPath()

    def draw(self, pen):
        self.drawPoints(PointToSegmentPen(pen))


def mismatch(orig_w, master_w):
    """元の形との食い違う画素の割合（%、元の塗りに対して）。"""
    a, b = render_points(orig_w), render_points(master_w)
    return float((a ^ b).sum()) / max(float(a.sum()), 1.0) * 100


def blob_score(masters, px=256, r=2):
    """中間の太さ（隣り合う原型の真ん中）で、両側の原型の塗りのどちらからも r 画素より離れた塗り（はみ出し）と、
    両側の原型がともに塗りの所の抜けを数え、3 つの区間の最大を返す（1 em = px 画素）。"""
    from scipy.ndimage import binary_dilation, binary_erosion
    worst = 0
    for wa, wb in zip(WEIGHTS, WEIGHTS[1:]):
        mid = [[[(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, p[2], p[3]] for p, q in zip(c, d)]
               for c, d in zip(masters[wa], masters[wb])]
        A, B, I = render_points(masters[wa], px), render_points(masters[wb], px), render_points(mid, px)
        excess = I & ~binary_dilation(A | B, iterations=r)
        missing = ~I & binary_erosion(A & B, iterations=r)
        worst = max(worst, int(excess.sum() + missing.sum()))
    return worst


def ip_problems(name, masters):
    """面積 0 に縮めた穴（どこかの太さで点が全部同じ輪郭）は、ペンで描くと閉じる線が省かれて点の数が
    違って見えるので、検査からは外す。"""
    from fontTools.varLib.interpolatable import test_gen
    keep = [i for i in range(len(masters[REF]))
            if all(len({(p[0], p[1]) for p in masters[w][i]}) > 1 for w in WEIGHTS)]
    gs = [{name: _G([masters[w][i] for i in keep])} for w in WEIGHTS]
    return sorted({p["type"] for _, p in test_gen(gs, glyphs=[name], names=WEIGHTS)})


def work(name):
    try:
        cs = {w: glyph_contours(_fonts[w][name]) for w in WEIGHTS}
        orig = {w: to_points(cs[w], rnd=False) for w in WEIGHTS}
        # 作り方の候補を順に試し、崩れの目安が BLOB_OK 以下になったら止める。どれも超えたら最小のものを使う
        best, err = None, None
        for ci, opts in enumerate(CANDIDATES):
            try:
                out, info = unify_or_fit(cs, opts)
            except Fail as e:
                err = err or e
                continue
            masters = {w: to_points(out[w]) for w in WEIGHTS}
            sig = [[p[2] for p in c] for c in masters[REF]]
            if any([[p[2] for p in c] for c in masters[w]] != sig for w in WEIGHTS):
                err = err or Fail("点の構造がそろわない")
                continue
            b = blob_score(masters)
            if opts.get("force_fit"):
                # 当てはめた太さが元の形から離れすぎるもの（穴が開く・閉じるのを失う等）は使わない
                if max(mismatch(orig[w], masters[w]) for w in opts["force_fit"]) > FIT_MISM_MAX:
                    continue
            if best is None or b < best[0]:
                best = (b, ci, out, info, masters)
            if b <= BLOB_OK:
                break
        if best is None:
            return name, {"status": f"fail:{err}"}, None
        blob, cand, out, info, masters = best
        mism = {w: mismatch(orig[w], masters[w]) for w in WEIGHTS}
        st = "aligned"
        if info.get("fit"):
            st = "fit"
        elif info["cut"] and info["holes_added"]:
            st = "cut+hole"
        elif info["cut"]:
            st = "cut"
        elif info["holes_added"]:
            st = "hole"
        row = {"status": st, "template": info["template"],
               "points": f"{sum(len(c) for c in orig[REF])}->{sum(len(c) for c in masters[REF])}",
               **{f"mism_{w}": f"{mism[w]:.3f}" for w in WEIGHTS},
               "ip": ",".join(ip_problems(name, masters)),
               "blob": blob, "cand": cand,
               "fit": (info.get("fit") or "").replace("\t", " "),
               "slits": info.get("slits", 0)}
        return name, row, masters
    except Exception as e:  # 予期しない誤り（台本の不具合）
        return name, {"status": f"error:{type(e).__name__}:{e}".replace("\t", " ").replace("\n", " ")[:200],
                      "trace": traceback.format_exc()[-400:].replace("\n", " | ")}, None


COLS = ["status", "template", "points"] + [f"mism_{w}" for w in WEIGHTS] + ["ip", "fit", "blob", "slits", "cand"]


def main():
    src, judge, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 8
    rows = [l.split("\t") for l in judge.read_text().splitlines()[1:]]
    cat = {r[0]: r[2] for r in rows}
    if "--glyphs" in sys.argv:
        names = [l.split()[0] for l in Path(sys.argv[sys.argv.index("--glyphs") + 1]).read_text().splitlines() if l.strip()]
    else:
        names = [r[0] for r in rows if r[3] == "A"]
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    with open(out / "masters.jsonl", "w") as fm, mp.Pool(jobs, initializer=_init, initargs=(src,)) as pool:
        for i, (name, row, masters) in enumerate(pool.imap_unordered(work, names, chunksize=8)):
            res[name] = row
            if masters is not None:
                fm.write(json.dumps({"glyph": name, "masters": masters}, ensure_ascii=False) + "\n")
            if i % 200 == 0:
                print(f"{i}/{len(names)}", flush=True)
    with open(out / "f0b.tsv", "w") as f:
        f.write("glyph\tcategory\t" + "\t".join(COLS) + "\ttrace\n")
        for name in names:
            r = res[name]
            f.write(f"{name}\t{cat.get(name, '')}\t" + "\t".join(str(r.get(c, "")) for c in COLS) + f"\t{r.get('trace', '')}\n")
    print("done", flush=True)


if __name__ == "__main__":
    main()
