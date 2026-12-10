# SPDX-License-Identifier: OFL-1.1
# このファイルは LINE Seed JP（© LY Corporation）の字の輪郭の座標を含むので、MIT ではなく OFL 1.1（../OFL.txt）に従う。
"""F0b 手直し: 恠（uni6060）の Bold（点は ExtraBold も）と、軀（uni8EC0）の身（輪郭 0）の Bold・ExtraBold。節の並びが崩れて、とげや
はねの潰れが出ていた。傷の無い Regular の原型を、元の Regular と太い側の角の点の対応で薄板スプラインにかけて歪める。
使い方: python build/f0b_hand_hane.py <base の masters.jsonl> <UFO のフォルダ> <base の f0b.tsv> <出力フォルダ>
（軀は f0b_hand_reki.py を通した原型に掛ける）
"""
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from scipy.interpolate import RBFInterpolator

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402


def P(s):
    """"r-k.i": Regular の番号 r → 太い側の輪郭 k の i 番。"r-=x,y": 座標を直接書く（元では隠れて点が無い所）。"""
    out = []
    for x in s.split():
        r, t = x.split("-", 1)
        out.append((int(r), ("=", *map(int, t[1:].split(","))) if t[0] == "=" else tuple(map(int, t.split(".")))))
    return out


# (字, 太さ) → { Regular の元の輪郭: 対応 }, 歪める原型の輪郭の番号 → 使う Regular の元の輪郭
HER = {1: P("0-1.34 1-1.35 2-1.0 3-1.29 4-1.30 5-1.31 6-1.32 7-1.33"),
       3: P("0-1.1 1-1.2 2-1.3 3-1.5 4-1.6 5-1.7 6-1.8 7-1.9 8-1.10 9-1.11 10-1.12 11-1.13 12-1.14 13-1.15 14-1.16 "
            "15-1.17 16-1.18 17-1.19 18-1.20 19-1.21 20-1.22 21-1.23 22-1.24 24-3.10 25-3.0"),
       2: P("0-1.25 1-1.26 2-1.28 3-3.1 4-3.2 5-3.3 6-3.5 7-3.6")}
KU_B = {0: P("0-0.3 1-0.5 2-0.7 3-0.8 4-0.9 5-0.10 6-0.12 7-0.13 8-0.15 9-0.16 10-0.17 11-0.19 12-0.21 13-0.22 14-0.23 "
             "15-0.24 16-=442,385 17-=436,407 18-0.41 19-0.42 20-0.43 21-0.44 22-0.45 23-0.46 24-0.47 25-0.48 26-0.49 "
             "27-0.50 28-0.51 29-0.52 30-0.0 31-0.1 32-0.2")}
KU_E = {0: P("0-0.28 1-0.29 2-0.30 3-0.31 4-0.32 5-0.33 6-0.34 7-0.35 8-=283,139 9-=283,100 10-=212,62 11-0.36 12-0.37 "
             "13-0.38 14-0.39 15-0.40 16-=458,405 17-=452,428 18-0.14 19-=412,468 20-0.15 21-0.16 22-0.17 23-0.18 24-0.19 "
             "25-0.20 26-0.21 27-0.22 28-0.23 29-0.24 30-0.25 31-0.26 32-0.27")}
# 恠の点は ExtraBold も隠れた節の並びが違い、中間に段が出るので作り直す
HER_E = {2: P("0-1.20 1-1.21 2-1.22 3-3.6 4-3.7 5-3.0 6-3.1 7-3.2")}
JOBS = {("uni6060", "Bold"): (HER, {1: 1, 2: 2, 3: 3}),
        ("uni6060", "ExtraBold"): (HER_E, {2: 2}),
        ("uni8EC0", "Bold"): (KU_B, {0: 0}),
        ("uni8EC0", "ExtraBold"): (KU_E, {0: 0})}


def on_curve(c):
    return [(p.x, p.y) for p in c if p.type]


def seg_samples(c, ts=(0.25, 0.5, 0.75)):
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


def landmarks(reg, heavy, groups):
    """角の組と、両端が隣り合って組になっている曲線の途中の点。"""
    out = []
    for rk, ps in groups.items():
        ro, rs = on_curve(reg.contours[rk]), seg_samples(reg.contours[rk])
        have = dict(ps)
        for r, t in ps:
            out.append((ro[r], t[1:] if t[0] == "=" else on_curve(heavy.contours[t[0]])[t[1]]))
            q = have.get((r - 1) % len(ro))
            if q is None or r not in rs:
                continue
            if t == ("=", 283, 139):  # 軀の左はらいの下の縁（ExtraBold）は、元では直線に近いので、直線の上に置く
                a0 = np.array(on_curve(heavy.contours[q[0]])[q[1]], float)
                out += [(p, a0 + (np.array(t[1:]) - a0) * f) for p, f in zip(rs[r], (0.25, 0.5, 0.75))]
                continue
            if t[0] == "=" or q[0] != t[0]:
                continue
            hs = seg_samples(heavy.contours[t[0]])
            # 間に長さのほぼ無い区間が 1 つ挟まる場合（番号の差 2）も、曲線の途中を組にする
            if (t[1] - q[1]) % len(on_curve(heavy.contours[t[0]])) in (1, 2) and t[1] in hs:
                out += list(zip(rs[r], hs[t[1]]))
    seen = {}
    for a, b in out:
        seen.setdefault((round(float(a[0]), 1), round(float(a[1]), 1)), (float(b[0]), float(b[1])))
    return np.array(list(seen.keys())), np.array(list(seen.values()))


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
            jobs = {w: j for (jg, w), j in JOBS.items() if jg == g}
            if not jobs:
                continue
            for w, (groups, use) in jobs.items():
                for mi, rk in use.items():
                    src, dst = landmarks(fonts["Regular"][g], fonts[w][g], {rk: groups[rk]})
                    fn = RBFInterpolator(src, dst - src, kernel="thin_plate_spline", smoothing=0.0)
                    c = m["Regular"][mi]
                    xy = np.array([(p[0], p[1]) for p in c], float)
                    m[w][mi] = [[round(float(x), 1), round(float(y), 1), p[2], p[3]] for (x, y), p in zip(xy + fn(xy), c)]
            if g == "uni6060":  # 右の「土」は元の Bold に同じ作りの輪郭があるので写す
                src = [[p.x, p.y, p.type, p.smooth] for p in fonts["Bold"][g].contours[2]]
                ref = m["Regular"][4]
                a = np.array([(p[0], p[1]) for p in ref], float)
                best = min((float(((np.array([(p[0], p[1]) for p in src[k:] + src[:k]]) - a) ** 2).sum()), k)
                           for k in range(len(src)) if [p[2] for p in src[k:] + src[:k]] == [p[2] for p in ref])
                m["Bold"][4] = src[best[1]:] + src[:best[1]]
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
