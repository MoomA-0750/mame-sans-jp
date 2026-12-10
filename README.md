# Mame Sans JP

LINE Seed JP（LY Corporation、SIL OFL 1.1）を、太さを 100〜800 の間で連続して変えられる **Variable フォント**にしたものです。元は太さごとの 4 つのファイル（Thin・Regular・Bold・ExtraBold）で公開されていて、Variable 版はありません。

> Mame Sans JP is a variable-weight (wght 100–800) font derived from LINE Seed JP 1.016. It is **not affiliated with or endorsed by LY Corporation**. [English](#english)

![100〜800 の太さの見本](docs/img/sample.png)

## ファイル

| ファイル | 中身 |
|---|---|
| [`fonts/MameSansJP[wght].ttf`](fonts/) | 全字（9,225 グリフ）、約 15.6MB |
| [`fonts/MameSansJP[wght].woff2`](fonts/) | 同じものの woff2、約 8.2MB |

再配布するときは [`fonts/OFL.txt`](fonts/OFL.txt) を一緒に入れてください。

Web で全字をそのまま配ると重いので、使う字に絞る（サブセット）か、`unicode-range` で分けて使ってください。

## 使い方

```css
@font-face {
  font-family: "Mame Sans JP";
  src: url("MameSansJP%5Bwght%5D.woff2") format("woff2");
  font-weight: 100 800;
  font-display: swap;
}

h1 {
  font-family: "Mame Sans JP", sans-serif;
  font-weight: 650; /* 100〜800 のどの値でも描ける */
}
```

- 名前付きの太さは Thin・ExtraLight・Light・Regular・Medium・SemiBold・Bold・ExtraBold の 8 つ
- 100・400・700・800 は元の 4 つの太さに当たる
- 縦書き（`vert`・`vrt2`）、カーニングなどの機能は元と同じ

## 元の字との違い

- 太さの間をなめらかにつなぐため、多くの字は輪郭の点の並びを作り直しています。各太さの形は元の字に寄せていますが、完全には一致しません（食い違う画素の中央値は 0.2% 以下、大きい字で 10% 弱）
- 込み入った漢字の一部では、中間の太さや拡大表示で小さな段や細い白い線が見えることがあります
- 一部の字は手で直しています（`data/hand/`）

## 作り直し方

[docs/BUILD.md](docs/BUILD.md)。仕組みは [docs/PLAN.md](docs/PLAN.md)、経緯は [docs/decisions.md](docs/decisions.md)、検査の結果は [docs/f1-report.md](docs/f1-report.md) にあります。

## ライセンス

| 対象 | ライセンス |
|---|---|
| フォント（`fonts/`）、字の輪郭（`data/hand/`）、文書の中の字の絵 | [SIL Open Font License 1.1](OFL.txt) |
| 手直しの台本 `build/f0b_hand_{er,hane,ju,reki,sou,warp}.py`（字の輪郭の座標を含む） | [SIL Open Font License 1.1](OFL.txt) |
| そのほかの台本（`build/`） | [MIT](build/LICENSE) |
| `build/erase_corners.py` の一部（[glyphsLib](https://github.com/googlefonts/glyphsLib) を改変） | [Apache-2.0](build/LICENSE-APACHE-2.0) |

- © LY Corporation / Copyright 2020-2022 LY Corporation（元のフォント [LINE Seed JP](https://github.com/line/seed)。デザイン: LY Corporation・Fontrix・Fontworks）
- 改変（Mame Sans JP）: © 2026 MoomA
- フォントのファイルだけを売ることはできません（OFL の条件 1）。ソフトウェアに同梱して配る・売るときは、`OFL.txt` を一緒に入れてください
- 商用で使うときは、LINE Seed JP への帰属の表示が[公式ページ](https://seed.line.me/index_jp.html)で強く推奨されています
- LINE・LINE Seed は LINEヤフー株式会社（LY Corporation）の商標または登録商標です。このフォントは非公式の改変版で、LY Corporation とは関係がなく、承認も受けていません

確かめた根拠は [docs/license.md](docs/license.md)。

## English

Mame Sans JP turns the four static weights of [LINE Seed JP](https://github.com/line/seed) (Thin, Regular, Bold, ExtraBold) into a single variable font with a continuous `wght` axis from 100 to 800.

- **Files**: [`fonts/`](fonts/) has the TTF (about 15.6 MB, 9,225 glyphs) and WOFF2 (about 8.2 MB). Subset it or split it with `unicode-range` for the web.
- **Differences from the original**: many outlines were rebuilt so that the weights can interpolate. Each master stays close to the original but is not identical, and some dense kanji may show small steps or hairline gaps at intermediate weights or large sizes.
- **Build**: see [docs/BUILD.md](docs/BUILD.md) (notes are in Japanese).
- **License**: the font, `data/hand/` and `build/f0b_hand_{er,hane,ju,reki,sou,warp}.py` are under the [SIL Open Font License 1.1](OFL.txt); the other build scripts are [MIT](build/LICENSE), with parts of `build/erase_corners.py` adapted from glyphsLib ([Apache-2.0](build/LICENSE-APACHE-2.0)). © LY Corporation, Copyright 2020-2022 LY Corporation; modifications © 2026 MoomA. The font files may not be sold by themselves. LINE and LINE Seed are trademarks or registered trademarks of LY Corporation. This unofficial modified version is not affiliated with or endorsed by LY Corporation.
