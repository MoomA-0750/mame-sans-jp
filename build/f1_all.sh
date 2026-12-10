#!/bin/sh
# F1: 原型づくり → 組み立て → 検査 (a)(c)(d)(e) → 見本の絵 (b)。--repro を付けると 2 回目を別のフォルダに組んで (f) を確かめる
# 前提: build/work/ufo（元の UFO）・$F0B/masters.jsonl（既定は build/work/f0b_v9、build/f0b_refit.sh → build/f0b_refit2.sh → build/f0b_pickall.sh → build/f0b_refit3.sh で作る。F0B=build/work/f0b_v3 で前の原型）・build/work/ref/ttf・build/work/f0_judge.tsv・build/work/seed がある
# 使い方: sh build/f1_all.sh [--repro]（重いので裏で回す。約 40 分）
set -eu
cd "$(dirname "$0")/.."
PY=.venv/bin/python
W=build/work
F0B=${F0B:-$W/f0b_v9}
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1787875200}

# 入力と道具の記録（どの入力から出たものかを後で確かめるため。docs/f1-report.md に写す）
{
  $PY --version
  git -C $W/seed rev-parse HEAD
  sha256sum $F0B/masters.jsonl $W/f0_judge.tsv $W/ref/ttf/*.ttf
  for w in Thin Regular Bold ExtraBold; do
    printf '%s  %s\n' "$(find $W/ufo/LINESeedJP-$w.ufo -type f | LC_ALL=C sort | xargs cat | sha256sum | cut -d' ' -f1)" "ufo/LINESeedJP-$w.ufo"
  done
} > $W/f1_inputs.txt
cat $W/f1_inputs.txt

$PY build/f1_sources.py $W/ufo $F0B/masters.jsonl $W/f1
$PY build/f1_build.py $W/f1/MameSansJP.designspace $W/f1/out
VF="$W/f1/out/MameSansJP[wght].ttf"
st=0
$PY build/check_names.py "$VF" > $W/f1_names.txt || st=1
cat $W/f1_names.txt
$PY build/f1_check.py "$VF" $W/ref/ttf $W/f0_judge.tsv $W/seed/qa/shaping_tests $W/f1_check.md --jobs 6 || st=1
$PY build/f1_fontbakery.py .venv-qa/bin/fontbakery "$VF" $W/ref/ttf $W/f1_fontbakery.md || st=1
$PY build/f1_samples.py "$VF" $W/f1/samples
if [ "${1:-}" = "--repro" ]; then
  $PY build/f1_sources.py $W/ufo $F0B/masters.jsonl $W/f1b
  $PY build/f1_build.py $W/f1b/MameSansJP.designspace $W/f1b/out
  if cmp $W/f1/out/SHA256SUMS $W/f1b/out/SHA256SUMS; then echo "再現性: 2 回の組み立てが一致"; else echo "再現性: 一致しない"; st=1; fi
fi
exit $st
