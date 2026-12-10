"""F1 受け入れ条件 (c): fontbakery（check-universal、opentype を含む）で、元の静的版に無い FAIL・ERROR が 0 かを見る。

使い方: python build/f1_fontbakery.py <fontbakery の実行ファイル> <Variable の ttf> <元の静的版の ttf フォルダ> <出力 md>
元の 4 つの静的版と Variable を別々に回し、check の id と結果を比べる。終了コードは「元に無い FAIL・ERROR」があれば 1
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BAD = {"FAIL", "ERROR", "FATAL"}
# 受け入れた FAIL（docs/f1-report.md）。新しい FAIL が埋もれないよう、名前で許す
ACCEPTED = {
    "file_size": "CJK の Variable は 4 つの太さの差分を持つので 9MB を超える（15.6MB、woff2 8.2MB）。2026-12-06 仮決定",
}


def run(fb, font):
    with tempfile.TemporaryDirectory() as d:
        j = Path(d) / "r.json"
        subprocess.run([fb, "check-universal", "-l", "PASS", "--succinct", "--json", str(j), str(font)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        data = json.loads(j.read_text())
    res = {}
    for sec in data.get("sections", []):
        for c in sec.get("checks", []):
            msgs = [f'{m.get("status")}: ' + str(m.get("message", {}).get("message", ""))[:300]
                    for m in c.get("logs", []) if m.get("status") in BAD | {"WARN"}]
            res[c["module"]] = (c.get("result"), msgs)
    return res


def main():
    fb, vf, ref_dir, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    ref_bad, ref_warn = set(), set()
    lines = ["# F1 fontbakery（check-universal）", ""]
    for p in sorted(ref_dir.glob("*.ttf")):
        r = run(fb, p)
        bad = {k for k, (s, _) in r.items() if s in BAD}
        ref_bad |= bad
        ref_warn |= {k for k, (s, _) in r.items() if s == "WARN"}
        lines.append(f"- 元 {p.name}: FAIL・ERROR {sorted(bad)}")
    r = run(fb, vf)
    bad = {k: m for k, (s, m) in r.items() if s in BAD}
    new = {k: m for k, m in bad.items() if k not in ref_bad and k not in ACCEPTED}
    acc = {k: m for k, m in bad.items() if k not in ref_bad and k in ACCEPTED}
    lines.append(f"- 組んだもの {vf.name}: FAIL・ERROR {sorted(bad)}")
    lines.append(f"- 元に無い FAIL・ERROR: {len(new)}")
    for k, m in new.items():
        lines.append(f"  - {k}: {' / '.join(m)}")
    for k, m in acc.items():
        lines.append(f"- 受け入れた FAIL {k}（{ACCEPTED[k]}）: {' / '.join(m)}")
    warns = sorted(k for k, (s, _) in r.items() if s == "WARN")
    lines.append(f"- 組んだものの WARN: {warns}")
    for k in warns:
        if k not in ref_warn:
            lines.append(f"  - 元に無い WARN {k}: {' / '.join(r[k][1][:5])}（ほか {max(len(r[k][1]) - 5, 0)} 件）")
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(1 if new else 0)


if __name__ == "__main__":
    main()
