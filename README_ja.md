# EMSolution input.json チェッカー

EMSolution の `input.json` を、EMSolution 本体を起動せずに確認する、ソース公開の独立した Python プロジェクトです。判定ルールは `EMSolBuild_VS2022/src@52d71bd` の C/C++ 読込処理を根拠にしています。入力ファイルは変更しません。

**監査用作業案:** 旧基準の実装へ、2026.09監査で採用した入力読取条件を追補しています。物性、時間関数、運動ID、周期条件、回路、出力設定の静的検査を拡張しました。これは製品readerの完全な移植や公開製品版の受理保証ではありません。[追補範囲と制限](AUDIT_SCOPE.md)を参照してください。

[English README](README.md)

## 関連リポジトリ

| リポジトリ | 用途 | ライセンス |
| --- | --- | --- |
| [EMSolution input.json チェッカー](https://github.com/EMSolution-SSIL/ems_input_json_reader) | 実行前の入力設定を静的に検査する `emso-input`。 | PolyForm Perimeter 1.0.1（ソース公開） |
| [EMSolution output.json リーダー](https://github.com/EMSolution-SSIL/ems_output_json_reader) | ポスト結果をCSV出力・グラフ表示する `emso-post`。 | MIT |

二つは独立した Python パッケージです。用途に応じて必要なものをインストールしてください。

## インストール

Python 3.10 以降を用意し、このフォルダで実行します。実行時の外部依存パッケージはありません。[GitHub Releases](https://github.com/EMSolution-SSIL/ems_input_json_reader/releases)にも wheel を置きます。

```powershell
python -m pip install -e .
```

## 使い方

```powershell
emso-check-input C:\path\to\input.json
emso-check-input C:\path\to\input.json --format json --output check-result.json
python -m emso_input_checker C:\path\to\input.json
```

終了コードは、`0` が検査済みで問題なし、`1` が確定した設定エラー、`2` が未検査部分あり、`3` がファイル・JSON 構文・コマンドの失敗です。診断には JSON 内の位置と根拠となる C/C++ ソースを表示します。

共通節の型・値域、解析方式による分岐、数値式、一部の入れ子の項目、時間関数や BH 曲線の参照を確認します。材料、磁界源、運動、メッシュに依存する条件、任意節の一部には未検査の詳細があり、`incomplete` と表示します。未対応の数値式を Python コードとして実行することはありません。

`--check-files` を指定しても、形式番号だけでは外部メッシュファイル名を確定できません。その場合は未検査として報告します。

ご提供のモータと IronCoil の例では、確定した設定エラーはありませんでした。未検査部分があるため、両方とも終了コード `2` です。これらの解析モデルは本プロジェクトに含めていません。テストは合成した入力を使います。

## テストと wheel

```powershell
python -m unittest discover -s tests -v
python -m pip wheel . --no-deps -w dist
```

検査範囲と残作業は[実装計画書](INPUT_JSON_CHECKER_PLAN.md)で確認できます。

## ライセンス

PolyForm Perimeter License 1.0.1。[LICENSE](LICENSE) と [NOTICE](NOTICE) を参照してください。ライセンスの範囲で利用・改変できますが、競合する input チェッカーを他者に提供する用途は制限されます。ソース公開のプロジェクトであり、OSI 定義の OSS ではありません。

## 検証用 JSON 群の一括テスト

独立した `../reader_json_files/data` の入力 JSON 255件を、次のコマンドで再検査できます。

```powershell
python tests/run_corpus.py --root ../reader_json_files --report build/corpus_report.json
```

スクリプトはファイルごとの判定を JSON レポートに保存します。終了コードは全件検証済みなら 0、確定した設定エラーがあれば 1、未検証の設定だけが残れば 2、ファイルの読み込みまたは実行に失敗したら 3 です。未検証を許容する場合は `--allow-incomplete` を指定できます。実データはパッケージに含めません。

過去の基準版で行った検証では、255件すべてに未検証項目が残り、確定した設定エラーは0件でした。今回の作業案ではコーパスを再実行していません。2件の `14_Periodic_Boundary_Conditions.PERIODIC_CONDITION[0].CYCLIC=0` は、ユーザーの説明に基づいて「周期境界条件なし」のプレースホルダーとして受け入れ、警告を記録します。通常はセクション自体を省略します。これは基準版C/C++コードの厳密な周期種別の条件より広い扱いです。命名規則上、対応する出力ファイルがない入力は15件で、入力の判定には影響しません。詳細は[検証レポート](VALIDATION_REPORT.md)を参照してください。

## 選択的な追補ルール

- SWITCHは秒の`ON_TIME/OFF_TIME`と度の`ON_PHASE/OFF_PHASE`を検査します。旧TIME系＋`PHASE_OP=0/1`の意味は維持し、新PHASE系とTIME系または旧フラグの混在を検出します。
- ON/OFF配列は同じ非ゼロ長で、各ON<OFF、後続ON>直前OFFが必要です。位相角指定には正の`CYCLE`が必要です。未対応の数式は推測せずincompleteとします。
- 非線形PlayModelが選択される場合の`MATERIAL`は、符号付き32ビットの読取整数として保持し、省略時0とします。0/1に制限しません。JsonCpp同様、整数値のJSON実数も範囲内なら受理します。

チェッカーは入力を変更・保存しません。物性の物理動作、その他のNETWORK要素・メッシュ結合等のincompleteは維持します。追加ルールは合成データの回帰テストで確認し、既存255件コーパス全体はこの作業案で再実行していません。

この作業案では、物性の各行集合は配列とし、0件は`[]`で指定します。旧チェッカーの`null`を空配列とみなす扱いは、製品読取案に合わせて終了します。過去に変換したJSONで0件の物性が`null`となっている場合は、再変換するか`[]`に修正してください。

追補の回帰試験は438件です。入力の不変性、正常値、欠落、不正型、境界値、配列の形、条件分岐を確認しています。未実装・外部依存・式の未対応はincompleteとして残し、過去の255入力は今回再実行していません。

認識済みCOIL各種別の必須幾何・積分配列と、通常/温度依存の非線形磁石の内部選択値を追補しています。PHICOILは単独MAT_IDではなくMAT_IDS配列を検査します。旧内部分布モードは整数セレクタを受理しても未検証です。
