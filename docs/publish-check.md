# 公開の前の点検（2026-12-10、2026-12-11 に更新。リポジトリは private）

## 問題が無かったもの
- OFL 1.1 の条件と台本のライセンスは `docs/license.md`
- name 欄: ID 0 に © LY Corporation、ID 7（LINE の商標表示）は無し、ID 9 は元のデザイナー、ID 10 に派生と無関係の断り、ID 11 はこのリポジトリの URL、ID 13・14 に OFL。fsType 0
- リポジトリの全ファイル: 認証情報・鍵・内部の IP・他人のファイルは見つからない。大きいファイルは `fonts/` の 2 つ
- `data/joyo2010.txt`: 常用漢字表（内閣告示）の字の一覧
- 検査: fontbakery の FAIL は file_size だけ（受け入れ）、元に無い FAIL・ERROR 0。元に無い WARN は interpolation_issues（邉・豬を 600〜800 で描いて崩れなし）。名前の検査 OK、2 回の組み立てが一致

## 名前と商標（調べた範囲）
- Web 検索、GitHub のリポジトリ検索、Google Fonts、Fontsource の npm で「Mame Sans」という書体は見つからない。似た名の別物: Maame、Fafu Mame、Neo Mameo
- 日本の商標: 「MAME」の文字商標は第三者の一覧（patent-i.com）で 18 件。読めた 10 件は食品・衣類・紙の工作キットなどで、フォント・ソフトウェアは無い。残り 8 件は読めていない（要約では第 9 類は日立製作所の電気制御用の機器 2 件）。「MAME SANS」の登録は検索では見つからない
- 調べられていないもの: J-PlatPat（自動のアクセスは 403）、TMview（画面が開かない）、米国・欧州などの国外
- 「MAME」はアーケードのエミュレーターの名前でもある（書体ではない）

## 公開の前に残ること
1. 名前と商標: J-PlatPat の商標検索で「MAME SANS」「マメサンス」（第 9 類・第 42 類）を一度見る
2. 公開（public への切り替え・Release の作成）
