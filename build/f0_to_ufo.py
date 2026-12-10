"""F0-1: 4 つの glyphspackage を UFO にする（原型 1 つずつ）。

使い方: python build/f0_to_ufo.py <seed の LINESeedJP/sources> <出力フォルダ>
出力: <出力>/LINESeedJP-<Weight>.ufo と、判定用の手書き designspace（F0.designspace）
"""
import sys
from pathlib import Path

import glyphsLib
from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, SourceDescriptor

WEIGHTS = ["Thin", "Regular", "Bold", "ExtraBold"]
# 判定用の仮の位置（CSS の値）。本番の軸の値は F1 で画の太さから決める
CSS = {"Thin": 100, "Regular": 400, "Bold": 700, "ExtraBold": 800}

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for w in WEIGHTS:
    font = glyphsLib.GSFont(str(src / f"LINESeedJP-{w}.glyphspackage"))
    # 原型は各ファイルに 1 つ。fontmake と同じく glyphsLib の to_ufos を通す（open corner などの
    # 書き出し時のフィルタは lib に残り、ufo2ft が組み立て時に掛ける）
    ufos = glyphsLib.to_ufos(font, minimal=True, family_name=None)
    assert len(ufos) == 1, (w, len(ufos))
    info = ufos[0].info
    # 元の stem 値は同じ並びが繰り返されて UFO の上限（12 個）を超えるので、重複を除く（ヒント用の値で形は変わらない）
    for attr in ("postscriptStemSnapH", "postscriptStemSnapV"):
        v = getattr(info, attr)
        if v:
            setattr(info, attr, sorted(set(v))[:12])
    ufos[0].save(str(out / f"LINESeedJP-{w}.ufo"), overwrite=True)
    print(w, len(ufos[0]), "glyphs", flush=True)

ds = DesignSpaceDocument()
ax = AxisDescriptor()
ax.name, ax.tag, ax.minimum, ax.default, ax.maximum = "Weight", "wght", 100, 400, 800
ds.addAxis(ax)
for w in WEIGHTS:
    s = SourceDescriptor()
    s.filename = f"LINESeedJP-{w}.ufo"
    s.styleName = w
    s.location = {"Weight": CSS[w]}
    ds.addSource(s)
ds.write(str(out / "F0.designspace"))
