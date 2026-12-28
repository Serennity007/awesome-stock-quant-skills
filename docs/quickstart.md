# 第一次使用 / First run

默认分支包含 38 个原创 Skill。先运行两个内置合成场景，检查安装和计算链路，再按目标安装 Skill 或接入市场数据。

The default branch includes all 38 original Skills. Start with the bundled synthetic examples, then select the Skills and market-data dependencies needed for your own research.

研究期货时，可以看 **[涛涛的期货研究](https://github.com/Serennity007/taotao-futures-research)**。总 Skill 按11个板块比较固定合约，提供产业数据和多周期报告，附模拟输入、命令与手算过程，可独立运行。本仓库同时提供三个只读本地 CSV 的期货/期权计算工具，见文末「期货与期权计算工具」。本页以下演示面向个股共识与回测核算。

## 1. 准备环境 / Setup

使用 Python 3.11 或更新版本。演示只需 NumPy 和 pandas；这份依赖文件不负责安装整个第三方合集。

```bash
git clone https://github.com/Serennity007/awesome-stock-quant-skills.git
cd awesome-stock-quant-skills
python -m pip install -r requirements-demo.txt
```

已有本地副本时，可在确认本地改动已保存后更新默认分支。此后的演示只读取仓库中的合成 CSV；安装依赖需要包源访问。

## 2. 一条命令运行 / Run

```bash
python scripts/run_demo.py
```

运行两个独立场景：多框架共识排序，以及含交易成本的月度回测核算。它们分别使用自己的合成输入。

成功后，终端会打印 `PASS` 和报告路径：`output/demo/run-…/REPORT.md`。每次创建新子目录，保留此前的结果。

Run two independent synthetic scenarios: consensus ranking and backtest arithmetic with transaction costs. The terminal prints the report path after validation passes; repeated runs preserve previous output.

## 3. 查看结果 / Inspect

`REPORT.md` 是阅读入口，也可以打开原始文件：

| 文件 | 用途 |
|---|---|
| `consensus.csv` | 共识分、排序、框架覆盖数与分项原始分 |
| `consensus.csv.meta.json` | 输入文件哈希、参数和运行时间 |
| `backtest/bt_result_danbin.csv` | 两期毛净收益、换手、成本和基准 |
| `backtest/bt_holdings_danbin.csv` | 逐期持仓与进出价格 |
| `backtest/bt_manifest.json` | 缓存哈希与回测参数 |
| `consensus.log` / `backtest.log` | 两个原有 CLI 的输出 |
| `status.json` | `passed` 或 `failed`，明确标记 `synthetic` |

共识排序应为：

| 合成代码 | 共识分 |
|---|---:|
| 000003 | 83.3 |
| 000001 | 66.7 |
| 000002 | 50.0 |

回测输入价格人为设为 `100 → 110 → 99`；净期末资产应为 `0.999 × 1.1 × 0.9 = 0.98901`，基准为 `1.01`。细节见 [场景说明](../examples/backtest/SCENARIO.md)。这些数值检查计算行为，不代表真实证券表现。

The examples are synthetic. Their scores and ending wealth are calculation fixtures, not trading performance.

## 指定输出位置 / Output location

```bash
python scripts/run_demo.py --output-dir "output/my demo"
```

这个路径是输出父目录；脚本仍会创建独立的 `run-…` 子目录。

## 常见问题 / Troubleshooting

- **缺依赖**：运行终端给出的 `pip install -r requirements-demo.txt` 命令，使用同一个 Python 解释器。
- **运行失败**：脚本非零退出；查看本次目录下的 `status.json` 和日志。失败不会生成成功报告。
- **准备使用真实数据**：阅读目标 Skill 的 `SKILL.md`、依赖和数据口径。演示不会安装 Skill、拉取实时行情或发送交易指令。
- **希望复核源码**：运行目录校验与完整测试；PyYAML 仅用于仓库校验，不是演示运行依赖。

```bash
python -m pip install pyyaml
python scripts/validate_repository.py
python -m unittest discover -s tests -v
```

2026-12-28 本地验证为 204 项本地测试通过（含 3 个期货/期权 Skill 的 52 项、可转债测算的 24 项、日报质量闸门与计划日期/缺口提示相关测试、披露时点 PIT 重建 13 项、解禁事件日历 14 项、因子 IC 衰减 14 项、Remotion 依赖回归 1 项、可转债条款及下修情景 10 项与代码质量核对/评分边界测试 2 项），环境与范围见 [验证记录](validation.md)。

## 继续做模拟记录与复盘

查看 [真实筛选起始记录与合成复盘](paper-journal.md)。`paper_journal.py` 是独立的模拟账户功能，沿用同一套合成价格，但资金、整手买入和建仓日期规则与上述算术演示不同。没有后续市场观察时保留待建仓状态。

## 黄金、白银、原油与欧线研究

使用 [黄金跨资产研究 Skill](../my-skills/gold-cross-asset-research/SKILL.md)。它面向价格结构与事件传导，提供独立的本地 OHLC 描述器；不能把 A 股样本或股票模拟账户直接当成期货账户。个人观点与当前数据分别验证。

## 期货与期权计算工具

三个原创 Skill 都只依赖 Python 标准库，读取本地 CSV、写出新 JSON，且不覆盖已有输出。从仓库根目录执行：

```bash
python my-skills/futures-curve-structure/scripts/futures_curve.py --csv my-skills/futures-curve-structure/references/example-curve.csv --product CU_DEMO --as-of 2026-10-15 --spot 70950 --out output/curve.json
python my-skills/futures-options-pricing/scripts/futures_options_pricing.py --csv my-skills/futures-options-pricing/references/example-options.csv --futures-price 100 --expiry 2027-06-30 --as-of 2026-11-24 --rate 0.03 --out output/pricing.json
python my-skills/options-strategy-payoff/scripts/options_strategy_payoff.py --csv my-skills/options-strategy-payoff/references/example-legs.csv --strategy covered-call-demo --prices 80 90 97 100 110 120 --out output/payoff.json
```

示例输入均为合成数据，只验证计算与报错行为。工具不拉取行情、不模拟美式提前行权、保证金、费用或盘中路径，也不输出交易指令。字段与限制见各 Skill 的 `references/data-contract.md`。
