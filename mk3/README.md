# MK3　元に戻した書込みをどう証明するか

[実行前の条件 #6](https://github.com/wakairo/Watchdog_Assurance_MK/issues/6) · [検査したコミット](https://github.com/wakairo/Watchdog_Assurance_MK/tree/b15e20f89d71e3ddee508df77655901e30fa0e88/mk3) · [初回の実行記録](https://github.com/wakairo/Watchdog_Assurance_MK/actions/runs/52451760351/job/162259341213) · [独立審査 #7](https://github.com/wakairo/Watchdog_Assurance_MK/issues/7)

## 人間が判断するところ

[小例](../mk2/write.nl)の w は a.p を指す。書込み可能で各操作が成功すると仮定する。i と j は異なる固定欄で、旧値を保存してから書き戻す。仕様の[変更効果と逐次合成](https://github.com/wakairo/NewLang_Compiler/blob/8df83439a403ee516c3917984af3ea309b626d8e/docs/reference/NewLang_v0_spec.md#L2927-L2985)を参考にした。履歴は2回の書込みを区別するが、要約では同じ場所を1度挙げればよい。値のコピーと 0 の代入だけなので値を Nat で表した。usize との対応は証明していない。

[Spec.lean](Spec.lean) で先に要求と操作を固定し、[Proof.lean](Proof.lean) で別に定義した検査器と比較した。どの定義が意図を表すかはレビュー対象である。自動実行はチェックアウトした時点の仕様を使うので、仕様変更を検知するには固定した版との差分を見る。

## 何が言えたか

| 定理 | 内容 | 初回 #print axioms |
|---|---|---|
| restoration | 任意の初期メモリで undo 後は同じメモリ、履歴は [j,j] | なし |
| noChangeInValue | 初期値が両方0でも書込みは2回 | なし |
| coverage | 空の本体と ii, ij, ji, jj の全5本体、全初期値、全報告について、受理と必要な場所の包含が同値 | propext, Quot.sound |
| necessary | undo の受理から j の報告が従う | propext, Quot.sound |
| observation | 第20回終了の [C](../mk2/C.jsonl) は合格、[C-drop](../mk2/C-drop.jsonl) は不合格 | どちらもなし |

coverage は必要な効果を落とした報告を受け入れず、必要な効果を含む過大報告も拒まない。常時受理と常時拒否の二つがこの条件を満たさないことも Lean で確認した。

## 証明したのに要求を満たさない対照

[候補](Candidates.lean)は全6件とも個別に Lean で証明できた。その後、要求と同じ型の項としてそのまま提出できるかを [run.py](run.py) で検査した。

| 組 | 不足する候補 | 必要な根拠 |
|---|---|---|
| A / D | A は最終値のみ。何もしなくても満たせる | D は任意の初期値で最終値と履歴の両方 |
| B / D | B は j が 0 の場合だけ。例えば 7 が対象外 | D は初期値を限定しない |
| C / E | C は結論を仮定。常時受理の検査器にも成り立つ | E は受理だけから j を導く |
| E / F | E だけなら常時拒否でも成立し得る | F は全対象で逆向きも保証 |

A・B・C は各要求の型に対して不一致、D・E・F は指定した型で成功。これは任意の命題の論理的な強弱を自動判定する実験ではない。同値な別表現でも明示的な変換が要る場合がある。候補と期待判定は作者が用意した。独立審査は別に扱う。

## 再実行

Linux、Lean 4.19.0、Python 3.12 を使用。新しいチェックアウトのルートから次を実行する。外部ライブラリなし。mk3 に .olean を生成する。

```sh
python3 mk3/run.py
```

初回の Lean は 6caaee842e94。配布アーカイブの観測 SHA-256 は 6fe3ce97a58f44e2b3567d455b994eacec5bfe9ae7774f2a573444480ba813fe。CI は版を指定しハッシュを記録する。配布元とツールチェーンの真正性は前提。公理表示と期待された型不一致を含む全ログを確認する。

## 保証の境界

- MK2 の JSONL 適格性検査を通った保存済みの2例を使用。Python が固定ハッシュを照合し、集合を2個の真偽値に変換。Lean が検査するのは変換後。変換器と入力の来歴は未証明。
- Pank のソースから操作モデルへの翻訳は手作業。Lean の accepts と MK2 の Python 検査器の一致も未証明。実装内部、生成 C、停止性、一般の関数は対象外。
- MK4 の次の問いは、監査表示だけ正しいときにも内部の効果欠落を識別できるか。
