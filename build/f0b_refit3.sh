#!/bin/sh
# F0b: f0b_v8 で白い点が 5 画素以上残る字を、折り返しを畳むだけ（unfold、untwist なし）で上限 3% と 10% で回し直し、
# 字ごとに良いほう（食い違いを 1 ポイント超えて悪くしないもの）を取る → f0b_v9
set -eu
cd "$(dirname "$0")/.."
W=build/work
PY=.venv/bin/python
awk -F'\t' '$3>=5{print $1}' $W/f0b_v8/holes.tsv | sort -u > $W/holes_v8.txt
prev=$W/f0b_v8
for M in 3 10; do
  F0B_UNFOLD=1 F0B_UNTWIST=0 F0B_FIT_MISM_MAX=$M $PY build/f0b_run.py $W/ufo $W/f0_judge.tsv $W/f0b_v9r$M --jobs ${JOBS:-6} --glyphs $W/holes_v8.txt
  $PY build/f0b_holes.py $W/ufo $W/f0b_v9r$M/masters.jsonl $W/f0b_v9r$M/f0b.tsv --all > $W/f0b_v9r$M/holes.tsv
  $PY build/f0b_pick.py $prev $W/f0b_v9r$M $W/f0b_v9_$M
  $PY build/f0b_holes.py $W/ufo $W/f0b_v9_$M/masters.jsonl $W/f0b_v9_$M/f0b.tsv > $W/f0b_v9_$M/holes.tsv
  prev=$W/f0b_v9_$M
done
rm -rf $W/f0b_v9 && mv $prev $W/f0b_v9
echo refit3-done
