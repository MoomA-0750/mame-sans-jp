# 作り直し方

`build/work/`（元のファイル・UFO・静的版・中間の表）はリポジトリに入れていないので、次の順で作る。Python 3.14 と git が要る（見本の絵の台本は HarfBuzz の `hb-view` も使う）。版は `build/requirements*.txt` に固定してある。全部を通すと 10 時間ほどかかる。この手順を空の状態から一度に通した確認はしていない。

```sh
python3 -m venv .venv && .venv/bin/pip install -r build/requirements.txt
python3 -m venv .venv-gftools && .venv-gftools/bin/pip install -r build/requirements-gftools.txt
git clone https://github.com/line/seed.git build/work/seed && git -C build/work/seed checkout 0564884c67ebdb3b31e90e2106c2d061f953b6a0
.venv/bin/python build/f0_to_ufo.py build/work/seed/LINESeedJP/sources build/work/ufo        # 約 15 分
cp build/gftools-static.yaml build/work/seed/LINESeedJP/sources/static-only.yaml
(cd build/work/seed/LINESeedJP/sources && PATH=$PWD/../../../../../.venv-gftools/bin:$PATH gftools builder static-only.yaml)  # → build/work/ref/ttf
.venv/bin/python build/f0_count.py build/work/ufo build/work/f0_counts.tsv
.venv/bin/python build/f0_judge.py build/work/ufo data/joyo2010.txt build/work/f0_judge.tsv
.venv/bin/python build/f0_tables.py build/work/ref/ttf > build/work/f0_tables.md
.venv/bin/python build/f0_proto.py build/work/ufo build/f0_proto_glyphs.txt docs/f0 build/work/ref/ttf
.venv/bin/python build/f0_scan.py build/work/ufo build/work/f0_judge.tsv build/work/ref/ttf build/work/f0_scan.tsv  # 約 20 分
.venv/bin/python build/f0b_run.py build/work/ufo build/work/f0_judge.tsv build/work/f0b_v3 --jobs 8  # F0b、約 4 時間（機械しだい）
# 崩れの目安 >60 の字だけ、当てはめの食い違いを 5% まで許して回し直し、差し替える
awk -F'\t' 'NR==1{for(i=1;i<=NF;i++)if($i=="blob")b=i} NR>1 && $b+0>60 {print $1}' build/work/f0b_v3/f0b.tsv > build/work/bad_v3.txt
F0B_FIT_MISM_MAX=5 .venv/bin/python build/f0b_run.py build/work/ufo build/work/f0_judge.tsv build/work/f0b_v3fix --jobs 8 --glyphs build/work/bad_v3.txt
.venv/bin/python build/f0b_merge.py build/work/f0b_v3 build/work/f0b_v3fix
# 残る 19 字を 10% まで許して回し直し（約 20 分）、下がった字だけ差し替える
awk -F'\t' 'NR==1{for(i=1;i<=NF;i++)if($i=="blob")b=i} NR>1 && $b+0>60 {print $1}' build/work/f0b_v3/f0b.tsv > build/work/bad_v4.txt
F0B_FIT_MISM_MAX=10 .venv/bin/python build/f0b_run.py build/work/ufo build/work/f0_judge.tsv build/work/f0b_v4fix --jobs 4 --glyphs build/work/bad_v4.txt
.venv/bin/python build/f0b_merge.py build/work/f0b_v3 build/work/f0b_v4fix
# 当てはめた字の白い点の直し（f0b_v3 の holes.tsv は refit/pickall が作る）。全部で約 6 時間
sh build/f0b_refit.sh && .venv/bin/python build/f0b_holes.py build/work/ufo build/work/f0b_v5/masters.jsonl build/work/f0b_v5/f0b.tsv > build/work/f0b_v5/holes.tsv
.venv/bin/python build/f0b_holes.py build/work/ufo build/work/f0b_v3/masters.jsonl build/work/f0b_v3/f0b.tsv > build/work/f0b_v3/holes.tsv
.venv/bin/python build/f0b_pick.py build/work/f0b_v3 build/work/f0b_v5 build/work/f0b_v6 && .venv/bin/python build/f0b_holes.py build/work/ufo build/work/f0b_v6/masters.jsonl build/work/f0b_v6/f0b.tsv > build/work/f0b_v6/holes.tsv
sh build/f0b_refit2.sh && sh build/f0b_pickall.sh && sh build/f0b_refit3.sh   # → build/work/f0b_v9
# 手直しした字（`data/hand/` の 19 字）を差し替える。原型そのものは data/hand/ に置いてある
.venv/bin/python build/f0b_merge.py build/work/f0b_v9 data/hand --force
# F1
python3 -m venv .venv-qa && .venv-qa/bin/pip install -r build/requirements-qa.txt
sh build/f1_all.sh --repro
```
- 元の静的版のハッシュ（sha256）: Thin 7a87d860…、Regular 61ddb99b…、Bold d8e6f1f0…、ExtraBold 7092d5c5…

組んだものは `build/work/f1/out/` にできる。配るものは `fonts/` に写す（`MameSansJP[wght].ttf`・`.woff2`・`SHA256SUMS`・`OFL.txt`）。
