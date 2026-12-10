"""A の字の合成の原型を 1 字ずつ作る。

方針（字ごと、作る太さ t ごと）
1. Regular の輪郭を synth.embolden_glyph で太らせる・細らせる。横画・縦画の増分の比は、元の「一」の
   横画と「丨」の縦画の太さの差から決めた値（STEM）を使う
2. できた輪郭の外枠を、元の太さ t の同じ字の外枠に合わせて伸び縮みさせる（位置と大きさを元に寄せる）。
   伸び縮みで画の太さが変わる分は、1 の増分を逆算して打ち消す
3. 増分の倍率 r を、塗りの面積（黒さ）が元の太さ t の字と同じになるよう二分探索で決める
   （込み入った字は元でも画が細くなっているので、一律に太らせると潰れる。黒さを合わせると自然に細くなる）
点の構造は Regular のまま変わらない。
"""
import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.pens.pointPen import PointToSegmentPen

from synth import embolden_glyph

# 元の Regular に対する画の太さの差（縦画 xs, 横画 ys）。「丨」の幅と「一」の高さから（UFO の単位、1000/em）
STEM = {"Thin": (-48, -45), "Bold": (62, 55), "ExtraBold": (122, 110)}
RASTER = 192  # 黒さを測る解像度（1 em の画素数）


def contours_of(glyph):
    return [[(p.x, p.y, p.type) for p in c.points] for c in glyph.contours]


def draw_contours(contours, pen):
    pp = PointToSegmentPen(pen)
    for c in contours:
        pp.beginPath()
        for x, y, t in c:
            pp.addPoint((x, y), segmentType=t)
        pp.endPath()


def bounds(contours):
    bp = BoundsPen(None)
    draw_contours(contours, bp)
    return bp.bounds


def ink(contours, size=RASTER):
    """塗りの面積（em に対する割合）。重なった輪郭は nonzero で 1 回だけ数える。"""
    pen = FreeTypePen(None)
    draw_contours(contours, pen)
    s = size / 1000.0
    a = pen.array(width=size * 1.4, height=size * 1.4, transform=(s, 0, 0, s, size * 0.2, size * 0.4),
                  contain=False, evenOdd=False)
    return float(a.sum()) / (size * size)


def map_bbox(contours, src, dst):
    sx0, sy0, sx1, sy1 = src
    dx0, dy0, dx1, dy1 = dst
    kx = (dx1 - dx0) / (sx1 - sx0) if sx1 - sx0 > 1 else 1.0
    ky = (dy1 - dy0) / (sy1 - sy0) if sy1 - sy0 > 1 else 1.0
    return [[(dx0 + (x - sx0) * kx, dy0 + (y - sy0) * ky, t) for x, y, t in c] for c in contours]


def make(reg_contours, target_bounds, target_ink, weight, iters=14):
    """返り値: (合成の輪郭, 倍率 r, 合成の黒さ)"""
    xs0, ys0 = STEM[weight]
    rb = bounds(reg_contours)
    if rb is None:
        return reg_contours, 0.0, 0.0

    def build(r):
        xs, ys = xs0 * r, ys0 * r
        if target_bounds is not None:
            # 外枠を合わせたあとの画の太さが r 倍の増分になるよう、伸び縮みの分を先に打ち消す
            Wr, Hr = rb[2] - rb[0], rb[3] - rb[1]
            Wt, Ht = target_bounds[2] - target_bounds[0], target_bounds[3] - target_bounds[1]
            kx = Wt / (Wr + xs) if Wr + xs > 1 else 1.0
            ky = Ht / (Hr + ys) if Hr + ys > 1 else 1.0
            kx, ky = min(max(kx, 0.85), 1.15), min(max(ky, 0.85), 1.15)
            # 目標の画の太さ（Regular の基準の画 83/80 に増分を足したもの）を、伸び縮みの後に得る
            xs = (83 + xs) / kx - 83
            ys = (80 + ys) / ky - 80
        c = embolden_glyph(reg_contours, xs, ys)
        if target_bounds is not None:
            c = map_bbox(c, bounds(c), target_bounds)
        return c

    if target_ink is None:
        c = build(1.0)
        return c, 1.0, ink(c)
    lo, hi = (0.0, 2.0) if weight != "Thin" else (0.0, 1.6)
    best = None
    for _ in range(iters):
        r = (lo + hi) / 2
        c = build(r)
        k = ink(c)
        best = (c, r, k)
        # 太らせる向きなら r が大きいほど黒い、細らせる向きなら r が大きいほど白い
        darker = k > target_ink
        if (weight == "Thin") ^ darker:
            hi = r
        else:
            lo = r
    return best
