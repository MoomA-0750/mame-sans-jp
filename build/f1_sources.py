"""F1-1: 組み立て用の原型（UFO 4 つ）と designspace を作る。

使い方: python build/f1_sources.py <元の UFO のフォルダ> <F0b の masters.jsonl> <出力フォルダ>
出力: <出力>/MameSansJP-<Weight>.ufo と MameSansJP.designspace

- A の字（masters.jsonl にある字）: F0b でそろえた 4 つの太さの輪郭に差し替える
- B の字: 元の輪郭を、f0_judge.py と同じ手順で輪郭の順番・向き・始点だけそろえる（形は変わらない）
- features: 4 つとも Regular のものにそろえる（違いは BASE だけ。BASE は Regular の値にする計画）
- eraseOpenCorners のフィルタは外す（全字で変わる字が 0 だったため。docs/decisions.md）
- 名前: build/names.py の定数から入れる。name ID 7（LINE の商標の文）は消す
- 軸: 内部の値は「一」（uni4E00）の横画の太さ。avar で CSS の 100・400・700・800 に合わせる
"""
import json
import shutil
import sys
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import (AxisDescriptor, AxisLabelDescriptor, DesignSpaceDocument,
                                      InstanceDescriptor, SourceDescriptor)

sys.path.insert(0, str(Path(__file__).parent))
from f0_judge import judge_glyph  # noqa: E402
from names import FAMILY, FAMILY_JA, PS_PREFIX  # noqa: E402

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
CSS = {"Thin": 100, "Regular": 400, "Bold": 700, "ExtraBold": 800}
# 名前付きの太さ（fvar の名前付きインスタンスと STAT）
NAMED = [(100, "Thin"), (200, "ExtraLight"), (300, "Light"), (400, "Regular"),
         (500, "Medium"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")]
STEM_GLYPH = "uni4E00"  # 一
LINKED_BOLD = 700

VERSION = (1, 0)
COPYRIGHT = "© LY Corporation"
MODIFIED = f"Modified as {FAMILY} by MoomA, 2026."
COPYRIGHT_FULL = f"{COPYRIGHT}. {MODIFIED}"
COPYRIGHT_FULL_JA = f"{COPYRIGHT}. {MODIFIED}"
DESCRIPTION = (f"{FAMILY} is a variable-weight font derived from LINE Seed JP 1.016 "
               "(github.com/line/seed 0564884c). "
               "It is not affiliated with or endorsed by LY Corporation.")
VENDOR_URL = "https://github.com/MoomA-0750/mame-sans-jp"
LICENSE = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
           "This license is available with a FAQ at: https://openfontlicense.org")
LICENSE_URL = "https://openfontlicense.org"


def segs_to_points(segs):
    """f0_judge の区間の列を [(x, y, 種類, smooth)] に戻す（最初の点 = 最後の区間の終わりの点）。"""
    last = segs[-1]
    pts = [(last[2][0], last[2][1], last[0], last[3])]
    for t, offs, on, sm in segs[:-1]:
        pts += [(x, y, None, False) for x, y in offs]
        pts.append((on[0], on[1], t, sm))
    pts += [(x, y, None, False) for x, y in last[1]]
    return pts


def set_contours(glyph, contours):
    glyph.clearContours()
    pen = glyph.getPointPen()
    for c in contours:
        pen.beginPath()
        for x, y, t, sm in c:
            pen.addPoint((x, y), segmentType=t, smooth=bool(sm))
        pen.endPath()


def stem(font):
    g = font[STEM_GLYPH]
    ys = [p.y for c in g for p in c]
    return max(ys) - min(ys)


def set_names(font, weight):
    i = font.info
    i.familyName = FAMILY
    i.styleName = weight
    i.styleMapFamilyName = None
    i.styleMapStyleName = None
    i.openTypeNamePreferredFamilyName = None
    i.openTypeNamePreferredSubfamilyName = None
    i.postscriptFontName = f"{PS_PREFIX}-{weight}"
    i.postscriptFullName = f"{FAMILY} {weight}"
    i.versionMajor, i.versionMinor = VERSION
    i.openTypeNameVersion = None
    i.openTypeNameUniqueID = None
    i.copyright = COPYRIGHT_FULL
    i.trademark = None  # name ID 7
    i.openTypeNameManufacturer = "MoomA"  # ID 8
    i.openTypeNameManufacturerURL = VENDOR_URL  # ID 11
    i.openTypeNameDescription = DESCRIPTION  # ID 10
    i.openTypeNameLicense = LICENSE  # ID 13
    i.openTypeNameLicenseURL = LICENSE_URL  # ID 14
    i.openTypeOS2VendorID = "NONE"
    i.openTypeOS2WeightClass = CSS[weight]
    recs = []
    for r in i.openTypeNameRecords or []:
        if r.nameID == 0:
            r.string = COPYRIGHT_FULL_JA
        elif r.nameID == 1:
            r.string = FAMILY_JA
        elif r.nameID not in (9,):
            continue
        recs.append(r)
    i.openTypeNameRecords = recs


def main():
    src, masters_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    fonts = {w: ufoLib2.Font.open(src / f"LINESeedJP-{w}.ufo") for w in WEIGHTS}
    ref = fonts["Regular"]
    order = ref.lib["public.glyphOrder"]

    a_names = set()
    with open(masters_path) as f:
        for line in f:
            d = json.loads(line)
            name, ms = d["glyph"], d["masters"]
            shapes = [[(len(c), [p[2] for p in c]) for c in ms[w]] for w in WEIGHTS]
            assert all(s == shapes[0] for s in shapes), f"A の原型の構造がそろっていない: {name}"
            for w in WEIGHTS:
                assert not fonts[w][name].components, name
                set_contours(fonts[w][name], ms[w])
            a_names.add(name)

    n_b = 0
    for name in order:
        if name in a_names:
            continue
        glyphs = {w: fonts[w][name] for w in WEIGHTS}
        cls, reasons, fixed = judge_glyph(glyphs)
        if fixed is None:
            raise SystemExit(f"B のはずの字がそろわない: {name} {cls} {reasons}")
        for w in WEIGHTS:
            set_contours(glyphs[w], [segs_to_points(s) for s in fixed[w]])
        n_b += 1

    fea = ref.features.text
    stems = {w: stem(fonts[w]) for w in WEIGHTS}
    assert sorted(stems.values()) == [stems[w] for w in WEIGHTS], stems
    for w in WEIGHTS:
        font = fonts[w]
        font.features.text = fea
        font.lib.pop("com.github.googlei18n.ufo2ft.filters", None)
        set_names(font, w)
        path = out / f"{PS_PREFIX}-{w}.ufo"
        if path.exists():
            shutil.rmtree(path)
        font.save(path)

    ds = DesignSpaceDocument()
    ax = AxisDescriptor()
    ax.name, ax.tag = "Weight", "wght"
    ax.minimum, ax.default, ax.maximum = 100, 400, 800
    ax.map = [(CSS[w], stems[w]) for w in WEIGHTS]
    # Regular には Bold を結ぶ印（STAT の format 3）を付ける。アプリの「太字」で 700 を選ばせるため（仮決定、外すなら None）
    ax.axisLabels = [AxisLabelDescriptor(name=n, userValue=v, elidable=(v == 400),
                                         linkedUserValue=LINKED_BOLD if v == 400 else None) for v, n in NAMED]
    ds.addAxis(ax)
    for w in WEIGHTS:
        s = SourceDescriptor()
        s.filename = f"{PS_PREFIX}-{w}.ufo"
        s.familyName, s.styleName = FAMILY, w
        s.location = {"Weight": stems[w]}
        ds.addSource(s)
    for v, n in NAMED:
        inst = InstanceDescriptor()
        inst.familyName, inst.styleName = FAMILY, n
        inst.postScriptFontName = f"{PS_PREFIX}-{n}"
        inst.userLocation = {"Weight": v}
        ds.addInstance(inst)
    ds.write(out / f"{PS_PREFIX}.designspace")
    print(f"A {len(a_names)} 字、B {n_b} 字、軸の内部の値（一の横画の太さ） {stems}")


if __name__ == "__main__":
    main()
