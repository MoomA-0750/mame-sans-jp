#!/bin/sh
# F0b: f0b_v6 で白い点が 5 画素以上残る字を、上限 3% と 10% で回し直し、字ごとに良いほうを取る（→ f0b_v7）
set -eu
cd "$(dirname "$0")/.."
W=build/work
PY=.venv/bin/python
awk -F"\t" '$3>=5{print $1}' $W/f0b_v6/holes.tsv | sort -u > $W/holes_v6.txt
for M in 3 10; do
  F0B_FIT_MISM_MAX=$M $PY build/f0b_run.py $W/ufo $W/f0_judge.tsv $W/f0b_v7r$M --jobs 8 --glyphs $W/holes_v6.txt
  $PY build/f0b_holes.py $W/ufo $W/f0b_v7r$M/masters.jsonl $W/f0b_v7r$M/f0b.tsv --all > $W/f0b_v7r$M/holes.tsv
done
$PY build/f0b_pick.py $W/f0b_v6 $W/f0b_v7r3 $W/f0b_v7a
$PY build/f0b_holes.py $W/ufo $W/f0b_v7a/masters.jsonl $W/f0b_v7a/f0b.tsv > $W/f0b_v7a/holes.tsv
$PY build/f0b_pick.py $W/f0b_v7a $W/f0b_v7r10 $W/f0b_v7
$PY build/f0b_holes.py $W/ufo $W/f0b_v7/masters.jsonl $W/f0b_v7/f0b.tsv > $W/f0b_v7/holes.tsv
echo refit2-done
