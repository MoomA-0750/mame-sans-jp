# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 掃（uni6383）。太い側で扌と帚、冖と巾が 1 つの輪郭につながり、当てはめでは中間の太さに欠けが出る。
4 つの太さとも同じ作りの重なる画（冖・巾・扌）に組み直す。座標は元の各太さの輪郭から読んだもの。
彐は元の 4 つの太さが同じ作り（36 点）なので、始点だけそろえて元の輪郭をそのまま使う。
使い方: python build/f0b_hand_sou.py <base の masters.jsonl> <UFO のフォルダ> <base の f0b.tsv> <出力フォルダ>
"""
import json
import math
import sys
from pathlib import Path

import ufoLib2

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402

G = "uni6383"

# 太さごとの値。順は Thin, Regular, Bold, ExtraBold
R = (6, 8, 9, 10)                       # 角の丸み
# 冖: 左端・右端・上端・横画の下端・左脚の右端・左脚の下端・右脚の左端・右脚の下端
WU = ((341, 943, 414, 385, 372, 259, 912, 263), (340, 947, 430, 368, 405, 252, 882, 255),
      (339, 951, 434, 343, 454, 236, 834, 239), (336, 969, 446, 320, 494, 220, 805, 222))
# 巾: 横画の左端・右端・下端・上端・左脚の右端・左脚の下端・中の縦画の左端・右端・下端
JIN = ((417, 864, 251, 279, 448, -2, 623, 654, -77), (413, 873, 215, 275, 477, -7, 605, 674, -76),
       (385, 905, 181, 273, 493, -14, 583, 700, -75), (366, 937, 139, 265, 516, -33, 566, 729, -89))
# 巾の右脚のはね（左の辺の下の端から右の辺の下の端まで）
JHOOK = (
    ((833, 121), (833, 41), (815, 28), (735, 29), (729, 29), (725, 25), (728, 18), (728, 18), (728, 18), (728, 18),
     (734, 7), (736, 2), (739, 0), (745, 0), (835, 2), (864, 21), (864, 121)),
    ((810, 121), (810, 60), (800, 49), (736, 50), (726, 50), (722, 44), (725, 36), (725, 36), (725, 36), (725, 36),
     (738, 3), (741, -4), (745, -7), (752, -7), (849, -7), (873, 33), (873, 122)),
    ((798, 120), (798, 82), (786, 74), (742, 76), (733, 76), (729, 73), (729, 67), (729, 65), (729, 63), (730, 61),
     (751, -3), (754, -11), (759, -15), (767, -15), (882, -17), (905, 10), (905, 123)),
    ((790, 111), (790, 92), (782, 87), (753, 89), (746, 89), (737, 89), (737, 79), (737, 77), (737, 74), (738, 72),
     (767, -22), (770, -31), (775, -35), (785, -35), (916, -39), (937, -8), (937, 116)),
)
# 扌: 縦画の左端・右端・上端、横画の左端・右端・下端・上端、斜めの画の左上・左下・右下・右上
TE = ((184, 214, 837, 52, 339, 605, 635, (43, 296), (54, 264), (313, 350), (313, 379)),
      (166, 238, 837, 52, 341, 580, 648, (42, 314), (55, 242), (317, 328), (317, 394)),
      (149, 260, 837, 51, 343, 552, 670, (41, 357), (57, 229), (322, 312), (322, 433)),
      (121, 276, 851, 37, 340, 530, 695, (25, 384), (45, 205), (331, 291), (336, 467)))
THOOK = (
    ((184, 48), (184, -28), (169, -46), (73, -45), (66, -45), (63, -49), (65, -56), (65, -56), (65, -56), (65, -56),
     (70, -69), (72, -74), (76, -76), (81, -76), (189, -73), (214, -51), (214, 48)),
    ((166, 79), (166, 14), (155, -2), (71, -1), (62, -1), (58, -6), (60, -15), (60, -15), (60, -15), (60, -15),
     (76, -64), (78, -71), (82, -74), (90, -74), (209, -73), (238, -45), (238, 77)),
    ((149, 118), (149, 65), (139, 52), (66, 53), (57, 53), (53, 49), (53, 43), (53, 41), (53, 39), (54, 37),
     (84, -61), (86, -71), (95, -73), (106, -73), (234, -73), (260, -38), (260, 114)),
    ((121, 144), (121, 100), (113, 89), (49, 91), (39, 91), (33, 87), (33, 79), (33, 77), (33, 75), (34, 73),
     (78, -72), (81, -81), (86, -85), (96, -85), (246, -89), (276, -48), (276, 138)),
)


def pt(x, y, t=None):
    return [round(float(x), 1), round(float(y), 1), t, False]


def corner(p, v, n, r):
    """p→v→n の角 v を丸める。直線で入り、曲線で出る。"""
    def toward(q):
        d = math.dist(v, q)
        return (v[0] + (q[0] - v[0]) * r / d, v[1] + (q[1] - v[1]) * r / d)
    a, b = toward(p), toward(n)
    k = 0.55
    return [pt(*a, "line"), pt(a[0] + (v[0] - a[0]) * k, a[1] + (v[1] - a[1]) * k),
            pt(b[0] + (v[0] - b[0]) * k, b[1] + (v[1] - b[1]) * k), pt(*b, "curve")]


def poly(vs, r):
    n = len(vs)
    return [q for i in range(n) for q in corner(vs[i - 1], vs[i], vs[(i + 1) % n], r)]


def rect(x0, y0, x1, y1, r):
    return poly([(x0, y1), (x0, y0), (x1, y0), (x1, y1)], r)  # 反時計回り


def hooked(h, top, r):
    """はねのある縦画: 左の辺を下りて はね を回り、右の辺を上がる。h は 17 点（始点 + 曲線 3 + 直線 + 曲線 2）。"""
    x0, x1 = h[0][0], h[-1][0]
    out = [pt(*h[0], "line")]
    out += [pt(*h[1]), pt(*h[2]), pt(*h[3], "curve")]
    out += [pt(*h[4]), pt(*h[5]), pt(*h[6], "curve")]
    out += [pt(*h[7]), pt(*h[8]), pt(*h[9], "curve")]
    out += [pt(*h[10], "line")]
    out += [pt(*h[11]), pt(*h[12]), pt(*h[13], "curve")]
    out += [pt(*h[14]), pt(*h[15]), pt(*h[16], "curve")]
    out += corner((x1, h[-1][1]), (x1, top), (x0, top), r)
    out += corner((x1, top), (x0, top), (x0, h[0][1]), r)
    return out


def build(i):
    r = R[i]
    x0, x1, top, bar, lx, lb, rx, rb = WU[i]
    gx0, gx1, gb, gt, glx, glb, cx0, cx1, cb = JIN[i]
    vx0, vx1, vtop, hx0, hx1, hb, ht, tl, bl, br, tr = TE[i]
    return [
        rect(x0, bar, x1, top, r), rect(x0, lb, lx, top, r), rect(rx, rb, x1, top, r),
        rect(gx0, gb, gx1, gt, r), rect(gx0, glb, glx, gt, r), rect(cx0, cb, cx1, bar + 2 * r + 2, r),
        hooked(JHOOK[i], gt, r),
        hooked(THOOK[i], vtop, r), rect(hx0, hb, hx1, ht, r), poly([tl, bl, br, tr], r),
    ]


def originals_e(fonts):
    """元の彐の輪郭（36 点）を、Regular と同じ作りの点が始点になるように回して返す。"""
    src = {w: next([[p.x, p.y, p.type, p.smooth] for p in c] for c in fonts[w][G].contours if len(c) == 36)
           for w in WEIGHTS}

    def unit(c):
        xs, ys = [p[0] for p in c], [p[1] for p in c]
        return [((p[0] - min(xs)) / (max(xs) - min(xs)), (p[1] - min(ys)) / (max(ys) - min(ys)), p[2]) for p in c]
    ref = unit(src["Regular"])
    out = {}
    for w, c in src.items():
        u = unit(c)
        ks = [k for k in range(36) if all(u[(i + k) % 36][2] == ref[i][2] for i in range(36))]
        k = min(ks, key=lambda k: sum(math.dist(u[(i + k) % 36][:2], ref[i][:2]) ** 2 for i in range(36)))
        out[w] = c[k:] + c[:k]
    return out


def main():
    base, ufo, tsv, out = map(Path, sys.argv[1:5])
    fonts = {w: ufoLib2.Font.open(ufo / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    lines = tsv.read_text().splitlines()
    head = lines[0].split("\t")
    row = next(dict(zip(head, l.split("\t"))) for l in lines[1:] if l.split("\t")[0] == G)
    d = next(d for d in map(json.loads, open(base)) if d["glyph"] == G)
    e = originals_e(fonts)
    m = {w: build(i) + [e[w]] for i, w in enumerate(WEIGHTS)}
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
