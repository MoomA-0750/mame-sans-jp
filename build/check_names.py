"""F1 受け入れ条件 (e): 名前として使う欄に元の名前・商標・元の vendor が残っていないかを確かめる。

使い方: python build/check_names.py <フォント> [...]
- 由来を示す欄（name ID 0 著作権・9 デザイナー・10 説明）以外の
  全ての name の記録（両方のプラットフォーム・全ての言語、fvar・STAT が指す 256 以上も含む）と、
  OS/2 の achVendID・CFF の名前を調べる。大文字小文字を区別する
- name ID 7（商標の文）が無いこと、ID 1・2 または 16・17 が build/names.py の名前であることも確かめる
- 残すもの: ID 0 に元の著作権表示（© LY Corporation）、ID 13 に OFL 1.1、ID 14 に OFL の URL（どの言語の記録にも）
- 1 つでも見つかれば終了コード 1
"""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).parent))
from names import FAMILY, FAMILY_JA, PS_PREFIX  # noqa: E402

FORBIDDEN = ["LINE Seed", "LINESeed", "FWKS", "RIXF", "ProportionalRot", "Fontrix", "fontrix"]
ORIGIN_IDS = {0, 9, 10}  # 由来を示す欄（計画の F1 (e)）


def check(path):
    f = TTFont(path)
    errs = []
    for r in f["name"].names:
        s = r.toUnicode()
        if r.nameID == 7:
            errs.append(f"name ID 7 が残っている: {s!r}")
        if r.nameID in ORIGIN_IDS:
            continue
        for w in FORBIDDEN:
            if w in s:
                errs.append(f"name ID {r.nameID}（{r.platformID}/{r.langID:#x}）に {w!r}: {s!r}")
    for nid, need in ((0, "© LY Corporation"), (13, "SIL Open Font License, Version 1.1"), (14, "openfontlicense.org")):
        recs = [r.toUnicode() for r in f["name"].names if r.nameID == nid]
        if not recs or any(need not in x for x in recs):
            errs.append(f"name ID {nid} に {need!r} が無い: {recs}")
    vid = f["OS/2"].achVendID
    for w in FORBIDDEN:
        if w in vid:
            errs.append(f"achVendID に {w!r}: {vid!r}")
    fam = {f["name"].getDebugName(1), f["name"].getDebugName(16)} - {None}
    if FAMILY not in fam:
        errs.append(f"family の名前が {FAMILY!r} でない: {fam}")
    ja = [r.toUnicode() for r in f["name"].names if r.nameID in (1, 16) and r.langID == 0x411]
    if ja and FAMILY_JA not in ja:
        errs.append(f"日本語の family の名前が {FAMILY_JA!r} でない: {ja}")
    ps = f["name"].getDebugName(6) or ""
    if not ps.startswith(PS_PREFIX):
        errs.append(f"PostScript 名が {PS_PREFIX} で始まらない: {ps!r}")
    if "CFF " in f:
        for n in f["CFF "].cff.fontNames:
            for w in FORBIDDEN:
                if w in n:
                    errs.append(f"CFF の名前に {w!r}: {n!r}")
    return errs


def main():
    bad = 0
    for p in sys.argv[1:]:
        errs = check(p)
        print(f"{p}: {'OK' if not errs else 'NG'}")
        for e in errs:
            print("  " + e)
        bad += bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
