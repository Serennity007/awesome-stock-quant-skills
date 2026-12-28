# 按研究任务选 skill

以下均为本仓库 `my-skills/` 下的目录名。安装导航器不会自动安装这些 skill；只安装当前任务需要的目录。

| 任务 | 首选 | 继续深入 | 交付证据 |
|---|---|---|---|
| 判断公司质量与估值 | buffett-value-investing | munger-quality-investing、li-lu-value-compounding | 财务序列、分项分数、估值假设、人工护城河判断 |
| 生成每日财务快照并核对取数质量 | buffett-value-investing | 用日报质量闸门区分正常快照与全 partial 降级 | complete/partial 计数、占比阈值、AKShare 版本与 data_issues |
| 逐条回应代码质量质疑 | quant-research-workflow | 对具体脚本做回归测试时配合对应 skill | 被点条目、文件/行号/实测数字、修复 PR 或明确反驳依据 |
| 找成长与动量候选 | lynch-garp-investing | oneil-canslim、fisher-growth-15 | 增长期间、PEG 口径、相对强度与基准日期 |
| 判断因子是否失效 | factor-ic-decay | 需要换因子定义或样本外检验时用 framework-backtest | Rank IC 均值/ICIR/Newey-West t、五分层年化与单调性、顶层换手、IC 半衰期、样本期与跳过原因 |
| 查低估与防御 | graham-defensive-investing | klarman-margin-safety、neff-low-pe-total-return | 估值分位窗口、分红期间、盈利与负债底线 |
| 找题材和概念关联 | hot-theme-scanner | concept-stock-mapper | 板块列表、成分与抓取日期；题材归属不等于收入暴露 |
| 看美股热门股 | us-hot-stocks-tracker | 需要深度财报时选择第三方美股分析 skill | 主题清单是静态配置，须核对最新业务与价格日期 |
| 看指数估值和配置 | bogle-index-investing | dalio-all-weather、howard-marks-cycle | 估值窗口、资产代理、相关性期间与配置假设 |
| 分析黄金与金银油运 | gold-cross-asset-research | 按具体市场补充官方事件、合约与 OHLC 数据 | 高低周期分工、结构触发/失效、跨资产反证；个人回顾不当作已验证战绩 |
| 分析期货曲线与展期收益 | futures-curve-structure | 补产业与库存数据后再判断方向 | 同品种不同到期合约、到期天数、年化斜率与基差；曲线形态不是收益预测 |
| 检查期货期权报价与波动率 | futures-options-pricing | 需要风险敏感度时同时核对期限与波动率假设 | 期货价、到期日、利率与波动率来源；Black-76 理论价不是可成交价 |
| 比较期权组合到期损益 | options-strategy-payoff | 需要盘中路径或保证金时另做定价与规则核对 | 腿定义、权利金、乘数、盈亏平衡与最大盈亏；不含保证金、费用与盘中路径 |
| 核对可转债转股溢价与债底 | convertible-bond-premium | 需要真实条款或公告时另查募集说明书与交易所文本 | 转债价格、转股价、正股价、票息与剩余年限、贴现率；溢价率与债底不是估值结论，强赎计数不是必然事件 |
| 对比强赎条款差异与下修影响 | convertible-bond-premium | 需要真实募集说明书、公告或法律判断时另查交易所文本 | 条款表、下修表、同一正股序列的触发对比表、`since-reset` 起算差异、下修前后 `conv_price` 与溢价率变化 |
| 排查回测前视偏差与披露时点 | disclosure-pit-rebuild | 需要真实公告、交易日历或更正记录时另查交易所与披露平台 | 披露日期表、as_of、lag_days、可见字段矩阵、PIT 违规条数与中位缺口；违规条数不是回测有效性证明 |
| 排查解禁与减持供给冲击 | lockup-release-calendar | 需要真实公告、减持计划或股东名册时另查交易所披露 | 未来 90 天解禁市值/流通市值排序、T-5~T+20 超额收益中位数与胜率、样本期与幸存者偏差 |
| 对比多个框架 | master-ensemble | 回到入选框架定性复核 | 同池同日输入、百分位、覆盖数、输入哈希 |
| 检验历史表现 | framework-backtest | 样本外与成本敏感性需单独实施 | 明确固定池、120 天滞后近似和未建模的交易约束 |
| 识别技术形态 | technical-pattern-recognition | livermore-trend-trading | 复权方式、信号日、指标参数；信号不等于成交 |

## 三个常见请求

- “用巴菲特和芒格的方法看这几家公司”：选两个质量框架，对齐股票池，列出共同因子和不同扣分项；需要排序时再用 `master-ensemble`。
- “今天 AI 算力有什么热点”：先核对“今天”是否交易日，再跑热点与概念映射；新闻关联必须另查原始公告，不能从涨幅推断事件原因。
- “这个框架过去三年赚多少”：先读回测局限，再跑已有缓存或取数。固定当前股票池的结果只能作为探索，不能标为无偏历史业绩。
