"""F0b: 全字の結果（base）に、一部の字だけ回し直した結果（fix）を、崩れの目安が下がった字だけ差し替えて書き戻す。

使い方: python build/f0b_merge.py <base のフォルダ> <fix のフォルダ> [--force]
--force: 崩れの目安によらず、fix にある字をすべて差し替える（当てはめの直しを全部入れるとき）
base/f0b.tsv と base/masters.jsonl を書き換える（元は base/*.orig に残す）。
"""
import json
import shutil
import sys
from pathlib import Path


def read_tsv(p):
    lines = p.read_text().splitlines()
    head = lines[0].split("\t")
    rows = {}
    for l in lines[1:]:
        r = dict(zip(head, l.split("\t")))
        rows[r["glyph"]] = r
    return head, lines, rows


def blob(r):
    try:
        return int(r.get("blob") or 1e9)
    except ValueError:
        return 1e9


def main():
    base, fix = Path(sys.argv[1]), Path(sys.argv[2])
    head, lines, brow = read_tsv(base / "f0b.tsv")
    _, _, frow = read_tsv(fix / "f0b.tsv")
    force = "--force" in sys.argv
    take = {g for g, r in frow.items() if g in brow and (force and not r["status"].startswith(("fail", "error")) or blob(r) < blob(brow[g]))}
    fm = {}
    for l in open(fix / "masters.jsonl"):
        d = json.loads(l)
        if d["glyph"] in take:
            fm[d["glyph"]] = l
    take &= set(fm)
    for name in ("f0b.tsv", "masters.jsonl"):
        if not (base / f"{name}.orig").exists():
            shutil.copy(base / name, base / f"{name}.orig")
    out = [lines[0]]
    for l in lines[1:]:
        g = l.split("\t", 1)[0]
        out.append("\t".join(frow[g].get(c, "") for c in head) if g in take else l)
    (base / "f0b.tsv").write_text("\n".join(out) + "\n")
    seen = set()
    with open(base / "masters.jsonl.new", "w") as f:
        for l in open(base / "masters.jsonl"):
            g = json.loads(l)["glyph"]
            seen.add(g)
            f.write(fm[g] if g in take else l)
        for g in take - seen:
            f.write(fm[g])
    (base / "masters.jsonl.new").replace(base / "masters.jsonl")
    print(f"差し替え {len(take)} 字: " + " ".join(sorted(take)))


if __name__ == "__main__":
    main()
