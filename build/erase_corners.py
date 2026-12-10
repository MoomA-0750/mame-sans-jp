# SPDX-License-Identifier: MIT AND Apache-2.0
# contours_as_segments・erase_lockstep・redraw は glyphsLib の glyphsLib/filters/eraseOpenCorners.py
# （https://github.com/googlefonts/glyphsLib、Copyright Google、Apache License 2.0、LICENSE-APACHE-2.0）を元に、
# 複数の原型の同じ角を同時に判定して消すように改変したもの。
"""原型（master）の間で判定をそろえて「開いた角」を消す。

Glyphs の元ファイルは角の線をわざと突き出させて描き、書き出しで消す前提になっている。
glyphsLib の eraseOpenCorners は原型ごとに判定するので、同じ角が原型によって
消えたり残ったりして補間できなくなる。ここでは3つの原型を同時に見て、
同じ位置の角を全部の原型で消すか、全部で残すかを決める。

先行例 flex-sans-jp の build/erase_corners_lockstep.py から、関数だけを流用（main は外した）。
- B の字: 4 つの原型の同じ輪郭を erase_lockstep に渡す（F1 で使う）
- A の字: Regular 1 つだけを渡して角を消してから、合成の原型を作る（erase_single_glyph）
"""
import sys
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.recordingPen import RecordingPen
from fontTools.misc.bezierTools import segmentSegmentIntersections, _split_segment_at_t
import ufoLib2
from glyphsLib.filters.eraseOpenCorners import open_corner_crossing

def contours_as_segments(glyph):
    rec = RecordingPen(); glyph.draw(rec)
    out = []; cur = None; start = None
    for op, args in rec.value:
        if op == "moveTo":
            cur = []; start = args[0]; last = args[0]
        elif op in ("lineTo", "curveTo", "qCurveTo"):
            cur.append((last, *args)); last = args[-1]
        elif op in ("closePath", "endPath"):
            closed = op == "closePath"
            if closed and last != start:
                cur.append((last, start))
            out.append((cur, closed))
    return out

def relaxed_crossing(prev_seg, line, next_seg):
    """しきい値なしで、前後の線が交わる位置を返す（片側の判定だけ通らなかったとき用）。"""
    ints = [i for i in segmentSegmentIntersections(prev_seg, next_seg) if 0 <= i.t1 <= 1 and 0 <= i.t2 <= 1]
    return (ints[0].t1, ints[0].t2) if ints else None

def erase_lockstep(seglists):
    """seglists: 原型ごとの、同じ輪郭のセグメント列。全部の原型で同じ角を消す。"""
    n = len(seglists)
    stats = {"erased": 0, "kept_mixed": 0}
    ix = 0
    while len(seglists[0]) > 2 and ix < len(seglists[0]):
        segs0 = seglists[0]
        if not all(len(s[ix]) == 2 for s in seglists):
            ix += 1; continue
        nx = (ix + 1) % len(segs0)
        cr = [open_corner_crossing(s[ix - 1], s[ix], s[nx]) for s in seglists]
        if all(c is None for c in cr):
            ix += 1; continue
        if any(c is None for c in cr):
            # 判定が分かれた角は、交わっていれば全部の原型で消す
            cr = [c if c is not None else relaxed_crossing(s[ix - 1], s[ix], s[nx]) for c, s in zip(cr, seglists)]
            if any(c is None for c in cr):
                stats["kept_mixed"] += 1; ix += 1; continue
        for s, (t1, t2) in zip(seglists, cr):
            s[ix - 1], _ = _split_segment_at_t(s[ix - 1], t1)
            _, s[nx] = _split_segment_at_t(s[nx], t2)
            s[nx] = (s[ix - 1][-1],) + tuple(s[nx][1:])
            del s[ix]
        stats["erased"] += 1
        ix = 0
    return stats

def redraw(glyph, contours):
    glyph.clearContours(); pen = glyph.getPen()
    for segs, closed in contours:
        pen.moveTo(segs[0][0])
        for seg in segs:
            if len(seg) == 2: pen.lineTo(seg[1])
            elif len(seg) == 3: pen.qCurveTo(*seg[1:])
            else: pen.curveTo(*seg[1:])
        pen.closePath() if closed else pen.endPath()



def erase_single_glyph(glyph):
    """1 つの原型の字の開いた角を消す（A の字の合成の前処理）。返り値: 消した角の数。"""
    cs = contours_as_segments(glyph)
    n = 0
    for segs, closed in cs:
        if closed:
            n += erase_lockstep([segs])["erased"]
    if n:
        redraw(glyph, cs)
    return n
