# 验证范围与复现证据

核心与真实数据记录日期：2026-10-24；默认版本与上手回归更新：2026-10-25；期货/期权工具与维护轮：2026-11-24；可转债测算：2026-11-25；日报质量闸门修复：2026-11-30；披露时点 PIT 重建：2026-12-05；限售解禁事件日历：2026-12-07；上游巡检已知失效源处理：2026-12-12；因子 IC 衰减诊断：2026-12-14；日报计划日期、缺口告警与缺日快照恢复：2026-12-19；演示依赖 semver 安全更新：2026-12-19；README 计数与证伪索引同步：2026-12-19；证伪候选队列补充：2026-12-19；可转债强赎条款差异与下修重算：2026-12-21；issue #5 代码质量逐条核对：2026-12-28。不能把文件数量、测试数量、历史选股分数解释为投资表现。

## 2026-12-28：issue #5 逐条核对与 screen.py 评分常量

- 对应 issue #5 的 6 点批评，新增 [代码质量逐条核对](code-quality-audit.md)，并在 issue #5 发布逐条回应评论。实测：`reports/*.csv` 为 123 个 / 388,021 字节（另有 64 个 `.meta.json`）；历史 CSV 表头只有 3 个世代（13/14/23 列，切换点 2026-09-24 与 2026-10-25）；`README.en.md` 为 9 行 / 582 字节跳转页；Skill 内 40 个 Python 文件中有 27 个各自定义 `_retry_call`、`except` 子句合计 372 个。
- 代码修复：`my-skills/buffett-value-investing/scripts/screen.py` 把内联评分数字提为命名常量（`SCORING_VERSION = "2026-12-28"`、ROE/毛利/负债/现金流/PE/PB/判定线常量），拆出 `score_roe`、`score_gross_margin`、`score_debt_ratio`、`score_cashflow`、`score_valuation`、`decision_for` 纯函数；`scoring_version` 写入 `.meta.json`。阈值与比较符未变，原有 15 项 buffett 测试中的 13 项继续通过；新增 2 项（满分 100 校验；15% ROE、40%/65% 负债率、PE/PB 0.3/0.5、70/50 判定线与 `needs_data` 优先）→ `tests/test_buffett_data.py` 13→15 项。
- 文档同步：`reports/README.md` 增补体量与 3 代字段表；`my-skills/dalio-all-weather/SKILL.md` 增补“黄金与商品为何分开”（`sh518880` 与中证商品期货指数为独立代理）；`buffett-value-investing/references/scoring_rules.md` 增补版本与命名阈值表；`docs/code-quality-audit.md` 记录 6 点逐条证据、已修项与未改理由。
- 验证数字：`python scripts/validate_repository.py` PASS（38 原创、16 来源快照、225 vendored `SKILL.md`）；`python -m unittest discover -s tests` 为 **204 项通过**（此前 202 项，加 2 项评分边界）。
- 边界：没有做全仓 `_retry_call` 抽取或评分模型归一化；前者受“每个 Skill 独立复制安装”的打包契约约束，后者会把规则清单变成另一套需重验的评分。`reports/` 字段取值分布回溯仍是队列第 10 项，本轮只给出表头世代与体量。

## 2026-12-21：可转债强赎条款差异与下修重算

- 扩写 `convertible-bond-premium`（非新增 Skill）：新增可选 `--clauses-csv` 与 `--reset-csv`，在原有单条款 `trigger` 之外输出 `clause_comparison`、`clause_summary` 与 `reset_scenarios`。原创 Skill 仍为 38、Python 脚本仍为 40；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **202 项通过**：此前 192 项，加可转债条款与下修 10 项。覆盖同一 `CB004` 正股序列在 `window-30-15`（30/30 达标 → triggered）、`tight-20-10`（20/20 → triggered）、`reset-aware-30-15`（`since-reset`，下修后仅 15 行 → insufficient-history）三种条款下的对比；下修前后溢价率 −0.1333333333 → −0.3066666667（变化 −0.1733333333、下修降幅 20%）；紧凑 10 行序列的 `window`/`since-reset` 差异与无下修时回退；条款/下修表的重复、非法枚举、非法日期与缺列拒绝。
- 方法：`since-reset` 只统计 `date >= reset_date` 的最近 `trigger_window` 行；`date >= reset_date` 的阈值改用 `trigger_ratio × new_conv_price`；下修重算保持 `price` 与 `stock_price` 不变，仅把 `conv_price` 从旧值换成新值。`rows[].trigger` 仍按输入 `conv_price` 的旧口径（示例 `count=16`、`triggered`），下修后的条款结论以 `clause_comparison` 为准。
- 边界：条款表、下修日与新转股价均为合成/用户输入，不核对募集说明书、公告或法律适用；下修重算不模拟正股反应、转股稀释、信用重定价或时间价值；示例数据不是真实行情或历史业绩。

## 2026-12-19：日报按计划日期落盘、缺口告警与恢复

- 问题（Issue #23）：`daily_report.py` 用运行完成时的北京日期命名；cron 计划 01:00Z 的运行延迟到 16:00Z 之后才提交时写成次日，造成 `2026-12-11`、`2026-12-15` 缺失，次日却出现两次写入，Actions 仍为绿。
- 修复：`resolve_report_date()` 对定时触发取最近一次不晚于当前时刻的 `01:00Z` 计划点再转北京日期；`workflow_dispatch` 无参数取北京当天，可选 `report_date` 经 `REPORT_DATE` 显式指定；非法日期或非 `0 1 * * *` 的 cron 非零退出。`add_gap_notice()` 在 `latest.md` 标题下列出此前 14 天缺失的 CSV。工作流新增 `report_date` 输入并传入 `DAILY_REPORT_SCHEDULE`。
- 验证数字：本地 `unittest` **191 项通过**（此前 187 项，新增 4 项：计划日期延迟样例 `2026-12-15T19:58:51Z → 2026-12-15`、`2026-12-11T16:01:48Z → 2026-12-11`、正常与提前时刻、手动默认/显式日期/5 种非法输入/非预期 cron、缺口列表与标题下告警、`REPORT_DATE=2026-12-11` 主流程写对应 CSV/模拟冻结/告警）；`validate_repository.py` PASS（38 原创、16 来源快照、225 vendored `SKILL.md`）。
- 恢复证据：`reports/2026-12-11.csv` 与侧车逐字节取自 `72052c7` 的 `reports/2026-12-12.*` 首次版本，生成时间 `2026-12-11T16:07:06Z`，CSV SHA-256 `1266d67a452ccad2…`；`reports/2026-12-15.csv` 与侧车取自 `e14b2c7` 的 `reports/2026-12-16.*` 首次版本，生成时间 `2026-12-15T20:02:45Z`，SHA-256 `6ce6680ded95f8bd…`。两者分别是 `reports/paper/2026-12-12/screen.csv`、`reports/paper/2026-12-16/screen.csv` 的原始输入；原日期上的后续快照与模拟冻结目录不改写。
- 边界：本地测试覆盖日期解析、告警与手动日期主流程；真实 cron 延迟场景的线上生效要等下一次 Actions 定时运行验证。`2026-10-01` 的更早缺口未补造；既有两份冻结模拟记录的标签仍是原完成日期，未重签或迁移。

## 2026-12-19：Remotion 演示依赖 semver 安全更新

- 问题（Issue #24）：`skills/cruisekkk__trading-ledger/demo` 的 `semver 7.5.3` 落在受影响范围 `>=7.0.0 <7.8.6`；`@remotion/cli`、`@remotion/studio`、`@remotion/studio-server` 的清单精确锁定 7.5.3，Dependabot 的修复路径因会降级 `@remotion/cli` 到 2.6.8 而被拒绝（运行 `49890610079` 失败，无 PR）。升级到最新 4.0.550 后三处清单仍锁 7.5.3，因此必须 override。
- 修复：`@remotion/cli` 升到 `^4.0.550`；`package.json` 的 `overrides` 只对上述三个 Remotion 包强制 `semver: 7.8.6`；`package-lock.json` 重新解析，移除受影响的 7.5.3 实例。没有采用会干预其它工具链旧主版本的全局 semver 覆盖，也没有用忽略告警掩盖问题。
- 验证数字：`npm ci --no-audit --no-fund` 退出 0（241 packages）；`npm ls semver --all` 所有实例为 `7.8.6`；`npm audit --omit=dev` 为 **0 vulnerabilities**、退出 0；`npm run render:web` 退出 0，`out/demo-web.gif` **1,622,199 字节**；`npm run render:terminal` 退出 0，`out/demo-terminal.gif` **261,134 字节**；`npm ls --all` 无 invalid/missing；Remotion 各包版本统一 `4.0.550`。
- 回归保护：新增 `tests/test_demo_dependencies.py` 1 项离线测试，校验三处 override、CLI 版本、锁内每个 semver 实例避开 `<5.7.3` / `>=6.0.0 <6.3.2` / `>=7.0.0 <7.8.6` 且根实例为 7.8.6、Remotion 包同一版本。完整本地测试由 191 增至 **192 项通过**，`validate_repository.py` PASS（38/16/225）。
- 边界：渲染实测在本机 Node 24.18.0 / npm 11.16.0 与 Windows 完成；`quality` CI 只跑 Python 离线检查，不安装 npm 依赖，不替代多平台渲染矩阵。`out/` 与 `node_modules/` 不入库；GitHub Dependabot 告警是否关闭以合并后的平台重评为准。

## 2026-12-19：README 计数与证伪索引同步

- 仓库元数据：2026-12-19 查询 GitHub API 为 **52 Stars / 10 Forks**；英文、中文、日文正文 README 的日期快照由「51 Stars / 10 Forks（2026-12-13）」更新为「52 / 10（2026-12-19）」。Fork 数未变，Stars 差 1 属快照过期，不是代码或数据异常。
- 测试计数：合并 #25（日报计划日期修复）与 #26（Remotion semver 覆写）后，实际运行 `python -m unittest discover -s tests` 为 **192 项通过**（38.400 秒，exit 0）；三份正文 README 中「187 项 / 2026-12-14」的当前计数断言与 `docs/quickstart.md` 同步为 **192 项 / 2026-12-19**。历史验证章节保留当日记录，不改写过去的 187 项。
- 证伪索引：三份 `falsification/README*.md` 原先停在 2026-12-13 的「13 条主张、9 个轮次文件、11 REFUTED / 2 AMBIGUOUS」，遗漏已合并的 F-014（2026-12-15，`AMBIGUOUS`）与 F-015（2026-12-18，`REFUTED`）。现更新为 **15 条已判定主张、11 个轮次文件（第 1、3–12 轮）、12 条 `REFUTED`、3 条 `AMBIGUOUS`**，并补上第 11、12 轮索引与两条主张总览；原有轮次原文与判定均未改动。同日随后另登记 3 条 `OPEN` 候选，见下节。
- 同步证据：`python scripts/validate_repository.py` PASS（38 原创、16 来源快照、225 vendored `SKILL.md`）；三份正文 README 的 inventory 标记仍为 `originals=38 mirrors=16 vendored=225`，与目录实际一致。
- 边界：Stars/Forks 是有日期的观测值，以后变化应再次更新；本轮只修索引与当前计数，不重写历史轮次或把证伪结论写成市场预测。

## 2026-12-19：证伪候选队列补充（F-016–F-018）

- 背景：F-015 收尾时 `claims.md` 已无 `OPEN` 主张，下一轮（周二/周五 21:00）若继续需临场新登记。为保持「先登记、后计算」的队列，本轮在 `claims.md` 追加 3 条候选，只登记不计算，状态全部为 `OPEN`。
- **F-016（最小方差/风险平价）**：主张是「历史样本协方差估计的最小方差或风险平价权重能稳定把 A 股等权组合年化波动降到显著更低并接近零风险」，直接承接 F-015 的后续问题。检验：30 只 A 股 2018–2026 日收益，滚动 252 日估协方差，仅做多、权重和为 1，对照等权与风险平价；主指标为样本外年化波动中位差、bootstrap 95% CI 与相对 σ̄√ρ̄ 的位置，阈值先登记。
- **F-017（杠杆收益可线性放大）**：主张是「日再平衡维持 2 倍杠杆的长期年化约等于无杠杆的 2 倍，波动拖累可忽略」。检验：`r_t^L = 2·r_t − r_f/252`，按复利比较 `CAGR_L` 与 `2×CAGR_unlev`，覆盖多组 μ、σ 的合成 GBM 与 A 股宽基历史，拆分波动拖累与融资成本；阈值先登记。
- **F-018（夏普可加权平均）**：主张是「组合夏普等于成分资产夏普的加权平均，因此加入更高夏普的资产一定提高组合夏普」。检验：两资产闭式夏普对照 `w·S1 + (1−w)·S2`，扫描相关系数 ρ∈{−0.5,0,0.5,1} 与波动比，给反例与成立条件，再用合成收益序列交叉复核。
- 验证：三份 `falsification/README*.md` 已同步为「15 条已判定主张 + 3 条 `OPEN` 候选 F-016–F-018，无 `BLOCKED`」，并在主张总览追加三行；`validate_repository.py` PASS（38/16/225），完整测试仍为 **192 项通过**（本次只改 Markdown，未新增可执行逻辑）。
- 边界：`OPEN` 只表示已登记待检验，不代表主张为真；判定规则与阈值必须在下一轮计算前写入轮次文件，一轮仍只推进一条，不预写任何结论。

## 2026-12-14：因子 IC 与分层衰减诊断

- 新增 1 个原创 Skill：`factor-ic-decay`。原创 Skill 37→38，Skill 内 Python 脚本 39→40；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **187 项通过**：此前 173 项，加因子 IC 衰减 14 项。覆盖逐期 Rank IC（0.951515/0.854545/0.745455/0.503030/0.527273）、IC 均值 0.716364、样本标准差 0.197802、ICIR 3.621612、Newey-West t（lag 3 为 8.086639，lag 2 为 7.437311）、五分层年化 [23.872053%, 28.324300%, 85.840538%, 105.823141%, 127.758005%]、层单调性 1.0、顶层减底层 103.885952pp、顶层换手 0.125、IC 自相关 0.451408 与半衰期 0.871463 期、月度 IC CSV、`too_few_names` / `degenerate_ic` 跳过、lag 截断、输入 SHA-256、双输出防覆盖与失败不留文件。
- 方法：每期对因子值与下一期收益做 Spearman 秩相关；按因子升序切五层等权；`年化 = (1 + 平均期收益) ** periods_per_year − 1`；Newey-West 用 Bartlett 核；半衰期为 IC 一阶自相关换算。示例为合成数据：6 个因子日期、10 只代码、5 个持有期，`--periods-per-year 12`、`--nw-lag 3`。
- 边界：只读本地 CSV，不核对因子构造、财报口径、复权、停牌或成分变更；IC 与分层是样本内描述，不构成因果效应、可交易 alpha 或收益预测；样本只含输入代码，带幸存者偏差；示例年化与 ICIR 偏高，仅用于验证计算行为。
- 与现有 Skill 的关系：不改变 `simons-factor-quant` 的打分或 `framework-backtest` 的持仓逻辑；`task-routing.md` 新增“判断因子是否失效”路由，交付时必须同时报告因子定义、样本期、日期频率、分层方式、`periods_per_year`、Newey-West lag 与跳过期数。

## 2026-12-12：上游巡检不再把已知失效源计为失败

- 问题：镜像 `AlexLiu0130/ibkr-options-assistant` 的上游在收录后被删除或转私有（HTTP 404），`scripts/check_upstreams.py` 把任何 404 都记成抓取故障并返回 1，`upstream-watch` 自 2026-12-07 起每周一固定变红，红色状态会掩盖真正的新异常（Issue #17）。
- 修复：`SOURCE.md` 新增可选记录 `- 上游状态: gone (HTTP 404 since 2026-12-07)`；脚本把带标记来源的 404 记为 `status=gone`、`upstream-gone`，在报告「已知失效源 / Known gone upstreams」单独分组，不计入取数错误、退出码 0。未标记的 404 与其它网络/解析错误仍为 `error` 并返回 1；标记来源恢复可访问时返回成功并加 `upstream-recovered`，提示复核标记。
- 验证数字：`python scripts/validate_repository.py` 通过（37 个原创 skill、16 个来源快照、225 份第三方 `SKILL.md`）；`python -m unittest discover -s tests` 为 **173 项通过**（此前 168 项，新增 5 项：已知失效源 404 单列、未标记 404 仍报错、来源恢复提示、`SOURCE.md` 标记解析、报告分组与退出码）。真实巡检在本机用 GitHub token 运行：16 个来源、1 个已知失效源、0 个取数错误、退出码 0，报告在「已知失效源」列出该源并注明 2026-12-07。
- 边界：只豁免「已标记的 404」一种情况；其它 HTTP 错误、超时、PyPI 查询失败与未标记 404 仍然非零退出。镜像文件未删除也未替换，报告如实写明来源无法再核对；周巡检的线上回归以 Actions run 为准。

## 2026-12-07：限售解禁与减持事件日历

- 新增 1 个原创 Skill：`lockup-release-calendar`。原创 Skill 36→37，Skill 内 Python 脚本 38→39；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **168 项通过**：此前 154 项，加解禁事件日历 14 项。覆盖未来 90 天解禁占比排序（25.0% 与 10.0% 两行）、解禁市值与流通市值手算、T-5/T+20 交易行窗口、三行超额收益 +10.0/−8.0/+9.0pp、中位数 +9.0pp、均值 +3.666667pp、胜率 66.666667%、as_of 移动后的日历变化、horizon 排除、基准缺日/价格窗口不足/无价格行/as_of 之后窗口四种跳过原因、`price_date > as_of` 拒绝、输入 SHA-256、`--out` 防覆盖与失败不留文件。
- 方法：`解禁占比 = unlock_shares / float_shares`；`解禁市值 = unlock_shares × close_price`；历史窗口取事件日前 5 个、后 20 个价格行，`超额收益 = 个股窗口收益 − 基准同窗口收益`。示例为合成数据：5 个事件、3 个历史窗口、2 个未来事件，`--as-of 2026-01-31`。
- 边界：只读本地 CSV，不拉公告、不核对解禁公告原文、不判断股东是否减持；事件窗口按价格表行偏移，未建模交易日历、停牌、复权、分红、交易成本与冲击成本；样本只含输入代码，中位数与胜率受幸存者偏差影响，不代表因果效应或市场规律。
- 与现有 Skill 的关系：不改变回测或因子实现；`task-routing.md` 新增“排查解禁与减持供给冲击”路由，交付时必须同时报告 `as_of`、`price_date`、样本期、基准与跳过事件数。

## 2026-12-05：财报披露时点 PIT 重建

- 新增 1 个原创 Skill：`disclosure-pit-rebuild`。原创 Skill 35→36，Skill 内 Python 脚本 37→38；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **154 项通过**：此前 141 项，加披露时点 PIT 重建 13 项。覆盖 as_of 可见性四态、`--allow-scheduled-fallback` 兜底、固定滞后日与缺口天数（示例 −95/−92/−9/+11 天）、`look-ahead` 与 `conservative` 分类、中位缺口 −50.5 天与绝对值中位 51.5 天、字段矩阵与不可见字段为 null、输入 SHA-256、两表配对校验、重复/非法日期/非有限数拒绝、`--out` 防覆盖与失败不留文件。
- 方法：`G = 实际披露日 − (报告期末 + lag_days)`；`G > 0` 记为 `look-ahead`（固定滞后近似会在实际披露前暴露数据），`G <= 0` 记为 `conservative`，无实际披露日记为 `unresolved`。示例为合成数据：3 只代码、2 个报告期、6 行，`--as-of 2024-05-01`、`--lag-days 120`。
- 边界：只读本地 CSV，不拉公告、不核对公告原文、不建模交易日历与更正公告；中位缺口与违规条数只是本次输入上的读数，不是市场统计或回测有效性证明。
- 与 `framework-backtest` 的关系：不改变回测实现，只把“报告期末 + 120 天”近似与真实披露日的差量化成前视偏差审计记录。

## 2026-11-30：日报质量闸门与 AKShare 1.20.52+ 兼容

- 根因：AKShare 1.20.52 起把 `stock_financial_report_sina` 的参数从 `stock=`/`symbol=` 改为 `symbol=`/`indicator=`，传旧关键字直接抛错。`screen.py` 的 `annual_report()` 把该异常吞成空表，导致毛利率与现金流历史全部为空，20 只股票从 2026-11-15 起全部 `partial`；`daily_report.py` 只把“非零退出或没有 CSV”当失败，所以工作流继续以 0 退出并提交快照。
- 修复：`screen.py` 新增 `report_frame()`，读取可调用签名后在新旧两套关键字之间分派；`daily_report.py` 新增 `enforce_quality()`，`complete=0` 或 `partial` 占比超过 50% 时在写报告和冻结模拟记录之前抛错并返回 1。`daily-report.yml` 的提交步骤加 `if: success()`，失败运行不再提交。回归测试使用新 AKShare 形状的合成报表（`报告日` + `营业收入`/`营业成本`/`经营活动产生的现金流量净额`）覆盖毛利率与现金流提取。
- 验证数字：`python scripts/validate_repository.py` 通过（35 个原创 skill、16 个来源快照、225 份第三方 `SKILL.md`）；`python -m unittest discover -s tests` 为 **141 项通过**（此前 136 项，新增 5 项：2 项新旧 AKShare 参数分派、1 项新形状财务提取、2 项日报质量闸门）。样本报表手算值：三年毛利率均为 60.0%，正现金流年数 3。
- 真实取数复测：同一 `600519` 在 AKShare **1.20.65** 与旧版 **1.18.96** 下均得到 `total=96`、`gross_years=5`、`cashflow_data_years=5`、`score_status=complete`，毛利率均值 91.7，估值日期 2026-11-27；修复前 1.20.65 下同一代码为 `total=56`、`gross_years=0`、`cashflow_data_years=0`、`partial`。这只证明取数与计算链路恢复，不是收益或选股结论。
- 边界：真实复测只跑了 600519 单只股票，不是完整 20 只的线上定时运行；下一次 `daily-report` 定时任务才是全量检查。历史 `reports/*.csv` 未回溯改写，2026-11-15 至 2026-11-29 的全 partial 快照保留原样。`enforce_quality()` 的阈值是 50%，不是统计意义上的数据质量模型。

## 2026-11-25：可转债溢价与债底测算

- 新增 1 个原创 Skill：`convertible-bond-premium`。原创 Skill 34→35，Skill 内 Python 脚本 36→37；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **136 项通过**：此前 112 项，加可转债测算 24 项。覆盖折价/溢价两侧的转股价值与溢价率、票息时点 `t_k = years_left - (m - k)`、零息与票息两种纯债价值、YTM 闭式解 0.066228 与 4% 往返、强赎计数 16/30、边界等号日、历史不足与无序列的区分、评级贴现曲线覆盖、输入 SHA-256、`--out` 防覆盖与失败不留文件。
- 脚本只用 Python 标准库，只读本地 CSV；示例转债表、正股序列与示例输出均为明确标注的合成数据。本轮未抓取真实转债行情、募集说明书条款或评级报告，未验证真实强赎公告、转股价下修或兑付。
- 票息期数多于剩余年限（任一时点 ≤ 0）时拒绝计算，而不是用负指数折现出更大的现值；该约束已写入 `SKILL.md` 与 `references/data-contract.md`。
- 顺带更正两处第三方来源计数：`atorber__qmt-trading-skill` 的 `skills/` 实为 22 个技能目录（另有 `_shared`），原文写 21；`zubair-trabzada__ai-trading-claude` 实为 15 个 `trade-*` 技能，原文写 16。两处按目录实测更正，并同步 `SOURCE.md` 备注。

## 2026-11-24：期货/期权分析工具与维护轮

- 新增 3 个原创 Skill：`futures-curve-structure`、`futures-options-pricing`、`options-strategy-payoff`。原创 Skill 31→34，Skill 内 Python 脚本 33→36；23 套投资方法参考框架与 16 个第三方来源目录不变。
- 完整本地测试 **112 项通过**：此前 60 项，加曲线结构 13 项、Black-76 定价 17 项、组合损益 22 项。覆盖手算价差与年化、到期过滤与重复拒绝、ATM 参考值 7.9656、平价关系与无套利带、隐含波动率往返、希腊字母有限差分、备兑/跨式/垂直价差/领口/蝶式盈亏平衡与最大盈亏、CLI 防覆盖与越权路径。
- 三个脚本只用 Python 标准库，只读本地 CSV，JSON 输出含 `scope` 与 `limitations`；示例输入全部是明确标注的合成 fixture。本轮未抓取任何期货/期权行情，未验证真实报价、合约乘数、保证金、行权方式（美式/欧式）与交易所规则。
- 组合损益采用 `S>0` 定义域：`S=0` 作为有限边界极限参与候选，只有价格上升方向可以标记 `"unbounded"`；负的期货结算价（如 2020 年 WTI）未建模，已在文档中列明，不能把边界值当成风险下限。
- 维护轮同时完成：本地分支同步 74 个上游提交；合并 Dependabot 对 `skills/cruisekkk__trading-ledger/demo` 依赖声明与锁文件的 5 个补丁 PR（Skill 源码、许可证与 `SOURCE.md` 未改）；删除已全部合入 `main` 的旧分支 `codex/quant-skills-refresh`；把 `README.en.md` 合并为指向 `README.md` 的兼容入口，避免两份英文说明长期不同步；`docs/resource-index.md` 收录 3 个社区建议条目（Issue #1、Issue #4、PR #2）并新增「期货 / 期权工具与数据」分区；新增 `reports/README.md` 说明日报快照的生成方式、CSV 口径与历史文件不改写策略；`scripts/validate_repository.py` 的清单标记与本地链接检查扩展到 `README.zh-CN.md`。
- 本轮未重跑 AKShare 实时筛选、上游巡检与 `run_demo.py` 之外的联网流程；本地环境 Python 3.11.9 / pandas 3.0.5 / PyYAML 6.0.4。各 Skill 的实际命令与产物见其 `references/example-output.json`。

## 2026-10-25：黄金跨资产研究 Skill

- 新增 `gold-cross-asset-research`。当前目录为 31 个原创 Skill、33 个 Skill 内 Python 脚本；23 套投资方法参考框架与第三方目录数不变。
- 按 Skill Creator 检查 frontmatter、引用、UI metadata 和功能边界。来源采用原始讨论上下文优先、模型二次总结作参考；公开包只包含重写方法、脱敏的个人回顾与新实现，不复制聊天或身份资料。
- 维护者确认“欧线”为 INE EC、事件回顾月份为 2026-03；没有当时计划和具体合约行情来验证预测收益，记录为个人事后陈述。
- 完整本地测试 **60 项通过**：此前 52 项，加 8 项黄金描述器测试。验证平价序列/手算 EMA、MACD 预热、截止日后价格的反事实不变性、时区与重复、OHLC 边界、收回/拒绝对称、柱数与到期、CLI 防覆盖。
- 48 根 K 线与输出全部为明确标注的合成演示；已运行生成 JSON。未在本轮抓取当前黄金行情、完成金油运回测、统计胜率或执行真实交易。
- INE 网页直接访问触发站点验证；品种定义用官方检索结果与资料索引核对，未声称逐项读取最新交易规则。Chicago Fed 与 EIA 背景页面可读取，方法保留关系不稳定与事件已计价的反例。

入口：[Skill](../my-skills/gold-cross-asset-research/SKILL.md)。此前阶段的 52/40/35 项测试记录保留如下。

## 2026-10-25：模拟记录与复盘

- 后续本地完整测试为 **52 项通过**：此前 40 项加模拟记录与日报展示的 12 项回归。检查整手/成本/现金的独立算术、信号日后建仓、未来价格拒绝、缺价与重复、冻结输入和复盘改动、历史价格修订、重复记录保护及每日脚本成功/失败路径。
- 保存真实筛选的待建仓快照：引用已提交的 `reports/2026-10-25.csv`，20 条返回记录中 14 条完整、6 条不完整。本轮未重拉行情，未生成未来价格或市场账户收益。
- 保存独立合成账户和两次复盘，明确历史日期为试验标签。模拟资金 100,000、900 股、入价 110、费用 99、余款 901，第二次价格 99 后总资产 90,001，可手工核对；这些不是历史证券业绩。
- 原始输入、参数、引擎哈希和实际创建时间一并保存；追加复盘验证已有输入及记录哈希，同日禁止覆盖。哈希只用于复核，不代表可信时间戳或不可篡改证明。
- 日报完整/不完整记录分别展示，数据缺口与判定状态不再藏在 CSV 中。现有脚本会保存每日独立观察快照；失败改为非零退出。线上下一次定时任务未在本轮执行，不能以本地测试替代线上验证。
- 仍为简化买入持有账户：不生成卖出/止损/再平衡，未建模全部可成交约束与公司行动，离散复盘点的回撤不是日频最大回撤。

入口：[功能与记录](paper-journal.md)。下方 40 项与 35 项是此前阶段记录。

## 2026-10-25：默认版本与上手验证

- 默认分支统一包含 30 个原创 Skill 及此前已验证的数据、共识与回测改进；不再要求用户切换增强分支。
- 新增 `python scripts/run_demo.py`：复用已有 CLI，运行共识排序和回测核算两个独立合成场景，核对结果后生成 `REPORT.md`、CSV、输入记录和日志。
- 每次创建独立输出目录，保留以前的产物；缺依赖给出安装提示，子进程失败非零退出且状态为 `failed`。
- 本轮 40 项测试通过：原有 35 项、4 项上手回归、1 项周末日期回归。此前使用自然日前一天构造 80 个工作日样本，在周末会只生成 79 个日期；现改用前一个工作日，并覆盖周六、周日和周一。
- 已从仓库外的工作目录运行，验证含空格的输出路径和输入文件未被改写；重复运行保留已有结果。
- 本地环境：Python 3.11.9 / pandas 3.0.2 / NumPy 2.4.4 / PyYAML 6.0.3。仅验证本地执行；远端结果以对应 Actions run 为准（`quality` / `upstream-watch` 已于 2026-11-30 部署）。
- 本轮未新增真实行情试跑；下方 2026-10-24 单股记录仍按原日期引用。

复现：[上手说明](quickstart.md)，依赖见 [requirements-demo.txt](../requirements-demo.txt)。

## 2026-10-24 原始验证范围

| 检查 | 结果 | 证明范围 |
|---|---|---|
| 原创 skill 与目录统计 | 30 个原创、16 个来源目录、225 份第三方 SKILL.md | 目录规模，不代表全部接口已跑通 |
| 原创 frontmatter、路由与文档链接 | `python scripts/validate_repository.py` | 结构、命名、描述、许可文件与本次文档本地链接；修复原有 29 份未正确引用的 YAML description，并将作者移入 metadata |
| 离线行为测试 | 35 个测试方法通过 | 估值窗口、TTM、缺失财务、日期对齐、退出缺价、首月回撤、漂移换手、成本与 CLI 持仓审计；共识与巡检行为 |
| 合成数据端到端运行 | 000003 / 000001 / 000002，分数 83.3 / 66.7 / 50.0 | CSV → 合成 → CSV + JSON 计算链路 |
| 合成回测端到端运行 | 两期净期末资产 0.98901，基准 1.01 | 价格 → 打分 → 持仓 → 毛净收益 → 输入哈希；不是历史业绩 |
| AKShare 1.19.3 实时小样 | 单股筛选成功，2021–2025 年报期，估值交易日 2026-10-23 | 当次真实取数与规则计算链路，非投资收益证明 |
| 实际上游巡检 | 16 个来源中 15 个查询成功，1 个返回 HTTP 404；AKShare PyPI 版本 1.19.3 | 当次远程元数据查询，不代表镜像已更新或行情接口可用 |

本地离线验证环境为 Python 3.11.9 / pandas 3.0.2。35 项测试也在禁止导入 AKShare 和 requests 的环境下通过，缓存回测可离线执行。AKShare 1.19.3 通过隔离目录安装做实时小样，未替换本机原有 1.18.96。[质量工作流](workflows/quality.yml)覆盖 Python 3.11 / 3.13，已于 2026-11-30 部署到 `.github/workflows/quality.yml`；远端通过以 Actions run 为准，不能把模板配置等同于远端通过。

原始上游巡检记录：[Markdown](../reports/upstreams/latest.md)、[JSON](../reports/upstreams/latest.json)。当次不可访问的来源为 `AlexLiu0130/ibkr-options-assistant`；404 本身无法确定其删除、迁移或权限变化原因。16 份旧来源均未记录精确提交号，因此标为 `snapshot-unpinned`。本次没有据此替换第三方代码。

实时原始产物：[查询记录](../examples/verification/2026-10-24/buffett-check.json)、[筛选 CSV](../examples/verification/2026-10-24/buffett-screen.csv)。单股评分只是规则计算结果，不是胜率或买入结论。

## 复现离线检查

在仓库根目录执行：

```bash
python -m pip install pandas pyyaml
python scripts/validate_repository.py
python -m unittest discover -s tests -v
python my-skills/master-ensemble/scripts/ensemble.py --csvs examples/ensemble/quality.csv examples/ensemble/momentum.csv --out output/consensus.csv
python my-skills/framework-backtest/scripts/backtest.py --cache-dir examples/backtest/cache --results-dir output/backtest-demo --frameworks danbin --start 2026-07-31 --top 1 --min-stocks 2 --cost-bps 10
```

查看输出 CSV 与 `.meta.json`。`as_of=null` 表示未提供数据日；即使使用 `--as-of`，它也只是用户声明，脚本不自动校验原始抓取日期。测试覆盖错误输入非零退出与防止覆盖输入，不能证明真实财务数据正确。

## 尚未证明的能力

- 2026-10-24 验证轮未重跑当时 30 个原创与 225 个第三方 skill 的全部联网接口；依赖、密钥与数据权限各不相同。2026-11-24 维护轮同样只做离线验证，未重跑全部联网接口。
- 本次未复测历史示例中的股价、财务数值、候选排名、估值或回测收益。[历史记录](historical-demos.md)保留原日期与出处，仅作既有样例。
- `framework-backtest` 已修复使用未来退出价格可得性提前选股、基准交易日改标及首月回撤问题，并加入成本、持仓与哈希产物。但实际披露日、历史修订版本、历史成分、复权分红和可成交约束尚未完整建模，仍非严格 point-in-time 或真实可成交总回报系统。
- 共识框架共享因子与数据源，不具备已证明的统计独立性；共识分不是胜率、收益预测或投资大师本人认可。

## 交易模型证伪记录

2026-11-27 起新增 [falsification/](../falsification/README.zh-CN.md)：把交易中的模型假设与流行说法写成可检验的主张，逐轮做可复现的计算尝试推翻，结论与证据登记在 [claims.md](../falsification/claims.md)。截至 2026-12-19 共登记 18 条主张：11 个轮次文件中 **15 条已判定（12 条 `REFUTED`、3 条 `AMBIGUOUS`）**，另有 **F-016–F-018 三条 `OPEN` 候选**等待后续轮次检验，没有 `BLOCKED`。

- 第 1 轮 [F-001](../falsification/rounds/2026-11-27.md)：公平 Black-76 定价下，胜率 21.6%–98.5% 的六档行权价卖方贴现期望损益都是 0，含 0.10 点成本后都是 −0.10；独立实现与仓库定价工具在 1e-6 内一致。
- 第 3 轮 [F-003](../falsification/rounds/2026-11-27-round3.md)：同一快照斜率 12.0614% 下，三条斜率路径的做空实现毛收益 6.46%/11.94%/17.46%（极差 11.00 pp），成本再降 0.48–1.19 pp；年化斜率是快照描述，不能当可实现收益。
- 第 4 轮 [F-008](../falsification/rounds/2026-11-27-round4.md)：30 只 A 股上 RSI(14)<30 后 5 日正收益概率 55.62%，对比基准 49.80%（+5.82 pp）；对 50% 的检验在 9 组 Holm 校正后 p=0.0585，扣 15 bp 成本后 95% 下界 0.4971，判 `AMBIGUOUS`。
- 第 5 轮 [F-009](../falsification/rounds/2026-11-27-round5.md)：算术年化 +126% 与复合年化 −11.84% 可以符号相反；30 只 A 股 30/30 高估，中位 +4.08 pp。
- 第 6 轮 [F-002](../falsification/rounds/2026-11-27-round6.md)：用 50ETF QVIX + 510050 的方差互换代理检验波动率风险溢价，ex ante 条件均值 −11.7（95% CI [−85.7, +55.5]），扣 0.5 vol-point 后 −30.9；ex post 版本是代数恒等式。
- 第 7 轮 [F-010](../falsification/rounds/2026-12-01.md)：财报公告后漂移，31 个季度、299 只随机股票、8,251 个事件，高意外组 20 日超额 +1.29%（95% CI [−0.014%, +2.57%]），未过预登记下界，判 `REFUTED`。
- 第 8 轮 [F-011](../falsification/rounds/2026-12-04.md)：春节前 5 个交易日，17 个春节（2010–2026）沪深300 均值 +1.3473%、胜率 12/17，置换 p=0.0347 但 bootstrap 95% CI 跨 0，判 `AMBIGUOUS`。
- 第 9 轮 [F-012](../falsification/rounds/2026-12-08.md)：30 只 A 股（2018–2026）几何夏普与标准夏普平均绝对差 0.1385（中位 0.1369、最大 0.2380），偏差与 σ(1−S²)/2 相关 0.905；Spearman 0.9875 但 16/435 对排序翻转、最大名次变化 4，数值不可互换，判 `REFUTED`。
- 第 10 轮 [F-013](../falsification/rounds/2026-12-11.md)：沪深300 2010–2026 月线，36 个月窗口 DCA 胜率 47.6%、均值差 −0.0433（95% CI [−0.1265, +0.0329]）；60 个月窗口胜率 31.2%、均值差 −0.0870；上证同向。近 5 年下跌市 DCA 反超，属于择时保险而非长期收益增强，判 `REFUTED`。
- 第 11 轮 [F-014](../falsification/rounds/2026-12-15.md)：沪深300 2010–2026，36 个月窗口 MDD 中位 DCA −24.23% vs lump −29.59%，配对差 +0.0233（95% CI [−0.0068, +0.0607]，方向对但不显著）；期末财富标准差 0.192 vs 0.293、亏损概率 35.1% vs 36.3%（DCA 更集中）；60 个月与上证 H=60 尾部反向。「更集中」成立，「回撤显著更小」未达门槛，判 `AMBIGUOUS`。
- 第 12 轮 [F-015](../falsification/rounds/2026-12-18.md)：30 只 A 股（2018–2026，1,933 个交易日）个股均波动 σ̄=32.70%、平均两两相关 ρ̄=0.292；等权组合波动 V(N)：N=1 32.9% → N=5 21.6% → N=10 20.0% → N=30 **18.66%**（0.571σ̄）；理论下限 σ̄√ρ̄=17.67%，等相关模型 18.37% 与实测接近。分散化降波动但不消除系统性风险，判 `REFUTED`。
- 边界：模型级证伪不等于真实市场没有 edge；F-002 是方差互换代理，不是期权链实际到期损益；F-008 的结论依赖多重比较校正与成本口径；F-004–F-007 是文档级证据，不是新计算。

## 维护验证与投资验证分开

离线测试回答“计算和报错行为是否符合约定”；实时取数回答“这一刻的接口与字段是否可用”；无偏历史回测与样本外研究才可能检验策略假设。发布 README 时应分别写清，不互相替代。

## 先验证能力，再调整叙述

本轮先用回归测试复现原实现错误，再修改筛选与回测脚本。单股实时接口、离线 CLI 与行为测试通过后，才更新 README。修复前五项估值/数据测试均失败；回测可复现未来缺价筛选、首月回撤遗漏和投资期间缺月等问题。测试使用原始行为构造反例，不以 README 措辞或测试数量作为能力证明。
