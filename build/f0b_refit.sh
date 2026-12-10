#!/bin/sh
# F0b: 当てはめた字（f0b_v3/f0b.tsv の fit が空でない字）を、当てはめの直し（untwist）を入れて回し直す。
# f0b_v3 を f0b_v5 へ写し、上限 3% で全部差し替え、崩れの目安 >60 の字だけ 5%・10% で回し直して下がれば差し替える。
# 戻すときは F0B=build/work/f0b_v3 sh build/f1_all.sh
set -eu
cd "$(dirname "$0")/.."
W=build/work
PY=.venv/bin/python
mkdir -p $W/f0b_v5
cp $W/f0b_v3/f0b.tsv $W/f0b_v3/masters.jsonl $W/f0b_v5/
rm -f $W/f0b_v5/*.orig
awk -F'\t' 'NR>1 && $11!="" {print $1}' $W/f0b_v3/f0b.tsv > $W/fit_all.txt
F0B_FIT_MISM_MAX=3 $PY build/f0b_run.py $W/ufo $W/f0_judge.tsv $W/f0b_v5a --jobs 8 --glyphs $W/fit_all.txt
$PY build/f0b_merge.py $W/f0b_v5 $W/f0b_v5a --force
for M in 5 10; do
  awk -F'\t' 'NR==1{for(i=1;i<=NF;i++)if($i=="blob")b=i} NR>1 && $b+0>60 {print $1}' $W/f0b_v5/f0b.tsv > $W/bad_v5_$M.txt
  F0B_FIT_MISM_MAX=$M $PY build/f0b_run.py $W/ufo $W/f0_judge.tsv $W/f0b_v5fix$M --jobs 8 --glyphs $W/bad_v5_$M.txt
  $PY build/f0b_merge.py $W/f0b_v5 $W/f0b_v5fix$M
done
$PY build/f0b_holes.py $W/ufo $W/f0b_v5/masters.jsonl $W/f0b_v5/f0b.tsv > $W/f0b_v5/holes.tsv
echo refit-done
