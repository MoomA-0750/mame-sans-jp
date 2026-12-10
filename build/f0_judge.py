"""F0-2: 字ごとに、4 つの太さの輪郭がそのまま補間できるか（B）を判定する。

使い方: python build/f0_judge.py <UFO のフォルダ> <常用漢字の一覧> <出力 TSV> [--no-interpolatable]

手順（字ごと、Regular を基準にする）
1. 部品: 部品の参照先の並びが 4 つでそろうか。並びだけ違うなら直せる（reorder）
2. 輪郭の数がそろうか（違えば A: path_count）
3. 輪郭の対応: 各輪郭の「点の種類の並び」（線・曲線と off curve の数）が、始点のずらし・向きの反転で
   一致するものどうしだけを候補にし、中心の距離・外枠の大きさの差・向きの違いの費用が最小になる組み合わせを取る。一致する組み合わせが
   取れなければ A: node_incompatible。輪郭の順番が違ったら直す（contour_order）
4. 向きを基準にそろえ（reversed）、始点は点の距離の合計が最小になる所に回す（start_point）
5. 直した輪郭で fontTools.varLib.interpolatable を回し、残った問題を記録する（kink・underweight・
   overweight・始点や順番の判断の食い違い）
あわせて、滑らかな点の印（smooth）が太さで違えば smooth_mismatch を記録する（分類は変えない）
分類: B（問題なし）・B_warn（5 の問題だけ）・A（1〜3 で落ちる）
"""
import math
import sys
import unicodedata
from pathlib import Path

import ufoLib2
from fontTools.varLib.interpolatableHelpers import min_cost_perfect_bipartite_matching

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
REF = "Regular"
INF = 1e9


# ---- 輪郭を「区間」（off curve の並び + 終わりの on curve）の列で持つ ----
def to_segments(contour):
    pts = [(p.x, p.y, p.type, p.smooth) for p in contour.points]
    if not pts:
        return None, True
    if pts[0][2] == "move":
        return pts, False  # 開いた輪郭
    k = next((i for i, p in enumerate(pts) if p[2] is not None), None)
    if k is None:  # on curve の無い TrueType の輪郭
        return pts, False
    rot = pts[k + 1:] + pts[:k + 1]
    segs, offs = [], []
    for x, y, t, sm in rot:
        if t is None:
            offs.append((x, y))
        else:
            segs.append((t, tuple(offs), (x, y), sm))  # 4 つ目: 終わりの点が滑らかか（smooth）
            offs = []
    return segs, True


def from_segments(segs):
    """区間の列を UFO の点の並びに戻す（最初の点 = 最後の区間の終わりの点）。"""
    last = segs[-1]
    pts = [(last[2][0], last[2][1], last[0])]
    for t, offs, on, _ in segs[:-1]:
        pts += [(x, y, None) for x, y in offs]
        pts.append((on[0], on[1], t))
    pts += [(x, y, None) for x, y in last[1]]
    return pts


def reverse_segments(segs):
    n = len(segs)
    out = []
    for i in reversed(range(n)):
        t, offs, _, _ = segs[i]
        prev_on, prev_sm = segs[i - 1][2], segs[i - 1][3]
        out.append((t, tuple(reversed(offs)), prev_on, prev_sm))
    return out


def sig(segs):
    return tuple((s[0], len(s[1])) for s in segs)


def rotations_matching(segs, target_sig):
    n = len(segs)
    for r in range(n):
        cand = segs[r:] + segs[:r]
        if sig(cand) == target_sig:
            yield cand


def area(segs):
    on = [s[2] for s in segs]
    return 0.5 * sum(on[i - 1][0] * on[i][1] - on[i][0] * on[i - 1][1] for i in range(len(on)))


def centroid(segs):
    on = [s[2] for s in segs]
    return (sum(p[0] for p in on) / len(on), sum(p[1] for p in on) / len(on))


def box(segs):
    xs = [s[2][0] for s in segs] + [q[0] for s in segs for q in s[1]]
    ys = [s[2][1] for s in segs] + [q[1] for s in segs for q in s[1]]
    return min(xs), min(ys), max(xs), max(ys)


def match_cost(a, b):
    """輪郭の対応の費用: 中心の距離 + 外枠の大きさの差 + 向きが違えば大きな罰
    （「口」のように中心が同じ外と内の輪郭を取り違えないため）"""
    ca, cb = centroid(a), centroid(b)
    ba, bb = box(a), box(b)
    size = abs((ba[2] - ba[0]) - (bb[2] - bb[0])) + abs((ba[3] - ba[1]) - (bb[3] - bb[1]))
    turn = 0 if (area(a) >= 0) == (area(b) >= 0) else 1000
    return math.hypot(ca[0] - cb[0], ca[1] - cb[1]) + size + turn


def compatible_sigs(a, b):
    """b を回す・反転して a の並びにできるか。"""
    sa = sig(a)
    if len(a) != len(b):
        return False
    if any(True for _ in rotations_matching(b, sa)):
        return True
    return any(True for _ in rotations_matching(reverse_segments(b), sa))


def align_contour(ref, other):
    """other を ref の向き・始点にそろえる。返り値: (直した区間, 反転したか, 回したか) か None。"""
    sa = sig(ref)
    want_sign = area(ref) >= 0
    cands = []
    for rev in (False, True):
        base = reverse_segments(other) if rev else other
        if (area(base) >= 0) != want_sign:
            continue
        for r in range(len(base)):
            cand = base[r:] + base[:r]
            if sig(cand) != sa:
                continue
            d = sum((p[2][0] - q[2][0]) ** 2 + (p[2][1] - q[2][1]) ** 2 for p, q in zip(ref, cand))
            cands.append((d, rev, r, cand))
    if not cands:
        return None
    d, rev, r, cand = min(cands, key=lambda c: c[0])
    return cand, rev, r != 0


def judge_glyph(glyphs):
    """glyphs: {weight: ufoLib2 Glyph}。返り値: (分類, 理由の集合, 直した輪郭 {weight: [segs]})"""
    reasons = set()
    ref = glyphs[REF]
    # 1) 部品
    comps = {w: [c.baseGlyph for c in g.components] for w, g in glyphs.items()}
    if any(c != comps[REF] for c in comps.values()):
        if all(sorted(c) == sorted(comps[REF]) for c in comps.values()):
            reasons.add("component_order")
        else:
            return "A", {"component_mismatch"}, None
    # 2) 輪郭の数
    segs = {}
    for w, g in glyphs.items():
        lst = []
        for c in g.contours:
            s, closed = to_segments(c)
            if not closed:
                return "A", {"open_or_offcurve_only"}, None
            lst.append(s)
        segs[w] = lst
    n = len(segs[REF])
    if any(len(s) != n for s in segs.values()):
        return "A", {"path_count"}, None
    fixed = {REF: segs[REF]}
    # 3) 対応と 4) 向き・始点
    for w in WEIGHTS:
        if w == REF:
            continue
        if n == 0:
            fixed[w] = []
            continue
        cost = []
        for a in segs[REF]:
            row = []
            for b in segs[w]:
                if compatible_sigs(a, b):
                    row.append(match_cost(a, b))
                else:
                    row.append(INF)
            cost.append(row)
        matching, total = min_cost_perfect_bipartite_matching(cost)
        if any(cost[i][matching[i]] >= INF for i in range(n)):
            return "A", {"node_incompatible"}, None
        if list(matching) != list(range(n)):
            reasons.add("contour_order")
        out = []
        for i in range(n):
            res = align_contour(segs[REF][i], segs[w][matching[i]])
            if res is None:
                return "A", {"direction_incompatible"}, None
            cand, rev, rot = res
            if rev:
                reasons.add("reversed")
            if rot:
                reasons.add("start_point")
            out.append(cand)
            # 滑らかな点の印（smooth）が太さで違うと、中間の太さで角が出ることがある（R0 の指摘）
            if [x[3] for x in cand] != [x[3] for x in segs[REF][i]]:
                reasons.add("smooth_mismatch")
        fixed[w] = out
    return "B", reasons, fixed


# ---- interpolatable に渡す、直した輪郭の glyphset ----
class FixedGlyph:
    def __init__(self, segs_list, components, width):
        self.segs_list, self.components, self.width = segs_list, components, width

    def draw(self, pen, outputImpliedClosingLine=False):
        from fontTools.pens.pointPen import PointToSegmentPen
        pp = PointToSegmentPen(pen, outputImpliedClosingLine=outputImpliedClosingLine)
        self.drawPoints(pp)

    def drawPoints(self, pp):
        for segs in self.segs_list:
            pp.beginPath()
            for x, y, t in from_segments(segs):
                pp.addPoint((x, y), segmentType=t)
            pp.endPath()
        for c in self.components:
            pp.addComponent(c.baseGlyph, tuple(c.transformation))


class GlyphSet(dict):
    def __getitem__(self, k):
        return self.get(k)


def category(unis, joyo):
    if not unis:
        return "unencoded"
    u = unis[0]
    ch = chr(u)
    if 0x3041 <= u <= 0x30FF or 0x31F0 <= u <= 0x31FF or 0xFF66 <= u <= 0xFF9F:
        return "kana"
    if ch in joyo:
        return "joyo"
    name = unicodedata.name(ch, "")
    if name.startswith("CJK UNIFIED IDEOGRAPH") or name.startswith("CJK COMPATIBILITY IDEOGRAPH"):
        return "kanji_other"
    if unicodedata.category(ch) == "Nd":
        return "digit"
    if "LATIN" in name:
        return "latin"
    return "symbol"


def main():
    src, joyo_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    run_interp = "--no-interpolatable" not in sys.argv
    joyo = {l.strip() for l in joyo_path.read_text().splitlines() if l.strip() and not l.startswith("#")}
    fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo") for w in WEIGHTS}
    order = fonts[REF].lib["public.glyphOrder"]
    results = {}
    gsets = {w: GlyphSet() for w in WEIGHTS}
    for name in order:
        glyphs = {w: fonts[w][name] for w in WEIGHTS if name in fonts[w]}
        if len(glyphs) < 4:
            results[name] = ("A", {"missing"})
            continue
        cls, reasons, fixed = judge_glyph(glyphs)
        results[name] = (cls, reasons)
        if fixed is not None:
            for w in WEIGHTS:
                gsets[w][name] = FixedGlyph(fixed[w], glyphs[w].components, glyphs[w].width)
    # 部品の参照先が A なら、その字も分解すると補間できない（F1 で分解して A の原型を使う）
    for name, (cls, reasons) in results.items():
        if cls == "B" and name in gsets[REF]:
            for c in gsets[REF][name].components:
                if results.get(c.baseGlyph, ("A",))[0] == "A":
                    reasons.add("component_base_is_A")
    if run_interp:
        from fontTools.varLib.interpolatable import test_gen
        names = sorted(n for n in gsets[REF])
        glyphsets = [gsets[w] for w in WEIGHTS]
        for gname, prob in test_gen(glyphsets, glyphs=names, names=WEIGHTS):
            cls, reasons = results[gname]
            reasons.add("ip_" + prob["type"])
            if results[gname][0] == "B":
                results[gname] = ("B_warn", reasons)
    with open(out, "w") as f:
        f.write("glyph\tunicodes\tcategory\tclass\treasons\n")
        for name in order:
            g = fonts[REF][name]
            cls, reasons = results[name]
            uni = ",".join(f"{u:04X}" for u in g.unicodes)
            f.write(f"{name}\t{uni}\t{category(g.unicodes, joyo)}\t{cls}\t{','.join(sorted(reasons))}\n")


if __name__ == "__main__":
    main()
