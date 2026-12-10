"""F0b: 当てはめで傷んだ原型を、節の位置を 1 つずつ動かして元の輪郭へ寄せ直す（手で直す字の道具）。

使い方: python build/f0b_polish.py <masters.jsonl の base> <UFO のフォルダ> <出力フォルダ> <字:太さ[,太さ]>...
  例: uni7667:ExtraBold uni8EC0:Bold,ExtraBold
目的: 食い違い（元との XOR、512 画素/em）＋ 隣り合う太さとの真ん中の崩れ（blob の素、256 画素/em）を小さくする。
各節を 8 方向に動かし、良くなれば採る（歩幅 24→12→6→3→1.5）。点の数・種類・順序は変えない。
出力: <出力フォルダ>/masters.jsonl と f0b.tsv（f0b_merge.py --force で base へ差し替える）。
"""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import ufoLib2
from scipy.ndimage import binary_dilation, binary_erosion

sys.path.insert(0, str(Path(__file__).parent))
from f0b_run import render_points, mismatch, blob_score, ip_problems, WEIGHTS  # noqa: E402

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


def mid_cl(a, b):
    return [[[(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, p[2], p[3]] for p, q in zip(c, d)] for c, d in zip(a, b)]


def interval_bad(A, B, I, r=2):
    return int((I & ~binary_dilation(A | B, iterations=r)).sum() + (~I & binary_erosion(A & B, iterations=r)).sum())


class Obj:
    def __init__(self, masters, orig, w, lam):
        self.m, self.orig, self.w, self.lam = masters, orig, w, lam
        self.O512 = render_points(orig, 512)
        self.E512 = binary_erosion(self.O512, iterations=3)
        i = WEIGHTS.index(w)
        self.nb = [WEIGHTS[j] for j in (i - 1, i + 1) if 0 <= j < 4]
        self.R = {n: render_points(masters[n], 256) for n in self.nb}

    def __call__(self, cl):
        r5 = render_points(cl, 512)
        x = int((r5 ^ self.O512).sum()) / 4.0 + float(__import__("os").environ.get("HOLEW","10")) * int((~r5 & self.E512).sum()) / 4.0
        if not self.lam:
            return x
        b = 0
        W = render_points(cl, 256)
        for n in self.nb:
            a, bb = (self.m[n], cl) if WEIGHTS.index(n) < WEIGHTS.index(self.w) else (cl, self.m[n])
            A, B = (self.R[n], W) if a is self.m[n] else (W, self.R[n])
            b += interval_bad(A, B, render_points(mid_cl(a, bb), 256))
        return x + self.lam * b


def polish(masters, orig, w, lam=1.0, passes=8, log=print):
    obj = Obj(masters, orig, w, lam)
    cl = copy.deepcopy(masters[w])
    best = obj(cl)
    log(f"  {w}: 開始 {best:.0f}")
    steps = [24, 12, 6, 3, 1.5]
    for st in steps:
        for _ in range(passes):
            improved = False
            # 傷のある画素の近くの節だけ
            a = render_points(cl, 512)
            bad = binary_dilation(a ^ obj.O512, iterations=14)
            for ci, c in enumerate(cl):
                for pi, p in enumerate(c):
                    px = int((p[0] + 120) * 512 / 1250)
                    py = 512 - int((p[1] + 320) * 512 / 1250)
                    if not (0 <= px < 512 and 0 <= py < 512 and bad[py, px]):
                        continue
                    for dx, dy in DIRS:
                        q = list(p)
                        q[0] = p[0] + dx * st
                        q[1] = p[1] + dy * st
                        c[pi] = q
                        v = obj(cl)
                        if v < best - 0.5:
                            best, p, improved = v, q, True
                        else:
                            c[pi] = p
            if not improved:
                break
        log(f"  {w}: 歩幅 {st} → {best:.0f}")
    return cl


def main():
    base, ufo, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    lam = float(__import__("os").environ.get("LAM", "1.0"))
    tasks = {}
    for a in sys.argv[4:]:
        g, ws = a.split(":")
        tasks[g] = [x for x in ws.split(",") if x]
    fonts = {w: ufoLib2.Font.open(ufo / f"LINESeedJP-{w}.ufo", lazy=True) for w in WEIGHTS}
    out.mkdir(parents=True, exist_ok=True)
    rows = {}
    head = (base / "f0b.tsv").read_text().splitlines()[0].split("\t")
    for l in (base / "f0b.tsv").read_text().splitlines()[1:]:
        r = dict(zip(head, l.split("\t")))
        rows[r["glyph"]] = r
    with open(out / "masters.jsonl", "w") as f:
        for line in open(base / "masters.jsonl"):
            d = json.loads(line)
            g = d["glyph"]
            if g not in tasks:
                continue
            m = d["masters"]
            orig = {w: [[(p.x, p.y, p.type, p.smooth) for p in c] for c in fonts[w][g].contours] for w in WEIGHTS}
            print(g)
            for w in tasks[g]:
                m[w] = polish(m, orig[w], w, lam)
            r = rows[g]
            for w in WEIGHTS:
                r[f"mism_{w}"] = f"{mismatch(orig[w], m[w]):.3f}"
            r["blob"] = str(blob_score(m))
            r["ip"] = ",".join(ip_problems(g, m))
            r["status"] = r["status"]
            print(g, {w: r[f"mism_{w}"] for w in WEIGHTS}, "blob", r["blob"], "ip", r["ip"])
            f.write(json.dumps({"glyph": g, "masters": m}, ensure_ascii=False) + "\n")
    with open(out / "f0b.tsv", "w") as f:
        f.write("\t".join(head) + "\n")
        for g in tasks:
            f.write("\t".join(rows[g].get(c, "") for c in head) + "\n")


main()
