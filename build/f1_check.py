"""F1 受け入れ条件 (a)・(d) の照合: 組んだ Variable フォントを、元の 4 つの静的版と比べる。

使い方: python build/f1_check.py <Variable の ttf> <元の静的版の ttf フォルダ> <F0 の判定 TSV> <shaping_tests のフォルダ> <出力 md> [--jobs N]

各原型の太さ（CSS の 100・400・700・800）で Variable を静的に切り出し（instancer、avar も通る）、元と比べる
(a) 字の並び・cmap が同じ／hmtx・vmtx の advance が一致・縦書きの原点が一致／字ごとの元との食い違う画素の割合
    （元の塗りに対する %、2000 単位を 400 画素）を A・B に分けて出す。B は B_MAX を超えたら NG
(d) GSUB・GDEF の表がバイトで同じ（文脈つきの置き換え・script・言語・LookupFlag を含む）、GPOS の機能の一覧と
    調整（機能ごとの組と値）が同じ
    qa/shaping_tests を各太さで通す（uharfbuzz）
表に出ない違いは 1 つでもあれば NG と書く。終了コードは NG があれば 1
"""
import json
import multiprocessing as mp
import statistics
import sys
from pathlib import Path

import numpy as np
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

sys.path.insert(0, str(Path(__file__).parent))
from f0_tables import features, gpos_pairs, gsub_mapping  # noqa: E402

WEIGHTS = {"Thin": 100, "Regular": 400, "Bold": 700, "ExtraBold": 800}
PX = 400
SPAN = 2000  # 描く範囲（単位）。x は -450 から、y は -550 から。はみ出す字（アクセント・j・W）も入れる
B_MAX = 1.5  # B の字の元との食い違いの上限（%）。超えたら NG

_fonts = None


def render(gs, name):
    pen = FreeTypePen(None)
    gs[name].draw(pen)
    s = PX / SPAN
    return pen.array(width=PX, height=PX, transform=(s, 0, 0, s, 450 * s, 550 * s),
                     contain=False, evenOdd=False) > 0.5


def _init(a, b):
    global _fonts
    _fonts = (TTFont(a), TTFont(b))


def _mism(names):
    a, b = _fonts
    ga, gb = a.getGlyphSet(), b.getGlyphSet()
    out = []
    for n in names:
        ra, rb = render(ga, n), render(gb, n)
        out.append((n, float((ra ^ rb).sum()) / max(float(ra.sum()), 1.0) * 100))
    return out


def shaping(path, tests_dir):
    import uharfbuzz as hb
    blob = hb.Blob.from_file_path(str(path))
    font = hb.Font(hb.Face(blob))
    fails, n = [], 0
    for p in sorted(Path(tests_dir).glob("*.json")):
        for t in json.loads(p.read_text())["tests"]:
            buf = hb.Buffer()
            buf.add_str(t["input"])
            buf.guess_segment_properties()
            if "direction" in t:
                buf.direction = t["direction"]
            hb.shape(font, buf, t.get("features", {}))
            got = "|".join(font.glyph_to_string(i.codepoint) for i in buf.glyph_infos)
            n += 1
            if got != t["expectation"]:
                fails.append(f"{p.name}: {t['input']} {t.get('features')} → {got}（期待 {t['expectation']}）")
    return n, fails


def main():
    vf_path, ref_dir, judge, tests_dir, out = map(Path, sys.argv[1:6])
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    cls = {}
    for line in judge.read_text().splitlines()[1:]:
        c = line.split("\t")
        cls[c[0]] = "A" if c[3] == "A" else "B"
    work = out.parent / "f1_instances"
    work.mkdir(exist_ok=True)
    lines, ng = ["# F1 元との照合（build/f1_check.py）", ""], 0
    vf = TTFont(vf_path)
    lines += [f"- Variable の表: {sorted(vf.keys())}",
              f"- fvar の名前付きの太さ: {[(i.coordinates['wght'], vf['name'].getDebugName(i.subfamilyNameID)) for i in vf['fvar'].instances]}",
              f"- avar: {vf['avar'].segments if 'avar' in vf else '無し'}", ""]
    for need in ("HVAR", "VVAR", "vhea", "vmtx", "BASE", "STAT", "avar", "gasp"):
        if need not in vf:
            lines.append(f"- NG: {need} が無い")
            ng += 1
    # 元の静的版の字の名前を UFO の名前（= Variable の名前）に合わせる（位置で対応）
    for w, v in WEIGHTS.items():
        ref = TTFont(ref_dir / f"LINESeedJP-{w}.ttf")
        inst = instancer.instantiateVariableFont(TTFont(vf_path), {"wght": v})
        ipath = work / f"{w}.ttf"
        inst.save(ipath)
        inst = TTFont(ipath)
        lines.append(f"## {w}（wght {v}）")
        same_order = ref.getGlyphOrder() == inst.getGlyphOrder()
        same_cmap = ref.getBestCmap() == inst.getBestCmap()
        lines.append(f"- 字の数 {len(inst.getGlyphOrder())}（元 {len(ref.getGlyphOrder())}）、並びが同じ {same_order}、cmap が同じ {same_cmap}")
        ng += (not same_order) + (not same_cmap)
        # 幅・高さ（advance）は一致が条件。左・上の余白（lsb・tsb）は輪郭の外枠から決まり、
        # 二次曲線への変換のしかたが元と違うと数単位ずれるので、数だけ出す
        for tag in ("hmtx", "vmtx"):
            diff = [g for g in ref.getGlyphOrder() if ref[tag][g][0] != inst[tag][g][0]]
            side = [abs(ref[tag][g][1] - inst[tag][g][1]) for g in ref.getGlyphOrder()]
            lines.append(f"- {tag} の advance が元と違う字 {len(diff)}（例 {[(g, ref[tag][g], inst[tag][g]) for g in diff[:5]]}）、"
                         f"余白が違う字 {sum(x > 0 for x in side)}（最大 {max(side)}）")
            ng += bool(diff)
        for tag in ("hhea", "vhea"):
            a = {k: getattr(ref[tag], k) for k in ("ascent", "descent", "lineGap") if hasattr(ref[tag], k)}
            b = {k: getattr(inst[tag], k) for k in a}
            if a != b:
                lines.append(f"- NG: {tag} が違う {a} {b}")
                ng += 1
        for tag in ("GSUB", "GPOS"):
            fa, fb = sorted(features(ref, tag)), sorted(features(inst, tag))
            if fa != fb:
                lines.append(f"- NG: {tag} の機能が違う 元 {fa} / 組んだもの {fb}")
                ng += 1
        for tag in ("GSUB", "GDEF"):
            same = ref[tag].compile(ref) == inst[tag].compile(inst)
            lines.append(f"- {tag} の表が元とバイトで同じ: {same}")
            ng += not same
        vo = [g for g in ref.getGlyphOrder()
              if ref["vmtx"][g][1] + getattr(ref["glyf"][g], "yMax", 0) != inst["vmtx"][g][1] + getattr(inst["glyf"][g], "yMax", 0)]
        lines.append(f"- 縦書きの原点（tsb + yMax）が元と違う字 {len(vo)}（例 {vo[:5]}）")
        ng += bool(vo)
        ma, mb = gsub_mapping(ref), gsub_mapping(inst)
        bad = [k for k in set(ma) | set(mb) if ma.get(k) != mb.get(k)]
        lines.append(f"- GSUB の置き換えの中身が違う機能 {bad}")
        ng += bool(bad)
        pa, pb = gpos_pairs(ref), gpos_pairs(inst)
        for k in sorted(set(pa) | set(pb)):
            a, b = pa.get(k, {}), pb.get(k, {})
            only_a = [p for p in a if p not in b]
            # 元に無い組は、値が 0 なら元と同じ働き（ufo2ft が原型ごとの組をそろえるときに 0 の組を足す）
            zero = [p for p in b if p not in a and all(x == 0 for _, x in b[p])]
            only_b = [p for p in b if p not in a and p not in zero]
            val = [p for p in a if p in b and a[p] != b[p]]
            lines.append(f"- GPOS {k}: 組 {len(b)}（元 {len(a)}）、元だけ {len(only_a)}、組んだものだけ {len(only_b)}（ほかに値 0 の組 {len(zero)}）、値が違う {len(val)}"
                         + (f"（例 {[(p, a[p], b[p]) for p in val[:3]]}）" if val else ""))
            if only_a or only_b or val:
                ng += 1
        n, fails = shaping(ipath, tests_dir)
        lines.append(f"- shaping_tests: {n - len(fails)}/{n} 通る")
        lines += [f"  - NG: {x}" for x in fails]
        ng += bool(fails)
        # 形の照合
        order = inst.getGlyphOrder()
        if len(cls) != len(order):
            lines.append(f"- NG: 判定 TSV の字の数 {len(cls)} が組んだものの {len(order)} と違う")
            ng += 1
        chunks = [order[i::jobs * 4] for i in range(jobs * 4)]
        with mp.Pool(jobs, initializer=_init, initargs=(str(ref_dir / f"LINESeedJP-{w}.ttf"), str(ipath))) as pool:
            res = [x for part in pool.map(_mism, chunks) for x in part]
        ufo_names = None
        for c in ("A", "B"):
            # 字の名前は書き出し用の名前（uniXXXX）。判定 TSV は UFO の名前なので、位置で対応を取る
            if ufo_names is None:
                ufo_names = list(cls)
                pos = {n: i for i, n in enumerate(order)}
            vals = sorted(m for n, m in res if cls[ufo_names[pos[n]]] == c)
            worst = sorted(((m, n) for n, m in res if cls[ufo_names[pos[n]]] == c), reverse=True)[:8]
            if c == "B" and vals[-1] > B_MAX:
                lines.append(f"- NG: B の字の食い違いが {B_MAX}% を超える")
                ng += 1
            lines.append(f"- 元との食い違う画素（{c}、{len(vals)} 字）: 中央値 {statistics.median(vals):.2f}%、"
                         f"95% 点 {vals[int(len(vals) * .95)]:.2f}%、最大 {vals[-1]:.2f}%、1% 超 {sum(v > 1 for v in vals)} 字"
                         f"（大きい順 {[(n, round(m, 1)) for m, n in worst]}）")
        lines.append("")
    lines.insert(2, f"- 判定: {'OK' if ng == 0 else f'NG {ng} 件'}")
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
