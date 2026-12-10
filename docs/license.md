# ライセンスの確認（2026-12-11）

## 確かめた元

| 元 | 内容 |
|---|---|
| GitHub [line/seed](https://github.com/line/seed) commit `0564884c`（このフォントの元ファイル） | `OFL.txt` は SIL OFL 1.1。著作権の行は「© LY Corporation」。Reserved Font Name の指定は無い。README も OFL 1.1 だけで、追加の条件は無い。`METADATA.pb` の license は `OFL` |
| 公式の配布物 `https://seed.line.me/src/images/fonts/LINE_Seed_JP.zip`（sha256 `75c0144c…7f4f48`、中身は `LINESeedJP_20241105/`） | `OFL.txt` の本文は GitHub と同じ。著作権の行は「Copyright 2020-2022 LY Corporation」。Reserved Font Name の指定は無い。ほかの規約の文書は無い。name 欄は ID 0「© LY Corporation」、ID 7「LINE Seed JP is registered trademark of LINE.」、ID 9「LY Corporation & Fontrix & Fontworks」、ID 13 OFL 1.1、fsType 0 |
| 公式ページ <https://seed.line.me/index_jp.html> のライセンスの節 | 全コンテンツの著作権は LINEヤフー。フォントは OFL 1.1。個人・商用を問わず使える。「フォントそのものを単体で LINEヤフー以外の第三者が販売することはできない」。商用では帰属の表示を強く推奨（義務ではない） |

## 守ることと、その満たし方

| OFL 1.1 の条件 | このリポジトリ |
|---|---|
| 1. フォント単体で売らない | README に書いた。配るのは無料 |
| 2. 著作権表示とライセンスを各コピーに付ける | `OFL.txt`・`fonts/OFL.txt` に元の著作権の 2 つの行と改変の行。name ID 0 に元の著作権、ID 13・14 に OFL |
| 3. Reserved Font Name を使わない | 指定が無い。そのうえで、商標を避けて名前に「LINE」「Seed」を使っていない（`build/check_names.py` が name 欄を検査） |
| 4. 著作権者・作者の名前を宣伝や推薦に使わない | 由来と貢献の表示にだけ使い、非公式で承認も無いことを README と name ID 10 に書いた |
| 5. 全体を OFL で配る | フォント、`data/hand/`、字の輪郭の座標を含む台本 6 本は OFL。ほかの台本は MIT |

商標: ID 7（LINE の商標の文）は改変版の名前の欄から外し、README で LINE・LINE Seed が LY Corporation の商標であることを断っている。ロゴや公式ページの画像は使っていない。

## 台本のほかの出どころ

- `build/erase_corners.py` の一部は glyphsLib（Apache-2.0）の改変。ファイルの頭に表示し、`build/LICENSE-APACHE-2.0` を置いた
- `build/synth.py` は FreeType の `FT_Outline_EmboldenXY` と同じ計算式を自分で書いたもので、コードは写していない
- `data/joyo2010.txt` は常用漢字表（内閣告示。著作権法 13 条で権利の対象外）の字の一覧
- Python の依存（`build/requirements*.txt`）は同梱していない

## 残る点

- 名前の商標（J-PlatPat の確認）は `docs/publish-check.md`
- これは法的な助言ではない。LINEヤフーへの問い合わせはしていない（OFL の範囲の利用で、許可を取る必要のある事項は見つからない）
