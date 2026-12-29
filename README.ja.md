[English](README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[![初期設定では 000003 が首位になり、75 点で 000001 と並んだ後、逆転されます。クリックして試す。](.github/quant-research.svg)](https://serennity007.github.io/Serennity007-portfolio/rank-lab.html?lang=en#3)

# AI 銘柄スクリーニング・クオンツ研究ツールチェーン

**[5 行目だけを変えて、3 件を同率首位にできますか？](https://serennity007.github.io/Serennity007-portfolio/rank-lab.html?lang=en#5)** 品質とモメンタムを調整し、結果をリンクで共有できます。2 つの CSV をダウンロードして Python で再計算することもできます。画面は英語と中国語に対応しています。

`awesome-stock-quant-skills`

[![GitHub Stars](https://img.shields.io/github/stars/Serennity007/awesome-stock-quant-skills?style=flat-square&color=00d4ff)](https://github.com/Serennity007/awesome-stock-quant-skills/stargazers) [![GitHub Forks](https://img.shields.io/github/forks/Serennity007/awesome-stock-quant-skills?style=flat-square&color=8b5cf6)](https://github.com/Serennity007/awesome-stock-quant-skills/forks) [![Original code: MIT](https://img.shields.io/badge/original_code-MIT-22c55e?style=flat-square)](LICENSE)

投資手法を Agent Skills と Python スクリプトで実装。財務スクリーニング、ファクター評価、複数手法の比較、取引費用を含むバックテストに対応し、A 株研究と米国注目銘柄の追跡を扱います。

**オリジナル Skill 38 件 · 投資手法の参考フレームワーク 23 件 · Python スクリプト 40 本 · ローカルテスト 204 件合格。**

オリジナル実装と第三者ソースを区分し、16 のソースディレクトリに 225 の `SKILL.md` を収録しています。

<!-- inventory: originals=38 mirrors=16 vendored=225 -->

**なぜ 0.98901 になる？** 合成データの例で、初期値 1 が 10% 上昇してから 10% 下落すると 0.99 になります。コスト 0.1% を一度だけ反映すると `0.999 × 1.10 × 0.90 = 0.98901` です。[入力を確認](examples/backtest/SCENARIO.md) · [ローカルで再現](docs/quickstart.md)

[Serennity007 をフォロー](https://github.com/Serennity007)して、再現可能な AI ツールとテスト例をチェックできます。コーディングエージェントの利用コストは [Agent Trace のデモ](https://serennity007.github.io/Serennity007-portfolio/agent-trace.html)で確認できます。

**[オフラインデモ](docs/quickstart.md) · [検証範囲](docs/validation.md) · [実データ記録](examples/verification/2026-10-24/buffett-check.json)**

## 初回実行：2 つのオフライン例

デフォルトブランチにオリジナル Skill 38 件とデータ・回測の検証を収録しました。依存を入れた後、1 コマンドで合意順位と回測計算の独立した合成例を実行し、レポート・CSV・入力ハッシュ・ログを生成します。

```bash
git clone https://github.com/Serennity007/awesome-stock-quant-skills.git
cd awesome-stock-quant-skills
python -m pip install -r requirements-demo.txt
python scripts/run_demo.py
```

出力された `output/demo/run-…/REPORT.md` を開きます。実行ごとに新規ディレクトリを作成し、依存不足には導入コマンドを表示、計算失敗には非ゼロ終了と失敗記録を返します。**入力は合成データで、動作検証のみです。** [詳細](docs/quickstart.md)。

## 個人の金・クロスアセット研究

**[gold-cross-asset-research](my-skills/gold-cross-asset-research/SKILL.md)** を追加。時間窓、H4 構造、H1/M30、MA/MACD と金・銀・原油・EC 海運先物の伝達経路を区別します。個人の過去の見方は未検証の回顧として保存し、運用成績とは扱いません。

ローカル OHLC スクリプトと [合成出力例](my-skills/gold-cross-asset-research/references/example-output.json)を収録。時点以降の足を除き、参照足数と検証期限を確認します。行情取得や取引指示は行いません。

## 先物・オプション分析ツール

標準ライブラリのみで動く 3 つのオフライン計算ツールを追加しました。ローカル CSV のみを読み、新しい JSON を書き出し、既存出力は上書きしません。

| Skill | 計算内容 | 入力 |
|---|---|---|
| [futures-curve-structure](my-skills/futures-curve-structure/SKILL.md) | 限月までの日数、隣接スプレッド、暦日ベースの年率スロープ、contango/backwardation/混合の分類、任意のスポット基差 | 同一銘柄の限月曲線 CSV（`contract,expiry,last`） |
| [futures-options-pricing](my-skills/futures-options-pricing/SKILL.md) | Black-76 理論価格、インプライド・ボラティリティ、Delta/Gamma/Vega/Theta/Rho、プットコール・パリティ残差 | オプション CSV + 先物価格、満期日、基準日、金利 |
| [options-strategy-payoff](my-skills/options-strategy-payoff/SKILL.md) | 純プレミアム、満期損益表、正確な損益分岐点、有限または無限の最大損益 | 複数レッグの戦略 CSV |

```bash
python my-skills/options-strategy-payoff/scripts/options_strategy_payoff.py --csv my-skills/options-strategy-payoff/references/example-legs.csv --strategy covered-call-demo --prices 80 90 97 100 110 120 --out output/covered-call.json
```

例はすべて合成データです。相場取得、アメリカン・オプションの早期行使、証拠金、手数料の計算、売買指示の生成は行いません。

## 模擬記録とレビュー

`paper_journal.py start / review` で入力を固定し、観測価格・費用・残金・保有明細を記録できます。[2026-10-25 の実データ入力記録](reports/paper/2026-10-25/INITIAL_REVIEW.md)は未約定の観察リストです。20 件中 14 件が完全、6 件が不完全で、将来価格や収益は生成していません。別途、[合成データによる損失を含むレビュー例](examples/paper/journal/reviews/2026-09-30.md)を用意しました。過去の日付は試験ラベルで、実運用実績ではありません。

[説明と再現コマンド](docs/paper-journal.md) · [データ品質レポート](reports/latest.md)。

## 具体的な研究タスクと出力

財務品質・割安度、成長・モメンタム・テーマ、複数フレームワークの順位比較、月次回測を扱います。項目別スコア、財報期、評価日、カバレッジ、入力ハッシュ、費用と保有明細を出力から確認できます。

現在の実装は年報期・TTM・評価日の整合性、欠損財務と合意入力を検証します。23 の手法 Skill は公開投資手法のルール化した参考実装です。

## 実データと動作の検証

2026-10-24、**AKShare 1.19.3** で **600519** の取得・スクリーニングを実行。**2021–2025 年報**と **2026-10-23** の評価観測を確認し、**204 件の動作テスト**（2026-12-28）に合格しました。JSON・CSV・再現手順を公開しています。これは取得と計算の検証であり、投資収益には別の根拠が必要です。

## 実装を確認できる強み

| 機能 | 確認先 |
|---|---|
| 目的に応じて skill を選び、データ時点を確認 | [研究ワークフロー](my-skills/quant-research-workflow/SKILL.md) |
| 財務項目別のスコアリング | [Buffett ルール](my-skills/buffett-value-investing/references/scoring_rules.md)、[全オリジナル一覧](README.zh-CN.md#原创技能) |
| パーセンタイルによる合成と入力検証 | [ensemble.py](my-skills/master-ensemble/scripts/ensemble.py) |
| 入力 SHA-256・パラメータ・実行時刻の保存 | [合成データ](examples/ensemble)、[動作テスト](tests/test_ensemble.py) |
| 制約を明示した月次バックテスト | [回測方法論](my-skills/framework-backtest/references/backtest_methodology.md) |
| 上流コミット・ライセンス・アーカイブ状態・AKShare 版の定期確認テンプレート | [保守手順](docs/maintenance.md)、[ワークフロー](docs/workflows/upstream-watch.yml) |

件数はディレクトリとファイルの集計であり、全 API の動作保証ではありません。[検証記録](docs/validation.md)では構造検証、オフライン動作、過去の実行記録と実データ検証を区別します。

## 実行検証を伴うコア改善

今回の対象は Buffett 財務スクリーニング、個別評価、回測と合意判定の接続です。評価履歴を日付順に並べ、過去5年の範囲と TTM 列を厳密に選択。同じ取引日の価格と PE から EPS を推算します。欠損財務データを `partial` と明示し、完全な合意票として扱いません。

回測は調整時点の情報で銘柄を選び、保有後の収益を計算します。退出価格・基準データの不足は停止。実取引日を揃え、初月損失もドローダウンに含め、価格変動後のウェイトで売買額を計算します。毛収益・費用・純収益と保有明細を追跡できます。

**動作テスト204件に合格（2026-12-28）。2026-10-24 に AKShare 1.19.3 で単一銘柄の取得・評価にも成功しました。** 年報期は2021–2025、評価取引日は2026-10-23です。[記録](examples/verification/2026-10-24/buffett-check.json)と [CSV](examples/verification/2026-10-24/buffett-screen.csv)を確認できます。利益や全 API の保証ではありません。

## まずオフラインで実行

リポジトリ直下で実行します。入力は**合成データ**で、現在の株価ではありません。API key は不要です。

```bash
git clone https://github.com/Serennity007/awesome-stock-quant-skills.git
cd awesome-stock-quant-skills
python -m pip install pandas
python my-skills/master-ensemble/scripts/ensemble.py --csvs examples/ensemble/quality.csv examples/ensemble/momentum.csv --out output/consensus.csv
```

期待される順序と合意スコアは `000003: 83.3`、`000001: 66.7`、`000002: 50.0` です。`consensus.csv.meta.json` に入力ハッシュなどを保存します。データ日付を指定しない場合、`as_of` は null。指定した日付も利用者の申告値であり、自動検証はしません。

実データで A 株を調べる場合：

```bash
python -m pip install akshare pandas numpy
python my-skills/buffett-value-investing/scripts/screen.py --codes 600519,000858,600036 --out output/buffett.csv
```

取得はネットワーク・データ提供元・API 版に依存します。実際の取引日と財務報告期を記録してください。`score_status` / `decision` を先に確認し、`partial` / `needs_data` なら追加データが必要です。全市場 API の再検証は行っていません。

## 費用と保有明細を再現する

```bash
python my-skills/framework-backtest/scripts/backtest.py --cache-dir examples/backtest/cache --results-dir output/backtest-demo --frameworks danbin --start 2026-07-31 --top 1 --min-stocks 2 --cost-bps 10
```

合成価格 `100 → 110 → 99`、初回購入費用10 bps、期末の強制売却なし。純期末資産は **0.98901**、基準は **1.01** です。月次毛・純収益、売買額、保有明細、入力ハッシュを確認できます。これは計算検証であり、過去の運用成績ではありません。[場面説明](examples/backtest/SCENARIO.md)。

## Agent に組み込む

必要な skill だけをコピーします。共通の agents ディレクトリを使う環境の例：

```bash
mkdir -p ~/.agents/skills
cp -r my-skills/quant-research-workflow ~/.agents/skills/
cp -r my-skills/buffett-value-investing ~/.agents/skills/
cp -r my-skills/master-ensemble ~/.agents/skills/
```

Claude Code では `~/.claude/skills/` を使えます。第三者の複数 skill 集合は、内部の `SKILL.md` を含む個別ディレクトリを選んでください。ナビゲーターは他の skill や依存パッケージを自動インストールしません。

依頼例：「quant-research-workflow でこの3社の財務品質を調べ、データ日付、減点項目、定性的な追加調査が必要な点を示してください。」

## 一覧と証拠

- [全オリジナル skill](README.zh-CN.md#原创技能)：価値、成長、防御、テーマ、配分、合成、回測。
- [第三者ソース一覧](README.zh-CN.md#第三方收录)と[権利表記](docs/NOTICE.md)。
- [外部リソース索引](docs/resource-index.md)：star 数は記載日の古い集計です。
- [過去の実行記録](docs/historical-demos.md)：今回再検証した行情や運用成績ではありません。
- [取引モデルの反証記録](falsification/README.ja.md)：2026-12-19 時点で 11 のラウンド記録・判定済み 15 主張（12 件 `REFUTED`、3 件 `AMBIGUOUS`）、さらに未検証の候補 F-016–F-018 を `OPEN` として登録。1 ラウンド 1 主張、再現可能な検証と明示的な判定。モデル水準の反証であり、売買シグナルや市場予測ではありません。

## 検証と継続更新

```bash
python -m pip install pandas pyyaml
python scripts/validate_repository.py
python -m unittest discover -s tests -v
python scripts/check_upstreams.py
```

最後のコマンドだけ通信が必要です。[品質・巡回ワークフロー](docs/workflows) は 2026-11-30 に `.github/workflows/` へ配備済みです（Python 3.11 / 3.13 の検証は push / PR 時、週次巡回は毎週月曜に実行）。テンプレートは `docs/workflows/` に参照用として残しています。第三者コードは自動置換しません。旧ミラーのコミットが不明なら `snapshot-unpinned` と記録し、取得失敗時は非ゼロ終了します。

更新基準日：**2026-11-24**。第三者ファイルは過去のスナップショットです。[保守手順](docs/maintenance.md)と[検証範囲](docs/validation.md)を参照してください。

## 利用範囲とライセンス

学習・研究用で、投資助言ではありません。投資家名を冠した手法は公開思想のルール化で、本人の推奨・判断の再現を意味しません。合意スコアは勝率ではありません。現行回測は現在の構成銘柄と報告期末 +120 日の近似を使用し、実際の開示日や過去の訂正を検証していません。厳密な point-in-time や相対順位の正しさは保証できません。

オリジナルと整理内容は [MIT](LICENSE)。第三者作品の著作権・ライセンスは各作者に帰属します。[NOTICE](docs/NOTICE.md)に範囲を記載。MIT / Apache-2.0 / BSD / CC0 のみコピーし、その他はリンク索引とする収録方針です。
