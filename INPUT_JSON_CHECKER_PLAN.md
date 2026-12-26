# EMSolution `input.json` チェッカー実装計画

作成日: 2026-11-24
状態: 基本 CLI と静的検査を実装済み・複合節の詳細検証は継続中

## 目的と方針

EMSolution を起動せずに `input.json` の設定を確認できる Python のコマンドを作る。判定の根拠は、現在の EMSolution ソースにある JSON 読込処理とその呼出順序とする。単に JSON として読めるかを調べるだけでなく、必須項目、型、値域、配列の形、解析方式に応じた条件、参照 ID を確認する。

実装先は独立した `emsinputJsonReader` プロジェクトとし、`emso_input_checker` パッケージと `emso-check-input` コマンドを提供する。配布名は `emso-input` とする。`output.json` 用の `emsoutputJsonReader` とは別の wheel として管理する。

チェッカーは入力ファイルを変更しない。EMSolution の実行や内部変数の完全な再現を目的にせず、静的に判定できる条件を明示して検証する。判定不能な設定を合格扱いにせず、検査範囲を結果に表示する。

## 現時点のソース調査

`src/io/read_control_input.c` の `read_execution_control_part_in_control_input()`（74 行付近）と `read_control_input()`（90～180 行付近）が主な読込順序を定めている。検証処理は `src/io/EMSInputJson.cpp` だけでなく、次のファイルにも分散している。以下のパスは EMSolution の `src/` を起点とする。

| 節・共通処理 | 主な根拠ソース | 確認した点 |
| --- | --- | --- |
| JSON 読込、`metaData`、節 0～8・8_2・10～12 | `io/EMSInputJson.cpp`, `io/EMSInputJson.h` | `metaData.type`、必須/任意項目、型、値域、式・配列の読込 |
| 節 9 出力ステップ | `post/post_files/output.c` | `OUTPUT_STEP_SET` の必須性と各行の要素数 |
| 節 13・14 境界条件 | `boundary/boundary_cond.c` | 条件付き項目、周期境界・ID |
| 節 14_2・14_3 | `option/nonconformal_element.c`, `analysis/regular_mesh.c` | 非整合面、定常電流用規則メッシュ |
| 節 15 ブロックメッシュ | `mesh/block_mesh/generate_block_mesh.c` | メッシュ生成設定 |
| 節 16 材料 | `property/mat_property.c` と同ファイルから呼ぶ材料別読込処理 | 3D/2D 材料配列、解析方式に応じた物性 |
| 節 17 磁界源 | `source/field_sources.c` と同ファイルから呼ぶ電源別読込処理 | `COIL` 等の種類ごとの構造、時間・運動 ID |
| 節 18 時間関数 | `time_function/time_evolutions.c` | 関数ごとの構造と参照 ID |
| 節 19 運動 | `option/dynamic_motion/motion.c` | 運動解析時の条件付き読込 |
| 節 20・21 | `property/magnetic_property.c`, `property/temperature_depend/temperature_dependent_nonlinear.c` | BH 曲線、温度依存導電率 |
| 共通の数値判定・式 | `io/EMSIO.h`, `basic/my_math.h` | `_chkInputValue` と `exprtk` による式評価 |

ソース上、交流解析では `8_2_Calculation_Frequency` を読み、それ以外では `8_Calculation_Step` と `9_Output_Step` を読む。`19_Motion` は運動の有無、`21_TempDepend_Sigma_Curve` は温度依存の有無によって読込が変わる。`_checkJsonValue` は項目がなければ `false` を返し、呼出側が必須かどうかを決める。したがって、キー一覧から必須性を推測せず、各呼出元まで追う必要がある。

ローカルの `input*.json` 262 件を構文解析したところ、トップレベル節は 28 種類見つかった。`20_BH_Curve` と `20_B_H_Curve` の表記差、交流解析用の節、メッシュ関連の任意節などがある。これらは網羅的な正解集合とはみなさず、ソースを根拠とするルール作成時の互換性確認に使う。既存の解析データを公開用テストデータとして複製しない。

## 検証仕様

### 判定する内容

1. ファイルの読込、JSON 構文、トップレベルの型、`metaData.type == "EMSolution_Input"`、`0_Release_Number.RLS_NO`。
2. ソースと照合した必須/任意の節・キー、JSON 型、整数/実数の扱い、値域・列挙値、配列の長さと要素型。
3. 解析方式、メッシュの有無、運動、温度依存などから決まる条件付き必須項目と排他的な設定。
4. 材料 ID、時間関数 ID、運動 ID、磁界源 ID など、入力内で参照先を確定できるものの整合性。存在確認できない外部メッシュ内の ID は別扱いにする。
5. `exprtk` で数値式として読まれる項目。ソースの許容構文とローカルの使用例を調べ、安全な式パーサーで対応する。未対応の式は「未検査」として報告し、Python の `eval` は使わない。
6. 未知のキー・未使用の節は、リリース差や将来の拡張を考慮して原則警告にする。ソース上で明確に禁止される場合だけエラーにする。

ファイル参照先の存在検査は、EMSolution の実行ディレクトリに依存するため、基本の内容検査とは分けて `--check-files` で選べるようにする。ソルバー実行後にしか分からない条件は静的検査の対象外として明記する。

### 診断とコマンド

想定する使用例:

```text
emso-check-input path/to/input.json
emso-check-input path/to/input.json --format json --output check-result.json
emso-check-input path/to/input.json --check-files --base-dir path/to/case
```

診断には重大度、ルール ID、JSON パス（例: `17_Field_Source[0].COIL.SERIES_ID`）、値と期待条件の要約、根拠ソース、対処のヒントを含める。通常は人が読みやすい一覧、`--format json` では機械処理しやすい同じ情報を出す。末尾に検査済み・一部検査・未対応の件数と適用した EMSolution ソース版を表示する。終了コードは `0=検査済みでエラーなし`、`1=入力エラー`、`2=未対応のため完全には判定できない`、`3=ファイル読込やコマンド自体の失敗` を予定する。警告のみなら 0 とし、未対応の式や節があれば 2 とする。複数状態が重なる場合の優先順位は `3 > 1 > 2 > 0` とする。

## 実装手順・進捗

- [x] **調査開始**: 入口、分散した読込関数、解析方式による大きな分岐、式評価器、ローカル入力の節の分布を確認。
- [ ] **1. ルール台帳を作成**: 各 JSON パスに、型、必須条件、値域、既定値、参照先、根拠ファイルと行、対象リリースを記録する。節 0～21 と補助節を対象に、呼出先の材料・電源別処理も追跡する。ソースに矛盾や曖昧さがあれば台帳に注記する。現状は `emso_input_checker/rules.py` に共通節を記録済み。
- [x] **2. 最小 CLI と診断基盤**: 読込、構文エラー、JSON パス付き診断、テキスト/JSON 出力、終了コード、読取専用動作を実装する。
- [ ] **3. 基本節の検査**: `metaData`、節 0～12 を読込順に実装する。交流/非交流、既定値、型と式の差を再現する。現状は主なスカラーと配列のルールを実装済み。複合項目は追加調査中。
- [ ] **4. 複合節の検査**: 節 13～21 と補助節を実装する。材料・電源などの種類別構造、条件付き項目、入力内の ID 参照を検査する。
- [ ] **5. 式と外部ファイル**: 実際に使う `exprtk` 構文を調べて安全な評価器を実装し、`--check-files` の基準ディレクトリと診断を追加する。
- [ ] **6. テスト**: C/C++ の各分岐に対応する最小の合成 `input.json` を作り、正常値、欠落、型違い、境界値、配列、式、ID 不一致、解析方式の切替を確認する。ローカル入力は読取専用の互換性検査に使い、誤検出を修正する。可能なら EMSolution の実際のチェック結果と差分を確認する。現状は合成テスト12件とご指定の2モデル、検証用入力255件の比較実行まで確認済み。255件に確定エラーはないが、未検証の設定は残る。EMSolution 本体の実行結果との突合は未実施。
- [x] **7. 配布・説明**: `pyproject.toml` に CLI とパッケージを追加し、README にインストール、実行例、診断例、検査範囲、未対応事項、ソース版との対応を記載する。wheel をビルドしてインストール確認する。2026-11-24にソース公開の依頼を受け、PolyForm Perimeter 1.0.1で公開する。独立プロジェクトの `0.1.0` wheel をビルドし、一時フォルダにインストールして指定の2モデルで CLI 実行を確認済み。

## 受入条件

- 合成データで、各ルールの正常系・異常系と条件分岐が確認できる。
- 既存の構文解析可能なローカル入力で、ソースの許容条件に反する誤検出がない。差がある場合は根拠と残課題を記録する。
- すべてのエラーが具体的な JSON パスと根拠ルールを示し、複数の独立した誤りを一回で報告できる。
- 検査できなかった式・節・外部依存を明示し、「検査済み」と混同しない。
- 入力ファイルと解析データを変更せず、既存の `emso-post` の動作も維持する。
- 追加した CLI を wheel から導入して実行できる。

## 実装前に再確認する点

ソースの更新があれば、実装開始時に参照するコミットまたはリリースを固定する。特に `20_BH_Curve` / `20_B_H_Curve` の表記、`exprtk` で使う式の種類、メッシュ側にある ID の参照範囲は、各読込関数と使用例を追って確定する。これらは調査項目であり、現時点でどちらかを無条件に正しいと決めない。


## Selected audit-draft refinements

The audit branch adds focused SWITCH timing validation for unit-specific keys and legacy PHASE_OP, plus signed reader-integer MATERIAL validation when the nonlinear Play-model branch is selected. Inputs remain read-only. SOURCE_DETAIL and MATERIAL_DETAIL remain incomplete, as do unsupported expressions and unimplemented rules. Synthetic tests cover the added constraints; this is not a complete rebase of all rules to a newer product version, and the full external corpus has not been rerun.

Material array shape follow-up: the selected draft reader rejects `null` material rows and accepts `[]`. Remove the earlier corpus tolerance for `null`, update its regression expectation, and check both 3D/2D empty arrays without mutating input.

## Additional adopted reader constraints

Selected adopted 2026.09 constraints are implemented in adopted.py and integrated through the existing public API. AUDIT_SCOPE.md records coverage, deliberate compatibility exceptions and unresolved state/mesh/expression checks. This does not mark the original full-port milestones complete.

Additional internal-branch refinement: recognized coil geometry and mandatory INTEG, nonlinear magnet selector types and conditional requirements, external-magnetization headers, and PHICOIL MAT_IDS are covered by synthetic tests. Mesh/external-file and legacy distribution limitations remain incomplete.
