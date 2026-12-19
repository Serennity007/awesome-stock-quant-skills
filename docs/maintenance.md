# 持续更新怎样工作

本次维护基准：2026-12-19（上一轮：2026-12-14）。2026-11-30 修复日报自 2026-11-15 起的静默降级：AKShare 1.20.52 起把三大报表接口的 `stock`/`symbol` 关键字改为 `symbol`/`indicator`，旧调用抛错后被当成空报表，20 只股票全部 `partial`，工作流仍以 0 退出。当时按可调用签名兼容两套参数，并让日报在质量闸门失败时非零退出。第三方文件仍是收录时的快照，不能因本次文档更新就标为最新版本。

## 每周巡检

[`upstream-watch.yml`](workflows/upstream-watch.yml) 已于 2026-11-30 部署到 `.github/workflows/upstream-watch.yml`，每周一 UTC 02:23（北京时间 10:23）自动运行，也可手动运行。GitHub 调度可能延迟，长期无活动仓库的定时任务可能被停用。报告放在对应 Actions run 的 summary 和 `upstream-status` artifact，不自动改源码或提交报告。


本地从仓库根目录执行（只用 Python 标准库）：

```bash
python scripts/check_upstreams.py
```

可选 `GITHUB_TOKEN` 仅发往 `api.github.com`；无 token 也可查询公开仓库，受匿名额度限制。脚本读取每个 `skills/*/SOURCE.md`，核对默认分支最新提交、许可证 SPDX 元数据、归档状态，同时查询 PyPI 的 AKShare 版本。任一抓取失败，仍写出报告并非零退出，不把失败显示成正常。若某个来源已确认删除或转私有（HTTP 404），在对应 `SOURCE.md` 写 `- 上游状态: gone (HTTP 404 since YYYY-MM-DD)`：巡检把它记为 `upstream-gone`，在报告「已知失效源」单列、不计入取数错误，退出码保持 0；其他 404、网络错误与未标记的失败仍非零退出。来源恢复后巡检标 `upstream-recovered`，应复核并移除标记。

首次核对建立远程观察基准。后续本地运行默认比较同目录上次 JSON；Actions 使用缓存保存前次巡检，对失败来源保留最近一次成功观察的 head，缓存不可用时从新基准开始。迁移报告时可用 `--previous path/to/latest.json --out-dir path/to/output`。

许多旧 `SOURCE.md` 没有提交号。报告将其标为 `snapshot-unpinned`，无法反推其精确镜像版本。`head-changed-since-check` 只说明两次观察间 head 不同；新增 star 不作为更新信号；许可证元数据差异只是待复核项。

## 每日报告快照与清理

`reports/` 由 `daily-report` 工作流自动生成并提交，保存 20 只代表股的每日数据质量快照；2026-10-25 起同时写 `.meta.json` 侧车，记录生成时间、AKShare 版本、股票池与成功/失败/不完整条数。这些文件用于对照取数失败、字段缺口与口径变化，不是收益记录。历史快照保持原样、不回溯改写；新增字段先改生成脚本与测试，再让新日期生效。目录用途与 CSV 口径见 [reports/README.md](../reports/README.md)。

日报脚本在写报告、冻结模拟记录之前执行质量闸门：`complete` 为 0，或 `partial` 占比超过 **50%**，一律非零退出；原因（complete/partial 计数、占比、AKShare 版本、`data_issues` 计数）写入 stderr 和 `reports/latest.md`。失败运行不生成 `reports/paper/<日期>/`，工作流的提交步骤也因 `if: success()` 跳过，所以全 partial 的降级快照不会被提交成绿色日常结果。**全 partial 视为数据源失败，不是正常交易日**；`daily_report.py` 的 `MIN_COMPLETE_ROWS` 与 `MAX_PARTIAL_SHARE` 是这两个阈值。

### 2026-12-19：按计划日期落盘、缺日告警与恢复

- **计划日期**：`daily-report` 的 cron 为 `0 1 * * *`（UTC，即北京时间 09:00）。`daily_report.py` 的 `resolve_report_date()` 在定时触发时取不晚于当前时刻的最近一次 01:00Z 计划点，再转成北京日期；运行完成得多晚都不改标签。例如计划 2026-12-15 01:00Z 的运行即使到 19:58Z 才结束，也写 `reports/2026-12-15.csv`。`workflow_dispatch` 无参数时仍取北京当天；可选输入 `report_date`（`YYYY-MM-DD`）写入 `REPORT_DATE` 供人工补跑，非法日期或非预期 cron 直接非零退出。
- **缺口可见**：每次成功写报告时，`add_gap_notice()` 检查此前 14 天（按报告日期）的 `reports/YYYY-MM-DD.csv`；有缺口就在 `reports/latest.md` 标题下加粗列出缺失日期。它只提示，不伪造数据，也不把缺口当休市。
- **恢复误命名快照**：Issue #23 的两个缺口来自延迟运行被写成次日文件名。`reports/2026-12-11.csv` 及其侧车从首次误命名提交 `72052c7`（生成于 2026-12-11T16:07:06Z，原文件 `2026-12-12.csv`）原样恢复；`reports/2026-12-15.csv` 及其侧车从 `e14b2c7`（生成于 2026-12-15T20:02:45Z，原文件 `2026-12-16.csv`）原样恢复。两份 CSV 的字节与当时冻结在 `reports/paper/2026-12-12`、`reports/paper/2026-12-16` 的 `screen.csv` 一致（SHA-256 前缀分别 `1266d67a452ccad2`、`6ce6680ded95f8bd`）；原 `12-12`、`12-16` 文件与模拟冻结记录未改写。`2026-10-01` 属更早的历史缺口，不在近 14 天告警窗内，未补造。

AKShare 1.20.52 起把 `stock_financial_report_sina` 的参数从 `stock=`/`symbol=` 改为 `symbol=`/`indicator=`。`screen.py` 的 `report_frame()` 读取可调用签名后分派，两套参数都可用；升级 AKShare 后应先用单只股票核对 `gross_years` 与 `cashflow_data_years`，再相信日报。

## 演示依赖与安全更新（2026-12-19，Issue #24）

第三方镜像 `skills/cruisekkk__trading-ledger/demo` 是 Remotion 的 README 动图脚手架。`@remotion/cli`、`@remotion/studio`、`@remotion/studio-server` 在 4.0.549 与 4.550 的清单里都精确声明 `semver: 7.5.3`，落在受影响范围 `>=7.0.0 <7.8.6`；Dependabot 尝试的修复路径会降级 `@remotion/cli`，因此 2026-12-16 的运行 `49890610079` 失败且未产生 PR。

- 处理：`package.json` 把 `@remotion/cli` 从 `^4.0.549` 升到 `^4.0.550`，并增加只作用于 `@remotion/cli`、`@remotion/studio`、`@remotion/studio-server` 子树的 `overrides.semver = 7.8.6`；不全局覆盖，避免波及其它工具链的旧主版本约束。用 `npm install --package-lock-only --ignore-scripts --no-audit --no-fund` 重生成 `package-lock.json`。
- 验证（Node 24.18.0 / npm 11.16.0，Windows）：`npm ci --no-audit --no-fund` 安装 241 个包，退出 0；`npm ls semver --all` 显示全部解析为 `7.8.6`（含去重项），Remotion 各包统一 `4.0.550`；`npm audit --omit=dev` 报 `found 0 vulnerabilities`，退出 0；`npm run render:web` 退出 0，产出 `out/demo-web.gif` 1,622,199 字节；`npm run render:terminal` 退出 0，产出 `out/demo-terminal.gif` 261,134 字节。`node_modules/` 与 `out/` 均被 demo 的 `.gitignore` 排除，不入库。
- 回归保护：`tests/test_demo_dependencies.py` 读取清单与锁文件，断言三处 scoped override 不低于 7.8.6、CLI 不低于 4.0.550、锁内每个 `semver` 实例均不在受影响区间且根实例为 7.8.6、Remotion 包同一版本。该检查只做静态断言，不需要在 CI 安装 npm 依赖。
- 边界：本机实际渲染通过不等于所有场景或所有平台通过；`npm ci` 在本机提示 `esbuild@0.28.1` 的 postinstall 脚本未经 npm 11 allowScripts 批准，但两套渲染均正常完成。线上 `quality` 只运行 Python 离线测试，不负责 npm 构建；GitHub 安全告警是否关闭以合并后的重新评估为准。

## 发现更新之后

1. 对比上游 diff，阅读实际许可证和变更说明；确认转载范围。
2. 在工作分支更新目标目录，保留署名、许可证，给 `SOURCE.md` 补上明确提交号与同步日期。
3. 检查调用参数、字段名与单位；跑目标 skill 的小样例。无法联网时明确标注仅做了离线检查。
4. 运行离线质量检查。文档只写已验证的能力，历史运行日期与本次验证日期分开。

新增资源应先确认可复用价值与许可；框架、应用和仅索引项目继续保留链接，不自动拉进 `skills/`。

## 交易模型证伪记录

`falsification/` 每周二、五 21:00（北京时间）由定时任务更新一轮：每轮一条主张，先登记口径再计算，结论与边界分开写，更新 `claims.md` 与 `rounds/<日期>.md`。协议与防作弊规则见 [falsification/README.zh-CN.md](../falsification/README.zh-CN.md)；模型级证伪不等于真实市场结论。

## 官方参考

- [AKShare 项目概览](https://akshare.akfamily.xyz/introduction.html)：2026-10-24 查阅时文档说明接口会随数据源页面变化而维护，使用方式应查最新文档；版本更新本身不代表所有接口可用。
- [GitHub Repository API](https://docs.github.com/en/rest/repos/repos#get-a-repository)：元数据与许可证字段。
- [GitHub List commits API](https://docs.github.com/en/rest/commits/commits#list-commits)：不传 sha 时查询默认分支。
- [GitHub schedule 触发说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)：默认分支、调度与停用条件。

## 工作流部署状态

`quality.yml` 与 `upstream-watch.yml` 已于 2026-11-30 部署到 `.github/workflows/`：质量检查随 push / pull_request 运行（Python 3.11 / 3.13 矩阵），巡检每周一自动运行或手动触发。模板源文件保留在 `docs/workflows/` 供参考与复核；本地命令（`python scripts/validate_repository.py`、`python -m unittest discover -s tests`、`python scripts/check_upstreams.py`）仍可直接使用。原有 `daily-report` 工作流保持原样。
