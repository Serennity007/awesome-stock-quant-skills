# 输入与输出契约

`scripts/lockup_calendar.py` 只用 Python 标准库，读取研究者本地整理的两张表：限售解禁事件表与日收盘价表；输出未来解禁日历、历史事件窗口与汇总统计。它不联网、不拉公告、不核对公告原文，也不生成投资信号或业绩证明。

## 输入一：解禁事件表（`--events`，必填）

表头必须含 `code,name,release_date,unlock_shares,float_shares,price_date,close_price`；列顺序任意，列名大小写不敏感。文件按 UTF-8 读取（允许 BOM）；空文件、只有表头或全空填充行都会被拒绝。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `code` | 文本 | 是 | 六位 ASCII 数字，与价格表的代码对应 |
| `name` | 文本 | 是 | 非空；只回显，不参与计算 |
| `release_date` | `YYYY-MM-DD` | 是 | 限售股解禁日；同一 `code` 下唯一 |
| `unlock_shares` | 正有限数 | 是 | 本次解禁股数（股） |
| `float_shares` | 正有限数 | 是 | 计算占比用的流通股数（股），由研究者按同一口径整理 |
| `price_date` | `YYYY-MM-DD` | 是 | 收盘价的观察日；不得晚于 `as_of` |
| `close_price` | 正有限数 | 是 | `price_date` 当日收盘价（元/股） |

- 同一 `code + release_date` 重复出现报错；`release_date`、`price_date` 必须严格为 `YYYY-MM-DD`。
- `price_date > as_of` 直接报错：未来日历不能用 `as_of` 之后才知道的价格。
- `unlock_shares`、`float_shares`、`close_price` 必须为正的有限数；零、负数、空值、`NaN`、`inf` 都会被拒绝。
- 行顺序不影响结果；未来日历按解禁占比降序、代码升序排名。

## 输入二：日收盘价表（`--prices`，必填）

表头必须含 `date,code,close`；列名大小写不敏感。必须包含 `--benchmark` 指定的基准代码（缺省 `BENCHMARK`）。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `date` | `YYYY-MM-DD` | 是 | 交易日或研究者整理的价格行日期 |
| `code` | 文本 | 是 | 六位 ASCII 数字，或基准代码 |
| `close` | 正有限数 | 是 | 收盘价；不补权、不插值 |

- 同一 `code + date` 重复出现报错；日期必须严格为 `YYYY-MM-DD`。
- 每只代码的行按日期升序使用；行顺序不影响结果。
- 基准代码必须至少出现一次；历史事件窗口的入场日与出场日都必须在基准序列中有收盘价，否则该事件进入 `skipped`。
- 价格表可以包含事件表之外的代码，多出的代码不参与计算。

## 未来解禁日历

- 入选条件：`0 < release_date − as_of <= horizon_days`（缺省 `horizon_days = 90`）。
- `unlock_value = unlock_shares × close_price`。
- `float_market_cap = float_shares × close_price`。
- `unlock_ratio_pct = unlock_shares / float_shares × 100`。
- 排序：`unlock_ratio_pct` 降序，`code` 升序，`release_date` 升序；`rank` 从 1 开始。
- 解禁日恰为 `as_of` 的事件不进入未来日历，按历史事件处理。

## 历史事件窗口

- 事件日：该代码价格序列中第一个 `date >= release_date` 的行。
- 入场：事件日前 `pre_days`（缺省 5）个交易行；出场：事件日后 `post_days`（缺省 20）个交易行。
- 若事件日前不足 `pre_days` 行、事件日后不足 `post_days` 行，或根本没有 `date >= release_date` 的价格行，记为 `skipped`，原因分别为 `insufficient_price_window`、`no_price_on_or_after_release`；没有该代码价格行记为 `no_price_rows`。
- 基准在入场日或出场日缺价，记为 `benchmark_window_missing`。
- 入场日或出场日晚于 `as_of`，记为 `window_extends_past_as_of`：报告不使用 `as_of` 之后的价格。
- `stock_return_pct = (exit_close / entry_close − 1) × 100`。
- `benchmark_return_pct = (benchmark_exit / benchmark_entry − 1) × 100`。
- `excess_return_pct = stock_return_pct − benchmark_return_pct`。
- 胜场：`excess_return_pct > 0`；等于 0 不算胜。
- 汇总的中位数与均值只统计已评估事件；没有已评估事件时为 `null`。

## 输出字段

顶层：`schema_version`（1）、`generated_at_utc`、`parameters`（`as_of`、`horizon_days`、`pre_days`、`post_days`、`benchmark`、两个输入文件名）、`source_sha256`（两个输入文件的 SHA-256）、`calendar`、`calendar_summary`、`event_study`、`scope`、`limitations`。

`calendar` 每项：`rank`、`code`、`name`、`release_date`、`days_until`、`unlock_shares`、`float_shares`、`price_date`、`close_price`、`unlock_value`、`float_market_cap`、`unlock_ratio_pct`。

`calendar_summary`：`events_total`、`future_events`、`horizon_end`、`max_unlock_ratio_pct`、`top_code`。

`event_study.events` 每项：`code`、`name`、`release_date`、`event_date`、`entry_date`、`exit_date`、`entry_close`、`exit_close`、`stock_return_pct`、`benchmark_return_pct`、`excess_return_pct`。

`event_study.skipped` 每项：`code`、`name`、`release_date`、`reason`。

`event_study.summary`：`historical_events`、`evaluated_events`、`skipped_events`、`wins`、`win_rate_pct`、`median_excess_return_pct`、`mean_excess_return_pct`、`sample_start`、`sample_end`、`window`（`pre_days`、`post_days`）、`benchmark`。

## 错误行为

- 缺列、空文件、只有表头、非法日期、`price_date > as_of`、重复 `code + release_date`、重复 `code + date`、非六位代码、非正有限数、缺基准代码、`--horizon-days <= 0`、`--pre-days` / `--post-days` 为负或同时为 0、`--out` 已存在 → stderr 打印 `ERROR: <message>`，退出码 2，不写输出文件。
- 成功：stdout 一行英文摘要，退出码 0；输出文件以新文件创建，父目录不存在时自动创建。
- 不修正、不插值、不猜测缺失的日期或价格；宁可报错或跳过，也不输出半成品。
