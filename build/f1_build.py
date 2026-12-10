"""F1-2: designspace から Variable フォント（TTF・woff2）を組む。

使い方: python build/f1_build.py <designspace> <出力フォルダ> [--skip-fontmake]
出力: <出力>/MameSansJP[wght].ttf・.woff2、SHA256SUMS

- fontmake で組む（STAT と fvar の名前付きの太さは designspace 5 の labels・instances から）
- 後処理:
  - 全ての字に OVERLAP_SIMPLE を立てる（A の字は画ごとの重なった輪郭なので、macOS などで重なりを正しく塗るため）
  - gasp と prep を元の静的版と同じにする（ヒント無しの字のための smart dropout。gftools fix-nonhinting と同じ命令）
  - name ID 3 を「版;NONE;PS 名」にする
- 再現性: SOURCE_DATE_EPOCH が無ければ元の commit の日時（2026-08-28）を使う
"""
import hashlib
import shutil
import os
import subprocess
import sys
from pathlib import Path

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import flagOverlapSimple as OVERLAP_SIMPLE

sys.path.insert(0, str(Path(__file__).parent))
from names import PS_PREFIX  # noqa: E402

EPOCH_DEFAULT = "1787875200"  # 2026-08-28 00:00 UTC


def postprocess(path):
    f = TTFont(path)
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours > 0:
            g.flags[0] |= OVERLAP_SIMPLE
    gasp = newTable("gasp")
    gasp.version = 1
    gasp.gaspRange = {0xFFFF: 0x000F}
    f["gasp"] = gasp
    prog = ttProgram.Program()
    prog.fromAssembly(["PUSHW[]", "511", "SCANCTRL[]", "PUSHB[]", "4", "SCANTYPE[]"])
    prep = newTable("prep")
    prep.program = prog
    f["prep"] = prep
    name = f["name"]
    ver = f"{f['head'].fontRevision:.3f}"
    for rec in list(name.names):
        if rec.nameID == 3:
            rec.string = f"{ver};NONE;{PS_PREFIX}[wght]"
    f.save(path)


def main():
    ds, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    ttf = out / f"{PS_PREFIX}[wght].ttf"
    env = dict(os.environ)
    env.setdefault("SOURCE_DATE_EPOCH", EPOCH_DEFAULT)
    os.environ.update(env)
    if "--skip-fontmake" not in sys.argv:
        venv_bin = Path(sys.executable).parent
        subprocess.run([str(venv_bin / "fontmake"), "-m", str(ds), "-o", "variable",
                        "--output-path", str(ttf), "--verbose", "WARNING",
                        # 前後の off curve の真ん中にあって省ける on curve を、全ての原型で省けるときだけ除く（形は変わらない）
                        "--drop-implied-oncurves"], check=True, env=env)
    postprocess(ttf)
    f = TTFont(ttf)
    f.flavor = "woff2"
    f.save(out / f"{PS_PREFIX}[wght].woff2")
    shutil.copyfile(Path(__file__).parent.parent / "OFL.txt", out / "OFL.txt")  # OFL 1.1 の第 2 条: 許諾書を同梱する
    with open(out / "SHA256SUMS", "w") as s:
        for p in sorted(out.glob(f"{PS_PREFIX}*")):
            s.write(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n")
    print((out / "SHA256SUMS").read_text())


if __name__ == "__main__":
    main()
