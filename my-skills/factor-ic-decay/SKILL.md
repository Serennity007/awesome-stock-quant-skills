---
name: factor-ic-decay
description: "A 股因子 IC 与分层衰减诊断：读取本地因子面板与日收盘价，计算逐期 Rank IC、IC 均值/ICIR/Newey-West t 值，构建五分层年化收益与单调性、顶层换手和 IC 半衰期，并输出月度 IC 时序 CSV。适用于判断因子是否失效、比较因子口径与记录样本期；不联网、不预测收益、不构成投资建议或业绩证明。"
license: MIT
metadata:
  author: Serennity007
---

# 我的因子 IC 与分层衰减诊断方法

这套方法只回答一个由本地输入决定的机械问题：给定一份按日期排列的因子值面板与一份日收盘价，因子在下一个持有期的横截面 Rank IC 是多少，IC 的均值、ICIR 与 Newey-West t 值是否支持“因子仍然有效”，把股票按因子分成五层后各层的年化收益是否单调，顶层换手有多高，IC 的自相关半衰期是多少？它把 IC、分层、换手与半衰期分开计算，允许某期样本不足、IC 退化或价格缺失，并把样本期、跳过原因与幸存者偏差写进输出。

## 目标与边界

- 输入是研究者自己整理的因子面板与日收盘价；脚本只读本地 CSV，不联网、不拉行情、不取指数成分，也不核对因子定义或财报口径。
- 输出是逐期 Rank IC、IC 汇总、五分层收益与单调性、顶层换手、IC 半衰期，以及月度 IC 时序 CSV；不生成买卖信号、目标价或收益预测。
- 每期收益是因子日期到下一个因子日期的收盘价收益；持有期长度由输入日期决定，不自动对齐自然月或交易日历。
- IC 是横截面 Spearman 秩相关：因子值排名与下一期收益排名的相关；它不是因果效应，也不是可交易 alpha 的证明。
- 分层为五层，按因子值升序分组，层内等权、只做多；不建模做空、成本、容量、冲击与成交约束。
- 年化收益只是把平均期收益按 `--periods-per-year` 复利换算，是描述性口径，不是未来收益预测。
- 半衰期使用 IC 序列的一阶自相关；样本短、IC 不平稳或自相关为负时可能为 `null`。
- 只出现输入面板里的代码；已退市、停牌或未被收录的样本不在表中，因此 IC 与分层结果带有幸存者偏差。
- 示例因子面板、价格表与示例输出全部是合成数据，只用于验证计算行为，不是真实因子、真实行情或历史业绩。

## 输入定义与口径

- 因子面板 `--factors` 必填列 `date,code,factor_value`；同一 `date + code` 只能出现一次。
- 价格表 `--prices` 必填列 `date,code,close`；同一 `date + code` 只能出现一次，`close` 必须为正的有限数。
- `date` 使用 `YYYY-MM-DD`；脚本按因子日期升序构造相邻持有期，最后一个因子日期没有下一期，不参与 IC 或分层。
- 每期至少需要 `MIN_NAMES = 10` 个同时具备期初与期末价格的代码，才能切成五层（每层至少两个名字）；不足则跳过该期并记录 `too_few_names`。
- 某代码在期初或期末缺价时，该代码-期观测被丢弃并计入 `dropped_observations`；不插值、不用邻近日期替代。
- 每期按因子值升序、代码升序排序，按名次切成五组：名次 `0..n-1` 中第 `i` 个进入 `min(4, i * 5 // n)` 层；层内等权。
- 每期 Rank IC 使用因子值与下一期收益的 Spearman 秩相关；因子值或收益全部相同导致方差为 0 时，该期记为 `degenerate_ic` 并跳过。

## 可复现的本地脚本

```bash
python scripts/factor_ic_decay.py \
  --factors references/example-factors.csv \
  --prices references/example-prices.csv \
  --out output/factor-ic.json \
  --ic-csv output/monthly-ic.csv
```

从本 Skill 目录运行。`--factors`、`--prices`、`--out`、`--ic-csv` 必填；`--periods-per-year` 缺省 12，必须为正整数；`--nw-lag` 缺省 3，必须为非负整数，实际计算时截断为 `IC 观测数 − 1`。`--out` 与 `--ic-csv` 必须是不同路径，且都以新文件创建，任一已存在则报错退出、不覆盖；父目录不存在时自动创建。成功时向 stdout 打印一行英文摘要并以 0 退出；任何输入、校验或写入错误向 stderr 打印 `ERROR: <message>`、以 2 退出，且不留下输出文件。字段与错误行为见[输入与输出契约](references/data-contract.md)，手算示例见[测算方法](references/method.md)。

## 输出与限制

- `--out` JSON 顶层包含 `schema_version`（固定 `1`）、`generated_at_utc`、`parameters`、`source_sha256`、`periods`、`ic_summary`、`layer_summary`、`layer_monotonicity`、`top_minus_bottom_annualized_pct`、`turnover`、`half_life`、`skipped_periods`、`dropped_observations`、`sample`、`scope`、`limitations`。
- `periods` 每项含因子日期、下一期日期、观测数、Rank IC、五层期收益百分比与顶层代码；`--ic-csv` 以 `date,forward_end,observations,rank_ic` 写出同一批 IC 时序。
- `ic_summary` 含 IC 均值、样本标准差、ICIR（均值/标准差）、Newey-West t 值与标准误、实际 lag、请求 lag 与正 IC 占比。
- `layer_summary` 含五层的平均期收益与年化收益；`layer_monotonicity` 是层序号与年化收益的 Spearman 相关；`top_minus_bottom_annualized_pct` 是顶层减底层的年化差。
- `turnover.top_layer_average` 是相邻已评估期顶层成分变化的平均值；`half_life` 是 IC 一阶自相关与由正自相关换算的半衰期（期数）。
- 分层年化、ICIR 与 Newey-West t 值都依赖输入的日期频率与 `--periods-per-year`；不能把本示例的高 ICIR 或高年化当作真实市场证据。
- 结果只说明“在这组输入与这段样本上，因子与下一期收益的秩相关及分层收益是什么样”；不说明因子在未来有效，也不说明可交易。
- 不把 IC、ICIR、t 值、分层收益或半衰期当作投资建议、业绩证明或对管理人的评价；示例数据为合成数据。

## 风险与表达边界

- 因子值本身可能来自未来数据、幸存者池或不可复现的清洗；本方法不审计因子构造，只做给定面板上的统计。
- 多重比较、样本期选择、日期频率与分组边界都会改变 ICIR、t 值与分层单调性；短样本的 t 值尤其不可靠。
- 顶层换手只覆盖顶层，且假设按收盘价成交；真实组合还要考虑成本、容量与冲击。
- IC 半衰期是 AR(1) 近似，不是因果衰减；自相关为负或接近 1 时不报告半衰期，不能把 `null` 当成“没有衰减”。
