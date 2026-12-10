"""F0b: f0b.tsv を分類ごとに数える（f0b-report.md の表）。使い方: python build/f0b_summary.py <f0b.tsv>"""
import csv
import statistics
import sys

rows = list(csv.DictReader(open(sys.argv[1]), delimiter="\t"))
cats = ["kana", "joyo", "kanji_other", "latin", "digit", "symbol", "unencoded"]
names = {"kana": "かな", "joyo": "常用漢字", "kanji_other": "その他の漢字", "latin": "欧文", "digit": "数字",
         "symbol": "記号", "unencoded": "符号の無い字"}
print("| 分類 | A の字 | そろった | うち切った | うち当てはめ | 残り | 崩れの目安 ≤60 | 61〜150 | >150 |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
tot = [0] * 8
for c in cats + [None]:
    rs = rows if c is None else [r for r in rows if r["category"] == c]
    ok = [r for r in rs if not r["status"].startswith(("fail", "error"))]
    b = [int(r["blob"]) for r in ok]
    v = [len(rs), len(ok), sum(r["status"].startswith("cut") for r in ok), sum(r["status"] == "fit" for r in ok),
         len(rs) - len(ok), sum(x <= 60 for x in b), sum(60 < x <= 150 for x in b), sum(x > 150 for x in b)]
    print(f"| {'計' if c is None else names.get(c, c)} | " + " | ".join(map(str, v)) + " |")
ok = [r for r in rows if not r["status"].startswith(("fail", "error"))]
nf = [max(float(r[f"mism_{w}"]) for w in ["Thin", "Regular", "Bold", "ExtraBold"]) for r in ok if r["status"] != "fit"]
f = [max(float(r[f"mism_{w}"]) for w in ["Thin", "Regular", "Bold", "ExtraBold"]) for r in ok if r["status"] == "fit"]
q = lambda xs, p: sorted(xs)[int(p * (len(xs) - 1))]
print(f"\n食い違いの最大（4 つの太さの最大、%）: 当てはめ以外 中央値 {statistics.median(nf):.2f}・99% {q(nf, .99):.2f}・最大 {max(nf):.2f}"
      + (f" / 当てはめ 中央値 {statistics.median(f):.2f}・最大 {max(f):.2f}（{len(f)} 字）" if f else ""))
from collections import Counter
print("使った候補:", dict(sorted(Counter(r.get("cand", "") for r in ok).items())))
bad = sorted(((int(r["blob"]), r["glyph"], r["category"]) for r in ok if int(r["blob"]) > 60), reverse=True)
print(">60:", " ".join(f"{g}({b})" for b, g, _ in bad))
print("失敗:", [(r["glyph"], r["status"]) for r in rows if r["status"].startswith(("fail", "error"))])
