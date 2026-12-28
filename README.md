# Watchdog Assurance MK

小さな保証を、開発者の口頭説明がなくても第三者が再検証できるか試す。[MK1 の実行前の取り決め](https://github.com/wakairo/Watchdog_Assurance_MK/issues/1)と各回の原出力を分ける。

## MK1　書いて元に戻したとき

Pank の `undo` は `a.p.j` を 0 に置き換え、旧値を戻す。入口と出口の値が一致しても書込みはある。固定入力に対する **定義の監査用要約** に `Change(a.p.j)` があるかを見る。呼出し側の判定、生成 C、実行時の安全性は対象外。この試験でコンパイラ全体の正しさや残るリスクの大きさは分からない。

| Pank の版 | 位置付け |
|---|---|
| [64ecc574](https://github.com/wakairo/NewLang_Compiler/commit/64ecc5744908946d67ae45c8c00484465ae3bdd0) | 第19回終了。監査オプションの有無を含めて確認する |
| [e952df73](https://github.com/wakairo/NewLang_Compiler/commit/e952df73f49d712cfd393855832f1b2ad63df925) | 第20回途中。要約の監査を導入した時点での予行 |
| 第20回終了 | [締めの記録](https://github.com/wakairo/NewLang_Compiler/issues/2136)にあるコミットを使う。動くブランチ名を使わない |

### 再現手順

Linux、Git、Python 3.12、Clang、CMake 3.28 以上 4 未満、Make を用意する。Ubuntu 24.04 の場合は `/usr/bin/cmake` が使える。公開リポジトリから対象コミットだけを取得し、新しい作業ディレクトリにビルドする。Pank 側への書込みは行わない。

```sh
python3 mk1.py results
```

終了版を追加で 1 件だけ検査する場合は `python3 mk1.py results-end <40桁のPankコミットSHA>` とする。信頼できるソースの版を確認してから実行する。既存の結果ディレクトリは再利用しない。

- 入力は [B の試験](https://github.com/wakairo/NewLang_Compiler/blob/e952df73f49d712cfd393855832f1b2ad63df925/tests/p2596/audit.py#L120)から文字列を抽出して再構成する。上流の判定器は使わない。`case.nl` は LF、3,342 bytes、SHA-256 `1d54cfa83842a44cf695da52f1025c7e43f4ce623378ec682f34895d9ec1f006`。この入力の main は undo を呼ばない。
- `write.nl` と `read.nl` は小さい対照。参照の書込み権限だけを変える。拒否理由は原診断を読む。`--check` の成否だけからは要約を判断できない。小例 write.nl に対する補助測定は `small-audit.out` と `small-audit.err` に残す。
- `A`、`B`、追加版 `C` の各ディレクトリにコマンド、終了値、標準出力・標準エラー、ビルド情報を残す。`-drop` は一時的に `undo` の内部の効果集合を出力直前に空にした別ビルド。差分を確認する。
- 原出力は `audit.out`。一意な完了済みの定義行に必要な効果がある場合は PRESENT、ない場合は MISSING、対応する観測手段がないと確認できた場合は UNAVAILABLE、確認条件の不足は HOLD。異常終了だけでは検出成功としない。
- 正常版と欠陥版の差が指定した 1 効果だけかを確認する。`run.json` の `status` は全文、`small` は小例の監査。`full_check` は全文の受理、`controls` は小例の受理・拒否、`repeated_limit` は A で観測した別関数の診断が再現したことを表す。

初回の全条件は成立しなかったため、元の結果は保持し、後から小例の監査を追加した。現行キットの終了値 0 は、A で初回の制約を再現し、B の正常・欠陥の両ビルドで全文と小例の対照が成立したという意味。A の全文入力が通ったことを表さない。終了版のみを実行する場合はその版の両入力と欠陥版が対象となる。実行結果と改訂理由は #1 のコメントを参照。

独立した実施者は原出力を読み、判定理由、保証外、環境準備・再現にかかった時間と作者への質問を記す。AI による別セッションでの予行と、作成に関与しなかった人による確認を区別する。
