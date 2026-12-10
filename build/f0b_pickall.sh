#!/bin/sh
# F0b: f0b_v3（前）に、f0b_v5・f0b_v7r3・f0b_v7r10（untwist を入れた回し直し）を字ごとに良いほうで重ねる → f0b_v8
# 前提: build/f0b_refit.sh と build/f0b_refit2.sh を回したあと（f0b_v7r* の holes.tsv がある）
set -eu
cd "$(dirname "$0")/.."
W=build/work
PY=.venv/bin/python
[ -f $W/f0b_v3/holes.tsv ] || $PY build/f0b_holes.py $W/ufo $W/f0b_v3/masters.jsonl $W/f0b_v3/f0b.tsv > $W/f0b_v3/holes.tsv
[ -f $W/f0b_v5/holes.tsv ] || $PY build/f0b_holes.py $W/ufo $W/f0b_v5/masters.jsonl $W/f0b_v5/f0b.tsv > $W/f0b_v5/holes.tsv
prev=$W/f0b_v3
i=0
for b in $W/f0b_v5 $W/f0b_v7r3 $W/f0b_v7r10; do
  i=$((i + 1))
  out=$W/f0b_v8_$i
  $PY build/f0b_pick.py $prev $b $out
  $PY build/f0b_holes.py $W/ufo $out/masters.jsonl $out/f0b.tsv > $out/holes.tsv
  prev=$out
done
rm -rf $W/f0b_v8 && mv $prev $W/f0b_v8
echo pickall-done
