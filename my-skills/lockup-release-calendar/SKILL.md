---
name: lockup-release-calendar
description: "A 股限售解禁与减持事件日历：读取本地整理的解禁事件表与日收盘价表，按未来 90 天解禁市值占流通市值比排序，并在历史解禁日前后 T-5 至 T+20 个交易行窗口上计算相对基准的超额收益中位数与胜率。适用于供给冲击排查、事件窗口复核与样本期记录；不联网、不拉公告、不预测减持行为，也不把排序或胜率当投资信号、交易建议或业绩证明。"
license: MIT
metadata:
  author: Serennity007
---

# 我的限售解禁与减持事件日历方法

这套方法只回答两个由本地输入决定的机械问题：给定一个 `as_of` 日期，未来 90 个自然日内哪些限售解禁事件的“解禁市值 / 流通市值”最高？对已经发生的解禁事件，解禁日前后 T-5 至 T+20 个交易行窗口里，个股相对基准的超额收益中位数和胜率是多少？它把“未来排序”与“历史窗口统计”分开，允许历史样本不足、价格窗口不完整或基准缺日，并把样本期与幸存者偏差写进输出。

## 目标与边界

- 输入是研究者自己整理的解禁事件表与日收盘价表；脚本只读本地 CSV，不联网、不拉公告、不取交易所日历，也不核对解禁公告原文。
- 输出是排好序的未来解禁日历、历史事件窗口记录、跳过原因与汇总统计；不生成买卖信号、目标价或收益预测。
- 日历中的“解禁市值”是 `unlock_shares × close_price` 的价格快照口径，不等于实际会卖出的金额，也不等于减持规模。
- 事件窗口使用价格表中实际存在的交易行，不使用交易所交易日历；停牌、缺价与退市不补、不插值。
- 收益是收盘价到收盘价的价格收益，未扣股息、交易成本、冲击成本，也未建模盘中时点。
- 只出现输入表里的代码；已退市、停牌或未被收录的样本不在表中，因此中位数与胜率带有幸存者偏差。
- 示例事件表、价格表与示例输出全部是合成数据，只用于验证计算行为，不是真实公告、真实行情或历史业绩。

## 输入定义与口径

- 解禁事件表 `--events` 必填列 `code,name,release_date,unlock_shares,float_shares,price_date,close_price`，列顺序任意、列名大小写不敏感。
- 价格表 `--prices` 必填列 `date,code,close`；必须包含 `--benchmark` 指定的基准代码，缺省为 `BENCHMARK`。
- `code` 为六位 ASCII 数字；`release_date`、`price_date`、`date` 使用 `YYYY-MM-DD`；`price_date` 不得晚于 `as_of`。
- `unlock_shares`、`float_shares`、`close_price` 必须是正的有限数；空值、零、负数、`NaN`、`inf` 与重复的 `code + release_date` 都会被拒绝。
- 未来日历：`0 < release_date − as_of <= horizon_days`（缺省 90 个自然日），按 `unlock_shares / float_shares` 降序、代码升序排名。
- 历史事件：`release_date <= as_of` 的事件进入事件研究；事件日取价格表中第一个 `date >= release_date` 的交易行。
- 事件窗口：入场为事件日前 `pre_days`（缺省 5）个交易行，出场为事件日后 `post_days`（缺省 20）个交易行；两者都必须存在于同一代码的价格序列中。
- 超额收益 = 个股窗口收益 − 基准在相同入场/出场日期的窗口收益；胜率按 `超额收益 > 0` 计，等于 0 不算胜。

## 可复现的本地脚本

```bash
python scripts/lockup_calendar.py \
  --events references/example-unlocks.csv \
  --prices references/example-prices.csv \
  --as-of 2026-01-31 \
  --out output/lockup.json
```

从本 Skill 目录运行，结果写入 `output/lockup.json`。`--events`、`--prices`、`--as-of`、`--out` 必填；`--horizon-days` 缺省 90 且必须为正整数；`--pre-days` 缺省 5、`--post-days` 缺省 20，二者必须非负且不能同时为 0；`--benchmark` 缺省 `BENCHMARK`。`--out` 以新文件创建，目标已存在则报错退出、不覆盖；父目录不存在时自动创建。成功时向 stdout 打印一行英文摘要并以 0 退出；任何输入、校验或读写错误向 stderr 打印 `ERROR: <message>`、以 2 退出，且不留下输出文件。字段与错误行为见[输入与输出契约](references/data-contract.md)，手算示例见[测算方法](references/method.md)。

## 输出与限制

- JSON 顶层包含 `schema_version`（固定 `1`）、`generated_at_utc`、`parameters`、`source_sha256`、`calendar`、`calendar_summary`、`event_study`、`scope`、`limitations`。
- `calendar` 每项含排名、代码、名称、解禁日、距今天数、解禁股数、流通股数、价格日期、收盘价、解禁市值、流通市值与解禁占比；排序只看占比，不看市值绝对值。
- `event_study.events` 每项含事件日、入场/出场日期与收盘价、个股收益、基准收益与超额收益；`event_study.skipped` 记录缺价格行、窗口不足或基准缺日的事件及原因。
- `event_study.summary` 含历史事件数、已评估数、跳过数、胜场数、胜率、超额收益中位数/均值、样本起止日期、窗口参数与基准代码；没有可评估事件时统计量为 `null`，脚本仍成功退出。
- 输入价格表与事件表都会被哈希进 `source_sha256`；示例输出的哈希对应合成 fixture 的字节内容。
- 解禁占比只反映本次输入的事件表与价格快照，不说明原始股东是否减持、减持计划是否已公告，也不说明解禁股是否已质押或受限。
- 事件窗口统计是样本内的描述，不是对解禁效应的因果估计；样本期、基准选择、幸存者偏差与市场环境都会改变读数。
- 不把排序、胜率或超额收益中位数当作投资信号、业绩证明或对发行人的评价；示例数据为合成数据。

## 风险与表达边界

- 解禁不等于减持，减持也不等于立即卖出；本方法不推断股东行为，只记录事件与价格窗口。
- 未来日历使用 `price_date` 收盘价快照，价格可能已经过时；使用者必须同时报告价格日期。
- 事件窗口的交易日以本地价格表为准，缺行会让窗口偏移或跳过；不能把跳过的事件当作“没有影响”。
- 胜率与中位数只针对本次输入的历史事件集合；样本量很小时不应外推为市场规律。
