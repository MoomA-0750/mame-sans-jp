"""F0b-2: 太さによって画のつながり方（輪郭の数・穴の数）が違う字を、4 つの太さで同じ「塊」の組にそろえる。

元の 4 つの太さは、どれも重なりを除いた輪郭（つながった塊ごとに 1 つの輪郭）で描かれている。太い太さでは
画が触れて塊がつながり、輪郭が減る。手順（字ごと）
1. 塊（外の輪郭 + その中の穴）がいちばん多い太さを手本 T にする。T の塊 1 つを「部品」と呼ぶ
2. ほかの太さ W の塊を T の部品に対応させる（塗りの重なりの大きさ）。W の 1 つの塊に T の部品が 2 つ以上
   入っていたら、その塊を切る:
   - W の塊の縁を細かく区切り、それぞれ最も近い T の部品の印を付ける（その塊に入る部品の中から選ぶ）
   - 印の変わる所（継ぎ目）を、近くの角の節に寄せる。部品の組ごとに、向きが逆の継ぎ目どうしを近いもの
     から対にして、直線で結ぶ（切り口）。切り口は塊の中を通ること
   - 縁と切り口をたどって輪を作り直し、印ごとに部品の輪郭にする。見えている縁は元の曲線のまま、
     切り口は隣の部品と接する（重ならない、すき間も無い）ので、塗りは元と同じ
3. 穴: 部品ごとに 4 つの太さの穴を対応させる。ある太さに無い穴は、ほかの太さの穴を中心に縮めた点
   （面積 0 の輪郭）として足す（太くなるにつれ穴が閉じる）
4. 輪郭ごとに f0b_align で点の構造をそろえる
切れない字（継ぎ目が 3 つの部品にまたがる・切り口が塊の外に出る・T が W の分かれ方を持っていない等）は
理由を返す（当てはめに回す）。
"""
import math

import numpy as np
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.pens.pointPen import PointToSegmentPen
from scipy.spatial import cKDTree

from f0b_align import (REF, WEIGHTS, align_contours, bbox, contour_match_cost, poly_area, reverse_segs,
                       seg_ctrl, seg_length, segments_points, split_ctrl, make_seg, bez)

RES = 4.0          # 縁を区切る長さ（単位）
MIN_RUN = 24.0     # これより短い印の区切りは、前後に吸収する
MIN_RUNS = [24.0, 48.0, 96.0]
SNAP = 30.0        # 継ぎ目を角の節に寄せる距離（弧長）
SNAP_CONCAVE = 90.0  # 凹んだ角なら、ここまで離れていても寄せる
RASTER = 160       # 重なりを測る解像度（1 em）
PREF = ["Regular", "Bold", "Thin", "ExtraBold"]  # 手本の選び方（塊の数が同じとき）


class Fail(Exception):
    pass


# ---- 形の道具 ----
def flatten(segs, step=RES):
    """輪を点の列にする。返り値: 点 (N, 2)、各点の (区間の番号, 区間の中の弧長の割合)、各点の輪の弧長"""
    pts, where, arc = [], [], []
    s0 = 0.0
    for j in range(len(segs)):
        ctrl = seg_ctrl(segs, j)
        L = seg_length(ctrl)
        k = max(1, int(math.ceil(L / step)))
        if len(ctrl) == 2:
            ts = [i / k for i in range(k)]
            fr = ts
        else:
            from f0b_align import t_at_fraction
            fr = [i / k for i in range(k)]
            ts = [t_at_fraction(ctrl, f) for f in fr]
        for t, f in zip(ts, fr):
            pts.append(bez(ctrl, t))
            where.append((j, f))
            arc.append(s0 + f * L)
        s0 += L
    return np.array(pts), where, np.array(arc), s0


K_TAN = 80.0  # 縁の向き（接線）の重み。向きが逆の縁（すき間の向こう側の画）を取り違えないため


def feats(segs, step=RES):
    """縁の点ごとの (x, y, K*接線x, K*接線y)。"""
    pts = flatten(segs, step)[0]
    d = np.roll(pts, -1, axis=0) - np.roll(pts, 1, axis=0)
    n = np.hypot(d[:, 0], d[:, 1])[:, None]
    t = np.where(n > 1e-9, d / np.maximum(n, 1e-9), 0.0)
    return np.hstack([pts, K_TAN * t])


def seg_feat(ctrl):
    if len(ctrl) == 2:
        p = ((ctrl[0][0] + ctrl[1][0]) / 2, (ctrl[0][1] + ctrl[1][1]) / 2)
        d = (ctrl[1][0] - ctrl[0][0], ctrl[1][1] - ctrl[0][1])
    else:
        p = bez(ctrl, 0.5)
        q0, q1 = bez(ctrl, 0.45), bez(ctrl, 0.55)
        d = (q1[0] - q0[0], q1[1] - q0[1])
    n = math.hypot(*d) or 1.0
    return [p[0], p[1], K_TAN * d[0] / n, K_TAN * d[1] / n]


def winding_inside(loops_flat, pts):
    """点が塗りの中か（nonzero）。loops_flat: [(N,2) 配列]"""
    pts = np.asarray(pts, dtype=float)
    wn = np.zeros(len(pts), dtype=int)
    for poly in loops_flat:
        a = poly; b = np.roll(poly, -1, axis=0)
        for (x0, y0), (x1, y1) in zip(a, b):
            up = (y0 <= pts[:, 1]) & (y1 > pts[:, 1])
            dn = (y0 > pts[:, 1]) & (y1 <= pts[:, 1])
            cross = (x1 - x0) * (pts[:, 1] - y0) - (pts[:, 0] - x0) * (y1 - y0)
            wn += (up & (cross > 0)).astype(int)
            wn -= (dn & (cross < 0)).astype(int)
    return wn != 0


def components(loops):
    """輪の列 → 塊の列 [(外の輪の番号, [穴の番号...])]。外 = 面積が正。"""
    flats = [flatten(l, 12)[0] for l in loops]
    areas = [poly_area(l) for l in loops]
    outers = [i for i, a in enumerate(areas) if a > 0]
    comps = {i: [] for i in outers}
    for h, a in enumerate(areas):
        if a > 0:
            continue
        p = flats[h][0:1]
        best = None
        for o in outers:
            if winding_inside([flats[o]], p)[0]:
                if best is None or areas[o] < areas[best]:
                    best = o
        if best is None:
            raise Fail("穴を囲む輪郭が無い")
        comps[best].append(h)
    return [(o, comps[o]) for o in outers]


def mask(loops, idxs):
    pen = FreeTypePen(None)
    pp = PointToSegmentPen(pen)
    for i in idxs:
        pp.beginPath()
        for x, y, t, sm in segments_points(loops[i]):
            pp.addPoint((x, y), segmentType=t)
        pp.endPath()
    s = RASTER / 1000.0
    return pen.array(width=RASTER * 1.4, height=RASTER * 1.4, transform=(s, 0, 0, s, RASTER * 0.2, RASTER * 0.4),
                     contain=False, evenOdd=False) > 0.5


# ---- 切り分け ----
def norm_pos(segs, pos):
    """(区間 j, 割合 f) で f が 0 なら、前の区間の終わり (j-1, 1.0) にする。"""
    j, f = pos
    if f <= 1e-6:
        return ((j - 1) % len(segs), 1.0)
    return (j, min(f, 1.0))


def split_loop_at(segs, cuts):
    """輪を位置 cuts（[(区間 j, 割合 f)]、norm_pos 済み）で分け、新しい区間の列と、各位置の節の番号
    （新しい区間の終わり）を返す。"""
    by_seg = {}
    for k, (j, f) in enumerate(cuts):
        by_seg.setdefault(j, []).append((f, k))
    out, node_of = [], {}
    for j in range(len(segs)):
        items = sorted(by_seg.get(j, []))
        inner = [(f, k) for f, k in items if f < 1 - 1e-6]
        pieces = split_ctrl(seg_ctrl(segs, j), [f for f, _ in inner])
        for pc, (f, k) in zip(pieces[:-1], inner):
            out.append(make_seg(pc, True))
            node_of[k] = len(out) - 1
        out.append(make_seg(pieces[-1], segs[j][3]))
        for f, k in items:
            if f >= 1 - 1e-6:
                node_of[k] = len(out) - 1
    return out, node_of


def label_loop(segs, tree, tree_lab, allowed, min_run=MIN_RUN):
    """輪の縁を区切って最も近い部品の印を付け、短い区切りを吸収する。返り値: 点の (区間, 割合)、弧長、印"""
    pts, where, arc, L = flatten(segs)
    q = feats(segs)
    d, idx = tree.query(q, k=min(64, len(tree_lab)))
    labs = tree_lab[idx]
    ok = np.isin(labs, list(allowed))
    d = np.where(ok, d, np.inf)
    lab = labs[np.arange(len(pts)), np.argmin(d, axis=1)]
    # 短い区切りの吸収（輪なので回して扱う）
    lab = list(lab)
    for _ in range(3):
        runs = runs_of(lab, arc, L)
        if len(runs) <= 1:
            break
        changed = False
        for (a, b, l, length) in runs:
            if length < min_run:
                prev = lab[(a - 1) % len(lab)]
                for i in range(a, b):
                    lab[i % len(lab)] = prev
                changed = True
                break
        if not changed:
            break
    return where, arc, L, lab


def runs_of(lab, arc, L):
    n = len(lab)
    if all(x == lab[0] for x in lab):
        return [(0, n, lab[0], L)]
    start = next(i for i in range(n) if lab[i] != lab[i - 1])
    runs = []
    i = start
    while True:
        j = i + 1
        while lab[j % n] == lab[i % n] and (j - start) < n:
            j += 1
        a_arc = arc[i % n]; b_arc = arc[j % n]
        length = (b_arc - a_arc) % L if j - i < n else L
        runs.append((i, j, lab[i % n], length))
        if j - start >= n:
            break
        i = j
    return runs


def node_arcs(segs):
    s, out = 0.0, []
    for j in range(len(segs)):
        s += seg_length(seg_ctrl(segs, j))
        out.append(s)  # 節 j（区間 j の終わり）の弧長
    return out


def concave_flags(segs):
    """節が凹んだ角か（輪の向きに対して逆に曲がる角）。"""
    from f0b_align import node_features
    sign = 1 if poly_area(segs) > 0 else -1
    out = []
    for p, tin, tout, corner in node_features(segs):
        cross = tin[0] * tout[1] - tin[1] * tout[0]
        out.append(bool(corner and cross * sign < 0))
    return out


def corner_flags(segs):
    from f0b_align import node_features
    return [f[3] for f in node_features(segs)]


def cut_component(loops, comp_loops, pieces_T, allowed, min_run=MIN_RUN):
    """W の 1 つの塊（輪の番号の列）を、T の部品 allowed で切る。
    pieces_T: {部品の印: 点の配列（その部品の縁）}。返り値: {印: [輪...]}"""
    tree_pts = np.concatenate([pieces_T[k] for k in allowed])
    tree_lab = np.concatenate([[k] * len(pieces_T[k]) for k in allowed])
    tree = cKDTree(tree_pts)
    comp_flat = [flatten(loops[i], 2)[0] for i in comp_loops]
    trans = []  # (輪の番号, (区間, 割合), 前の印, 後の印, 点)
    loop_label = {}
    for li in comp_loops:
        segs = loops[li]
        where, arc, L, lab = label_loop(segs, tree, tree_lab, allowed, min_run)
        n = len(lab)
        changes = [i for i in range(n) if lab[i] != lab[i - 1]]
        if not changes:
            loop_label[li] = lab[0]
            continue
        nar = node_arcs(segs)
        corner = corner_flags(segs)
        concave = concave_flags(segs)
        for i in changes:
            s = arc[i]
            # 近くの角の節に寄せる（凹んだ角を優先: 画の継ぎ目はふつう凹んだ角になる）
            best = None
            for j, sj in enumerate(nar):
                dd = min(abs(sj - s), L - abs(sj - s))
                if concave[j] and dd <= SNAP_CONCAVE and (best is None or dd < best[0]):
                    best = (dd, j)
            if best is None:
                for j, sj in enumerate(nar):
                    dd = min(abs(sj - s), L - abs(sj - s))
                    if corner[j] and dd <= SNAP and (best is None or dd < best[0]):
                        best = (dd, j)
            if best is not None:
                pos = (best[1], 1.0)
            else:
                pos = norm_pos(segs, where[i])
            trans.append([li, pos, lab[i - 1], lab[i]])
    # 継ぎ目をまとめる。3 つの部品が 1 か所で接する所（A→B・B→C・C→A）は、3 つの継ぎ目の中心から Y の字に切る。
    # 残りは印の組ごとに (A→B) と (B→A) を近いものから対にして、直線で切る
    from scipy.optimize import linear_sum_assignment
    P = {id(t): pos_point(loops[t[0]], t[1]) for t in trans}
    rest = list(trans)
    groups = []  # [(継ぎ目の列, 中心 or None)]

    def imbalance(lst):
        d = {}
        for t in lst:
            a_, b_ = t[2], t[3]
            key = tuple(sorted((a_, b_)))
            d[key] = d.get(key, 0) + (1 if (a_, b_) == key else -1)
        return {k: v for k, v in d.items() if v}

    while imbalance(rest):
        best = None
        for x in rest:
            for y in rest:
                if y[2] != x[3] or y[3] == x[2] or y is x:
                    continue
                for z in rest:
                    if z[2] != y[3] or z[3] != x[2] or z is x or z is y:
                        continue
                    per = math.dist(P[id(x)], P[id(y)]) + math.dist(P[id(y)], P[id(z)]) + math.dist(P[id(z)], P[id(x)])
                    if best is None or per < best[0]:
                        best = (per, (x, y, z))
        if best is None or best[0] > 600:
            raise Fail("継ぎ目の数が合わない（4 つ以上の部品が 1 か所で接する等）")
        g = best[1]
        hub = tuple(np.mean([P[id(t)] for t in g], axis=0))
        groups.append((list(g), hub))
        rest = [t for t in rest if all(t is not u for u in g)]
    keys = {tuple(sorted((t[2], t[3]))) for t in rest}
    for a, b in keys:
        X = [t for t in rest if (t[2], t[3]) == (a, b)]
        Y = [t for t in rest if (t[2], t[3]) == (b, a)]
        C = np.array([[math.dist(P[id(p)], P[id(q)]) for q in Y] for p in X])
        r, c = linear_sum_assignment(C)
        for i, j in zip(r, c):
            groups.append(([X[i], Y[j]], None))
    # 切り口（線分）の列
    cut_lines = []
    for g, hub in groups:
        if hub is None:
            cut_lines.append((P[id(g[0])], P[id(g[1])]))
        else:
            cut_lines += [(P[id(t)], hub) for t in g]
    # 切り口が塊の中を通るか（縁の上をなぞる切り口も許す: 画が縁に沿って接している所）
    bpts = np.concatenate(comp_flat)
    btree = cKDTree(bpts)
    for p, q in cut_lines:
        if math.dist(p, q) < 1e-6:
            continue  # 画が 1 点で触れている所（輪がその点を 2 回通る）。長さ 0 の切り口で分かれる
        ts = np.linspace(0.08, 0.92, 12)
        mid = np.array([(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in ts])
        inside = winding_inside(comp_flat, mid)
        near = btree.query(mid)[0] <= 2.5
        if not (inside | near).all():
            raise Fail("切り口が塊の外を通る")
    # 切り口どうしが交わらないか
    for i in range(len(cut_lines)):
        for j in range(i + 1, len(cut_lines)):
            if seg_cross(*cut_lines[i], *cut_lines[j]):
                raise Fail("切り口が交わる")
    # 輪を継ぎ目で分ける
    new_loops, nodeid = {}, {}
    for li in comp_loops:
        ts_ = [(k, t) for k, t in enumerate(trans) if t[0] == li]
        segs2, node_of = split_loop_at(loops[li], [t[1] for _, t in ts_])
        new_loops[li] = segs2
        for (k, t), kk in zip(ts_, range(len(ts_))):
            nodeid[k] = (li, node_of[kk])
    # 同じ節に 2 つの継ぎ目が寄ったら失敗
    if len(set(nodeid.values())) != len(nodeid):
        raise Fail("2 つの継ぎ目が同じ節に寄った")
    # 継ぎ目 X→Y に着いたら（X の部品の縁の終わり）、同じまとまりの「?→X」の継ぎ目へ渡る（中心があれば経由する）
    partner = {}
    tid = {id(t): k for k, t in enumerate(trans)}
    for g, hub in groups:
        for t in g:
            nxt = next(u for u in g if u[3] == t[2])
            partner[nodeid[tid[id(t)]]] = (nodeid[tid[id(nxt)]], hub)
    # たどる: 縁の区間を進み、節が継ぎ目なら切り口を渡って相手の節から続ける
    used = set()
    out = {}
    seg_label = {}
    for li in comp_loops:
        if li in loop_label:
            continue
        # 各区間の印（区間の中ほどの最も近い部品）
        for j in range(len(new_loops[li])):
            ctrl = seg_ctrl(new_loops[li], j)
            _, k = tree.query(seg_feat(ctrl))
            seg_label[(li, j)] = tree_lab[k]
    for li in comp_loops:
        if li in loop_label:
            out.setdefault(loop_label[li], []).append(loops[li])
            continue
        for j0 in range(len(new_loops[li])):
            if (li, j0) in used:
                continue
            face, labs = [], []
            cur = (li, j0)
            guard = 0
            while cur not in used:
                guard += 1
                if guard > 10000:
                    raise Fail("たどりが終わらない")
                used.add(cur)
                l, j = cur
                seg = new_loops[l][j]
                face.append([seg[0], list(seg[1]), seg[2], seg[3]])
                labs.append(seg_label[(l, j)])
                end = (l, j)
                if end in partner:
                    (pl, pj), hub = partner[end]
                    q = new_loops[pl][pj][2]
                    if hub is not None:
                        face.append(["line", [], hub, False])
                    if math.dist(q, face[-1][2]) > 1e-6:
                        face.append(["line", [], q, False])
                    cur = (pl, (pj + 1) % len(new_loops[pl]))
                else:
                    cur = (l, (j + 1) % len(new_loops[l]))
            if cur != (li, j0):
                raise Fail("たどりが閉じない")
            vals, cnt = np.unique(labs, return_counts=True)
            out.setdefault(vals[np.argmax(cnt)], []).append(face)
    return out


def pos_point(segs, pos):
    j, f = pos
    ctrl = seg_ctrl(segs, j)
    if f >= 1.0:
        return ctrl[-1]
    pc = split_ctrl(ctrl, [f])[0]
    return pc[-1]


def seg_cross(p1, p2, p3, p4):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = o(p3, p4, p1), o(p3, p4, p2), o(p1, p2, p3), o(p1, p2, p4)
    return (d1 * d2 < -1e-6) and (d3 * d4 < -1e-6)


# ---- 字ごと ----
def pieces_of(loops):
    return components(loops)


def cut_weight(w, loops, cw, src):
    """太さ w の輪 loops（塊 cw）を、手本の部品 src（{印: [外の輪, 穴...]}）に合わせて切る。
    返り値: ({印: [外の輪, 穴...]}, 切ったか)"""
    from scipy.optimize import linear_sum_assignment
    keys = sorted(src)
    pieces = {k: np.concatenate([feats(l) for l in src[k]]) for k in keys}
    msrc = [mask(src[k], range(len(src[k]))) for k in keys]
    mw = [mask(loops, [o] + hs) for o, hs in cw]
    # 部品 → W の塊。1 対 1 で重なりが最大になる組を先に決め、残りの部品は重なりが最大の塊へ
    OV = np.array([[float((mt & m).sum()) for m in mw] for mt in msrc])
    CD = np.array([[math.dist(bcenter(src[k][0]), bcenter(loops[o])) for o, hs in cw] for k in keys])
    r, c = linear_sum_assignment(-(OV * 1000 - CD))
    assign = {keys[int(i)]: int(j) for i, j in zip(r, c)}
    for i, k in enumerate(keys):
        if k not in assign:
            assign[k] = int(np.argmax(OV[i] * 1000 - CD[i]))
    byc = {}
    for k, c in assign.items():
        byc.setdefault(c, []).append(k)
    if len(byc) != len(cw):
        raise Fail(f"{w} に、手本の部品が対応しない塊がある（手本がつないでいる所を {w} が離している）")
    res, did_cut = {}, False
    for c, ks in byc.items():
        o, hs = cw[c]
        if len(ks) == 1:
            res[ks[0]] = [loops[o]] + [loops[h] for h in hs]
            continue
        did_cut = True
        # 印の短い区切りを吸収する長さを段々に長くして試す（継ぎ目の近くの印の揺れで、細い切れ端ができるため）
        err = None
        for mr in MIN_RUNS:
            try:
                parts = cut_component(loops, [o] + hs, pieces, ks, mr)
                got = {}
                for k in ks:
                    if k not in parts:
                        raise Fail(f"切ったら部品 {k} が無い")
                    pos = [l for l in parts[k] if poly_area(l) > 0]
                    if len(pos) != 1:
                        raise Fail(f"切った部品の外の輪が {len(pos)} 個")
                    got[k] = pos + [l for l in parts[k] if poly_area(l) <= 0]
                res.update(got)
                err = None
                break
            except Fail as e:
                err = e
        if err is not None:
            raise Fail(f"{w}: {err}")
    return res, did_cut


def to_pieces(cs, ws=WEIGHTS, pref=PREF, src_first="nb"):
    """cs: {weight: [輪...]}。返り値: (手本 T, {weight: {部品: [外の輪, 穴...]}}, 切ったか)
    T から近い太さの順に切り、切るときの手本は「T の側の隣の太さ（切ったあと）」を先に試し、だめなら T。"""
    ws = list(ws)
    comps = {w: components(cs[w]) for w in ws}
    nmax = max(len(c) for c in comps.values())
    T = next((w for w in pref if w in comps and len(comps[w]) == nmax), None)
    if T is None:
        T = next(w for w in PREF if w in comps and len(comps[w]) == nmax)
    ti = ws.index(T)
    result = {T: {k: [cs[T][o]] + [cs[T][h] for h in hs] for k, (o, hs) in enumerate(comps[T])}}
    did_cut = False
    for w in sorted((w for w in ws if w != T), key=lambda w: abs(ws.index(w) - ti)):
        i = ws.index(w)
        nb = ws[i - 1] if i > ti else ws[i + 1]
        err = None
        for srcw in dict.fromkeys([nb, T] if src_first == "nb" else [T, nb]):
            try:
                res, dc = cut_weight(w, cs[w], comps[w], result[srcw])
                err = None
                break
            except Fail as e:
                err = e
        if err is not None:
            raise err
        result[w] = res
        did_cut |= dc
    return T, result, did_cut


def bcenter(segs):
    b = bbox(segs)
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def collapse(segs):
    """輪を、その中心の 1 点に縮める（面積 0。穴が閉じた太さで使う）。"""
    b = bbox(segs)
    c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    return [[s[0], [c for _ in s[1]], c, s[3]] for s in segs]


def match_holes(holes):
    """holes: {weight: [穴...]}。返り値: 穴の枠の列 [{weight: 穴}]。塗りの重なり（IoU）で 1 対 1 に対応させる。"""
    from scipy.optimize import linear_sum_assignment
    slots = []
    for w in PREF:
        if w not in holes:
            continue
        hs = holes[w]
        if not hs:
            continue
        if not slots:
            slots = [{w: h} for h in hs]
            continue
        rep = [s.get(REF) or next(iter(s.values())) for s in slots]
        mr = [mask([h], [0]) for h in rep]
        mh = [mask([h], [0]) for h in hs]
        C = np.zeros((len(rep), len(hs)))
        for i in range(len(rep)):
            for j in range(len(hs)):
                inter = float((mr[i] & mh[j]).sum()); uni = float((mr[i] | mh[j]).sum()) or 1.0
                C[i, j] = inter / uni
        r, c = linear_sum_assignment(-C)
        used = set()
        for i, j in zip(r, c):
            if C[i, j] > 0.05 or math.dist(bcenter(rep[i]), bcenter(hs[j])) < 40:
                slots[i][w] = hs[j]
                used.add(j)
        for j, h in enumerate(hs):
            if j not in used:
                slots.append({w: h})
    return slots


class Raster:
    """輪の塗りを細かい格子に描いて、点が塗りの中かを速く引く（1 単位 = SC 画素）。"""
    SC, X0, Y0, W, H = 0.5, -400, -500, 2000, 2000

    def __init__(self, loops):
        pen = FreeTypePen(None)
        pp = PointToSegmentPen(pen)
        for l in loops:
            pp.beginPath()
            for x, y, t, sm in segments_points(l):
                pp.addPoint((x, y), segmentType=t)
            pp.endPath()
        sc = self.SC
        self.a = pen.array(width=int(self.W * sc), height=int(self.H * sc),
                           transform=(sc, 0, 0, sc, -self.X0 * sc, -self.Y0 * sc), contain=False, evenOdd=False) > 0.5

    def inside(self, pts):
        pts = np.asarray(pts, dtype=float)
        ix = np.clip(((pts[:, 0] - self.X0) * self.SC).astype(int), 0, self.a.shape[1] - 1)
        iy = np.clip((self.a.shape[0] - 1 - (pts[:, 1] - self.Y0) * self.SC).astype(int), 0, self.a.shape[0] - 1)
        return self.a[iy, ix]


def find_gap(hole, own, open_loops):
    """find_gap_within を、すき間の幅の上限を段々に広げて試す（の の尾と丸の間のように、細い太さで離れが大きい所）。"""
    for g in (70.0, 140.0):
        r = find_gap_within(hole, own, open_loops, g)
        if r is not None:
            return r
    return None


def find_gap_within(hole, own, open_loops, max_gap=70.0):
    """穴の無い太さ（open_loops）で、穴の所と外をつなぐすき間を探す。すき間 = 縁の 2 点 p・q で、近いのに
    縁に沿うと遠く（画の端と隣の画）、p-q の線が穴の無い太さでは白、穴のある太さ（own）では塗りで、
    穴の近くにあるもの。返り値: すき間の中点か None"""
    pts, ids, arcs, Ls = [], [], [], []
    for li, l in enumerate(open_loops):
        p, _, arc, L = flatten(l, 3)
        pts.append(p); ids += [li] * len(p); arcs.append(arc); Ls.append(L)
    P = np.concatenate(pts); ids = np.array(ids); A = np.concatenate(arcs)
    Lof = np.array([Ls[i] for i in ids])
    of = Raster(open_loops)
    hole_pts = flatten(hole, 3)[0]
    htree = cKDTree(hole_pts)
    tree = cKDTree(P)
    cands = []
    for i, j in tree.query_pairs(max_gap):
        p, q = P[i], P[j]
        d = math.dist(p, q)
        if d < 2:
            continue
        if ids[i] == ids[j]:
            along = abs(A[i] - A[j]); along = min(along, Lof[i] - along)
            if along < 3 * d + 20:
                continue  # 同じ縁の近い所（画の幅を横切るだけ）
        ts = np.linspace(0.15, 0.85, 6)
        mid = p[None, :] + (q - p)[None, :] * ts[:, None]
        if of.inside(mid).any() or not own.inside(mid).all():
            continue
        m = (p + q) / 2
        dh = htree.query(m)[0]
        if dh > 120:
            continue
        cands.append((d + 0.5 * dh, m, (q - p) / d, p, q))
    if not cands:
        return None
    # すき間らしい所のうち、そこを塞ぐと穴の所が外から切り離されるもの（本当の出入り口）を先に選ぶ。
    # 画の付け根の細い白い楔（ð の弧と縦の付け根など）は、近いのに縁に沿うと遠いが、塞いでも穴は開いたまま
    cands.sort(key=lambda c: c[0])
    tried = []
    for c in cands:
        if len(tried) >= 30:
            break
        if any(math.dist(c[1], t) < 12 for t in tried):
            continue
        tried.append(c[1])
        if gap_separates(of, hole, c[3], c[4]):
            return c[1], c[2]
    return cands[0][1], cands[0][2]


def gap_separates(of, hole, p, q):
    """穴の無い太さの塗り of（Raster）で、p-q の線を塗ると、穴の所の白がそれまでつながっていた白から
    切り離されるか（穴の所の側と、反対側の両方に、穴の所の 1/4 以上の白が残る）。反対側は外でも、別の穴でもよい。
    画の付け根の楔を塞ぐ線は、楔の先の小さな所を切り離すだけなので当たらない。"""
    from scipy.ndimage import label
    from PIL import Image, ImageDraw
    a0 = of.a
    sc = of.SC
    tx = lambda v: ((v[0] - of.X0) * sc, a0.shape[0] - 1 - (v[1] - of.Y0) * sc)
    im = Image.fromarray(a0.astype(np.uint8) * 255)
    ImageDraw.Draw(im).line([tx(p), tx(q)], fill=255, width=3)
    a1 = np.asarray(im) > 0
    hr = Raster([reverse_segs(hole) if poly_area(hole) < 0 else hole]).a
    hr0 = hr & ~a1
    if hr0.sum() < 4:
        return False
    lab0, _ = label(~a0)
    lab1, _ = label(~a1)
    c0 = np.bincount(lab0[hr0]).argmax()
    c1 = np.bincount(lab1[hr0]).argmax()
    if c0 == 0 or c1 == 0:
        return False
    before = (lab0 == c0)
    after = (lab1 == c1)
    near = after.sum()
    far = (before & ~a1 & ~after).sum()
    need = 0.25 * hr0.sum()
    return near >= need and far >= need


def find_slit(targets, hole, open_loops, own, m=None):
    """穴 hole を、targets（外の輪や同じ塊のほかの穴の輪の列）のどれかへつなぐ切れ目（幅 0）を探す。穴の無い太さの
    すき間（find_gap）の中点を通り、塗り（own）の中を通るもの。返り値: (targets の番号, その輪の位置, 穴の位置,
    すき間) か None"""
    if m is None:
        m = find_gap(hole, own, open_loops)
    if m is None:
        return None
    m, gdir = m
    ph, wh, _, _ = flatten(hole, 2)
    ih = np.argsort(np.hypot(*(ph - m).T))[:150]
    best = None
    for ti, tl in enumerate(targets):
        po, wo, _, _ = flatten(tl, 2)
        io = np.argsort(np.hypot(*(po - m).T))[:150]
        for i in ih:
            for j in io:
                p, q = ph[i], po[j]
                v = q - p
                L = float(np.hypot(*v))
                if L < 1e-6:
                    continue
                t = float(np.clip(np.dot(m - p, v) / (L * L), 0, 1))
                off = float(np.hypot(*(p + v * t - m)))
                if off > 45:
                    continue
                if abs(float(np.dot(v / L, gdir))) > 0.45:
                    continue  # すき間を横切る向きでなく、すき間の通り道に沿う向き（すき間の両端を結ぶ線にほぼ直交）
                ts = np.linspace(0.05, 0.95, 12)
                mid = p[None, :] + v[None, :] * ts[:, None]
                if not own.inside(mid).all():
                    continue
                if best is None or L + 2 * off < best[0]:
                    best = (L + 2 * off, ti, wo[j], wh[i])
    if best is None:
        return None
    _, ti, a_, b_ = best
    return ti, norm_pos(targets[ti], a_), norm_pos(hole, b_), (m, gdir)


def follow_slit(outer, hole, prev, own, max_move=120.0):
    """隣の太さの切れ目 prev（(外の端, 穴の端) の座標）に対応する切れ目を探す。穴の端は prev の穴の端に、
    外の端は prev の外の端に近く、向きが prev の切れ目に近く、塗りの中を通るもの。
    すき間の中点の近くを通る切れ目が見つからない太さ（画が太くて中点が画の中に入る等）で使う。"""
    po, wo, _, _ = flatten(outer, 2)
    ph, wh, _, _ = flatten(hole, 2)
    a, b = np.asarray(prev[0], float), np.asarray(prev[1], float)
    v0 = (a - b) / (np.hypot(*(a - b)) or 1.0)
    io = [i for i in np.argsort(np.hypot(*(po - a).T))[:150] if math.dist(po[i], a) <= max_move]
    ih = [i for i in np.argsort(np.hypot(*(ph - b).T))[:150] if math.dist(ph[i], b) <= max_move]
    best = None
    for i in ih:
        for j in io:
            p, q = ph[i], po[j]
            v = q - p
            L = float(np.hypot(*v))
            if L < 1e-6:
                continue
            cosang = float(np.dot(v / L, v0))
            if cosang < 0.8:
                continue
            ts = np.linspace(0.05, 0.95, 12)
            mid = p[None, :] + v[None, :] * ts[:, None]
            if not own.inside(mid).all():
                continue
            key = math.dist(p, b) + math.dist(q, a) + 100 * (1 - cosang)
            if best is None or key < best[0]:
                best = (key, wo[j], wh[i])
    if best is None:
        return None
    return norm_pos(outer, best[1]), norm_pos(hole, best[2])


def slit_merge(outer, hole, po, ph):
    """外の輪と穴を、幅 0 の切れ目で 1 つの輪にする: 外 → 切れ目 → 穴を一周 → 切れ目 → 外"""
    o2, no = split_loop_at(outer, [po])
    h2, nh = split_loop_at(hole, [ph])
    io, ih = no[0], nh[0]
    o_rot = o2[io + 1:] + o2[:io + 1]  # 最後の区間の終わり = 切れ目の点
    h_rot = h2[ih + 1:] + h2[:ih + 1]
    a, b = o_rot[-1][2], h_rot[-1][2]
    out = [list(x) for x in o_rot]
    out.append(["line", [], b, False])
    out += [list(x) for x in h_rot]
    out.append(["line", [], a, False])
    return out


def unify_glyph(cs, ws=WEIGHTS, opts=None):
    """cs: {weight: [輪...]}（f0b_align.glyph_contours の形）。ws: そろえる太さ（既定は 4 つ全部）。
    返り値: {weight: [輪...]}（輪の数と点の構造がそろったもの）、情報 dict
    ある太さに無い穴: その太さで穴の所が白（画が離れていて穴が開いている）なら、穴のある太さの側で、
    すき間の所に幅 0 の切れ目を入れて穴を外の輪へつなぐ（補間すると、すき間が少しずつ閉じる）。
    塗り（穴が潰れている）なら、穴を中心の点に縮めて足す"""
    ws = list(ws)
    opts = opts or {}
    T, pieces, did_cut = to_pieces(cs, ws, opts.get("pref", PREF), opts.get("src_first", "nb"))
    out = {w: [] for w in ws}
    holes_added = slits = 0
    slit_keys = []
    skip = {tuple(x) for x in opts.get("skip_slits", ())}
    for k in sorted(pieces[T]):
        outer = {w: pieces[w][k][0] for w in ws}
        slots = match_holes({w: pieces[w][k][1:] for w in ws})
        keep = []
        merged = set()
        for si, s_ in enumerate(slots):
            have = [w for w in ws if w in s_]
            miss = [w for w in ws if w not in s_]
            if not miss:
                keep.append(s_)
                continue
            src = s_[REF] if REF in s_ else s_[have[0]]
            hole_area = Raster([reverse_segs(src) if poly_area(src) < 0 else src]).a
            open_ws = []
            for m in miss:
                white = (hole_area & ~Raster(cs[m]).a).sum() / max(hole_area.sum(), 1)
                if white > 0.3:  # 穴の所の 3 割より多くが白 → 画が離れていて穴が開いている
                    open_ws.append(m)
            done = False
            if open_ws and opts.get("slit", True) and (int(k), si) not in skip:
                # 穴の無い太さに近い順に探す。つなぐ先は外の輪か、同じ塊のほかの穴（穴の無い太さで、その穴とつながって
                # いる所。四の ノ の先が壁に触れて穴が 2 つに分かれる等）。2 つ目の太さからは、隣の太さの切れ目に
                # 対応する所を先に探す（太さで切れ目の位置がずれると節の対応が崩れる）
                tkeys = ["o"] + [j for j in range(len(slots))
                                 if j != si and j not in merged and all(x in slots[j] for x in have)]
                cuts, gap, prev, tk = {}, None, None, None
                dist = lambda w: min(abs(WEIGHTS.index(m) - WEIGHTS.index(w)) for m in open_ws)
                for w in sorted(have, key=dist):
                    m = min(open_ws, key=lambda m: abs(WEIGHTS.index(m) - WEIGHTS.index(w)))
                    tl = {j: (outer[w] if j == "o" else slots[j][w]) for j in tkeys}
                    own = Raster([outer[w]] + [slots[j][w] for j in range(len(slots))
                                               if j not in merged and w in slots[j]])
                    r = None
                    if prev is not None:
                        r = follow_slit(tl[tk], s_[w], prev, own)
                        if r is not None:
                            r = (tk, *r, gap)
                    keys = tkeys if tk is None else [tk]
                    if r is None:
                        r = find_slit([tl[j] for j in keys], s_[w], cs[m], own)
                        if r is None and gap is not None:
                            r = find_slit([tl[j] for j in keys], s_[w], cs[m], own, gap)
                        if r is not None:
                            r = (keys[r[0]], *r[1:])
                    if r is None:
                        break
                    tk = r[0]
                    cuts[w] = r[1:3]
                    gap = r[3]
                    prev = (pos_point(tl[tk], r[1]), pos_point(s_[w], r[2]))
                else:
                    for w in have:
                        if tk == "o":
                            outer[w] = slit_merge(outer[w], s_[w], *cuts[w])
                        else:
                            slots[tk][w] = slit_merge(slots[tk][w], s_[w], *cuts[w])
                    merged.add(si)
                    slits += 1
                    slit_keys.append((int(k), si))
                    done = True
            if not done:
                keep.append(s_)
        res = align_contours(outer)[0]
        for w in ws:
            out[w].append(res[w])
        for s_ in keep:
            have = {w: s_[w] for w in ws if w in s_}
            res = align_contours(have)[0]
            if len(have) < len(ws):
                holes_added += 1
                src = res[REF] if REF in res else next(iter(res.values()))
                for w in ws:
                    if w not in res:
                        res[w] = collapse(src)
            for w in ws:
                out[w].append(res[w])
    return out, {"template": T, "cut": did_cut, "holes_added": holes_added, "slits": slits, "slit_keys": slit_keys}


def self_crossings(segs, m=8):
    """輪が自分と交わる区間の組 (i, j)（i <= j）。各区間を m 本の線に折って、隣り合わない線どうしの交わりを見る。"""
    P, lab = [], []
    for j in range(len(segs)):
        c = seg_ctrl(segs, j)
        k = m if len(c) > 2 else 1
        for t in range(k):
            P.append(bez(c, t / k) if len(c) > 2 else c[0])
            lab.append(j)
    A = np.array(P, float)
    n = len(A)
    if n < 4:
        return []
    B = np.roll(A, -1, axis=0)
    i, j = np.triu_indices(n, 2)
    keep = ~((i == 0) & (j == n - 1))
    i, j = i[keep], j[keep]

    def orient(p, q, r):
        return (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (r[:, 0] - p[:, 0])
    hit = ((orient(A[i], B[i], A[j]) * orient(A[i], B[i], B[j]) < 0)
           & (orient(A[j], B[j], A[i]) * orient(A[j], B[j], B[i]) < 0))
    return sorted({(int(lab[a]), int(lab[b])) for a, b in zip(i[hit], j[hit])})


def _moved(segs, q):
    new = []
    for i, (ty, offs, on, sm) in enumerate(segs):
        d0, d1 = q[i - 1], q[i]  # 区間 i は節 i-1 → 節 i
        if len(offs) == 2:
            offs2 = [(offs[0][0] + d0[0], offs[0][1] + d0[1]), (offs[1][0] + d1[0], offs[1][1] + d1[1])]
        else:
            offs2 = [(o[0] + d1[0], o[1] + d1[1]) for o in offs]
        new.append([ty, offs2, (on[0] + d1[0], on[1] + d1[1]), sm])
    return new


UNTWIST_ITERS = 12


def untwist(segs, q):
    """当てはめで輪が自分と交わったら（ねじれた所は nonzero で白く抜ける）、交わる区間の間の節の動きを、
    その外の節の動きから直線で補い直す（元の隣の太さの形を保ったまま寄せる）。範囲を広げながら繰り返す。"""
    n = len(segs)
    q = list(q)
    bad = set()
    base = set(self_crossings(segs))  # 隣の太さに元からある交わりは数えない
    for it in range(UNTWIST_ITERS):
        new = _moved(segs, q)
        x = [p for p in self_crossings(new) if p not in base]
        if not x:
            return new, q
        pad = 1 + it // 2
        for i, j in x:
            inner = j - i  # 節 i..j-1 の側
            if inner <= n - inner:
                lo, hi = i - 1 - pad, j + pad
            else:
                lo, hi = j - 1 - pad, i + n + pad
            for k in range(lo, hi + 1):
                bad.add(k % n)
        if len(bad) >= n - 1:
            q = [(0.0, 0.0)] * n
            continue
        start = next(k for k in range(n) if k not in bad)
        run, prev = [], start
        for s_ in range(1, n + 1):
            k = (start + s_) % n
            if k in bad:
                run.append(k)
                continue
            if run:  # prev と k の間の節を補う
                a, b = q[prev], q[k]
                for t, m in enumerate(run, 1):
                    f = t / (len(run) + 1)
                    q[m] = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                run = []
            prev = k
    return _moved(segs, q), q


def unfold(segs, q, iters=6):
    """寄せた先で、隣り合う節の並びが隣の太さと逆向きになった所（輪が折り返して小さな結び目になる）を、
    2 つの節を寄せた先の真ん中へ集めて畳む。ほかの節は寄せた先のまま（形を保つ）。"""
    n = len(segs)
    q = list(q)
    P = [s[2] for s in segs]
    for _ in range(iters):
        changed = False
        for k in range(n):
            k2 = (k + 1) % n
            vx, vy = P[k2][0] - P[k][0], P[k2][1] - P[k][1]
            if math.hypot(vx, vy) < 1.0:
                continue
            a = (P[k][0] + q[k][0], P[k][1] + q[k][1])
            b = (P[k2][0] + q[k2][0], P[k2][1] + q[k2][1])
            if (b[0] - a[0]) * vx + (b[1] - a[1]) * vy < 0:
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                q[k] = (m[0] - P[k][0], m[1] - P[k][1])
                q[k2] = (m[0] - P[k2][0], m[1] - P[k2][1])
                changed = True
        if not changed:
            break
    return q


def fit_weight(master_nb, target_loops):
    """当てはめ: 隣の太さのそろえた原型 master_nb の点を、太さ w の元の輪郭 target_loops へ寄せる。
    on curve の点は、縁の向きも見て最も近い元の縁の点へ動かし、off curve の点は付いている on curve と一緒に動かす。
    見えない継ぎ目の点も最も近い縁へ寄るので、形は元と少し食い違う（食い違いは f0b_run で数える）。
    寄せた輪が自分と交わったら untwist で直す（F0B_UNTWIST=0 で切る）。"""
    import os
    from f0b_align import node_features
    tgt = np.concatenate([feats(l, 1.0) for l in target_loops])
    tree = cKDTree(tgt)
    out = []
    for segs in master_nb:
        fs = node_features(segs)
        q = []
        for (p, tin, tout, _) in fs:
            t = (tin[0] + tout[0], tin[1] + tout[1])
            n = math.hypot(*t) or 1.0
            _, k = tree.query([p[0], p[1], K_TAN * t[0] / n, K_TAN * t[1] / n])
            q.append((tgt[k][0] - p[0], tgt[k][1] - p[1]))
        if os.environ.get("F0B_UNFOLD", "0") != "0" and len(segs) >= 3:
            q = unfold(segs, q)
        if os.environ.get("F0B_UNTWIST", "1") != "0" and len(segs) >= 3:
            new, _ = untwist(segs, q)
        else:
            new = _moved(segs, q)
        out.append(new)
    return out


def failing_weight(msg):
    for w in WEIGHTS:
        if str(msg).startswith(w):
            return w
    return None


def unify_or_fit(cs, opts=None):
    """unify_glyph を試し、ある太さだけ切れないときは、ほかの太さでそろえてから、その太さを当てはめで作る。
    残りの太さでもまた切れない太さが出たら、それも当てはめに回す（2 つまで。少なくとも 2 つの太さは元の形で）。"""
    opts = opts or {}
    fitted, errs = list(opts.get("force_fit", [])), [f"{w}: 崩れを避けるため当てはめ" for w in opts.get("force_fit", [])]
    while True:
        ws = [x for x in WEIGHTS if x not in fitted]
        try:
            out, info = unify_glyph(cs, ws, opts)
            break
        except Fail as e:
            w = failing_weight(e)
            if w is None or w in fitted or len(ws) <= 2:
                raise
            fitted.append(w)
            errs.append(f"{w}: {e}")
    # 当てはめる太さは、そろった太さに近いものから順に、いちばん近いそろった太さを元に作る
    have = set(ws)
    for w in sorted(fitted, key=lambda w: min(abs(WEIGHTS.index(w) - WEIGHTS.index(h)) for h in ws)):
        nb = min(have, key=lambda h: (abs(WEIGHTS.index(w) - WEIGHTS.index(h)), WEIGHTS.index(h)))
        out[w] = fit_weight(out[nb], cs[w])
        have.add(w)
    info["fit"] = " / ".join(errs) or None
    return out, info
