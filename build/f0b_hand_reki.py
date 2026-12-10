# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 癧（uni7667）の ExtraBold と、軀（uni8EC0）の右の箱・匚の右端（Bold・ExtraBold）。当てはめで節の並びが崩れ、700〜800 の間がぎざついていた。
軀: 匚の右端の角と身の右の出っ張り、3 つの箱は元の Bold・ExtraBold にも同じ作りの輪郭があるので、節の始まりを合わせてそのまま写す。
癧: 元の ExtraBold は部品がつながっていて節の数が違うが、作りは Bold と同じ。傷の無い Bold の原型を、
  元の Bold・ExtraBold の角の点の対応（手で組にしたもの）で薄板スプラインにかけて歪め、ExtraBold にする。
使い方: python build/f0b_hand_reki.py <base の masters.jsonl> <UFO のフォルダ> <base の f0b.tsv> <出力フォルダ>
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from scipy.interpolate import RBFInterpolator

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402


def pairs(s):
    return [tuple(map(int, x.split("-"))) for x in s.split()]


def span(b0, b1, e0):
    return [(b, e0 + b - b0) for b in range(b0, b1 + 1)]


# (元の輪郭の番号, [(Bold の on-curve の番号, ExtraBold の番号)])
SHI = (0, [(k, (k - 2) % 26) for k in range(26)])                          # 止
GAN = (1, pairs("2-32 3-0") + span(4, 18, 1) + pairs("19-16 21-17 22-18 24-19 25-20 26-21 28-22 29-23 30-24 31-25 "
                                                     "33-26 34-27 35-29 36-30 37-31"))  # 外の厂と左の点
NOGI = (2, pairs("6-83 7-84 8-85") + span(10, 20, 0) + span(22, 31, 11) + span(32, 39, 21) + pairs("40-29 41-30 43-31 44-32 46-33")
        + span(48, 53, 34) + span(57, 67, 43) + pairs("68-54 70-55 71-56 73-57") + span(75, 84, 58) + pairs("85-68"))  # 禾禾
INNER = (2, pairs("0-79 1-80 3-81 5-82 6-83 85-68 86-70 87-71") + span(88, 91, 72) + pairs("92-76 93-77 94-78"))  # 内の厂
# 原型の輪郭の番号 → 使う対応
USE = {0: [SHI], 1: [GAN], 2: [NOGI], 3: [INNER], 4: [NOGI], 5: [GAN]}


def on_curve(c):
    return [(p.x, p.y) for p in c if p.type]


def seg_samples(c, ts=(0.25, 0.5, 0.75)):
    """on-curve の番号 k → その点で終わる曲線の区間の途中の点。直線の区間は空。"""
    pts = list(c)
    on = [i for i, p in enumerate(pts) if p.type]
    out = {}
    for k, i in enumerate(on):
        j = on[k - 1]
        seg = [pts[(j + d) % len(pts)] for d in range((i - j) % len(pts) + 1)]
        if len(seg) == 4:
            a = np.array([(p.x, p.y) for p in seg], float)
            out[k] = [(1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * a[1] + 3 * (1 - t) * t * t * a[2] + t ** 3 * a[3] for t in ts]
    return out


def landmarks(fonts, k, ps):
    """角の組に、両端が隣り合って組になっている曲線の途中の点を足す。"""
    cb, ce = fonts["Bold"]["uni7667"].contours[k], fonts["ExtraBold"]["uni7667"].contours[k]
    ob, oe = on_curve(cb), on_curve(ce)
    sb, se = seg_samples(cb), seg_samples(ce)
    have = set(ps)
    out = [(ob[b], oe[e]) for b, e in ps]
    for b, e in ps:
        if ((b - 1) % len(ob), (e - 1) % len(oe)) in have and b in sb and e in se:
            out += list(zip(sb[b], se[e]))
    return out


def reki(m, fonts):
    out = []
    for i, c in enumerate(m["Bold"]):
        lm = [x for k, ps in USE[i] for x in landmarks(fonts, k, ps)]
        src = np.array([a for a, _ in lm], float)
        dst = np.array([b for _, b in lm], float)
        f = RBFInterpolator(src, dst - src, kernel="thin_plate_spline", smoothing=0.0)
        xy = np.array([(p[0], p[1]) for p in c], float)
        new = xy + f(xy)
        out.append([[round(float(x), 1), round(float(y), 1), p[2], p[3]] for (x, y), p in zip(new, c)])
    return out


def rotate_like(src, ref):
    """src の始まりの点を、ref と点の種類がそろい、外接矩形で正規化した位置が一番近いものに合わせる。"""
    def norm(c):
        a = np.array([(p[0], p[1]) for p in c], float)
        return (a - a.min(0)) / np.maximum(a.max(0) - a.min(0), 1)
    n, R = len(ref), norm(ref)
    assert len(src) == n
    best = None
    for k in range(n):
        s = src[k:] + src[:k]
        if [p[2] for p in s] != [p[2] for p in ref]:
            continue
        d = float(((norm(s) - R) ** 2).sum())
        if best is None or d < best[0]:
            best = (d, s)
    return best[1]


# 軀: (原型の輪郭の番号, 元の輪郭の番号)
BOXES = {"Bold": [(4, 6), (7, 7), (9, 2)], "ExtraBold": [(4, 1), (7, 2), (9, 3)]}


# 軀の匚（原型の輪郭 6）の横画 2 本の右端の角。当てはめで節が前後していた。(原型の始まりの節, 元の始まりの節) を 8 節ずつ
ENDS = {"Bold": [(1, 72), (17, 62)], "ExtraBold": [(1, 11), (17, 1)]}


# 軀の身（原型の輪郭 0）の右の出っ張り（節 3〜10）。節 3〜6 は先（匚の中に隠れる）、7〜10 は元の上の角
TIP = {"Bold": [(440, 385), (443, 392), (441, 399), (436, 407), (399, 444), (396, 447), (392, 449), (389, 449)],
       "ExtraBold": [(456, 405), (459, 412), (457, 419), (452, 428), (415, 465), (412, 468), (410, 469), (408, 470)]}


# 同じ輪郭の、出っ張りの上の縦の縁へ戻る所（節 10〜13）と、身の右上の角（節 14〜17）。曲線の制御点が外へ飛んでいた
SHOULDER = {"Bold": [(10, [(389, 449), (388, 449), (387, 450), (386, 451)]), (14, [(386, 757), (386, 765), (382, 769), (374, 769)])],
            "ExtraBold": [(10, [(410, 470), (409, 470), (408, 471), (408, 472)]), (14, [(408, 777), (408, 785), (404, 789), (396, 789)])]}


def ku(m, fonts):
    for w, ps in BOXES.items():
        cs = fonts[w]["uni8EC0"].contours
        for mi, oi in ps:
            src = [[p.x, p.y, p.type, p.smooth] for p in cs[oi]]
            m[w][mi] = rotate_like(src, m["Regular"][mi])
        for k, (x, y) in enumerate(TIP[w]):
            m[w][0][3 + k][:2] = [x, y]
        for i0, pts in SHOULDER[w]:
            for k, (x, y) in enumerate(pts):
                m[w][0][i0 + k][:2] = [x, y]
        big = max(cs, key=len)  # 太い所の元は 身 と匚 が 1 本の輪郭
        for mi, oi in ENDS[w]:
            for k in range(8):
                p, ref = big[oi + k], m["Regular"][6][mi + k]
                assert (p.type or None) == ref[2]
                m[w][6][mi + k] = [p.x, p.y, ref[2], ref[3]]


def main():
    base, ufo, tsv, out = map(Path, sys.argv[1:5])
    fonts = {w: ufoLib2.Font.open(ufo / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    lines = tsv.read_text().splitlines()
    head = lines[0].split("\t")
    rows = {l.split("\t")[0]: dict(zip(head, l.split("\t"))) for l in lines[1:]}
    out.mkdir(parents=True, exist_ok=True)
    done = []
    with open(out / "masters.jsonl", "w") as f:
        for line in open(base):
            d = json.loads(line)
            g, m = d["glyph"], d["masters"]
            if g == "uni7667":
                m["ExtraBold"] = reki(m, fonts)
            elif g == "uni8EC0":
                ku(m, fonts)
            else:
                continue
            r = rows[g]
            for w in WEIGHTS:
                orig = [[(p.x, p.y, p.type, p.smooth) for p in c] for c in fonts[w][g].contours]
                r[f"mism_{w}"] = f"{mismatch(orig, m[w]):.3f}"
            r["blob"] = str(blob_score(m))
            r["ip"] = ",".join(ip_problems(g, m))
            print(g, {w: r[f"mism_{w}"] for w in WEIGHTS}, "blob", r["blob"], "ip", r["ip"])
            f.write(json.dumps({"glyph": g, "masters": m}, ensure_ascii=False) + "\n")
            done.append(g)
    (out / "f0b.tsv").write_text("\t".join(head) + "\n" + "".join("\t".join(rows[g][c] for c in head) + "\n" for g in done))


main()
