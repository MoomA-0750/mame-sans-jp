# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 漏（uni6F0F）・蹶（uni8E76）の ExtraBold（蹶は Bold の角 1 か所も）。癧と同じ方法で、傷の無い Bold の原型を
元の Bold・ExtraBold の角の点の対応（手で組にしたもの）で薄板スプラインにかけて歪める。
使い方: python build/f0b_hand_warp.py <base の masters.jsonl> <UFO のフォルダ> <base の f0b.tsv> <出力フォルダ>
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from scipy.interpolate import RBFInterpolator

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402


def seq(s):
    """"b-e" は 1 組、"b0:b1-e0" は b0..b1 を e0 から順に。"""
    out = []
    for x in s.split():
        b, e = x.split("-")
        if ":" in b:
            b0, b1 = map(int, b.split(":"))
            out += [(i, int(e) + i - b0) for i in range(b0, b1 + 1)]
        else:
            out.append((int(b), int(e)))
    return out


def ring(n, off):
    return [(k, (k + off) % n) for k in range(n)]


# 組の名前 → [(Bold の元の輪郭, ExtraBold の元の輪郭, [(on-curve の番号の組)])]
LOU = {
    "big": [(1, 0, seq("3:9-32 10-39 11:23-41 24:28-54 29-0 30:32-1 33:46-13")), (1, 4, seq("47-1 48-2"))],
    "inner": [(1, 4, seq("47-1 48-2"))],
    "dots": [(1, 4, seq("49-3 50:53-4 55-8 56-9 58:63-10 64-0")), (1, 0, seq("66-27 67-28 68-29 0-30 1-31")),
             (1, 4, seq("47-1 48-2"))],
    "d_top": [(0, 0, seq("7:10-4 0:4-8"))],
    "d_mid": [(3, 2, ring(11, 5))],
    "d_bot": [(4, 3, ring(8, 2))],
    "rect": [(2, 1, ring(4, 2))],
    "r_up": [(5, 5, seq("0-5 1-6 2-7 4-0 6-1 7-2 8-3 9-4"))],
    "r_low": [(6, 6, seq("0-5 1-6 2-7 4-0 6-1 7-2 8-3 9-4"))],
}
JUE = {
    "ashi": [(0, 0, seq("0-25 1-26 2-29 3-30 5-31 7-32 8-33 98-1 99:107-2 108:114-11 115-18 116-21 117:119-22")),
             (2, 1, [(0, 3), (1, 0), (2, 1), (3, 2)])],
    "rect": [(2, 1, [(0, 3), (1, 0), (2, 1), (3, 2)])],
    "body": [(0, 0, seq("11:13-34 26-37 28:31-38 32:34-42 35-45 39-54 40:53-55 60:72-68 74:79-81 81-87 82-88 84-89 86-90 87:96-91 97-101")),
             (0, 2, seq("54-0 56-1 57-2 58-3")),
             (0, 3, seq("14-4 15-5 16-6 18:23-7 24-0 25-1")),
             (1, 0, seq("1-49 2-50 4-51 5-52"))],
}
# 原型の輪郭の番号 → 組の名前
USE = {"uni6F0F": ["d_bot", "dots", "dots", "r_low", "big", "rect", "r_up", "d_mid", "d_top"],
       "uni8E76": ["ashi", "rect", "body", "body", "body", "body", "body"]}
SPEC = {"uni6F0F": LOU, "uni8E76": JUE}


# 蹶の Bold の厥の左下の角（原型の輪郭 2 の節 3〜12）。制御点がジグザグで小さなとげになっていた。元の角に合わせる
JUE_BOLD = [(437, 17), (433, 14), (430, 10), (430, 6), (430, 6), (430, 6), (430, 6), (430, 3), (432, 0), (435, -3)]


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


def split_curve(fonts):
    """蹶の厂の内側は Bold で 1 本の曲線（13→14）、ExtraBold では途中から別の輪郭（輪郭 3 の 3→4）。高さの比で対応させる。"""
    b = seg_samples(fonts["Bold"]["uni8E76"].contours[0], np.linspace(0, 1, 201))[14]
    e = seg_samples(fonts["ExtraBold"]["uni8E76"].contours[3], np.linspace(0, 1, 201))[4]
    e = np.array(e)
    e = e[np.argsort(e[:, 1])]
    out = []
    for p in b[::20]:
        y = -69 + (p[1] + 59) * (433 + 69) / (464 + 59)
        if e[0, 1] + 15 < y < e[-1, 1] - 15:
            out.append((p, (np.interp(y, e[:, 1], e[:, 0]), y)))
    return out


def landmarks(fonts, g, groups):
    out = []
    for kb, ke, ps in groups:
        cb, ce = fonts["Bold"][g].contours[kb], fonts["ExtraBold"][g].contours[ke]
        ob, oe = on_curve(cb), on_curve(ce)
        sb, se = seg_samples(cb), seg_samples(ce)
        have = set(ps)
        out += [(ob[b], oe[e]) for b, e in ps]
        for b, e in ps:
            if ((b - 1) % len(ob), (e - 1) % len(oe)) in have and b in sb and e in se:
                out += list(zip(sb[b], se[e]))
    if g == "uni8E76":
        if any(k == (0, 3) for k in [(a, b) for a, b, _ in groups]):
            out += split_curve(fonts)
    seen = {}
    for a, b in out:  # 同じ元の点は 1 つにする（行列が解けなくなるため）
        seen.setdefault((round(float(a[0]), 1), round(float(a[1]), 1)), (float(b[0]), float(b[1])))
    return np.array(list(seen.keys())), np.array(list(seen.values()))


def warp(m, fonts, g):
    out = []
    for c, name in zip(m["Bold"], USE[g]):
        src, dst = landmarks(fonts, g, SPEC[g][name])
        f = RBFInterpolator(src, dst - src, kernel="thin_plate_spline", smoothing=0.0)
        xy = np.array([(p[0], p[1]) for p in c], float)
        out.append([[round(float(x), 1), round(float(y), 1), p[2], p[3]] for (x, y), p in zip(xy + f(xy), c)])
    return out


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
            if g not in SPEC:
                continue
            if g == "uni8E76":
                for k, (x, y) in enumerate(JUE_BOLD):
                    m["Bold"][2][3 + k][:2] = [x, y]
            m["ExtraBold"] = warp(m, fonts, g)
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
