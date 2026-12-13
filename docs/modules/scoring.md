# Part A — 评分系统（scorer.py）

> 本模块从 storage.py 读取预计算的指标值，通过连续映射函数加权评分（0~100），输出信号等级。
> 当前为 **v4** 版本（v2.4 重构 + v2.9 调优），不依赖 Futu OpenD，可纯离线运行。
>
> **权威口径**：`src/trader_analysis/futu_strategy/scorer.py`。本文档的因子编号、名称、顺序、权重均以该文件为准。
> **状态：有效**（与代码一致；若代码变更未同步本文档，状态应转「需复核」）
> **锚定提交**：`repo://TraderAnalysis@785124e`（下文所有 `#L` 引用均指向该提交，代码更新后需重新锚定并更新此 sha）
> 说明：表格中的「代码证据」列用完整 `repo://` 链接；正文行内的 `scorer.py:行号` / `config.py:行号` 简写等价于 `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/<文件>#L<行号>`。

---

> **概念区分（消歧）**：本文讲的是「**个股评分**」（`scorer.py`），与「**市场温度**」（`market_scorer.py`）是**两套不同的体系**，勿混淆：
> - 个股评分 = 单只股票的 **6 因子均值回归评分**（本文），权重 20/20/15/20/10/15，权威源码 `scorer.py`
> - 市场温度 = 大盘/板块/单资产的情绪恐慌程度，三维度权重 **50/35/15**，权威源码 `market_scorer.py`（详见 `docs/modules/market-temperature.md`）
>
> 本文的「温度加成」是指**个股评分里引用市场温度的一个加分项**（见文末 C 加成），不是市场温度本身。

---

## 评分维度（6 因子 + 温度加成）

> 编号采用代码注释里的 **C1~C6**（见 `scorer.py:8-16`），函数名见各因子对应行号。
> ⚠️ **勘误（2026-12-08）**：本表此前用 **F1~F6** 编号且顺序与代码不一致（F3/F4、F5/F6 对调），已统一为代码的 C1~C6 编号与顺序，消除「同一套因子两套编号」的混淆。

| # | 因子 | 权重 | 映射公式 | 代码证据（`repo://`） |
|---|------|-----|---------|----------------------|
| C1 | 周线 RSI6 | **20** | `(80 - rsi) / 60`，截断至 [0,1] | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L27-L34`（WEIGHTS）+ `#L56`（`_score_weekly_rsi`） |
| C2 | 日线 MACD 百分位 | **20** | `1 - percentile_rank(252)` | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L68`（`_score_daily_macd_pct`） |
| C3 | 布林带 %B | **15** | `1 - %B`（%B = (close-lower)/(upper-lower)） | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L80`（`_score_boll_position`） |
| C4 | 日线 RSI6 | **20** | `(80 - rsi) / 60`，截断至 [0,1] | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L94`（`_score_daily_rsi`） |
| C5 | 周线 MACD 百分位 | **10** | `1 - percentile_rank(52)` | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L106`（`_score_weekly_macd_pct`） |
| C6 | 60 日回撤 | **15** | `(drawdown - 0.05) / 0.20`，截断至 [0,1] | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L118`（`_score_drawdown`） |
| + | 大盘温度加成 | 最多 **+15** | `composite > 60` 时 `(composite-60)/40 * 15` `[需确认：口径反转]` | `repo://TraderAnalysis@785124e/src/trader_analysis/futu_strategy/scorer.py#L180-L185` |

> **权重合计 100**，权威来源 `scorer.py:27-34` 的 `WEIGHTS` 字典。
>
> **因子 key 名与权重一一对应**（`WEIGHTS` 键名即 breakdown 键名）：
> `weekly_rsi`(20) / `daily_macd_pct`(20) / `boll_position`(15) / `daily_rsi`(20) / `weekly_macd_pct`(10) / `drawdown`(15)。

---

## 实现思路

- scorer.py **不做任何指标计算**，只从 DB 读取预计算好的指标值做连续映射（`scorer.py:1-6` 模块 docstring）
- 每个维度独立计算 [0,1] 的得分（`ratio`），再乘以对应权重，最终加权求和（`scorer.py:169-178` `calculate_score` 的 `breakdown` 与 `base_score`）
- 大盘温度加成：由 `cli.py` / `runner.py` 调 `storage.query_panic_composite_map()` / `query_latest_panic_composite()` 取数后，作为 `market_composite` 参数传给 `calculate_score()`（`scorer.py:145` 参数签名；`scorer.py` 本身不读表）。取数**优先 `market_temp_split` 表中 SPY/QQQ 两指数的算术平均**，拆分表没有的日期（2025-01-01 以前）才回落到已冻结的 `market_score`；`composite > 60`（恐慌，2026-10-19 口径反转）时最多额外 +15 分（`scorer.py:180-185`）
- `--backfill N` 模式：滑窗逐日计算历史评分，不覆盖已有数据

---

## 信号等级（v4 调优后）

| 总分 | 信号 | 说明 | 代码证据 |
|------|------|------|---------|
| ≥ 80 | `STRONG_BUY` | 极端低估，模拟盘较大仓位买入 | `config.py:140` `SCORE_STRONG_BUY=80` |
| 60 ~ 79 | `BUY` | 估值偏低，模拟盘标准仓位买入 | `config.py:141` `SCORE_BUY=60` |
| < 60 | `NO_ACTION` | 记录日志，不交易 | `scorer.py:191-196` |

> v2.4 前阈值为 STRONG_BUY=90 / BUY=70；v2.9 调优后降至 80 / 60，更早识别回调机会。

---

## 关键说明

### 连续映射 vs 二值判断

v1（C1~C9）使用"超过阈值得满分"的二值判断，导致评分离散、临界值不敏感。
v4 改为连续映射：每个指标在合理范围内线性给分，临界区域得部分分，更平滑。

### 回撤因子（C6）

60 日回撤 = `(high_60d - close) / high_60d`，其中 `high_60d` 是最近 60 日的最高价（`scorer.py:125-131`），反映标的从近期高点的跌幅：

- 回撤 < 5%：得 0 分（未触及买入区间）
- 回撤 5% ~ 25%：线性映射至 0~**15** 分
- 回撤 > 25%：得满 **15** 分

公式：`ratio = clamp((drawdown - 0.05) / 0.20)`（`scorer.py:133`），权重 **15**（`scorer.py:33`）。

强势股回调 10%~20% 也能触发，不再依赖 MA250 的长期偏离。

### 温度加成的数学等价性

`scorer.py:181-182` 注释明确：镜像反转 `composite_new = 100 - composite_old` 后，
`(composite_new - 60) / 40 ≡ (40 - composite_old) / 40`，加成值逐位不变。
即「高分=恐慌=加仓」的新口径与旧「低分=恐慌」在数学上完全等价，只是阈值从 40 翻转成 60。
