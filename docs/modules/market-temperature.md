# 市场温度与仓位映射（模块文档）

> 最后更新：2026-11-30 | 权威口径：`src/trader_analysis/futu_strategy/market_scorer.py`（指数 + 资产温度）与 `sector_scorer.py`（板块轮动）。
> 本文档**全文以当前实现为准**：三维度、6 宽基 + 11 板块、口径已反转（高分 = 恐慌）。
> 2026-11-30 全量重写，删除旧「六维度」设计、VIX / 量能 / 避险维度、CNN F&G、`scheduler.py` 等已废弃内容。

---

## 1. 一句话总览

> **概念区分（消歧）**：本文讲的是「**市场温度**」（`market_scorer.py`），与「**个股评分**」（`scorer.py`）是**两套不同的体系**，勿混淆：
> - 市场温度 = 大盘/板块/单资产的**情绪恐慌程度**，三维度权重 **50/35/15**，权威源码 `market_scorer.py`
> - 个股评分 = 单只股票的 **6 因子均值回归评分**，权重 20/20/15/20/10/15，权威源码 `scorer.py`（详见 `docs/modules/scoring.md`）
>
> 问「评分因子/权重」时，请先区分是问个股评分（6 因子）还是市场温度（三维度）。

市场温度衡量**情绪恐慌程度**，用来回答「现在该加仓还是减仓」。当前口径：

- **方向**：分数越高 = 越恐慌 = 越该加仓（与个股 `total_score` 同向）；越低 = 越贪婪 = 越该减仓。
- **维度**：三维 **50 / 35 / 15**（日线技术面 / 周线技术面 / 价格位置）。
- **标的**：6 个宽基指数 + 11 个行业板块 + 2 个单资产（黄金 / 比特币）。
- **输出**：每个标的一套 0~100 温度 + 状态文案 + 建议仓位（30%~120%）。
- **数据源**：完全读本地 `kline_indicators`，**不调 Futu OpenD**。

> ⚠️ **最容易做反的一点**：看到「高分」不要以为是强势。高分 = 跌得狠 = 均值回归空间大 = 该买。
> 这个口径是 2026-10-19 镜像反转的结果，与个股评分方向对齐，数学上逐位等价。

---

## 2. 监控标的与数据源

### 2.1 六个宽基指数（`market_scorer._INDEX_CONFIGS`，顺序即接口顺序）

| key | 代理 ETF | 中文名 | 备注 |
|---|---|---|---|
| `SPY` | US.SPY | 标普 500 | 宽基基准 |
| `QQQ` | US.QQQ | 纳斯达克 100 | 科技权重高 |
| `DIA` | US.DIA | 道琼斯工业 | 30 只蓝筹、价格加权，与 SPY 相关性极高，信息增量有限 |
| `IWM` | US.IWM | 罗素 2000 | 小盘股、风险偏好最敏感 |
| `SOXX` | US.SOXX | 费城半导体 | 高波动周期行业，见 §5 ⚠️ |
| `RSP` | US.RSP | 标普 500 等权 | 与 SPY 背离 = 市场宽度变化 |

> **全部为 ETF 代理**：富途不提供 DJI / RUT / SOX 指数本身行情，页面上的「点位」是 **ETF 价格**，不是指数点位。

### 2.2 十一个行业板块（`sector_scorer.SECTOR_CONFIGS`）

XLK 科技 / XLF 金融 / XLV 医疗 / XLY 可选消费 / XLP 日常消费 / XLE 能源 / XLI 工业 / XLB 原材料 / XLU 公用事业 / XLRE 房地产 / XLC 通信服务。全部用 SPDR ETF 代理，与宽基同一处理方式。

### 2.3 两个单资产（`market_scorer._ASSET_CONFIGS`）

| 资产 | key | 代码 | ATH 回撤零分线 | MA200 映射区间 |
|---|---|---|---|---|
| 黄金 | `GLD` | US.GLD | 25% | ±20% |
| 比特币 | `BTC` | US.IBIT | 50% | ±60% |

---

## 3. 三维度评分规则（当前有效口径）

```
单标的温度 = 日线技术面 × 0.50 + 周线技术面 × 0.35 + 价格位置 × 0.15
```

三个维度的打分函数是**通用**的（`_score_asset_daily` / `_score_asset_weekly` / `_score_asset_price_position`），
指数、板块、单资产都走同一套，只是阈值参数（`cfg`）不同。每个维度内部**三项等权平均**。

### 3.1 日线技术面（50%）—— 三项平均

| 子项 | 公式 | 说明 |
|---|---|---|
| RSI(6) 分档 | `100 − int(rsi/10) × 10` | 用 `rsi6`，非线性分档 |
| MACD 柱百分位 | `(1 − percentile_rank(macd, 252)) × 100` | 当前 MACD 柱在近 252 根中的百分位 |
| 布林 %B | `(1 − %B) × 100` | `%B = (P − lower) / (upper − lower)` |

### 3.2 周线技术面（35%）—— 三项平均

与日线同结构，MACD 百分位回看 **52 周**（而非 252 日）。

### 3.3 价格位置（15%）—— 三项平均

| 子项 | 公式 | 说明 |
|---|---|---|
| 52 周位置 | `(1 − pos_52w) × 100` | `pos = (P−L)/(H−L)`，近 252 根高低 |
| ATH 回撤 | `drawdown / ath_zero × 100` | 指数/板块 `ath_zero=0.15`；GLD=0.25、BTC=0.50 |
| MA200 偏离 | `(ma_range − dev) / (2×ma_range) × 100` | `dev=(P−MA200)/MA200`；指数/板块 `ma_range=0.15`；GLD=0.20、BTC=0.60 |

> 所有子项都「越低 / 越跌 → 分越高」，所以**整个温度是纯均值回归，无动量项**。

---

## 4. 状态分档与仓位映射

### 4.1 状态分档（`market_scorer._STATUS_LEVELS`，按 `>=` 从高到低命中）

| 综合评分 | 状态 | 建议动作 |
|---|---|---|
| ≥ 95 | 极端恐慌 | 融资 + 期权超配 |
| ≥ 85 | 极度恐慌 | 重仓逆势买入 |
| ≥ 70 | 偏悲观 | 积极加仓 |
| ≥ 55 | 略偏冷 | 适度加仓 |
| ≥ 45 | 中性 | 维持仓位 |
| ≥ 30 | 略偏热 | 适度减仓 |
| ≥ 15 | 偏贪婪 | 积极减仓 |
| < 15 | 极度贪婪 | 大幅减仓 |

### 4.2 仓位映射（`market_scorer._map_position`，区间 30% ~ 120%，高分 = 高仓位）

| 档 | 触发条件 | 公式 | 钳位 |
|---|---|---|---|
| 重度极端 | `composite ≥ 85` 且**该标的自身**日 RSI(6) < 30 且周 RSI(6) < 30 | `100 + (composite − 85) × 20/15` | [100%, 120%] |
| 轻度极端 | `composite ≥ 75` 且非重度 | `85 + (composite − 75) × 15/10` | [85%, 100%] |
| 正常区 | 其余 | `30 + composite × 55/75` | [30%, 85%] |

> **极端层按该标的自己的 RSI 判定**，不沿用合并期结论（`_build_index_result`）。
> 对应输出字段：`extreme_level`（none/light/heavy）、`extreme_triggered`、`leverage_tool`（none / margin / margin+OTM_call）。

### 4.3 杠杆执行（人工参考规则，代码未实现具体数字）

代码只输出 `leverage_tool` 文案（>100% 为 `margin + OTM_call`、>90% 为 `margin`）。
「融资上限 30%、期权上限 10%、止损 50%、回中性后 5 日内偿还」等具体执行数字是**人工交易规则**，
不在代码里，属「设计稿 / 人工参考」，勿当作已实现能力。

---

## 5. 指数温度：拆分与共用阈值

- **2026-11-10 起拆分**：SPY / QQQ 各自独立计算（不再合并成单一「大盘温度」），2026-11-14 扩到 6 个。
- **共用阈值**：6 个指数用同一套 ATH 满分线（15%）与 MA200 区间（±15%），所以分数可跨指数直接比较。
  代价是波动大的指数（SOXX）系统性偏高、波动小的（DIA）系统性偏低，解读时扣掉这部分偏差。
- **等价性**：`(SPY 温度 + QQQ 温度) / 2 ≡ 拆分前合并温度`（容差 ±0.5，来自四舍五入）。

> ⚠️ **「温差（spread）」已于 2026-11-14 下线**（spec 005）：只有两个指数时 SPY−QQQ 差值才有意义，
> 扩到 6 个后只是 15 个两两组合之一。`spread` 字段、温差走势均已从接口移除，替代品见 §7「YTD」。

---

## 6. 板块温度与轮动（`sector_scorer.py`）

与指数温度**同算法、同阈值、同表**（`market_temp_split`，`kind='sector'`），但独立成模块：

- 板块**不参与**恐慌加成、不进温度页、不参与温差。
- 相对强度 `RS = 板块收盘 / SPY 收盘`，输出 **20 日变化率**；RS **不参与温度评分**，只在展示层与温度组合成**四象限**。
- 四象限阈值：温度 **60**、RS20 变化率的 **0 轴**（只在本模块定义一次）。

> 温度（恐慌程度）与 RS（相对强弱）是两回事：温度高 + RS 负 = 跌得多且还在更弱，不构成机会；
> 温度高 + RS 正 = 均值回归与轮动共振区。广度 = 11 板块中 MA200 上方的数量（0~11）。

---

## 7. 今年以来走势（YTD，2026-11-14 起）

回答「今年谁在领跑 / 掉队」，属**动量**，与温度**完全独立**（可反向）。

| 项 | 口径 |
|---|---|
| 指标 | `pct = (close / base_close − 1) × 100` |
| 基准 | **上年最后一个交易日收盘**（美股元旦休市，无法取 1 月 1 日收盘） |
| 数据来源 | 只读 `kline_indicators`，**不落库** |
| 缺失处理 | 基准日无收盘价 → 跳过并记 `skipped`，不画假线 |

---

## 8. 恐慌加成（对个股 `total_score` 的输入）

个股 6 因子评分的「恐慌加成」取数入口唯一：`storage.query_panic_composite_map()` / `query_latest_panic_composite()`。
取数**优先 `market_temp_split` 中 SPY/QQQ 两指数的算术平均**，拆分表没有的日期（2025-01-01 以前）回落到冻结的 `market_score`。
`composite > 60`（恐慌口径）时触发，最多额外 +15 分。**`scorer.py` 本身不读表**，由 CLI / `runner.py` 取数后传参。

> 必须限定 `code IN ('US.SPY','US.QQQ')`：指数扩到 6 个后若不加限定，AVG 会把 DIA/IWM/SOXX/RSP 一起算进去，
> 均值被拉低、全池 `total_score` 被静默压低（spec 004 SC-007 就是抓这个）。

---

## 9. 存储与接口

### 9.1 存储

- 现行写入表：`market_temp_split`（复合主键 `date + code`，`kind` 列区分 `index` / `sector`）。
  一个数据日 **6 行指数 + 11 行板块**。
- 冻结表：`market_score` / `market_score_detail`（合并口径宽表，2022-09-30 ~ 2026-11-09 共 956 行），**只读、无写入口**，用于追溯与 2025-01-01 前回算回落。
- 温度历史回算起点 **2025-01-01**，更早不补算。

### 9.2 CLI

```bash
trader-analysis temperature              # 默认 6 个宽基（scope=index）
trader-analysis temperature --scope all  # 指数 + 11 板块
trader-analysis temperature --scope sector
trader-analysis temperature --backfill 900
trader-analysis temperature --since 2025-01-01
```

### 9.3 API

| 端点 | 说明 |
|---|---|
| `GET /api/market-temperature` | 最新一期 6 指数温度，附 GLD/BTC 单资产温度 |
| `GET /api/market-temperature/history` | 6 指数温度序列（2025-01-01 起） |
| `GET /api/index-ytd-performance` | 6 指数 YTD 归一化涨跌幅 |
| `GET /api/sector-rotation` | 11 板块温度 + RS + 四象限 + 广度 |
| `GET /api/sector-rotation/history` | 板块广度历史 + SPY + 各板块温度序列 |
| `GET /api/asset-temperature/history?asset=GLD` | 单资产温度历史 |

---

## 10. 实现现状核对表（2026-11-30）

| 要素 | 现状 | 代码位置 |
|---|---|---|
| 三维度权重 50/35/15 | ✅ | `market_scorer._INDEX_WEIGHTS` |
| RSI(6) 分档（日/周） | ✅ | `_score_asset_daily/_weekly` |
| MACD 百分位（日 252 / 周 52） | ✅ | 同上 |
| 布林 %B（日/周） | ✅ | 同上 |
| 52 周位置 / ATH 回撤 / MA200 偏离 | ✅ | `_score_asset_price_position` |
| 6 宽基指数温度 | ✅ | `_INDEX_CONFIGS` / `compute_index_temperature` |
| 11 板块温度 + RS + 四象限 + 广度 | ✅ | `sector_scorer.py` |
| 单资产温度（GLD/BTC 独立标定） | ✅ | `_ASSET_CONFIGS` / `compute_asset_temperature` |
| 状态分档 + 仓位映射 30~120% | ✅ | `_STATUS_LEVELS` / `_map_position` |
| 极端层判定（heavy/light，按自身 RSI） | ✅ | `_build_index_result` |
| `leverage_tool` 文案分级 | ✅ | `_build_index_result` |
| 杠杆具体执行数字（融资 30% / 期权 10% …） | ❌ 人工规则 | — |
| 温差（spread） | ❌ 已下线（spec 005） | 由 YTD 取代 |
| YTD 今年以来走势 | ✅ | `compute_index_ytd` |
| 恐慌加成取数（split 优先、回落冻结表） | ✅ | `storage.query_panic_composite_map` |
| 底部确认辅助信号（背离/金叉/收口/放量） | ❌ 人工参考 | 不在评分公式 |
| 定时调度 | ❌ 无内置调度器（外部 crontab / 任务计划程序） | `runner.py` 注释 |

---

## 11. 历史口径与勘误

- **2026-10-19 口径反转**：温度镜像翻转（高分 = 恐慌 = 加仓），历史 940 天已镜像迁移。跨 2026-10-19 的温度数值不可直接比大小（旧 36.8 ↔ 新 63.2 是同一状态）。
- **六维度 → 三维**：波动率（VIX）、量能确认、避险信号（GLD）三维度已从温度评分移除。
- **合并 → 拆分**：2026-11-10 起 SPY/QQQ 各自独立，合并值冻结。
- 历史版本正文（六维度设计、旧方向公式）已随本次重写移除，如需追溯见 git 历史。
