# F1 組み立ての結果（2026-12-10 に 13 字を寄せ直し、掃・綬は手で組み直して通し直した。ハッシュ・2026-12-11 に掃・綬の欠片を直して通し直した。ハッシュはそのときのもの）

組んだもの: `build/work/f1/out/MameSansJP[wght].ttf`（15.6MB）・`.woff2`（8.2MB）。手順は `sh build/f1_all.sh --repro`。
原型: A の 8054 字は F0b の原型（`build/work/f0b_v9/masters.jsonl`。F0b の 3 回目 f0b_v3 に、当てはめの直し（untwist・unfold）で白い点が減った字を、元との食い違いを悪くしない範囲で差し替えたもの。docs/decisions.md の 2026-12-06 夜）、B の 1171 字は元の 4 原型。前の原型で組むなら `F0B=build/work/f0b_v3 sh build/f1_all.sh`

## 軸
- wght 100〜800、既定 400。内部の値は「一」の横画の太さ（Thin 35・Regular 80・Bold 135・ExtraBold 190）
- avar: CSS の 100・400・700・800 が元の 4 つの太さにそのまま当たる（間は画の太さで直線）
- 名前付きの太さ 8 つ（Thin・ExtraLight・Light・Regular・Medium・SemiBold・Bold・ExtraBold）と STAT（Regular に Bold を結ぶ format 3 の印、仮決定）
- 表: BASE（Regular の値）・GDEF・GPOS・GSUB・HVAR・MVAR・VVAR・vhea・vmtx・STAT・avar・fvar・gasp・prep

## 受け入れ条件
| | 条件 | 結果 |
|---|---|---|
| (a) | 字の数・cmap が元と同じ | 4 つの太さとも 9225 字、並び・cmap が同じ |
| | 各原型の太さで hmtx・vmtx が元と一致 | advance（幅・高さ）と縦書きの原点（tsb + yMax）は全字で一致。左・上の余白（lsb・tsb）は輪郭の外枠から決まり、二次曲線への変換のしかたが元と違うので数単位ずれる（当てはめた字では最大 25） |
| | B の字の黒さの差が小さい | 元との食い違う画素（元の塗りに対する %、2000 単位を 400 画素）B: 中央値 0.00%、最大 1.4%（上限 1.5% で検査）。A: 中央値 0.03〜0.19%、最大 9.9%（当てはめた字） |
| (b) | 中間の太さで崩れた字が無い | 見本（かな・常用漢字・欧文・記号・縦書き、100〜800 を 50 刻み、`build/work/f1/samples/`）を 別の点検役 に見せた。崩れの指摘は「適」だけ（F0b の残り）。【】が黒いのは元の字形。f0b_v9 で組み直したあと（joyo 1〜3・kana_1・symbol_1）も、白い点・欠け・塊の指摘は無し。750〜800 で込み入った字（因・鬱・議 など）のすき間が詰まるのは元の ExtraBold の形 |
| (c) | fontbakery で元に無い FAIL・ERROR が 0 | 0（受け入れた file_size を除く。15.6MB、上限 9MB、仮決定）。smart_dropout は prep を足して直した。元の 4 つは FAIL・ERROR 0。元に無い WARN は interpolation_issues（600〜800 で細りすぎ。感・蒲・式・威・誠・桟を描いて崩れなし、docs/f1/interp_warn.png） |
| (d) | GSUB・GPOS の機能・置き換えが元と同じ | GSUB・GDEF の表は 4 つの太さで元とバイトまで同じ（文脈つきの置き換え・vert・vrt2 を含む）。kern の値も同じ（Thin に元で無い組 317 が値 0 で入る。働きは同じ）。qa/shaping_tests 10/10。Chrome の縦書き（`build/f1_vertical.html`）は置き換え・向きとも正常 |
| (e) | 名前の検査 | `build/check_names.py` OK（name ID 7 は無い、ID 0・9・10 以外に LINE Seed・LINESeed・FWKS・RIXF・ProportionalRot・Fontrix が無い、ID 0 に © LY Corporation、ID 13・14 に OFL）。OFL.txt をリポジトリと出力に置いた |
| (f) | 再現性 | 2 回組んで TTF・woff2 のハッシュが一致（SOURCE_DATE_EPOCH=1787875200）。道具の版は build/requirements*.txt |

ハッシュ（sha256）
```
a9fce4992fdc9d1db3f49e139fe363026949a0d174fa3aca0cafe0d5f4962a74  MameSansJP[wght].ttf
8634b145b72a933d67a37b43ac8f95b4eb575cd1178dc127360e371009820080  MameSansJP[wght].woff2
```
入力（build/work/f1_inputs.txt。f1_all.sh が毎回書く）
```
Python 3.14.8
0564884c67ebdb3b31e90e2106c2d061f953b6a0
b8780c649cdedb882ae45a86faa68c5692cb1ba2c490d992c31c6e8ca5c6297f  build/work/f0b_v9/masters.jsonl
9fd8ea66e8605f6e72454696520dba9eb4961b632d56577b3f30ac484407b5eb  build/work/f0_judge.tsv
d8e6f1f0b54bb4345ff13492c7e7165d1cbe27d7ace685f44700c603313d2122  build/work/ref/ttf/LINESeedJP-Bold.ttf
7092d5c57e037e9f1ac5a531773007f43d1afd7c3ebce03a39edad4cd089698c  build/work/ref/ttf/LINESeedJP-ExtraBold.ttf
61ddb99b62c4656addd315a3a67e4d859aaed0d3819cc1b65f03fdf68996a648  build/work/ref/ttf/LINESeedJP-Regular.ttf
7a87d8604067b94f550b273a48d45602e55ebea523323c818df138dfe6dd8577  build/work/ref/ttf/LINESeedJP-Thin.ttf
2fd3b2be06a8ec7ce8f1c4134088e501a81ea6c7c16485b6054d92d0025562a0  ufo/LINESeedJP-Thin.ufo
eff12032aaca12f079562e1b4025fa47b6072f1e0a716d1568c6d4f58db5d07d  ufo/LINESeedJP-Regular.ufo
92d284664301e2de1d7ee526ca54eb424ef7f471c4787c8ca26bdad89ee51a7e  ufo/LINESeedJP-Bold.ufo
7cd3603e8ca4509e4d67805c301a56eb81a66d9b3253659d85465bae7805003a  ufo/LINESeedJP-ExtraBold.ufo
```
道具: fontmake 3.12.2・fonttools 4.68.0・ufo2ft 3.11.0・glyphsLib 6.17.2・fontbakery 1.1.0

## file_size について
- 元の静的版は 1 つ 3.6〜3.8MB。組んだものは glyf 4.5MB（元の Regular 3.3MB。A の字は画ごとに分けたので点が多い）＋ gvar 10.7MB（3 つの太さの差分）
- `--drop-implied-oncurves` で省ける点を除いても 15.6MB（ほとんど減らない）
- Web では woff2（8.2MB）とサブセットを使う前提。fontbakery の上限（9MB）は Google Fonts の目安で、CJK の Variable では超えるのが普通 → 仮決定で「受け入れる」。減らすなら、A の字の点を減らす（F3 で元の形に寄せるときに画を分けない形にする）のが本筋

## 残り
- 崩れの目安 >60 の 9 字（掃・欅・瓰・瘧・莠・襷・嘱は 63〜75 でおおむね大丈夫、Х・ogonek は形の違いで目安が高いだけ）。はっきり崩れた 6 字（爾・漏・恠・癧・蹶・軀）は 2026-12-07 に手で直した。軀・癧に残っていた 750 付近のぎざつきと、同じ傷があった漏・蹶は、同日の夕方に節を作り直して直した（`build/f0b_hand_reki.py`・`build/f0b_hand_warp.py`・`build/f0b_hand_hane.py`（恠・軀の身）、結果は `data/hand/`。組んだフォントで描いた絵は docs/f0b/hand6_font.png）。直した後に通し直して終了コード 0、(a)(d)(e)(f) OK、元に無い FAIL 0（file_size のみ受け入れ）
- 当てはめた字の原型の白い点: 5 画素以上が 70 字（v3 の 105 字から減った。白い点の画素の合計 3465 → 1341）。外の白とつながった細い切れ込みは数えられないので、実際の傷はもう少し多い（docs/f0b/unfold.png の点検）

## R1（change-reviewer、2026-12-06）
- 組んだフォントに戻せない誤りは無し。指摘 7 件のうち台本・文書で直せるものは直した（通しの台本の終了コード、受け入れた FAIL の扱い、入力のハッシュ、著作権・OFL の確認と OFL.txt、照合の漏れ、新しい WARN の中身、ID 10 に元の版）
- 本人に残すもの: BASE を Regular の値で固定してよいか（元との差は最大 19 単位）、ID 11 の URL（private のリポジトリ）、STAT に Regular と Bold を結ぶ印（format 3）を足すか
