# 引き継ぎ（今の状態）

更新: 2026-12-11

## 目的
LINE Seed JP（line/seed、OFL）から、太さを連続して変えられる Variable フォント Mame Sans JP を作る。計画は `docs/PLAN.md`。

## どこまでできたか
- 組み立て・検査まで済み。2026-12-11 に掃・綬の細い欠片を直して通し直した（終了コード 0、元に無い FAIL 0、2 回の組み立てが一致）
- ライセンスを整えた（`docs/license.md`）
- GitHub の `MoomA-0750/mame-sans-jp`（private）を 1 commit で作り直した。それまでの履歴は private の `MoomA-0750/mame-sans-jp-archive`
  - 戻し方: 新しい方を別の名前に改名し、`gh repo rename mame-sans-jp -R MoomA-0750/mame-sans-jp-archive`

## 残り
- 公開の前: J-PlatPat で「MAME SANS」「マメサンス」（第 9 類・第 42 類）を見る
- 公開: `gh repo edit MoomA-0750/mame-sans-jp --visibility public --accept-visibility-change-consequences`（Release は別に作る）

## 注意
- このリポジトリの commit の作者は GitHub の noreply アドレス。commit の本文にセッションの URL を入れない。手元のパス・機械の名前を文書に書かない
- 作り直し方は `docs/BUILD.md`、経緯は `docs/decisions.md`
