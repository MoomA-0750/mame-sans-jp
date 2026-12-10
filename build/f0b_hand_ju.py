# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 綬（uni7DAC）。Bold・ExtraBold は元で画がつながっていて、当てはめた原型の隠れた節が散らばり、欠片が出た。
傷の無い Regular の原型を画ごと・区間ごとに、元の Bold・ExtraBold の角の位置（元の輪郭から読んだ座標。隠れた角は見当）へ
写して作り直す（直線は直線のまま）。輪郭 0（左の点）はそのまま。
爫の 2 点（輪郭 4・5）は太い側では上下の横画につながるので、元の左右の辺をそのまま延ばし、丸い端を横画の中に埋める。
使い方: python build/f0b_hand_ju.py <base の masters.jsonl> <UFO のフォルダ> <base の f0b.tsv> <出力フォルダ>
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402

G = "uni7DAC"


def P(s):
    return [tuple(map(float, x.split(","))) for x in s.split()]


# 輪郭の番号 → Regular の元の輪郭の on-curve の順に並べた、太い側の座標
TARGET = {
    "Bold": {
        1: P("342,5 380,13 392,28 386,240 374,251 320,240 308,227 331,18"),
        2: P("415,52 397,-15 414,-61 427,-71 678,23 908,-70 925,-61 963,36 953,53 777,104 886,279 889,296 889,366 875,380 "
             "460,380 446,368 446,301 460,287 761,287 678,170 585,287 551,287 484,255 476,244 579,104"),
        3: P("47,389 53,305 68,292 184,298 184,-62 198,-76 277,-76 291,-62 291,308 337,315 340,286 352,274 410,290 421,303 "
             "372,479 360,488 308,473 298,461 316,408 225,403 397,669 389,680 324,718 305,713 224,566 184,614 277,800 269,817 "
             "198,844 181,835 115,687 100,702 81,698 44,619 48,600 163,472 110,401 61,402"),
        6: P("512,472 827,472 827,380 841,366 930,366 944,380 944,557 930,571 875,571 926,687 916,704 868,717 852,710 800,571 "
             "413,571 399,557 399,398 413,384 498,384 512,398"),
        7: P("375,775 396,696 411,684 937,730 948,745 914,819 899,828 387,788"),
    },
    "ExtraBold": {
        1: P("345,-7 383,1 395,16 392,229 378,243 334,235 321,220 332,8"),
        2: P("409,84 398,-20 415,-73 431,-84 673,-9 915,-87 935,-76 988,66 976,85 824,105 914,251 917,270 917,345 901,361 "
             "450,361 434,345 434,255 450,239 737,239 679,171 612,239 521,239 460,209 451,197 523,103"),
        3: P("33,413 41,290 58,274 160,279 160,-74 176,-90 292,-90 308,-74 308,294 336,299 337,285 350,271 404,283 417,299 "
             "375,484 361,495 312,481 301,468 313,429 256,426 391,697 385,708 311,744 289,738 214,596 195,622 280,804 270,824 "
             "166,862 146,852 103,732 98,737 76,733 24,615 28,593 128,466 98,425 60,427"),
        6: P("549,431 800,431 800,362 814,345 948,345 964,361 964,552 948,568 915,568 955,666 944,686 891,699 875,692 826,568 "
             "407,568 391,552 391,380 407,364 533,364 549,380"),
        7: P("366,795 391,697 406,685 954,710 966,725 917,835 900,846 380,810"),
    },
}


# 爫の 2 点の左右の辺（元の輪郭の 3 次曲線。上から下）
DOTS = {
    "Bold": {4: (P("429,684 448,648 462,610 470,571"), P("532,687 549,652 562,611 570,571")),
             5: (P("596,691 616,650 629,609 635,571"), P("698,698 715,657 726,612 730,571"))},
    "ExtraBold": {4: (P("424,684 444,642 453,603 455,568"), P("551,686 566,647 575,605 577,568")),
                  5: (P("603,690 624,646 635,603 637,568"), P("734,699 747,658 754,612 755,568"))},
}


def cut(c, t0, t1):
    """3 次曲線 c の t0〜t1 の部分（0〜1 の外へは延長）。"""
    def blossom(a, b, d):
        p = [np.array(v, float) for v in c]
        for t in (a, b, d):
            p = [(1 - t) * p[i] + t * p[i + 1] for i in range(len(p) - 1)]
        return p[0]
    return [blossom(t0, t0, t0), blossom(t0, t0, t1), blossom(t0, t1, t1), blossom(t1, t1, t1)]


def dot(left, right, old):
    """Regular の点の原型と同じ並び（右上の角→上の辺→左上の角→左の短い区間→左の辺→左下の角→下の辺→
    右下の角→右の短い区間→右の辺）で、両端を横画の中に延ばした点を作る。"""
    le = cut(left, -0.14, 1.3)
    ri = cut(right, -0.14, 1.3)
    r, k = 9.0, 0.45
    short, long = cut(le, 0.07, 0.16), cut(le, 0.16, 0.93)
    rshort, rlong = cut(ri, 0.93, 0.84), cut(ri, 0.84, 0.07)

    def toward(a, b):
        d = np.linalg.norm(b - a)
        return a + (b - a) * r / d

    def arc(a, v, b):
        return [a + (v - a) * (1 - k), b + (v - b) * (1 - k)]
    tl, bl, br, tr = le[0], le[-1], ri[-1], ri[0]
    top_r, top_l = toward(tr, tl), toward(tl, tr)
    bot_l, bot_r = toward(bl, br), toward(br, bl)
    if len(old) == 23:  # 右の短い区間の無い点
        rshort, rlong = None, cut(ri, 0.93, 0.07)
    pts = [rlong[-1], *arc(rlong[-1], tr, top_r), top_r, top_l, *arc(top_l, tl, short[0]), short[0],
           *short[1:], *long[1:], *arc(long[-1], bl, bot_l), bot_l, bot_r]
    if rshort:
        pts += [*arc(bot_r, br, rshort[0]), rshort[0], *rshort[1:]]
    else:
        pts += [*arc(bot_r, br, rlong[0]), rlong[0]]
    pts += rlong[1:3]
    assert len(pts) == len(old), (len(pts), len(old))
    return [[round(float(v[0]), 1), round(float(v[1]), 1), p[2], p[3]] for v, p in zip(pts, old)]


def samples(c):
    """元の輪郭の区間（on-curve i → i+1）ごとの点の列。"""
    pts = list(c)
    on = [i for i, p in enumerate(pts) if p.type]
    out = []
    for k, i in enumerate(on):
        j = on[(k + 1) % len(on)]
        seg = [pts[(i + d) % len(pts)] for d in range((j - i) % len(pts) + 1)]
        a = np.array([(p.x, p.y) for p in seg], float)
        t = np.linspace(0, 1, 101)[:, None]
        if len(a) == 4:
            out.append((1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * a[1] + 3 * (1 - t) * t * t * a[2] + t ** 3 * a[3])
        else:
            out.append(a[0] + t * (a[-1] - a[0]))
    return out


def move(q, segs, dst):
    """点 q を、いちばん近い区間の弦の移り（回転と伸び縮み）で写す。直線は直線のまま。"""
    i = min(range(len(segs)), key=lambda k: np.min(np.sum((segs[k] - q) ** 2, axis=1)))
    a, b = segs[i][0], segs[i][-1]
    a2, b2 = np.array(dst[i]), np.array(dst[(i + 1) % len(dst)])
    v, v2 = complex(*(b - a)), complex(*(b2 - a2))
    if abs(v) < 1e-6:
        return a2 + (q - a)
    z = complex(*(q - a))
    t = (z / v).real  # 弦に沿う位置
    n = (z / v).imag  # 弦からの離れ（比）。太さで伸びないよう、元の長さのまま
    u = v2 / abs(v2) if abs(v2) > 1e-6 else v / abs(v)
    off = u * 1j * n * abs(v)
    return a2 + t * (b2 - a2) + np.array([off.real, off.imag])


def main():
    base, ufo, tsv, out = map(Path, sys.argv[1:5])
    fonts = {w: ufoLib2.Font.open(ufo / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    lines = tsv.read_text().splitlines()
    head = lines[0].split("\t")
    row = next(dict(zip(head, l.split("\t"))) for l in lines[1:] if l.split("\t")[0] == G)
    m = next(d for d in map(json.loads, open(base)) if d["glyph"] == G)["masters"]
    reg = fonts["Regular"][G].contours
    for w, targets in TARGET.items():
        for k, dst in targets.items():
            segs = samples(reg[k])
            assert len(segs) == len(dst), (w, k, len(segs), len(dst))
            m[w][k] = [[*(round(float(v), 1) for v in move(np.array(p[:2], float), segs, dst)), p[2], p[3]]
                       for p in m["Regular"][k]]
    for w, dots in DOTS.items():
        for k, (left, right) in dots.items():
            m[w][k] = dot(left, right, m["Regular"][k])
    # 「又」の左はらいの頭（点 3〜6）は太い側では横画の下端に重なる。丸みが下端からはみ出さないよう平らにする
    for w in TARGET:
        for k in (4, 5):
            m[w][2][k][1] = m[w][2][3][1]
    for w in WEIGHTS:
        orig = [[(p.x, p.y, p.type, p.smooth) for p in c] for c in fonts[w][G].contours]
        row[f"mism_{w}"] = f"{mismatch(orig, m[w]):.3f}"
    row["blob"] = str(blob_score(m))
    row["ip"] = ",".join(ip_problems(G, m))
    print(G, {w: row[f"mism_{w}"] for w in WEIGHTS}, "blob", row["blob"], "ip", row["ip"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "masters.jsonl").write_text(json.dumps({"glyph": G, "masters": m}, ensure_ascii=False) + "\n")
    (out / "f0b.tsv").write_text("\t".join(head) + "\n" + "\t".join(row.get(c, "") for c in head) + "\n")


main()
