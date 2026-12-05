# 输入与输出契约

`scripts/disclosure_pit.py` 只用 Python 标准库，读取研究者本地整理的两张表：披露日期表与财报表字段表；按 `as_of` 日期重建可见性、比较固定滞后近似并输出字段矩阵。它不联网、不拉公告、不核对公告原文，也不生成投资信号或业绩证明。

## 输入一：披露日期表（`--disclosures`，必填）

表头必须含 `code,name,report_period,scheduled_date,actual_date`；列顺序任意，列名大小写不敏感。文件按 UTF-8 读取（允许 BOM）；空文件、只有表头或全空填充行都会被拒绝。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `code` | 文本 | 是 | 非空；与财报表的 `code` 对应 |
| `name` | 文本 | 是 | 非空；只回显，不参与计算 |
| `report_period` | `YYYY-MM-DD` | 是 | 报告期截止日；同一 `code` 下唯一 |
| `scheduled_date` | `YYYY-MM-DD` | 是 | 首次预约披露日；仅用于 `--allow-scheduled-fallback` 的兜底判定 |
| `actual_date` | `YYYY-MM-DD` | 否 | 实际披露日；留空表示“截至快照时无实际披露日”，不视为已披露 |

- 同一 `code + report_period` 重复出现报错；日期必须严格为 `YYYY-MM-DD`，不接受其他格式或空值（`actual_date` 除外）。
- 行顺序不影响结果；输出按 `code`、`report_period` 升序排列。
- `scheduled_date`、`actual_date` 之间没有任何先后约束：变更、提前披露都由输入表表达，脚本不推断原因。

## 输入二：财报表字段表（`--fundamentals`，必填）

表头必须含 `code,report_period` 与 `--fields` 指定的全部字段；列名大小写不敏感，字段名会被转成小写。

| 列 | 类型 | 必填 | 口径 |
|---|---|---|---|
| `code` | 文本 | 是 | 非空；必须与披露表对应 |
| `report_period` | `YYYY-MM-DD` | 是 | 与披露表的报告期对应 |
| `--fields` 指定列 | 有限数 | 是 | 缺省 `revenue,net_profit`；允许负数，禁止空值、`NaN`、`inf` |

- 两张表必须覆盖完全相同的 `code + report_period` 组合：披露表有而财报表缺、或财报表有而披露表缺，都报错退出。
- `--fields` 不允许重复，也不允许复用 `code`、`report_period`。
- 财报表的字段名会出现在输出的 `fields`、`matrix` 和 `summary.fields_exposed` 中。

## 可见性判定

| 条件 | `visible` | `visibility_basis` | `status` |
|---|---|---|---|
| `actual_date` 存在且 `<= as_of` | `true` | `actual` | `visible` |
| `actual_date` 为空、传入 `--allow-scheduled-fallback` 且 `scheduled_date <= as_of` | `true` | `scheduled-fallback` | `visible-scheduled-fallback` |
| `actual_date` 存在但 `> as_of` | `false` | `null` | `pending-disclosure` |
| `actual_date` 为空且未启用兜底（或预约日未到） | `false` | `null` | `no-actual-date` |

不可见行的 `fields` 全部为 `null`；可见行的字段取财报表原值。

## 固定滞后比较

- `fixed_lag_date = report_period + lag_days 个自然日`（缺省 `lag_days = 120`），与仓库回测的固定滞后近似一致。
- 仅对存在实际披露日的行计算 `lag_gap_days = actual_date − fixed_lag_date`：
  - `> 0` → `pit_classification = "look-ahead"`：固定滞后近似会在实际披露之前暴露数据；
  - `<= 0` → `"conservative"`：该行近似更保守，没有提前暴露；
  - 无实际披露日 → `"unresolved"`。
- `summary.median_lag_gap_days` 只统计存在实际披露日的行，单位为自然日；`min`/`max` 同口径，`median_abs_lag_gap_days` 取绝对值中位数。

## 输出字段

顶层：`schema_version`（1）、`generated_at_utc`、`parameters`（`as_of`、`lag_days`、`fields`、`allow_scheduled_fallback`、两个输入文件名）、`source_sha256`（两个输入文件的 SHA-256）、`rows`、`matrix`、`summary`、`scope`、`limitations`。

`rows` 每项：

| 字段 | 说明 |
|---|---|
| `code`、`name` | 回显 |
| `report_period` | 报告期截止日 |
| `scheduled_date` | 预约披露日 |
| `actual_disclosure_date` | 实际披露日，无则 `null` |
| `fixed_lag_date` | `report_period + lag_days` |
| `lag_gap_days` | 实际披露日与固定滞后日之差，无实际披露日为 `null` |
| `visible` | 布尔 |
| `visibility_basis` | `actual` / `scheduled-fallback` / `null` |
| `status` | 上文四种状态之一 |
| `pit_classification` | `look-ahead` / `conservative` / `unresolved` |
| `fields` | 字段名到数值或 `null` |

`summary`：`total_rows`、`visible_rows`、`pending_rows`、`unresolved_rows`、`look_ahead_violations`、`conservative_rows`、`median_lag_gap_days`、`min_lag_gap_days`、`max_lag_gap_days`、`median_abs_lag_gap_days`、`fields_exposed`。

## 错误行为

- 缺列、空文件、只有表头、非法日期、重复 `code + report_period`、字段非有限数、两表组合不匹配、`--lag-days` 为负、`--fields` 为空或重复、`--out` 已存在 → stderr 打印 `ERROR: <message>`，退出码 2，不写输出文件。
- 成功：stdout 一行英文摘要，退出码 0；输出文件原子创建，父目录不存在时自动创建。
- 不修正、不插值、不猜测缺失的日期或数值；宁可报错，也不输出半成品。
