[English](README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[![In the default example, row 000003 leads, ties with 000001 at 75.0, then falls behind. Try it in Rank Lab.](.github/quant-research.svg)](https://serennity007.github.io/Serennity007-portfolio/rank-lab.html?lang=en#3)

# AI Stock Screening & Quant Research Toolchain

**[Change only the fifth row. Can you make three tie for first?](https://serennity007.github.io/Serennity007-portfolio/rank-lab.html?lang=en#5)** Adjust quality and momentum, share your result or download both CSVs and check the scores in Python.

`awesome-stock-quant-skills`

[All projects by task](https://github.com/Serennity007/repo-catalog) · [Independent futures Skills](https://github.com/Serennity007/repo-catalog/blob/main/docs/catalog.md#markets)

[![GitHub Stars](https://img.shields.io/github/stars/Serennity007/awesome-stock-quant-skills?style=flat-square&color=00d4ff)](https://github.com/Serennity007/awesome-stock-quant-skills/stargazers) [![GitHub Forks](https://img.shields.io/github/forks/Serennity007/awesome-stock-quant-skills?style=flat-square&color=8b5cf6)](https://github.com/Serennity007/awesome-stock-quant-skills/forks) [![Original code: MIT](https://img.shields.io/badge/original_code-MIT-22c55e?style=flat-square)](LICENSE)

Investment research implemented as Agent Skills and Python scripts: financial screening, factor ranking, multi-framework consensus and backtesting with transaction costs. Covers A-share research and US hot-stock tracking.

**38 original Skills · 23 investment-method reference frameworks · 40 Python scripts · 204 passing local tests.**

Original implementations, third-party source snapshots and external links are maintained separately; 16 source directories contain 225 vendored `SKILL.md` files.

<!-- inventory: originals=38 mirrors=16 vendored=225 -->

**Can you reproduce 0.98901?** In the synthetic backtest, a 10% rise followed by a 10% fall leaves 0.99. Apply the example's 0.1% cost once and you get `0.999 × 1.10 × 0.90 = 0.98901`. [Check the fixture](examples/backtest/SCENARIO.md) or [run it locally](docs/quickstart.md).

[Follow Serennity007](https://github.com/Serennity007) for reproducible AI tools and test cases. To inspect the cost of running a coding agent, [try Agent Trace](https://serennity007.github.io/Serennity007-portfolio/agent-trace.html) with six synthetic sessions.

**[One-command offline demo](docs/quickstart.md) · [Validation scope](docs/validation.md) · [Live-data record](examples/verification/2026-10-24/buffett-check.json)**

[Language and release coverage](docs/LANGUAGES.md): English is the default entry, Chinese guides are preserved, and Japanese guides remain where supplied. This is a source / Skill bundle; research scripts, reports and third-party snapshots are not fully localized.

## First run: two offline examples

The default branch now contains all 38 original Skills and the data/backtest checks. After installing demo dependencies, one command runs two independent synthetic scenarios: consensus ranking and backtest arithmetic. It writes a readable report, CSVs, provenance and logs.

```bash
git clone https://github.com/Serennity007/awesome-stock-quant-skills.git
cd awesome-stock-quant-skills
python -m pip install -r requirements-demo.txt
python scripts/run_demo.py
```

Open the printed `output/demo/run-…/REPORT.md` path. Runs use fresh directories; missing dependencies produce an install hint, and failed calculations return a nonzero exit code with a failure record. **Inputs are synthetic and validate program behavior only.** [Full guide](docs/quickstart.md).

## Personal gold and cross-asset research

**[gold-cross-asset-research](my-skills/gold-cross-asset-research/SKILL.md)** combines explicit time windows, H4 structure, H1/M30 triggers, MA/MACD observations and separate transmission checks for gold, silver, crude and INE EC shipping futures. It preserves the owner's dated recollections as unverified recollections rather than a trading track record.

The included offline OHLC helper checks closing-time cutoffs, manual boundaries and reference-bar expiry. A [synthetic example](my-skills/gold-cross-asset-research/references/example-output.json) is provided; it does not fetch quotes or issue trade instructions. [Method and inputs](my-skills/gold-cross-asset-research/references/data-contract.md).

## Futures and options analytics

Three standard-library calculators extend the futures work. They read local CSV only, write a new JSON report and refuse to overwrite existing output:

| Skill | Computes | Inputs |
|---|---|---|
| [futures-curve-structure](my-skills/futures-curve-structure/SKILL.md) | Days to expiry, adjacent spreads, calendar-day annualized slope, contango/backwardation/mixed classification and optional spot basis | One product's contract curve CSV (`contract,expiry,last`) |
| [futures-options-pricing](my-skills/futures-options-pricing/SKILL.md) | Black-76 theoretical prices, implied volatility, Delta/Gamma/Vega/Theta/Rho and put-call parity residuals | Option quote CSV plus futures price, expiry, as-of date and rate |
| [options-strategy-payoff](my-skills/options-strategy-payoff/SKILL.md) | Net premium, expiry P&L table, exact breakevens, finite or unbounded maximum profit and loss | Multi-leg strategy CSV |

```bash
python my-skills/options-strategy-payoff/scripts/options_strategy_payoff.py --csv my-skills/options-strategy-payoff/references/example-legs.csv --strategy covered-call-demo --prices 80 90 97 100 110 120 --out output/covered-call.json
```

The examples are synthetic fixtures. These tools do not fetch quotes, model American early exercise, margin or fees, or produce trade instructions. [Quick start](docs/quickstart.md) and [validation scope](docs/validation.md) record what was and was not verified.

## Paper records and reviews

Freeze screening inputs with `scripts/paper_journal.py start`, then append dated buy-and-hold paper reviews with `review`. The saved [2026-10-25 market snapshot](reports/paper/2026-10-25/INITIAL_REVIEW.md) is pending execution: 14 complete and 6 partial records, with no invented prices or returns. The separately labeled [synthetic account](examples/paper/journal/reviews/2026-09-30.md) demonstrates round lots, costs, residual cash, benchmark comparisons and a loss. Historical fixture dates are not a live track record; these examples were created on 2026-10-25.

[Guide and commands](docs/paper-journal.md) · [Daily data-quality report](reports/latest.md). Existing daily automation saves independent pending snapshots; continuous reviews must keep using the same journal.

## Research tasks, concrete outputs

| Task | Implementation | Inspectable outputs |
|---|---|---|
| Financial quality and valuation | Buffett, Munger and Li Lu reference frameworks | Financial series, valuation percentiles and component deductions |
| Growth, momentum and themes | Lynch, Fisher, CANSLIM, theme scanning and concept mapping | Growth metrics, relative strength, sectors and candidates |
| Compare screening frameworks | Percentile normalization and consensus ranking | Consensus scores, coverage, input hashes and parameters |
| Examine historical behavior | Monthly rebalancing, drift-aware turnover and transaction costs | Gross/net returns, holdings, benchmark and data manifest |

## Engineering behind the research

Combine task routing, retrieval, scoring, consensus and historical checks around a research question. Run Python scripts directly or load individual Skills in an agent. CSV and JSON outputs preserve results for inspection and further analysis.

The tools check annual reporting periods, valuation dates, TTM fields, missing financials and consensus inputs, and record trading costs and holdings. The 23 methodology Skills are rule-based references to public investment methods.

## Hands-on validation

On 2026-10-24, **AKShare 1.19.3** retrieved real financial data and completed screening for **600519**, spanning **FY2021–2025**, with a **2026-10-23** valuation observation. **204 behavioral tests** (2026-12-28) cover missing financials, valuation dates, consensus validation, turnover, costs, the offline futures/options calculators, the convertible-bond calculators and clause/reset scenarios, the daily-snapshot quality gate and planned-date/gap-notice handling, the lockup-release calendar, the factor IC decay diagnostics and the Remotion demo dependency guard. Original JSON, CSV, scope and reproduction commands are public. This validates retrieval and calculation; investment performance requires separate evidence.

## What makes it useful

| Capability | Inspect the implementation |
|---|---|
| A research entry point that selects relevant skills and checks data dates | [quant-research-workflow](my-skills/quant-research-workflow/SKILL.md) |
| Financial screening with component-level reasoning | [Buffett rules](my-skills/buffett-value-investing/references/scoring_rules.md), [all originals](README.zh-CN.md#原创技能) |
| Percentile-based consensus with strict code, score, name and pool validation | [ensemble.py](my-skills/master-ensemble/scripts/ensemble.py) |
| Input SHA-256, parameters and timestamps alongside consensus results | [synthetic inputs](examples/ensemble), [behavior tests](tests/test_ensemble.py) |
| Exploratory monthly backtests with stated data limitations | [backtest methodology](my-skills/framework-backtest/references/backtest_methodology.md) |
| Ready-to-enable weekly upstream head/license/archive checks and AKShare version lookup | [maintenance](docs/maintenance.md), [workflow](docs/workflows/upstream-watch.yml) |

Counts describe files and source directories, not independently verified integrations. The [validation record](docs/validation.md) separates structural checks, offline behavior, historical examples and live-data verification.

## Core upgrades, backed by executable checks

The current pass strengthens Buffett screening, single-stock valuation, framework backtesting and their consensus handoff. Valuation uses an explicit five-year date window and exact TTM fields; price and PE come from the same observation. Partial financial scores carry data issues and cannot enter consensus as complete votes.

Backtests rank using information at rebalance time, then evaluate selected holdings. Missing exit prices and benchmark data stop the run. Trading dates stay aligned, first-month losses count toward drawdown, and drift-aware turnover produces separate gross returns, costs, net returns and holding-level audit records.

**204 behavior tests pass (2026-12-28). A single-stock live screen also passed with AKShare 1.19.3 on 2026-10-24**, using 2021–2025 annual periods and a 2026-10-23 valuation observation. See the [record](examples/verification/2026-10-24/buffett-check.json) and [CSV](examples/verification/2026-10-24/buffett-screen.csv). This verifies that path, not strategy profitability or every integration.

## Quick start: no market API required

Run from the repository root. These are **synthetic data**, not current stock observations:

```bash
git clone https://github.com/Serennity007/awesome-stock-quant-skills.git
cd awesome-stock-quant-skills
python -m pip install pandas
python my-skills/master-ensemble/scripts/ensemble.py --csvs examples/ensemble/quality.csv examples/ensemble/momentum.csv --out output/consensus.csv
```

Expected order and consensus scores: `000003: 83.3`, `000001: 66.7`, `000002: 50.0`. A `consensus.csv.meta.json` sidecar records provenance. `as_of` is null because no market-data date was supplied; a supplied date is user-declared and remains unverified.

For live A-share screening:

```bash
python -m pip install akshare pandas numpy
python my-skills/buffett-value-investing/scripts/screen.py --codes 600519,000858,600036 --out output/buffett.csv
```

Live retrieval depends on network, provider availability and package/API versions. Record actual trading dates and financial reporting periods. Read `score_status` and `decision` before using a score: `partial` / `needs_data` requires more evidence. This maintenance pass did not rerun all live-market integrations.

## Reproduce the cost and holdings audit

```bash
python my-skills/framework-backtest/scripts/backtest.py --cache-dir examples/backtest/cache --results-dir output/backtest-demo --frameworks danbin --start 2026-07-31 --top 1 --min-stocks 2 --cost-bps 10
```

This uses synthetic prices `100 → 110 → 99`, a 10 bps initial entry cost and no forced final liquidation. Expected net ending wealth: **0.98901**; benchmark: **1.01**. Inspect monthly gross/net returns, turnover, holding details and the input-hash manifest. This is a calculation fixture, not historical performance. [Scenario](examples/backtest/SCENARIO.md).

## Use in an agent

Copy only the skill folders you need into your assistant's skill directory. For environments using the common agents directory:

```bash
mkdir -p ~/.agents/skills
cp -r my-skills/quant-research-workflow ~/.agents/skills/
cp -r my-skills/buffett-value-investing ~/.agents/skills/
cp -r my-skills/master-ensemble ~/.agents/skills/
```

Claude Code may use `~/.claude/skills/`. For a bundled third-party project, install its inner folder containing `SKILL.md`, not the outer collection. The workflow skill does not install dependencies or other skills automatically.

Example: “Use quant-research-workflow to screen these companies for financial quality. Report data dates, component deductions and moat questions that still need qualitative evidence.”

## Browse the collection

- [Full original-skill table](README.zh-CN.md#原创技能): value, growth, defensive, themes, allocation, consensus and backtesting.
- [Third-party sources](README.zh-CN.md#第三方收录), each with its own license and SOURCE.md.
- [External resource index](docs/resource-index.md): legacy star counts are explicitly dated, not live rankings.
- [Historical demo records](docs/historical-demos.md): prior maintainer observations, not revalidated market data or investment performance.
- [Trading-model falsification journal](falsification/README.md): fifteen decided claims across eleven round files (rounds 1 and 3–12) as of 2026-12-19, twelve refuted and three ambiguous, plus three OPEN candidates F-016–F-018 awaiting tests; one claim per round, a reproducible test, and an explicit verdict; model-level refutations, not signals or forecasts.

## Verify and keep current

```bash
python -m pip install pandas pyyaml
python scripts/validate_repository.py
python -m unittest discover -s tests -v
python scripts/check_upstreams.py
```

Only the final command needs network access. The [quality and upstream-watch workflows](docs/workflows) are deployed in `.github/workflows/` (enabled 2026-11-30): Python 3.11 / 3.13 quality checks run on push and pull requests, and weekly metadata reports run every Monday. The source templates stay in `docs/workflows/` for reference. They publish reports without replacing third-party code. A missing mirror commit is marked `snapshot-unpinned`; fetch failures remain visible and produce a nonzero exit.

Maintenance baseline: **2026-11-24**. Third-party files remain historical snapshots. See [maintenance details](docs/maintenance.md) and [validation scope](docs/validation.md).

## Scope and license

For research and education; not investment advice. Named-investor frameworks are rule-based approximations of public ideas, without endorsement or claims to replicate their decisions. Consensus scores are not win probabilities. The current backtest uses a present-day pool and a fixed 120-day reporting-lag approximation; actual disclosure dates and historical revisions are unverified, so strict point-in-time correctness is not established. Relative strategy rankings may also be biased.

Original skills and curation use [MIT](LICENSE); vendored works retain their own licenses and authorship. See [NOTICE](docs/NOTICE.md). The collection policy copies MIT / Apache-2.0 / BSD / CC0 projects and links other projects without copying them.
