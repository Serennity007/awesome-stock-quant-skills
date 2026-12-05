# 测算方法、字段口径与手算示例

本页固定可见性判定、固定滞后比较与汇总口径，并给出一份可以手算复核的合成示例。脚本只做算术，不做投资判断。

## 1. 符号

| 符号 | 含义 |
|---|---|
| `P` | 报告期截止日（`report_period`） |
| `S` | 首次预约披露日（`scheduled_date`） |
| `A` | 实际披露日（`actual_date`，可能为空） |
| `T` | 本次重建的观察日（`as_of`） |
| `L` | 固定滞后天数（`lag_days`，缺省 120） |
| `F` | 固定滞后日：`F = P + L` 个自然日 |
| `G` | 缺口天数：`G = A − F`（无 `A` 时为 `null`） |

## 2. 可见性

```
visible = (A is not None and A <= T)
          or (A is None and fallback and S <= T)
basis   = "actual"             if A is not None and A <= T
        = "scheduled-fallback" if A is None and fallback and S <= T
        = None                 otherwise
```

- 未通过可见性判定的行，`fields` 全部为 `null`。
- `fallback` 只在显式传入 `--allow-scheduled-fallback` 时为真；默认关闭，避免把“预约披露日”当成“已披露”。

## 3. 固定滞后比较

`F` 是仓库回测中“报告期末 + 120 天”近似的日期：

```
F = P + L (calendar days)
G = (A - F).days          if A is not None else None
```

- `G > 0`：实际披露晚于固定滞后日，近似会提前暴露数据 → `look-ahead`（PIT 违规）。
- `G <= 0`：实际披露不晚于固定滞后日，近似更保守 → `conservative`。
- `A is None`：无法判定 → `unresolved`。

`summary` 的中位缺口只统计 `G` 非空的行；`median_abs_lag_gap_days` 用 `|G|` 的中位数。

## 4. 手算示例（`references/example-disclosures.csv` + `example-fundamentals.csv`）

输入：`--as-of 2024-05-01 --lag-days 120`，字段 `revenue,net_profit`。

固定滞后日：

- `P = 2023-12-31` → `F = 2024-04-29`（1 月 31 + 2 月 29 + 3 月 31 + 4 月 29 天 = 120 天）。
- `P = 2024-03-31` → `F = 2024-07-29`（4 月 30 + 5 月 31 + 6 月 30 + 7 月 29 天 = 120 天）。

逐行计算：

| 行 | code | P | S | A | F | G | 可见（T=2024-05-01） | 分类 |
|---|---|---|---|---|---|---:|---|---|
| 1 | 600001 | 2023-12-31 | 2024-04-15 | 2024-04-20 | 2024-04-29 | −9 | 是（actual） | conservative |
| 2 | 600001 | 2024-03-31 | 2024-04-25 | 2024-04-28 | 2024-07-29 | −92 | 是（actual） | conservative |
| 3 | 600002 | 2023-12-31 | 2024-04-20 | 2024-05-10 | 2024-04-29 | +11 | 否（A > T） | look-ahead |
| 4 | 600002 | 2024-03-31 | 2024-04-28 | 2024-04-25 | 2024-07-29 | −95 | 是（actual） | conservative |
| 5 | 600003 | 2023-12-31 | 2024-04-25 | 空 | 2024-04-29 | null | 否 | unresolved |
| 6 | 600003 | 2024-03-31 | 2024-04-30 | 空 | 2024-07-29 | null | 否 | unresolved |

汇总（默认模式）：

- `total_rows = 6`，`visible_rows = 3`（行 1、2、4），`pending_rows = 1`（行 3），`unresolved_rows = 2`（行 5、6）。
- `look_ahead_violations = 1`，`conservative_rows = 3`。
- 缺口序列 `[−9, −92, +11, −95]`，排序后 `[−95, −92, −9, +11]`，中位数 `(−92 + −9) / 2 = −50.5` 天。
- `min_lag_gap_days = −95`，`max_lag_gap_days = +11`；绝对值中位数：`[9, 11, 92, 95]` → `(11 + 92) / 2 = 51.5` 天。

接入兜底模式（`--allow-scheduled-fallback`，T 不变）：

- 行 5 `S = 2024-04-25 <= T` → 可见，依据 `scheduled-fallback`；行 6 `S = 2024-04-30 <= T` → 同样可见。
- `visible_rows = 5`，`visible-scheduled-fallback` 2 条；`pending_rows = 1`，`unresolved_rows` 仍为 2（可见性不等于有实际披露日），缺口与中位数不变。

## 5. 与回测的关系

`framework-backtest` 的固定滞后近似把报告期末加 120 天当作可用日；本 Skill 把“实际披露日”作为独立输入，用 `G` 直接量化这两者的差：

- `look-ahead > 0` 表示该行会提前看到数据，属于前视偏差；
- `conservative` 表示近似更保守，不会因此提前看到数据（但可能迟到，降低回测的信息量）；
- `unresolved` 表示缺少实际披露日，无法判断，不应默认为“没有前视偏差”。

这张表本身不改变回测实现，只作为审计记录：数据源、报告期覆盖、股票池与观察日都必须写在输出里。

## 6. 已知限制

- 交易所节假日、交易日历、日内披露时点、公告更正与重述均未建模；`F` 按自然日计算。
- 实际披露日为空的处理只有两种：默认不可见，或启用兜底按预约日可见；不判断“应当披露而未披露”。
- 中位缺口与违规条数是本组输入上的读数，不是市场统计；样本选择会改变结论。
- 字段值直接取自财报表，不核对审计意见、追溯调整或口径差异。
