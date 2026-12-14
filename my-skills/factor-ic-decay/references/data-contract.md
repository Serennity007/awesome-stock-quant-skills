# 输入与输出契约

`scripts/factor_ic_decay.py` 只用 Python 标准库，读取研究者本地整理的两张表：因子面板与日收盘价；输出因子 IC、五分层收益、换手、半衰期与月度 IC 时序 CSV。它不联网、不拉行情、不核对因子定义，也不生成投资信号或业绩证明。

## 输入一：因子面板（`--factors`，必填）

表头必须含 `date,code,factor_value`；列顺序任意，列名大小写不敏感。文件按 UTF-8 读取（允许 BOM）；空文件、只有表头或全空填充行都会被拒绝。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `date` | `YYYY-MM-DD` | 是 | 因子观察日；同一日期可有多只代码 |
| `code` | 文本 | 是 | 非空；与价格表对应 |
| `factor_value` | 有限数 | 是 | 因子值；允许正负与零，禁止空值、`NaN`、`inf` |

- 同一 `date + code` 重复出现报错。
- 因子日期去重后升序使用；至少需要两个因子日期，才能构造一个持有期。
- 因子值全部相同的日期仍可输入，但该期 IC 会因方差为 0 被跳过，原因 `degenerate_ic`。

## 输入二：日收盘价表（`--prices`，必填）

表头必须含 `date,code,close`；列名大小写不敏感。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `date` | `YYYY-MM-DD` | 是 | 价格观察日 |
| `code` | 文本 | 是 | 非空；与因子表对应 |
| `close` | 正有限数 | 是 | 收盘价；必须大于 0 |

- 同一 `date + code` 重复出现报错。
- 价格表可以包含因子表之外的代码，多出的代码不参与计算。
- 不补权、不插值、不前向填充；某代码在期初或期末缺价时，该代码-期观测被丢弃。

## 持有期与分层

- 因子日期 `D[0] < D[1] < ... < D[m-1]`；第 `t` 期从 `D[t]` 到 `D[t+1]`，最后一期没有下一日期，不参与计算。
- 每期可用代码必须同时有 `D[t]` 与 `D[t+1]` 的正收盘价；缺任一端则丢弃并计入 `dropped_observations`。
- 可用代码少于 `MIN_NAMES = 10` 时跳过该期，原因 `too_few_names`；不把不足十只的样本硬切成五层。
- 可用代码按 `(factor_value, code)` 升序排序；第 `i` 个（从 0 开始）分到第 `min(4, i * 5 // n)` 层，层内等权。
- 每层收益为该层所有代码下一期收盘价收益的算术平均；收益 = `close(D[t+1]) / close(D[t]) - 1`。

## Rank IC

- 每期对可用代码的 `factor_value` 与下一期收益做 Spearman 秩相关；秩相同取平均秩。
- 因子值或收益的秩方差为 0 时，IC 无法定义，该期跳过，原因 `degenerate_ic`。
- IC 时序 CSV 只包含已评估期：`date,forward_end,observations,rank_ic`。
- `ic_summary.mean` 与 `std` 为 IC 序列的算术均值与样本标准差（`n-1` 分母）；`icir = mean / std`，`std = 0` 或样本不足时为 `null`。
- Newey-West：`gamma_l = (1/n) Σ (x_t − mean)(x_{t−l} − mean)`；`S = gamma_0 + 2 Σ_{l=1..L} (1 − l/(L+1)) gamma_l`；`SE = sqrt(S/n)`，`t = mean/SE`。`L` 为实际 lag，取 `min(--nw-lag, n−1)`。
- `positive_ratio` 为 IC 大于 0 的期数占比。

## 分层汇总

- `layer_mean_returns[layer]` 为该层所有已评估期的平均期收益。
- `annualized_return_pct = ((1 + mean_period_return) ** periods_per_year − 1) × 100`；`1 + mean <= 0` 时为 `null`。
- `layer_monotonicity` 为层序号 `[0,1,2,3,4]` 与年化收益的 Spearman 相关；无法计算时为 `null`。
- `top_minus_bottom_annualized_pct` 为顶层年化减底层年化，单位百分点。
- `turnover.top_layer_average`：对相邻且日期首尾相接的已评估期，计算 `1 − |上一期顶层 ∩ 本期顶层| / |上一期顶层|`，再取平均；无相邻期时为 `null`。
- `half_life.ic_autocorrelation` 为 IC 序列一阶自相关 `rho`；`0 < rho < 1` 时 `periods = ln(0.5) / ln(rho)`，否则为 `null`。

## 输出字段

顶层：`schema_version`（1）、`generated_at_utc`、`parameters`（两个输入文件名、`periods_per_year`、`nw_lag`、`quantiles`、`min_names`）、`source_sha256`（两个输入文件的 SHA-256）、`periods`、`ic_summary`、`layer_summary`、`layer_monotonicity`、`top_minus_bottom_annualized_pct`、`turnover`、`half_life`、`skipped_periods`、`dropped_observations`、`sample`、`scope`、`limitations`。

`periods` 每项：`date`、`forward_end`、`observations`、`rank_ic`、`layer_returns_pct`（五层）、`top_layer_codes`。

`ic_summary`：`observations`、`mean`、`std`、`icir`、`newey_west_lag`（实际）、`newey_west_lag_requested`、`newey_west_t`、`newey_west_se`、`positive_ratio`。

`layer_summary`：五项的 `layer`、`mean_period_return_pct`、`annualized_return_pct`。

`turnover`：`top_layer_average`、`transitions`。

`half_life`：`ic_autocorrelation`、`periods`。

`skipped_periods` 每项：`date`、`reason`（`too_few_names` / `degenerate_ic`）、`observations`。

## 错误行为

- 缺列、空文件、只有表头、非法日期、重复 `date + code`、非有限因子值、非正或非有限收盘价、少于两个因子日期、所有期均无法评估、`--periods-per-year <= 0`、`--nw-lag < 0`、`--out` 与 `--ic-csv` 同路径、任一输出已存在 → stderr 打印 `ERROR: <message>`，退出码 2，不写输出文件。
- 成功：stdout 一行英文摘要，退出码 0；两个输出文件均以新文件创建，父目录不存在时自动创建。
- 不修正、不插值、不猜测缺失的日期或价格；宁可报错或跳过，也不输出半成品。
