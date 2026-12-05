---
name: disclosure-pit-rebuild
description: "财报披露时点的 point-in-time 重建：用本地整理的预约/实际披露日期表与财报表字段表，重建给定 as_of 日期当天的可见字段矩阵，统计固定 120 天滞后近似造成的 PIT 违规条数，并给出真实披露日与固定滞后日之间的中位差（天）。适用于回测前视偏差排查、披露口径核对与数据质量记录；不联网、不拉公告、不预测业绩，也不把重建结果当投资信号或业绩证明。"
license: MIT
metadata:
  author: Serennity007
---

# 我的财报披露时点 PIT 重建方法

这套方法只回答一个机械问题：给定一份本地整理的披露日期表（预约披露日、实际披露日）与一份财报表字段表，在某个 `as_of` 日期当天，哪些报告期的哪些字段是“当时已经可见”的？如果回测沿用本仓库的固定 120 天滞后近似，会在多少条记录上提前看到实际披露日之后才公开的数据？真实披露日与“报告期末 + 120 天”之间的差距中位数是多少天？它把可见性判定、滞后近似比较与字段矩阵分开处理，允许结论是“尚无实际披露日”“未到披露日”或“数据不足”。

## 目标与边界

- 输入是研究者自己整理的披露日期表与财报表；脚本只读本地 CSV，不联网、不拉公告、不取交易所日历，也不核对公告原文。
- 输出是判定结果：每条报告期的可见性、可见依据、PIT 分类、固定滞后日与缺口天数，以及给定 `as_of` 的字段矩阵和汇总。
- 只做机械比较：不预测业绩、不判断“应该披露而未披露”、不推断公告是否延迟的原因。
- 不建模：交易所节假日与交易日历、日内披露时点、更正/补充公告、重述历史、退市与代码变更、报告期与自然年的对齐。
- 实际披露日为空表示“截至数据快照时尚无实际披露日”，不会被当作已披露；只有显式传入 `--allow-scheduled-fallback` 时才按预约披露日做可见性兜底，并单独标注可见依据。
- 固定滞后日严格等于 `报告期末 + lag_days 个自然日`，与仓库回测里的 120 天近似保持一致；正缺口表示近似会把报告提前暴露，负缺口表示近似更保守。
- 示例披露表、财报表与示例输出均为合成数据，只用于验证计算行为，不是真实公告、真实财报或历史业绩。

## 输入定义与口径

- 披露日期表 `--disclosures` 必填列 `code,name,report_period,scheduled_date,actual_date`，列顺序任意、大小写不敏感；`actual_date` 允许为空。
- 财报表 `--fundamentals` 必填列 `code,report_period` 加 `--fields` 指定的字段（缺省 `revenue,net_profit`）。
- `report_period` 是报告期截止日（如 `2023-12-31`），全部日期使用 `YYYY-MM-DD`；两张表必须覆盖相同的 `code + report_period` 组合，缺一边即报错。
- 数值字段必须是有限数（可为负，例如净利润为负）；空值、`NaN`、`inf` 与重复的 `code + report_period` 都会被拒绝。
- 可见性判定：`actual_date` 存在且不晚于 `as_of` → 可见（依据 `actual`）；否则不可见。传入 `--allow-scheduled-fallback` 时，`actual_date` 为空且 `scheduled_date` 不晚于 `as_of` → 可见（依据 `scheduled-fallback`），其余仍不可见。
- PIT 分类（只对存在实际披露日的行）：`lag_gap_days = actual_date − fixed_lag_date`；大于 0 记为 `look-ahead`（固定滞后近似会提前看到数据），小于等于 0 记为 `conservative`（近似更保守）；无实际披露日记为 `unresolved`。
- 汇总的中位缺口只统计存在实际披露日的行，单位为自然日。

## 可复现的本地脚本

```bash
python scripts/disclosure_pit.py \
  --disclosures references/example-disclosures.csv \
  --fundamentals references/example-fundamentals.csv \
  --as-of 2024-05-01 --lag-days 120 \
  --out output/pit.json
```

从本 Skill 目录运行，结果写入 `output/pit.json`。`--disclosures`、`--fundamentals`、`--as-of`、`--out` 必填；`--lag-days` 缺省 120 且必须为非负整数；`--fields` 缺省 `revenue,net_profit`；`--allow-scheduled-fallback` 缺省关闭。`--out` 以新文件创建，目标已存在则报错退出、不覆盖；父目录不存在时自动创建。成功时向 stdout 打印一行英文摘要并以 0 退出；任何输入、校验或读写错误向 stderr 打印 `ERROR: <message>`、以 2 退出，且不留下输出文件。字段与错误行为见[输入与输出契约](references/data-contract.md)，手算示例见[测算方法](references/method.md)。

## 输出与限制

- JSON 顶层包含 `schema_version`（固定 `1`）、`generated_at_utc`、`parameters`、`source_sha256`、`rows`、`matrix`、`summary`、`scope`、`limitations`。
- `rows` 每项含 `code`、`name`、`report_period`、`scheduled_date`、`actual_disclosure_date`、`fixed_lag_date`、`lag_gap_days`、`visible`、`visibility_basis`、`status`、`pit_classification`、`fields`；`status` 取 `visible`、`visible-scheduled-fallback`、`pending-disclosure`、`no-actual-date`。
- `matrix` 按代码分组列出各报告期的可见性与字段值（不可见时字段为 `null`），对应“给定 as_of 的当日可见字段矩阵”。
- `summary` 含 `total_rows`、`visible_rows`、`pending_rows`、`unresolved_rows`、`look_ahead_violations`、`conservative_rows`、`median_lag_gap_days`、`min_lag_gap_days`、`max_lag_gap_days`、`median_abs_lag_gap_days`、`fields_exposed`；无实际披露日时缺口与中位数为 `null`。
- 可见矩阵只说明“按输入表判断，当时是否已经披露”，不说明字段口径是否可比、是否经过审计或是否存在更正公告。
- 固定滞后近似只是本仓库回测的既有近似，不是行业标准；缺口分布不能外推为真实市场的披露规律。
- 不把重建结果、违规条数或中位差当作投资信号、业绩证明或对发行人的评价；示例数据为合成数据。
- 交付时同时给出输入快照、`as_of`、`lag_days`、字段列表、缺失实际披露日的条数与限制，不能只给一个违规数字。

## 风险与表达边界

- PIT 违规条数衡量的是“用固定滞后近似代替真实披露日”这一具体错误，不是对回测整体有效性的证明；即使违规为 0，也不能说明数据无前视偏差。
- 真实披露日与预约日可能变更、公告可能更正或补充，本方法不判断哪一天“应当”披露。
- 中位缺口只反映本次输入的行；样本选择、报告期覆盖与股票池都会改变读数。
