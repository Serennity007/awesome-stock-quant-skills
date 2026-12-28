# Issue #5「代码水平堪忧」逐条核对

核对日期：2026-12-28。基线为合并前的 `main`（`57fe95d`）；本文件所有数字均由仓库内脚本或命令实测，不用估算替代。范围以 issue #5 点名的 `screen.py`、`reports/`、README、达利欧全天候配置为主。

## 1. `reports/` 有大量逐日 CSV

实测（2026-12-28）：`reports/*.csv` 共 **123** 个（2026-08-26 至 2026-12-27），合计 **388,021 字节**（约 379 KiB），另有 **64** 个 `.meta.json` 侧车（2026-10-25 起）。issue 正文写的 139 是当时数量，现在不是。

处置：**保留，不是缺陷**。这些文件是 `daily-report` 对同一批 20 只代表股的连续观察快照，用来核对取数失败、字段缺口和口径变化，不是行情分发或收益记录。删除会破坏 `latest.md`、`reports/paper/` 冻结输入与文档日期引用。`reports/README.md` 已说明生成方式与不回溯改写规则；本轮补充了文件数量、体量与字段世代表。

## 2. 评分「魔数」、无归一化与 action 逻辑位置

已修（本轮）：`my-skills/buffett-value-investing/scripts/screen.py` 把原来的内联数字提成命名常量（`SCORING_VERSION`、`ROE_GOOD/EXCELLENT`、`GROSS_MEAN_*`、`DEBT_*`、`CASHFLOW_POINTS_PER_YEAR`、`PE_*`、`PB_*`、`REVIEW_*`，见文件第 37–54 行），并把打分拆成 `score_roe`、`score_gross_margin`、`score_debt_ratio`、`score_cashflow`、`score_valuation`、`decision_for` 六个纯函数（第 156–213 行）。行为保持不变；`SCORING_VERSION = "2026-12-28"` 写入 `.meta.json`，以后改规则可追溯。`tests/test_buffett_data.py` 新增 2 项：权重上限合计 100，以及 15% ROE、40% 负债率、65% 负债率、PE/PB 0.3/0.5、70/50 判定线、`needs_data` 优先等边界。

未改的部分与理由：

- 这套 100 分是**规则清单**（ROE 30 + 毛利 20 + 负债 15 + 现金流 20 + 估值 15），不是统计因子；做 z-score/分位数归一化会把它变成另一套评分，需要重新验证历史样本，不能为了“看起来像模型”而改。
- `decision` 字段（`review_moat/review_weakness/below_threshold/needs_data`）保留在脚本里，是因为它是确定性的规则映射，不是外部的“动作触发”。工作流只负责运行脚本并提交 `reports/`；是否因分数采取行动由使用者判断。防“假触发”的检查在测试（当前 15 项 buffett 测试）与 CI 里，且日报质量闸门会在全部 partial 时非零退出（见 `docs/validation.md` 2026-11-30 节）。
- 权重的经验性（没有统计拟合）仍是已知局限，不声称是“科学最优”。

## 3. `README.md` 与 `README.en.md` 重复

实测：`README.en.md` 为 **9 行 / 582 字节**的兼容跳转页，正文只指向 `README.md`；英文正文只在 `README.md`（176 行 / 15,374 字节）维护，中文、日文各自一份。`scripts/validate_repository.py` 会检查四份 README 的 `<!-- inventory -->` 标记与本地链接。该问题在 2026-11-24 已修复，本轮未发现新的英文重复正文。

## 4. 达利欧全天候同时配置黄金与商品

`my-skills/dalio-all-weather/scripts/allocation.py` 的 `DEFAULT_ASSETS`（第 43–49 行）把两者作为独立资产分别拉取、分别计算收益/波动/相关性/权重：

- `sh518880` 黄金 ETF，`category="黄金"`，`fetch_type="etf"`；
- `中证商品期货指数`，`category="商品"`，`fetch_type="commodity"`。

两者不是同一暴露的重复：黄金 ETF 跟踪金价，主要受实际利率、美元与避险需求影响；中证商品期货指数是能源、工业品、农产品等一篮子商品，受供需周期与库存影响更大。脚本对每类资产单独给权重，并在输出里给相关性矩阵；风险平价权重会随样本期变化。它们在“通胀”象限里可能同向，但相关性和波动并不相同，所以保留两个代理。本轮在 `my-skills/dalio-all-weather/SKILL.md` 增补“黄金与商品为何分开”小节，写清代理代码、类别与用途；不改配置算法。

## 5. 拉取的 CSV 格式不统一且都能从 akshare 获得

实测 `reports/*.csv` 的表头只有 **3 个世代**：

| 世代 | 文件数 | 日期范围 | 列数 | 变化 |
|---|---:|---|---:|---|
| 第 1 代 | 29 | 2026-08-26 至 2026-09-23 | 13 | 基础字段 |
| 第 2 代 | 30 | 2026-09-24 至 2026-10-24 | 14 | 增加 `data_years` |
| 第 3 代 | 64 | 2026-10-25 至 2026-12-27 | 23 | 增加 `gross_years`、`cashflow_data_years`、`score_status`、`decision`、`data_issues`、`financial_periods`、`valuation_date`、`valuation_history_start`、`valuation_observations` |

只有 2 个切换点，且 2026-10-25 以来 64 个文件保持 23 列稳定。`reports/README.md` 本轮新增了这张世代表；历史文件按既有政策不回溯改写。确实可以重新从 AKShare 拉数，但提交快照的目的不是分发数据，而是保留“当时看到了什么/缺了什么”的可审计证据；`.meta.json` 记录 AKShare 版本、股票池与成功/失败/partial 计数。完整的字段分布与日期回溯仍留给队列第 10 项，不在本轮冒充全部完成。

## 6. `try/except` 太多、重复与低内聚

实测（只统计 `my-skills/**/*.py`）：40 个 Skill 内 Python 文件中有 **27** 个各自定义 `_retry_call`；`except` 子句合计 372 个。重复确实存在，属于技术债，不回避。

以被点名的 `screen.py` 为例，9 处 `except` 可分为：Windows 控制台编码兜底 1、可选导入 akshare 1、重试循环 1、网络错误包装 1、`inspect.signature` 兼容 1、报表/估值缺失返回空或 `None` 2、股票池与单股异常汇总 2（行号 27、32、63、75、97、108、146、294、328）。这些不是把错误吞掉：单股失败计数进 `failed`，全失败非零退出；日报层再有 `complete=0` / partial >50% 的硬闸门。真正危险的是 `annual_report()` 把报表异常转成空表（第 108 行附近），这正是 #12 的根因；本轮不改变它的单股容错语义，但已有回归测试与质量闸门阻止它再“静默变绿”。

未做全仓重构的理由：每个 `my-skills/<name>/` 按 `SKILL.md` + `scripts/` 独立安装/复制，把 `_retry_call` 抽到技能目录之外的公共模块会让单技能复制后无法运行；而复制 27 份的代价是重复，不是错误。若要做公共层，需要先决定打包与安装契约，属于单独议题；本轮只做被点名脚本的阈值命名与边界测试，其余登记为技术债。

## 关于「资料重合」

`my-skills/` 为 MIT 原创实现；`skills/` 为带 `SOURCE.md` 与上游许可证的第三方快照（16 个来源目录、225 份 `SKILL.md`），`LICENSE` 与 `docs/NOTICE.md` 区分两者。若指出具体未署名文件，可按路径逐项核对；本轮没有发现可定位的未署名转载。

## 本轮代码与验证

- 代码：`screen.py` 命名常量与纯函数拆分、`SCORING_VERSION` 写入 manifest；新增 2 项边界/权重测试；`tests/test_buffett_data.py` 由 13 项增至 15 项。
- 文档：本文件、`reports/README.md` 的体量与世代表、`dalio-all-weather/SKILL.md` 的黄金/商品说明、`buffett-value-investing/references/scoring_rules.md` 的版本与常量说明。
- 验证：`python scripts/validate_repository.py` PASS（38 原创 / 16 来源 / 225 第三方）；`python -m unittest discover -s tests` 为 **204 项通过**（此前 202 项，加 2 项）；`screen.py` 的 600519 单股实跑在 2026-11-30 已验证 total=96，本次重构不改变阈值与比较符，15 项 buffett 测试全过。
