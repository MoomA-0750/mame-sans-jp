"""F0b: 当てはめた字を、2 つの結果（前: a、後: b）のうち字ごとに良いほうから取り、out に書く。

使い方: python build/f0b_pick.py <a のフォルダ> <b のフォルダ> <out のフォルダ>
各フォルダに f0b.tsv・masters.jsonl・holes.tsv（f0b_holes.py の出力）が要る。
良さ = max(崩れの目安 - 60, 0) + 原型の白い点の画素（小さいほうを取る。同じなら a）。
ただし b の元との食い違い（4 つの太さの最大、%）が a より MISM_SLACK ポイントを超えて大きいときは a を取る
（untwist で白い点は消えても、ふところが潰れて元の形から離れる字がある）。
a にあって b に無い字は a のまま。out/pick.tsv に字ごとの値と選んだ側を書く。
"""
import json
import sys
from collections import defaultdict
from pathlib import Path


def load(d):
    lines = (d / "f0b.tsv").read_text().splitlines()
    head = lines[0].split("\t")
    rows = {l.split("\t", 1)[0]: l for l in lines[1:]}
    holes = defaultdict(int)
    for l in open(d / "holes.tsv"):
        g, w, n = l.rstrip("\n").split("\t")
        holes[g] += int(n)
    ms = {}
    for l in open(d / "masters.jsonl"):
        ms[json.loads(l)["glyph"]] = l
    return head, lines[0], rows, holes, ms


MISM_SLACK = 1.0
WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]


def score(head, row, holes):
    r = dict(zip(head, row.split("\t")))
    if r["status"].startswith(("fail", "error")):
        return 1e9, None, 1e9
    b = int(r["blob"] or 0)
    m = max(float(r.get(f"mism_{w}") or 0) for w in WEIGHTS)
    return max(b - 60, 0) + holes, b, m


def main():
    a, b, out = (Path(x) for x in sys.argv[1:4])
    ha, h0, ra, hola, ma = load(a)
    hb, _, rb, holb, mb = load(b)
    out.mkdir(parents=True, exist_ok=True)
    pick = {}
    with open(out / "pick.tsv", "w") as f:
        f.write("glyph\tblob_a\tholes_a\tblob_b\tholes_b\tpick\n")
        for g in ra:
            if g not in rb or g not in mb:
                pick[g] = "a"
                continue
            sa, ba, mma = score(ha, ra[g], hola[g])
            sb, bb, mmb = score(hb, rb[g], holb[g])
            pick[g] = "b" if sb < sa and mmb <= mma + MISM_SLACK else "a"
            if (ba, hola[g]) != (bb, holb[g]):
                f.write(f"{g}\t{ba}\t{hola[g]}\t{bb}\t{holb[g]}\t{pick[g]}\n")
    (out / "f0b.tsv").write_text("\n".join([h0] + [rb[g] if pick[g] == "b" else ra[g] for g in ra]) + "\n")
    with open(out / "masters.jsonl", "w") as f:
        for g, l in ma.items():
            f.write(mb[g] if pick.get(g) == "b" else l)
    print(f"b から {sum(v == 'b' for v in pick.values())} 字")


if __name__ == "__main__":
    main()
