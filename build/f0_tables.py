"""F0-3: 4 つの太さの元の静的版で、輪郭以外がそろうかを見る。

使い方: python build/f0_tables.py <元の静的版の ttf フォルダ> > 出力.md
見るもの: 字の並び・cmap、字の幅（hmtx）、縦の寸法（vmtx・VORG 相当）、カーニング（GPOS の kern の組の数と値）、
GSUB・GPOS の機能と置き換えの中身、GDEF の字の種類、BASE、主な寸法（OS/2・hhea・vhea）
"""
import sys
from collections import Counter
from pathlib import Path

from fontTools.ttLib import TTFont

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]


def features(font, tag):
    if tag not in font:
        return {}
    t = font[tag].table
    out = {}
    for fr in t.FeatureList.FeatureRecord:
        out.setdefault(fr.FeatureTag, set()).update(fr.Feature.LookupListIndex)
    return {k: sorted(v) for k, v in out.items()}


def gsub_mapping(font):
    """単純な置き換え（type 1）の字の組を機能ごとに。"""
    res = {}
    t = font["GSUB"].table
    for fr in t.FeatureList.FeatureRecord:
        m = set()
        for li in fr.Feature.LookupListIndex:
            lk = t.LookupList.Lookup[li]
            for st in lk.SubTable:
                if lk.LookupType == 7:
                    st = st.ExtSubTable
                if hasattr(st, "mapping"):
                    m.update(st.mapping.items())
                elif hasattr(st, "ligatures"):
                    for first, ligs in st.ligatures.items():
                        for lg in ligs:
                            m.add(((first, *lg.Component), lg.LigGlyph))
                elif hasattr(st, "alternates"):
                    m.update((k, tuple(v)) for k, v in st.alternates.items())
        res.setdefault(fr.FeatureTag, set()).update(m)
    return res


def gpos_pairs(font):
    """GPOS の位置の調整を機能ごとに（左の字, 右の字 → 値）で平らにする。単独の調整（type 1）も含む。"""
    res = {}
    t = font["GPOS"].table
    for fr in t.FeatureList.FeatureRecord:
        d = res.setdefault(fr.FeatureTag, {})
        for li in fr.Feature.LookupListIndex:
            lk = t.LookupList.Lookup[li]
            for st in lk.SubTable:
                typ = lk.LookupType
                if typ == 9:
                    st, typ = st.ExtSubTable, st.ExtensionLookupType
                if typ == 1:
                    cov = st.Coverage.glyphs
                    vals = st.Value if st.Format == 2 else [st.Value] * len(cov)
                    for g, v in zip(cov, vals):
                        d[(g,)] = tuple(sorted(v.__dict__.items())) if v else ()
                elif typ == 2 and st.Format == 1:
                    for g, ps in zip(st.Coverage.glyphs, st.PairSet):
                        for pv in ps.PairValueRecord:
                            d[(g, pv.SecondGlyph)] = tuple(sorted(pv.Value1.__dict__.items())) if pv.Value1 else ()
                elif typ == 2 and st.Format == 2:
                    c1, c2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                    firsts = st.Coverage.glyphs
                    seconds = Counter()
                    by2 = {}
                    for g, c in c2.items():
                        by2.setdefault(c, []).append(g)
                    for g in firsts:
                        rec = st.Class1Record[c1.get(g, 0)]
                        for ci, r2 in enumerate(rec.Class2Record):
                            if ci == 0 or not r2.Value1:
                                continue
                            v = tuple(sorted(r2.Value1.__dict__.items()))
                            if all(x == 0 for _, x in v):
                                continue
                            for g2 in by2.get(ci, []):
                                d[(g, g2)] = v
    return res


def main():
    src = Path(sys.argv[1])
    F = {w: TTFont(src / f"LINESeedJP-{w}.ttf") for w in WEIGHTS}
    ref = F["Regular"]
    order = ref.getGlyphOrder()
    p = print
    p("# F0-3 輪郭以外の照合（元の静的版、4 つの太さ）\n")
    p("## 字の並びと cmap")
    for w, f in F.items():
        p(f"- {w}: 字 {len(f.getGlyphOrder())}、cmap {len(f.getBestCmap())}、並びが Regular と同じ: {f.getGlyphOrder() == order}、cmap が同じ: {f.getBestCmap() == ref.getBestCmap()}")
    p("\n## 字の幅（hmtx の advance）")
    for w, f in F.items():
        diff = [g for g in order if f["hmtx"][g][0] != ref["hmtx"][g][0]]
        p(f"- {w}: Regular と幅が違う字 {len(diff)}（例: {', '.join(diff[:8])}）")
    widths = Counter(ref["hmtx"][g][0] for g in order)
    p(f"- Regular の幅の多い順: {widths.most_common(6)}")
    diff_any = [g for g in order if len({F[w]['hmtx'][g][0] for w in WEIGHTS}) > 1]
    cmap_r = {v: k for k, v in ref.getBestCmap().items()}
    kinds = Counter()
    for g in diff_any:
        u = cmap_r.get(g)
        kinds["符号なし" if u is None else ("全角幅 1000 の字" if ref["hmtx"][g][0] == 1000 else "その他")] += 1
    p(f"- どれかの太さで幅が違う字 {len(diff_any)}: {dict(kinds)}")
    full_diff = [g for g in diff_any if ref["hmtx"][g][0] == 1000]
    p(f"  - Regular で幅 1000 なのに他で違う字の例: {full_diff[:10]}")
    p("\n## 縦の寸法（vmtx・VORG）")
    for w, f in F.items():
        has = [t for t in ("vhea", "vmtx", "VORG", "VVAR") if t in f]
        if "vmtx" in f:
            dv = [g for g in order if f["vmtx"][g] != ref["vmtx"][g]]
            dh = [g for g in order if f["vmtx"][g][0] != ref["vmtx"][g][0]]
            p(f"- {w}: 表 {has}、vmtx（高さ・上の余白）が Regular と違う字 {len(dv)}、高さだけで違う字 {len(dh)}（例: {dv[:6]}）")
        else:
            p(f"- {w}: 表 {has}")
    p("\n## 主な寸法")
    for w, f in F.items():
        o, h = f["OS/2"], f["hhea"]
        vh = f["vhea"] if "vhea" in f else None
        p(f"- {w}: usWeightClass {o.usWeightClass}、typo {o.sTypoAscender}/{o.sTypoDescender}/{o.sTypoLineGap}、win {o.usWinAscent}/{o.usWinDescent}、hhea {h.ascent}/{h.descent}/{h.lineGap}" + (f"、vhea {vh.ascent}/{vh.descent}/{vh.lineGap}" if vh else ""))
    p("\n## GSUB・GPOS の機能")
    for tag in ("GSUB", "GPOS"):
        for w, f in F.items():
            feats = features(f, tag)
            p(f"- {tag} {w}: {sorted(feats)}")
    p("\n### GSUB の置き換えの中身（機能ごとの組の数、Regular との違い）")
    gr = gsub_mapping(ref)
    for w, f in F.items():
        g = gsub_mapping(f)
        diffs = {k: (len(g.get(k, ())), len(gr.get(k, ())), len(set(g.get(k, ())) ^ set(gr.get(k, ())))) for k in sorted(set(g) | set(gr))}
        bad = {k: v for k, v in diffs.items() if v[2]}
        p(f"- {w}: 機能 {len(g)}、Regular と違う機能 {len(bad)} {bad if bad else ''}")
    p("\n### GPOS の調整（機能ごとの組の数、Regular と組・値が違う数）")
    pr = gpos_pairs(ref)
    for w, f in F.items():
        q = gpos_pairs(f)
        out = []
        for k in sorted(set(q) | set(pr)):
            a, b = q.get(k, {}), pr.get(k, {})
            only_w = len(set(a) - set(b))
            only_r = len(set(b) - set(a))
            valdiff = sum(1 for x in set(a) & set(b) if a[x] != b[x])
            out.append(f"{k}: 組 {len(a)}（Regular {len(b)}、{w} だけ {only_w}、Regular だけ {only_r}、値が違う {valdiff}）")
        p(f"- {w}: " + "; ".join(out))
    p("\n## GDEF")
    for w, f in F.items():
        if "GDEF" not in f:
            p(f"- {w}: なし")
            continue
        gd = f["GDEF"].table
        cd = gd.GlyphClassDef.classDefs if gd.GlyphClassDef else {}
        rcd = ref["GDEF"].table.GlyphClassDef.classDefs if ref["GDEF"].table.GlyphClassDef else {}
        p(f"- {w}: 字の種類 {len(cd)}、Regular と違う {sum(1 for g in set(cd) | set(rcd) if cd.get(g) != rcd.get(g))}、"
          f"LigCaret {bool(gd.LigCaretList)}、MarkAttach {bool(gd.MarkAttachClassDef)}")
    p("\n## BASE")
    for w, f in F.items():
        if "BASE" not in f:
            p(f"- {w}: なし")
            continue
        b = f["BASE"].table
        vals = []
        for axname in ("HorizAxis", "VertAxis"):
            ax = getattr(b, axname, None)
            if not ax:
                continue
            tags = ax.BaseTagList.BaselineTag
            for rec in ax.BaseScriptList.BaseScriptRecord:
                coords = [c.Coordinate for c in rec.BaseScript.BaseValues.BaseCoord] if rec.BaseScript.BaseValues else []
                vals.append(f"{axname[:5]} {rec.BaseScriptTag} {dict(zip(tags, coords))}")
        p(f"- {w}: " + "; ".join(vals))


if __name__ == "__main__":
    main()
