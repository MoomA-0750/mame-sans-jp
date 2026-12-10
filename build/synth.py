"""A（合成）の原型: Regular の輪郭を、点の構造を変えずに太らせる・細らせる。

1. on curve の点を、前後の接線（隣の点への向き）の法線の二等分の方向へずらす（FreeType の
   FT_Outline_EmboldenXY と同じ式。横と縦で量を変えられる）。ほぼ折り返す角は動かさない
2. off curve の点は、付いている on curve と一緒に動かし、取っ手の向きは保ったまま、長さを区間の弦の
   伸び縮みの比で変える（円を太らせると取っ手も伸びる）
3. 細らせたとき、小さな丸い角（半径 < ずらす量）では区間の向きが裏返って突起になる。弦の向きが元と
   逆になった区間は、両端と取っ手を、前後の接線の交点 1 点に畳む（点の数は変えない）
点の数・種類・順番は Regular と同じなので、必ず補間できる。
- xs: 縦画の太さの増分（左右の合計、UFO の単位）、ys: 横画の太さの増分（上下の合計）。負なら細る
"""
import math
from collections import Counter

import numpy as np

CORNER = 40.0  # これより弦の短い曲線は「角の丸み」とみなし、大きさを変えずに平行に動かす
GAP_K = 0.4  # ずらす量の上限: 動く向きにある隣の輪郭までの距離のこの割合（すき間・画の潰れを防ぐ）


def signed_area(pts):
    return 0.5 * sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))


def _unit(dx, dy):
    l = math.hypot(dx, dy)
    return (dx / l, dy / l) if l > 1e-9 else None


def _neighbor_dir(pts, i, step):
    """i から step 方向（-1 / +1）に、位置の違う最初の点への単位ベクトル（i から見た向き）。"""
    n = len(pts)
    k = (i + step) % n
    while k != i:
        u = _unit(pts[k][0] - pts[i][0], pts[k][1] - pts[i][1])
        if u is not None:
            return u, k
        k = (k + step) % n
    return None, None


def _intersect(p, u, q, v):
    """直線 p + s u と q + t v の交点（平行なら None）。"""
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-6:
        return None
    s = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return (p[0] + s * u[0], p[1] + s * u[1])


def free_distance(p, u, edges):
    """点 p から向き u へ飛ばした光線が、ほかの辺（edges: E×4 の配列）に最初に当たるまでの距離。"""
    if edges is None or not len(edges):
        return math.inf
    a, b = edges[:, :2], edges[:, 2:]
    e = b - a
    ap = a - np.asarray(p)
    den = u[0] * e[:, 1] - u[1] * e[:, 0]
    ok = np.abs(den) > 1e-9
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (ap[:, 0] * e[:, 1] - ap[:, 1] * e[:, 0]) / den
        s = (ap[:, 0] * u[1] - ap[:, 1] * u[0]) / den
    hit = ok & (t > 1.0) & (s >= 0) & (s <= 1)
    return float(t[hit].min()) if hit.any() else math.inf


def embolden_contour(pts, types, xs, ys, sign, edges=None):
    """pts: [(x, y)]、types: 各点の種類（None = off curve）。sign: 外へ広がる向き（+1 / -1）。
    edges: 字の全部の輪郭の辺（制御点を結んだ折れ線）。あれば、ずらす量を隣の輪郭までの距離の GAP_K 倍に抑える。"""
    n = len(pts)
    on = [i for i in range(n) if types[i] is not None]
    if n < 2 or not on:
        return list(pts)
    xstr, ystr = xs / 2.0, ys / 2.0
    new = list(pts)
    # 角の丸み: 弦の短い曲線の区間。両端の点は、区間の手前の接線と先の接線でできる尖った角として動かす
    # （どちらの端も同じだけ動くので、丸みの大きさは変わらない。元の太字も角の丸みは小さいまま）
    corner_of = {}
    arcs = []
    for idx, i in enumerate(on):
        j = on[(idx + 1) % len(on)]
        if j == i or (j - i) % n <= 1:
            continue
        if math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]) < CORNER:
            arcs.append((i, j))
    used = Counter(x for a in arcs for x in a)
    for i, j in arcs:
        if used[i] == 1 and used[j] == 1:
            corner_of[i] = corner_of[j] = (i, j)
    # 1) on curve を動かす
    for i in on:
        p = pts[i]
        ci, cj = corner_of.get(i, (i, i))
        a, j = _neighbor_dir(pts, ci, -1)  # 前の点への向き（角の丸みなら丸みの手前）
        b, k = _neighbor_dir(pts, cj, +1)  # 次の点への向き（角の丸みなら丸みの先）
        if a is None or b is None:
            continue
        ins = (-a[0], -a[1])  # 入ってくる向き
        outs = b
        d = ins[0] * outs[0] + ins[1] * outs[1]
        if d <= -0.9375:
            continue
        d += 1.0
        sx = sign * (ins[1] + outs[1]) / d
        sy = -sign * (ins[0] + outs[0]) / d
        dx, dy = sx * xstr, sy * ystr
        m = math.hypot(dx, dy)
        if edges is not None and m > 1e-6:
            # 動く向きの空き（太らせるなら隣の画まで、細らせるなら画の反対側まで）の GAP_K 倍までにする
            room = free_distance(p, (dx / m, dy / m), edges)
            if m > GAP_K * room:
                dx, dy = dx * GAP_K * room / m, dy * GAP_K * room / m
        new[i] = (p[0] + dx, p[1] + dy)
    # 区間（on curve から次の on curve まで）
    segs = []
    for idx, i in enumerate(on):
        j = on[(idx + 1) % len(on)]
        offs = []
        k = (i + 1) % n
        while k != j:
            offs.append(k)
            k = (k + 1) % n
        segs.append((i, offs, j))
    # 3) 向きが裏返った区間を、前後の接線の交点に畳む
    for i, offs, j in segs:
        oc = (pts[j][0] - pts[i][0], pts[j][1] - pts[i][1])
        nc = (new[j][0] - new[i][0], new[j][1] - new[i][1])
        if math.hypot(*oc) < 1e-6 or oc[0] * nc[0] + oc[1] * nc[1] > 0:
            continue
        a, _ = _neighbor_dir(pts, i, -1)
        b, _ = _neighbor_dir(pts, j, +1)
        x = None
        if a is not None and b is not None:
            x = _intersect(new[i], a, new[j], b)
        if x is None or math.hypot(x[0] - new[i][0], x[1] - new[i][1]) > 4 * max(abs(xstr), abs(ystr)) + 1:
            x = ((new[i][0] + new[j][0]) / 2, (new[i][1] + new[j][1]) / 2)
        new[i] = new[j] = x
    # 2) off curve を、付いている on curve と一緒に動かし、長さを弦の比で変える
    for i, offs, j in segs:
        if not offs:
            continue
        oc = math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1])
        nc = math.hypot(new[j][0] - new[i][0], new[j][1] - new[i][1])
        r = min(nc / oc, 3.0) if oc > 1e-6 else 1.0
        half = len(offs) / 2
        for m, k in enumerate(offs):
            base = i if m < half else j
            new[k] = (new[base][0] + (pts[k][0] - pts[base][0]) * r,
                      new[base][1] + (pts[k][1] - pts[base][1]) * r)
    return new


def glyph_edges(contours):
    segs = []
    for c in contours:
        for i in range(len(c)):
            x0, y0 = c[i - 1][0], c[i - 1][1]
            x1, y1 = c[i][0], c[i][1]
            segs.append((x0, y0, x1, y1))
    return np.array(segs, dtype=float) if segs else None


def embolden_glyph(contours, xs, ys, limit_gap=True):
    """contours: [[(x, y, type)]]（UFO の点の並び）。返り値: 同じ形の列で座標だけ変えたもの。"""
    pts_only = [[(x, y) for x, y, _ in c] for c in contours]
    total = sum(signed_area(p) for p in pts_only)
    # 外側の輪郭の向き: 面積の合計が正（反時計回りが外、UFO / PostScript の流儀）なら +1
    sign = 1 if total >= 0 else -1
    edges = glyph_edges(contours) if limit_gap else None
    out = []
    for c, p in zip(contours, pts_only):
        moved = embolden_contour(p, [t for _, _, t in c], xs, ys, sign, edges)
        out.append([(x, y, t) for (x, y), (_, _, t) in zip(moved, c)])
    return out
