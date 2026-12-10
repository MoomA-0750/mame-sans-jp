# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 爾（uni723E）の Thin。冠の両肩で、払いの先（Thin では節 63〜73 / 30〜40）と縦画の節（83〜102 / 7〜20）が、
Regular 以降では逆の役になっている（Regular は 払いの先 = 84〜92 / 14〜20、縦画の上の継ぎ目 = 63〜73 の細い切れ込み）。
→ Thin の節を Regular と同じ役の順に並べ直す。輪郭の形はほぼ同じ（払いの下の縁の曲線を縦画の位置で割り、縦画の縁をそこまで延ばす。
  縦画の上のすき間 約 15〜35 単位が閉じる）。
使い方: python build/f0b_hand_er.py <base の masters.jsonl> <出力フォルダ>
"""
import json
import sys
from pathlib import Path

G = "uni723E"


def split(c, t):
    """3 次ベジエ c=(p0,p1,p2,p3) を t で 2 つに割る。"""
    lerp = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    p0, p1, p2, p3 = c
    a, b, d = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
    e, f = lerp(a, b), lerp(b, d)
    m = lerp(e, f)
    return (p0, a, e, m), (m, f, d, p3)


def at_x(c, x):
    lo, hi = 0.0, 1.0
    inc = c[3][0] > c[0][0]
    for _ in range(60):
        mid = (lo + hi) / 2
        px = split(c, mid)[0][3][0]
        if (px < x) == inc:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def line(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def fix(thin, reg):
    c = [list(p) for p in thin]
    xy = lambda i: (thin[i][0], thin[i][1])

    def put(i, pt):
        c[i] = [round(pt[0], 1), round(pt[1], 1), reg[i][2], reg[i][3]]

    def slit(i0, i1, a, b, fr):
        """節 i0..i1 を a→b の直線上に fr（i0 から i1 まで）の割合で置く。"""
        for i, f in zip(range(i0, i1 + 1), fr):
            put(i, line(a, b, f))

    # ---- 左（節 63〜102）----
    J = xy(63)
    cub = (xy(73), xy(74), xy(75), xy(76))
    t = at_x(cub, 140.0)
    A, B = split(cub, t)
    P = A[3]
    slit(64, 73, J, P, [.1, .2, .3, .4, .5, .6, .7, .75, .85, 1.0])
    put(74, B[1]); put(75, B[2])
    put(79, xy(79))
    slit(80, 82, xy(79), J, [.25, .5, .75])
    put(83, J)
    for i, j in zip((84, 85, 86, 87, 88, 89), (64, 65, 66, 67, 68, 69)):
        put(i, xy(j))
    for i, f in zip((90, 91), (1 / 3, 2 / 3)):
        put(i, line(xy(69), xy(70), f))
    put(92, xy(70)); put(93, xy(70))
    put(94, xy(71)); put(95, xy(72)); put(96, xy(73))
    put(97, A[1]); put(98, A[2]); put(99, P)
    V = (140, xy(102)[1])
    put(100, line(P, V, 1 / 3)); put(101, line(P, V, 2 / 3)); put(102, V)
    # ---- 右（節 7〜40）----
    cub = (xy(27), xy(28), xy(29), xy(30))
    t = at_x(cub, xy(7)[0])
    A, B = split(cub, t)
    P = A[3]
    J = xy(40)
    put(7, P); put(8, B[1]); put(9, B[2]); put(10, xy(30))
    put(11, xy(31)); put(12, xy(32)); put(13, xy(33))
    put(14, xy(34)); put(15, xy(35)); put(16, xy(36)); put(17, xy(37)); put(18, xy(38)); put(19, xy(39)); put(20, J)
    S = xy(24)
    slit(21, 24, J, S, [.25, .5, .75, 1.0])
    put(28, A[1]); put(29, A[2]); put(30, P)
    slit(31, 40, P, J, [.1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0])
    return c


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for line_ in open(src):
        d = json.loads(line_)
        if d["glyph"] == G:
            m = d["masters"]
            m["Thin"][0] = fix(m["Thin"][0], m["Regular"][0])
            (out / "masters.jsonl").write_text(json.dumps({"glyph": G, "masters": m}, ensure_ascii=False) + "\n")
            return


main()
