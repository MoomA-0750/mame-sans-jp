"""F0b-1: 輪郭の数がそろう字の、点の構造を 4 つの太さでそろえる（形は元のまま）。

考え方（輪郭ごと）
- 輪郭を「節」（on curve の点）の輪で見る。節の特徴は、位置・入る向きと出る向き（接線）・角か滑らかか
- 基準の太さ（Regular）の節と、ほかの太さの節を、輪を保ったまま対応させる（動的計画法の並べ合わせ。
  相手の無い節は「差し込み」）。基準の始点は、全部の太さで対応が付く角を選ぶ
- 全部の太さの節を、基準の輪郭の弧長の位置に写して並べ、1 つの「枠」の列にする。各太さは、自分の節の
  無い枠の所で、自分の区間を弧長の割合で分ける（直線は直線のまま、曲線は de Casteljau で分ける）
  ので、形は変わらない
- 同じ枠の区間が、ある太さで直線・別の太さで曲線なら、直線を同じ形の曲線（取っ手を 1/3・2/3）にする

使い方（試し）: python build/f0b_align.py <UFO のフォルダ> <判定の TSV> <出力 TSV> [字の名前 ...]
"""
import math
import sys
from pathlib import Path

import numpy as np

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
REF = "Regular"

# 並べ合わせの費用（UFO の単位、1000/em）
W_POS = 1.0       # 位置の差 1 単位あたり
W_ANG = 120.0     # 接線の向きの差 1 ラジアンあたり（入る・出るの合計）
CORNER_MISMATCH = 60.0
GAP_SMOOTH = 70.0  # 滑らかな節を差し込みで済ませる費用
GAP_CORNER = 220.0  # 角を差し込みで済ませる費用（角は対応させたい）


# ---- 区間の表し方: (種類 "line"|"curve", [取っ手...], 終わりの点 (x, y), smooth) ----
def contour_segments(points):
    """[(x, y, type, smooth)] → 区間の列。始点 = 最後の区間の終わり。"""
    k = next(i for i, p in enumerate(points) if p[2] is not None)
    rot = points[k + 1:] + points[:k + 1]
    segs, offs = [], []
    for x, y, t, sm in rot:
        if t is None:
            offs.append((x, y))
        else:
            if t == "qcurve":
                raise ValueError("qcurve")
            segs.append([t, offs, (x, y), bool(sm)])
            offs = []
    return segs


def segments_points(segs):
    """区間の列 → [(x, y, type, smooth)]（最初の点 = 最後の区間の終わりの点）。"""
    last = segs[-1]
    pts = [(last[2][0], last[2][1], last[0], last[3])]
    for t, offs, on, sm in segs[:-1]:
        pts += [(x, y, None, False) for x, y in offs]
        pts.append((on[0], on[1], t, sm))
    pts += [(x, y, None, False) for x, y in last[1]]
    return pts


def seg_ctrl(segs, i):
    """区間 i の制御点の列（始まりの on・取っ手・終わりの on）。"""
    p0 = segs[i - 1][2]
    t, offs, p3, _ = segs[i]
    return [p0] + list(offs) + [p3]


def as_cubic(ctrl):
    if len(ctrl) == 4:
        return ctrl
    if len(ctrl) == 2:
        (x0, y0), (x1, y1) = ctrl
        return [(x0, y0), (x0 + (x1 - x0) / 3, y0 + (y1 - y0) / 3), (x0 + (x1 - x0) * 2 / 3, y0 + (y1 - y0) * 2 / 3), (x1, y1)]
    raise ValueError(f"区間の制御点が {len(ctrl)} 個")


def bez(ctrl, t):
    pts = list(ctrl)
    while len(pts) > 1:
        pts = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(pts, pts[1:])]
    return pts[0]


def split_cubic(c, t):
    p0, p1, p2, p3 = c
    lerp = lambda a, b: ((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1])
    a, b, cc = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
    d, e = lerp(a, b), lerp(b, cc)
    f = lerp(d, e)
    return [p0, a, d, f], [f, e, cc, p3]


N_FLAT = 24


def seg_table(ctrl):
    """区間の弧長の表（t, 累積の長さ）。"""
    ts = np.linspace(0, 1, N_FLAT + 1)
    pts = np.array([bez(ctrl, t) for t in ts])
    d = np.hypot(*np.diff(pts, axis=0).T)
    return ts, np.concatenate([[0], np.cumsum(d)])


def t_at_fraction(ctrl, f):
    if len(ctrl) == 2:
        return f
    ts, cum = seg_table(ctrl)
    if cum[-1] <= 1e-9:
        return f
    return float(np.interp(f * cum[-1], cum, ts))


def seg_length(ctrl):
    if len(ctrl) == 2:
        return math.dist(*ctrl)
    return float(seg_table(ctrl)[1][-1])


def unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 1e-9 else None


def node_features(segs):
    """節ごとに (位置, 入る向き, 出る向き, 角か)。節 i = 区間 i の終わり。"""
    n = len(segs)
    feats = []
    for i in range(n):
        ci = seg_ctrl(segs, i)
        cn = seg_ctrl(segs, (i + 1) % n)
        p = ci[-1]
        tin = None
        for q in reversed(ci[:-1]):
            tin = unit((p[0] - q[0], p[1] - q[1]))
            if tin:
                break
        tout = None
        for q in cn[1:]:
            tout = unit((q[0] - p[0], q[1] - p[1]))
            if tout:
                break
        tin = tin or tout or (1.0, 0.0)
        tout = tout or tin
        corner = (tin[0] * tout[0] + tin[1] * tout[1]) < math.cos(math.radians(12))
        feats.append((p, tin, tout, corner))
    return feats


def ang(a, b):
    return math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1])))


def cost_matrix(fa, fb):
    n, m = len(fa), len(fb)
    pa = np.array([f[0] for f in fa]); pb = np.array([f[0] for f in fb])
    ia = np.array([f[1] for f in fa]); ib = np.array([f[1] for f in fb])
    oa = np.array([f[2] for f in fa]); ob = np.array([f[2] for f in fb])
    ca = np.array([f[3] for f in fa]); cb = np.array([f[3] for f in fb])
    d = np.hypot(pa[:, None, 0] - pb[None, :, 0], pa[:, None, 1] - pb[None, :, 1])
    ai = np.arccos(np.clip(ia @ ib.T, -1, 1))
    ao = np.arccos(np.clip(oa @ ob.T, -1, 1))
    cm = (ca[:, None] != cb[None, :]) * CORNER_MISMATCH
    return W_POS * d + W_ANG * (ai + ao) + cm


def align_linear(M, ga, gb):
    """M[i, j]: 節 a_i と b_j の費用（0 行・0 列は始点どうしで、対応が決まっている）。
    返り値: (費用, [(i or None, j or None), ...]) 1 から並べる。"""
    n, m = M.shape
    INF = 1e18
    D = np.full((n, m), INF)
    D[0, 0] = M[0, 0]
    cgb = np.concatenate([[0], np.cumsum(gb[1:])])  # cgb[j] = gb[1..j] の和
    # 0 行: a_0 は b_0 にだけ対応。b_1.. は差し込み
    D[0, 1:] = M[0, 0] + cgb[1:]
    for i in range(1, n):
        E = np.full(m, INF)
        E[1:] = np.minimum(D[i - 1, :-1] + M[i, 1:], D[i - 1, 1:] + ga[i])
        E[0] = D[i - 1, 0] + ga[i]
        # 行の中で左から差し込み: D[i, j] = min_k<=j (E[k] + cgb[j] - cgb[k])
        D[i] = np.minimum.accumulate(E - cgb) + cgb
    # 戻り
    path = []
    i, j = n - 1, m - 1
    while i > 0 or j > 0:
        if i > 0 and j > 0 and abs(D[i, j] - (D[i - 1, j - 1] + M[i, j])) < 1e-6:
            path.append((i, j)); i -= 1; j -= 1
        elif i > 0 and abs(D[i, j] - (D[i - 1, j] + ga[i])) < 1e-6:
            path.append((i, None)); i -= 1
        else:
            path.append((None, j)); j -= 1
    path.append((0, 0))
    return float(D[n - 1, m - 1]), path[::-1]


def gaps(feats):
    return np.array([GAP_CORNER if f[3] else GAP_SMOOTH for f in feats])


def align_cyclic(fa, fb, a0, cands=6):
    """a を a0 から回した輪と b を並べる。a0 は b のどれかと必ず対応する。
    返り値: (費用, b の始まり r, path（a・b とも回したあとの番号）)"""
    n, m = len(fa), len(fb)
    Mfull = cost_matrix(fa, fb)
    ga, gb = gaps(fa), gaps(fb)
    ra = [(a0 + k) % n for k in range(n)]
    best = None
    for r in np.argsort(Mfull[a0])[:cands]:
        rb = [(r + k) % m for k in range(m)]
        M = Mfull[np.ix_(ra, rb)]
        c, path = align_linear(M, ga[ra], gb[rb])
        if best is None or c < best[0]:
            best = (c, int(r), path)
    return best


def cum_lengths(segs):
    """節 i（区間 i の終わり）までの弧長。節 -1（始点）が 0。"""
    L = [seg_length(seg_ctrl(segs, i)) for i in range(len(segs))]
    return np.concatenate([[0], np.cumsum(L)]), L


def rotate(segs, k):
    """節 k が最後（= 始点）になるよう回す。"""
    k = (k + 1) % len(segs)
    return segs[k:] + segs[:k]


def pick_start(fref, others):
    """全部の太さで対応がよく付く角を基準の始点に選ぶ。"""
    best, bi = None, 0
    for i, f in enumerate(fref):
        s = sum(float(cost_matrix([f], fo).min()) for fo in others) - (50 if f[3] else 0)
        if best is None or s < best:
            best, bi = s, i
    return bi


def align_contours(contours, R=None):
    """contours: {weight: 区間の列}（同じ輪郭の 4 つの太さ。向きはそろっていること）。
    返り値: {weight: 区間の列}（区間の数・種類がそろったもの）、並べ合わせの費用の合計"""
    ws = list(contours)
    R = R or (REF if REF in contours else ws[0])
    ref = contours[R]
    fref = node_features(ref)
    a0 = pick_start(fref, [node_features(contours[w]) for w in ws if w != R])
    ref = rotate(ref, a0)  # 始点 = 節 a0 → 回したあとは節 n-1 が始点。並べ合わせでは節を始点から数える
    n = len(ref)
    # 回したあと、始点は「最後の区間の終わり」。並べ合わせの番号は 0 = 始点、k = 区間 k-1 の終わり
    def order(segs):
        m = len(segs)
        return [m - 1] + list(range(m - 1))
    fr = node_features(ref)
    fr_o = [fr[i] for i in order(ref)]
    cum_r, _ = cum_lengths(ref)
    # 基準の節の弧長（並べ合わせの番号 k の節は cum_r[k]、始点は 0）
    s_ref = [0.0] + [float(cum_r[k]) for k in range(1, n)]
    Lr = float(cum_r[-1])
    aligned = {}
    total = 0.0
    slots = [(s, R, k) for k, s in enumerate(s_ref)]  # (基準の弧長, 出どころ, 番号)
    native = {R: {k: k for k in range(n)}}  # weight → {枠の番号候補: 自分の節の番号}
    maps = {}
    for w in ws:
        if w == R:
            continue
        segs = contours[w]
        fo = node_features(segs)
        c, r, path = align_cyclic(fr_o, fo, 0)
        total += c
        segs = rotate(segs, r)  # 節 r が始点
        aligned[w] = segs
        m = len(segs)
        cum_w, _ = cum_lengths(segs)
        s_w = [0.0] + [float(cum_w[k]) for k in range(1, m)]
        Lw = float(cum_w[-1])
        # 対応した組（基準の弧長, 自分の弧長）。輪を閉じるため最後に (Lr, Lw)
        pairs = [(s_ref[i], s_w[j]) for i, j in path if i is not None and j is not None] + [(Lr, Lw)]
        pr = np.array([p[0] for p in pairs]); pw = np.array([p[1] for p in pairs])
        maps[w] = (pr, pw)
        native[w] = {}
        for i, j in path:
            if j is None:
                continue
            if i is not None:
                native[w][("ref", i)] = j
            else:
                s = float(np.interp(s_w[j], pw, pr))
                slots.append((s, w, j))
                native[w][(w, j)] = j
    aligned[R] = ref
    # 枠の列を基準の弧長で並べる（同じ所は出どころの順）
    slots.sort(key=lambda s: (s[0], 0 if s[1] == R else 1 + WEIGHTS.index(s[1]), s[2]))
    keys = [("ref", k) if src == R else (src, k) for s, src, k in slots]
    out = {}
    for w in ws:
        segs = aligned[w]
        if w == R:
            own = {("ref", k): k for k in range(n)}
            pr = pw = None
        else:
            own = native[w]
            pr, pw = maps[w]
        cum_w, _ = cum_lengths(segs)
        m = len(segs)
        s_w = [0.0] + [float(cum_w[k]) for k in range(1, m)]
        Lw = float(cum_w[-1])
        # 各枠の、自分の輪郭での弧長の位置（自分の節ならその節）
        pos = []
        for (s, src, k), key in zip(slots, keys):
            if key in own:
                pos.append(("node", own[key]))
            else:
                sw = s if pr is None else float(np.interp(s, pr, pw))
                pos.append(("at", sw))
        out[w] = cut_at(segs, pos, s_w, Lw)
    # 区間の種類をそろえる（どれかが曲線なら全部曲線）
    K = len(keys)
    for k in range(K):
        if any(out[w][k][0] == "curve" for w in ws):
            for w in ws:
                if out[w][k][0] == "line":
                    p0 = out[w][k - 1][2]
                    c = as_cubic([p0, out[w][k][2]])
                    out[w][k] = ["curve", [c[1], c[2]], out[w][k][2], out[w][k][3]]
    return out, total


def cut_at(segs, pos, s_w, Lw):
    """segs（節 0 = 始点 = 最後の区間の終わり、区間 j は節 j → 節 j+1）を、枠の列 pos で分ける。
    pos[k] は ("node", 自分の節の番号) か ("at", 自分の輪郭での弧長)。pos[0] は始点。
    返り値の区間 k は枠 k → 枠 k+1（最後の区間は最後の枠 → 始点）。"""
    m = len(segs)
    if pos[0] != ("node", 0):
        raise RuntimeError(f"始点が枠 0 でない: {pos[0]}")
    bnd = list(s_w) + [Lw]
    out, cur, inner = [], 0, []
    for kind, v in list(pos[1:]) + [("node", m)]:
        if kind == "at":
            inner.append(v)
            continue
        if v != cur + 1:
            raise RuntimeError(f"節の順が飛んだ: {cur} → {v}")
        a, b = bnd[cur], bnd[cur + 1]
        fr = sorted(min(max((x - a) / (b - a), 0.0), 1.0) if b - a > 1e-9 else 0.5 for x in inner)
        pieces = split_ctrl(seg_ctrl(segs, cur), fr)
        for pc in pieces[:-1]:
            out.append(make_seg(pc, True))
        out.append(make_seg(pieces[-1], segs[cur][3]))
        cur, inner = v, []
    return out


def split_ctrl(ctrl, fracs):
    """区間を弧長の割合 fracs（昇順）で分ける。"""
    if not fracs:
        return [ctrl]
    if len(ctrl) == 2:
        p0, p1 = ctrl
        ps = [p0] + [(p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f) for f in fracs] + [p1]
        return [[a, b] for a, b in zip(ps, ps[1:])]
    ts = [t_at_fraction(ctrl, f) for f in fracs]
    out, cur, t_prev = [], ctrl, 0.0
    for t in ts:
        tt = (t - t_prev) / (1 - t_prev) if 1 - t_prev > 1e-12 else 0.0
        a, cur = split_cubic(cur, min(max(tt, 0.0), 1.0))
        out.append(a)
        t_prev = t
    out.append(cur)
    return out


def make_seg(ctrl, smooth):
    if len(ctrl) == 2:
        return ["line", [], ctrl[1], smooth]
    return ["curve", [ctrl[1], ctrl[2]], ctrl[3], smooth]


# ---- 字ごと ----
def glyph_contours(glyph):
    return [contour_segments([(p.x, p.y, p.type, p.smooth) for p in c.points]) for c in glyph.contours]


def reverse_segs(segs):
    n = len(segs)
    out = []
    for i in reversed(range(n)):
        t, offs, _, _ = segs[i]
        prev = segs[i - 1]
        out.append([t, list(reversed(offs)), prev[2], prev[3]])
    return out


def poly_area(segs):
    """取っ手も含めた多角形の面積（向きを見るだけ）。"""
    pts = [q for s in segs for q in list(s[1]) + [s[2]]]
    return 0.5 * sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))


def bbox(segs):
    pts = [q for s in segs for q in list(s[1]) + [s[2]]]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def contour_match_cost(a, b):
    ba, bb = bbox(a), bbox(b)
    ca = ((ba[0] + ba[2]) / 2, (ba[1] + ba[3]) / 2); cb = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
    size = abs((ba[2] - ba[0]) - (bb[2] - bb[0])) + abs((ba[3] - ba[1]) - (bb[3] - bb[1]))
    turn = 0 if (poly_area(a) >= 0) == (poly_area(b) >= 0) else 1000
    return math.hypot(ca[0] - cb[0], ca[1] - cb[1]) + size + turn


def match_contours(ref_list, other_list):
    from scipy.optimize import linear_sum_assignment
    C = np.array([[contour_match_cost(a, b) for b in other_list] for a in ref_list])
    r, c = linear_sum_assignment(C)
    return [int(x) for x in c[np.argsort(r)]], float(C[r, c].sum())


def align_glyph(cs):
    """cs: {weight: [区間の列, ...]}（輪郭の数が同じ）。返り値: {weight: [区間の列, ...]}（並びもそろえる）。"""
    ref = cs[REF]
    ordered = {REF: ref}
    for w in cs:
        if w == REF:
            continue
        perm, _ = match_contours(ref, cs[w])
        lst = []
        for i, k in enumerate(perm):
            segs = cs[w][k]
            if (poly_area(segs) >= 0) != (poly_area(ref[i]) >= 0):
                segs = reverse_segs(segs)
            lst.append(segs)
        ordered[w] = lst
    out = {w: [] for w in cs}
    for i in range(len(ref)):
        res, _ = align_contours({w: ordered[w][i] for w in cs})
        for w in cs:
            out[w].append(res[w])
    return out
