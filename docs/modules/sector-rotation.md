# 板块温度与轮动定位

> 代码：`src/trader_analysis/futu_strategy/sector_scorer.py`
> 接口：`GET /api/sector-rotation`、`GET /api/sector-rotation/history`
> 页面：`/sector-rotation`（导航「板块轮动」）
> 规范：`specs/006-sector-rotation/`

## 1. 它解决什么问题

宽基指数（SPY / QQQ / DIA / IWM / SOXX / RSP）彼此高度相关。当指数距 ATH 只有 3.5% 时，
六个指数给出的读数几乎是同一个答案，**看不出内部结构**。

真正分化的是板块：同一时点，科技可能距 ATH −16% 且仍在跑输大盘，而医疗、日常消费、金融
却贴着 ATH 且持续跑赢。这些信息在宽基温度里被平均掉了。

本模块同时呈现两套度量：

| 度量 | 含义 | 回答的问题 |
|---|---|---|
| **温度** | 恐慌程度（三维 50/35/15） | 这个板块跌得够不够狠、有没有均值回归空间 |
| **RS** | 相对 SPY 的强度（20 日变化） | 资金在流入还是流出、有没有开始转强 |

> ⚠️ **两者独立，不可互相替代**。温度高 + RS 负 = 跌得多但还在更弱（不构成机会）；
> 温度高 + RS 正 = 跌得多且开始转强（共振区）。

## 2. 11 个板块

全部用 SPDR 行业 ETF 代理（富途不提供行业指数本身行情），`category=sector_etf`：

| key | 代理 ETF | 名称 | 备注 |
|---|---|---|---|
| `XLK` | US.XLK | 科技 | |
| `XLF` | US.XLF | 金融 | |
| `XLV` | US.XLV | 医疗 | |
| `XLY` | US.XLY | 可选消费 | |
| `XLP` | US.XLP | 日常消费 | 防御 |
| `XLE` | US.XLE | 能源 | **高波动周期** |
| `XLI` | US.XLI | 工业 | |
| `XLB` | US.XLB | 原材料 | **周期** |
| `XLU` | US.XLU | 公用事业 | 防御 |
| `XLRE` | US.XLRE | 房地产 | |
| `XLC` | US.XLC | 通信服务 | |

顺序即接口返回顺序（`SECTOR_KEYS`）。板块清单与宽基 `INDEX_KEYS` **完全分离**，
板块不会出现在温度页、不参与温差（温差已于 2026-11-14 下线）。

## 3. 温度口径

**与 6 个宽基指数完全同一套算法**：

```
温度 = 日线技术面(50%) + 周线技术面(35%) + 价格位置(15%)
```

- 日线：RSI(6) 分档、MACD 252 日百分位、布林 %B
- 周线：同三项，用周线数据
- 价格位置：52 周位置、ATH 回撤（15% 满分）、MA200 偏离（±15% 映射）

阈值与宽基**刻意共用**：只有同一把尺子，板块温度才能与指数温度直接比大小。

**代价**：波动越大的板块越偏高。半导体/能源的 15% 回撤是常态，会长期挂在「偏悲观」；
日常消费/公用事业波动小，会系统性偏低。`XLE` / `XLB` 的 `note` 字段会返回提示，
前端在表格里显示 ⚑ 标记。

> 历史起点 `2025-01-01`（`SECTOR_HISTORY_START`），与指数温度一致。

## 4. 位置字段

用户主要观测 MA50 / MA200，因此单独输出：

| 字段 | 含义 |
|---|---|
| `vs_ma50_pct` | 相对 MA50 偏离（%） |
| `vs_ma200_pct` | 相对 MA200 偏离（%） |
| `ma50_above_ma200` | MA50 是否在 MA200 上方（趋势排列） |
| `ath_drawdown_pct` | 距历史最高收盘的回撤（%） |
| `pos_52w` | 52 周区间位置（0~1） |

`vs_ma50_pct` / `ma50_above_ma200` 在 `sector_scorer._compute_position_fields()` 里算；
`ath_drawdown_pct` / `pos_52w` 直接取自 `_score_asset_price_position()` 的 breakdown，
**不重复实现**，避免同一指标两套口径。

## 5. RS（相对强度）

```
RS = 板块收盘 / SPY 收盘
RS20 = (RS[t] / RS[t-20] - 1) × 100
```

- 基准是 **SPY**（不是 11 板块等权）。理由是板块超卖后跟随的是**大盘**的均值回归。
- 比值本身是绝对水平（取决于归一化基准），因此只用于算**变化率**。
- 数据点不足 21 个 → 返回 `None`，**不用 0 代替**。
- RS **不参与温度评分**，只在展示层与温度组合成四象限。

## 6. 四象限

阈值在 `sector_scorer` 里定义一次（`QUADRANT_TEMP_THRESHOLD = 60`、0 轴），前端不重算。

| key | 条件 | 标签 | 方位（图上） |
|---|---|---|---|
| `oversold_improving` | 温度 ≥ 60 且 RS20 > 0 | 超卖转强 | **右上**（均值回归 + 轮动共振） |
| `oversold_weakening` | 温度 ≥ 60 且 RS20 ≤ 0 | 超卖走弱 | 右下（跌得多但还在更弱） |
| `strong_improving` | 温度 < 60 且 RS20 > 0 | 强势跑赢 | 左上（贵但还在涨） |
| `strong_weakening` | 温度 < 60 且 RS20 ≤ 0 | 强势转弱 | 左下（该减） |

> ⚠️ **方位容易记反**：X 轴温度向右增大，所以「超卖」在**右侧**，不是左侧。
> 0 轴（RS20 = 0）归入「走弱 / 转弱」一侧。

## 7. 板块广度

```
breadth_ma200 = 11 个板块中 MA200 偏离 > 0 的个数（0~11）
```

- 这是「内部健康度」的量化。指数创新高而广度走低 = 上涨靠少数权重股。
- 历史序列从 `market_temp_split` 查（`kind='sector'` 且 `ma200_dev IS NOT NULL`），
  **不实时计算**（469 天 × 11 只实时算太慢）。
- 回算时若没写 `ma200_dev`，那天不会出现在结果里，**不伪造 0**。

## 8. 存储

复用 `market_temp_split` 表，新增 `kind` 列区分：

| kind | 内容 | 行数（2026-11-14） |
|---|---|---|
| `index` | 6 个宽基指数 | 2814（6×469） |
| `sector` | 11 个行业板块 | 5159（11×469） |

**关键的隔离要求**（都是踩过的坑）：

- `query_latest_market_temp_split()` 默认 `kind='index'`，且 `MAX(date)` 子查询也带 kind
- `query_market_temp_split_history()` 默认 `kind='index'`
- `query_panic_composite_map()` 用 `code IN ('US.SPY','US.QQQ')`，板块行不参与
- **恐慌加成永远只取 SPY/QQQ 平均**，加板块后该值不变（59.3）

## 9. 更新方式

```bash
# 只算指数（默认，日更主路径）
trader-analysis temperature

# 只算板块（算最新一天并落库）
trader-analysis temperature --scope sector

# 两者都算
trader-analysis temperature --scope all

# 板块历史回算（一次性，约 11 分钟）
trader-analysis temperature --scope sector --since 2025-01-01
```

日更时若要让板块数据同步，应使用 `--scope all` 或单独跑一次 `--scope sector`。

## 10. 已知限制

1. **只有 11 个一级行业**，二级行业（半导体、生物科技、银行等）不在本页。半导体用宽基里的
   `SOXX` 观测。
2. **不做四象限时间轴回放**：拖动时间看历史每天的散点分布需要逐日算 RS，成本高，留待后续。
  当前只能看单板块温度历史 + 广度历史。
3. **无估值数据**：11 只 ETF 的 `morningstar_fair_value` 全为空，本页不提供估值维度。
4. **GDX 不在本页**：金矿股 ETF 不属于 11 个 GICS 一级行业，虽然已补历史但不进板块视图。
