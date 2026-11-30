# TraderAnalysis API 文档

> 最后更新：2026-10-12
> 协议：HTTP/1.1，响应格式：`application/json`，编码：UTF-8

## 策略数据服务（futu_strategy/api_server.py）

> Base URL（本地开发）：`http://localhost:8000`
> 数据来源：SQLite 数据库（`data/indicators.db`），由 `init_history.py` / `daily_update.py` 写入
> 特点：**大部分端点不依赖 Futu OpenD**，只要数据库有数据即可独立运行
> ⚠️ **例外（共 4 个，需本机富途 OpenD 127.0.0.1:11111）**：
> `GET /api/position`、`GET /api/allocation`（实时持仓/资产）、
> `POST /api/watchlist`（内部调 `fetch_stock_info` 补全快照）、
> `POST /api/watchlist/refresh-snapshot`（内部调 `fetch_snapshot_batch`）
> ⚠️ **本服务并非只读**：另有 8 个写端点（`POST/PUT/PATCH/DELETE`），见概览表

### 启动

```bash
# 通过 CLI
trader-analysis serve --host 0.0.0.0 --port 8000

# 或直接 uvicorn（开发模式，代码修改后自动重载）
uvicorn trader_analysis.futu_strategy.api_server:app --host 0.0.0.0 --port 8000 --reload --reload-dir src
```

Swagger UI：`http://localhost:8000/docs`

---

## 跨域（CORS）

服务已配置 CORS 中间件：

| 配置项 | 值 | 说明 |
|--------|------|------|
| `allow_origins` | `["*"]` | 允许任意域名跨域请求 |
| `allow_methods` | `["*"]` | 允许所有 HTTP 方法（GET/POST 等） |
| `allow_headers` | `["*"]` | 允许任意请求头（含 Authorization，但服务端并不校验） |

前端可直接 `fetch` 调用，无需代理。

> ⚠️ **本服务当前没有任何认证/鉴权**。`api_server.py` 中无 `Depends`、无 token 校验、无中间件；
> `users` 表虽存在（2 行历史数据），但**当前没有任何代码读写它**（保留备用，后续可能重新开发用户功能）——
> 认证体系（`auth.py` / `auth_storage.py`）已于 v2.8+ 从仓库彻底移除。因此**此前给写端点标注的「（admin）」已删除**，那是历史残留标签，会让人误以为需要权限。
> `cli.py` 的 `create-admin` 命令**已于 2026-10-19 删除**（此前曾因依赖已删模块而 ImportError，现已不存在）。

---

## 数据更新频率与缓存建议

| 数据 | 更新频率 | 前端缓存建议 |
|------|---------|-------------|
| K 线 + 指标 (`/api/indicators`) | 每日收盘后更新一次（美东 16:00 / 北京 04:00） | 缓存至次日凌晨 |
| 个股评分 (`/api/scores/latest`) | 跟随 `trader-analysis run` 执行 | 同上 |
| 市场温度 (`/api/market-temperature`) | 跟随 `trader-analysis temperature` 执行 | 同上 |
| 标的池 (`/api/watchlist`) | **通过标的管理页/API 增删改后变化**（存 SQLite `watchlist` 表，**唯一数据源**；JSON 回退路径已于 2026-11-01 移除） | 可长期缓存 |

> **注意**：周末/节假日不产生新数据，API 返回最近一个交易日的结果。

---

## 概览

共 **41 个路由**（只读 33 + 写 8，2026-11-30 核对；端点清单见下表，字段级说明见后续各节）。

| 方法 | 路径 | 说明 | 前端页面 |
|------|------|------|---------|
| GET | `/health` | 健康检查 | App.vue（启动时检测） |
| GET | `/api/indicators` | 某标的某周期最近 N 根 K 线 + 全部指标 | Chart.vue |
| GET | `/api/indicators/latest` | 最新一根的所有指标值 | ⚠️ 当前无页面引用（`getIndicatorsLatest` 已定义未使用） |
| GET | `/api/scores/latest` | 单个标的评分结果（支持指定日期） | Dashboard.vue |
| GET | `/api/scores/overview` | 全标的评分速览（按信号分组） | MomentumLeaders.vue / ScoresOverview.vue |
| GET | `/api/watchlist` | 标的池列表（支持筛选） | Chart / Dashboard / Backtest / WatchlistManage |
| GET | `/api/watchlist/{code}` | 单只标的详情 | ⚠️ 当前无页面引用（`getWatchlistDetail` 已定义未使用） |
| POST | `/api/watchlist` | 新增标的（**需 OpenD** 自动填充富途信息） | 标的管理页 |
| PATCH | `/api/watchlist/{code}` | 修改标的可编辑字段 | 标的管理页 |
| DELETE | `/api/watchlist/{code}` | 删除标的 | 标的管理页 |
| POST | `/api/watchlist/batch` | 批量新增 | ⚠️ 当前无页面引用（`batchAddWatchlist` 已定义未使用） |
| POST | `/api/watchlist/refresh-snapshot` | 刷新静态快照字段（**需 OpenD**） | 标的管理页 |
| GET | `/api/fundamental` | 基本面估值（分析师目标价 + 晨星公允价值） | Dashboard.vue |
| GET | `/api/daily-picks` | 高置信度低估做多机会 | MomentumLeaders.vue |
| GET | `/api/ema-cross-signals` | EMA5/30 交叉信号（空转多/多转空） | MomentumLeaders.vue |
| GET | `/api/top-signals` | 顶部信号 | ⚠️ 当前无页面引用 |
| GET | `/api/bottom-signals` | 底部信号 | ⚠️ 当前无页面引用（`getBottomSignals` 已定义未使用） |
| GET | `/api/trade-signals` | 顶/底交易信号 | ⚠️ 当前无页面引用（`getTradeSignals` 已定义未使用） |
| ~~GET~~ | ~~`/api/fundamental/latest`~~ | ~~单标的基本面数据+评分~~ **从未实现**（Yahoo Finance 中国不可用，功能已废弃） | - |
| ~~GET~~ | ~~`/api/fundamental/overview`~~ | ~~全标的基本面速览~~ **从未实现**（同上） | - |
| GET | `/api/market-temperature` | **六指数温度**（SPY/QQQ/DIA/IWM/SOXX/RSP），附 GLD/BTC 单资产温度 | **MarketTemperature.vue** |
| GET | `/api/market-temperature/history` | 六指数温度序列（2025-01-01 起） | **MarketTemperature.vue（趋势图）** |
| GET | `/api/index-ytd-performance` | 六指数今年以来涨跌幅（基准=上年末收盘） | **MarketTemperature.vue（YTD 走势图）** |
| GET | `/api/sector-rotation` | 11 行业板块温度 + RS + 四象限 + 广度 | **SectorRotation.vue** |
| GET | `/api/sector-rotation/history` | 板块广度历史 + SPY + 各板块温度序列 | **SectorRotation.vue（广度图 / 温度图）** |
| GET | `/api/asset-temperature/history` | 单资产（GLD/BTC）历史温度评分序列（实时计算） | **MarketTemperature.vue（黄金/比特币视图）** |
| GET | `/api/tp-sl` | 止盈止损自动计算（ATR+支撑/阻力） | ScoresOverview.vue |
| GET | `/api/backtest/run` | 信号回测（5 种策略模式） | **Backtest.vue** |
| GET | `/api/position` | 实时持仓（**需 OpenD**） | ⚠️ 当前无页面引用（2026-11-02 前端下线） |
| GET | `/api/position-states` | 持仓状态（不传 `code` 返回所有非 EMPTY 持仓） | ⚠️ 当前无页面引用 |
| GET | `/api/allocation` | 目标仓位配置 + 偏离 + 加仓建议（**需 OpenD**） | ⚠️ 当前无页面引用（**日更技能第 6 步仍直接调用**） |
| PUT | `/api/allocation` | 保存目标仓位配置 | ⚠️ 当前无页面引用（改配置走接口或手改 JSON） |
| GET | `/api/sell-log` | 卖出日志（读 `trade_log.jsonl` 的 SELL 记录） | ⚠️ 当前无页面引用 |
| GET | `/api/review` | 日/周复盘报告 | Review.vue |
| GET | `/api/content-generator` | 自媒体文案生成 | Review.vue |
| GET | `/api/content-templates` | 文案模板列表 | Review.vue |
| PUT | `/api/content-templates/{key}` | 保存文案模板 | Review.vue |
| DELETE | `/api/content-templates/{key}` | 删除文案模板 | Review.vue |
| GET | `/api/grid/status` | 网格交易运行状态 | ⚠️ **前端页面已删除**（原 GridTrading.vue 不复存在） |
| GET | `/api/grid/orders` | 网格交易记录 | ⚠️ **前端页面已删除**（同上） |
| GET | `/api/analysis` | 技术分析辅助决策（支撑/压力位 + 形态 + 趋势） | **Dashboard.vue / Chart.vue** |
| GET | `/api/livermore/signals` | 利弗莫尔关键点信号（独立体系，四个分组） | **Livermore.vue** |
| GET | `/api/livermore/detail` | 单标的利弗莫尔关键点全景 + 可画线 levels | **Chart.vue（K 线叠加）/ Livermore.vue（抽屉）** |

> ⚠️ **勘误（2026-10-12，2026-11-30 更新）**：本表此前列出 `GET /api/stock-filter/search` 与 `GET /api/stock-filter/info` 两个端点，
> 但 `api_server.py` 的 41 个路由中**并不存在**；前端选股页 `StockFilter.vue` 也已从仓库删除。**两个端点已从本文档移除。**
> 同时本表此前**漏记** `/api/position-states` 与 `/api/sell-log` 两个已实现端点，已补入。
> （2026-11-30 起，原本「有实现但无路由」的 `search_stocks()` 已按决策删除，条件选股不再保留。）

---

## 通用约定

- 日期字段统一为 `YYYY-MM-DD` 格式字符串
- 数值字段在无法计算时（如指标预热期不足）返回 `null`
- **所有接口统一返回 HTTP 200**，无数据时通过 `data: null` + `message` 字段表示
- 所有价格、指标值均为 `number`（float），成交量为 `number`（integer）
- 布尔值使用 JSON 原生 `true` / `false`

### 无数据时的统一响应格式（HTTP 200）

```json
{"data": null, "message": "描述性提示文案"}
```

**前端判断逻辑：**

```javascript
const res = await api.get('/api/xxx', { params })
if (res.data.data === null || res.data.message) {
  // 无数据，展示 res.data.message 提示文案
} else {
  // 正常渲染
}
```

> 注意：只有参数校验失败（如 ktype 传了非法值）才返回 HTTP 422。

---

## 接口详情

### GET `/health`

健康检查，前端启动时调用以检测后端是否在线。

**请求参数**：无

**响应 200**

```json
{"status": "ok"}
```

> 前端实现：App.vue 启动时调用，成功显示绿点，失败/超时显示红点。

---

### GET `/api/indicators`

返回某标的某周期最近 N 根 K 线 + 全部技术指标（日期升序，供图表使用）。

**请求参数**

| 参数 | 位置 | 类型 | 默认值 | 约束 | 说明 |
|------|------|------|--------|------|------|
| `code` | query | `string` | — | 必填 | 标的代码，如 `US.AAPL` |
| `ktype` | query | `string` | `"1d"` | `1d` \| `1w` | K 线周期 |
| `days` | query | `integer` | `60` | 1 ≤ days ≤ 500 | 返回最近 N 根 |

**响应 200**

```json
{
  "code": "US.AAPL",
  "ktype": "1d",
  "data": [
    {
      "date": "2026-02-14",
      "open": 398.0, "high": 405.0, "low": 396.0, "close": 402.0,
      "volume": 12340000,
      "ma5": 399.2, "ma10": 397.8, "ma20": 394.1, "ma60": 385.3, "ma120": 375.0, "ma200": 365.0, "ma250": 358.0,
      "rsi6": 54.2, "rsi12": 50.1, "rsi24": 48.5,
      "dif": 2.31, "dea": 1.85, "macd": 0.92,
      "boll_upper": 418.5, "boll_mid": 394.1, "boll_lower": 369.7,
      "vol_ma20": 11200000,
      "ema5": 401.2, "ema10": 398.5, "ema15": 396.1, "ema20": 393.8, "ema25": 391.5, "ema30": 389.2
    }
  ]
}
```

**无数据时（HTTP 200）**

```json
{
  "code": "US.FAKECODE",
  "ktype": "1d",
  "data": [],
  "message": "US.FAKECODE 暂无日线数据，请等待历史数据导入完成"
}
```

---

### GET `/api/indicators/latest`

返回最新一根 K 线的全部指标值。

**请求参数**

| 参数 | 位置 | 类型 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | query | `string` | — | 必填，标的代码 |
| `ktype` | query | `string` | `"1d"` | `1d` \| `1w` |

**响应 200**

```json
{
  "code": "US.AAPL",
  "ktype": "1d",
  "date": "2026-05-01",
  "open": 398.0,
  "high": 405.0,
  "low": 396.0,
  "close": 402.0,
  "volume": 12340000,
  "turnover": 4950000000,
  "ma5": 399.2,
  "ma10": 397.8,
  "ma20": 394.1,
  "ma60": 385.3,
  "ma120": 375.0,
  "ma250": 358.0,
  "rsi6": 54.2, "rsi12": 50.1, "rsi24": 48.5,
  "dif": 2.31,
  "dea": 1.85,
  "macd": 0.92,
  "boll_upper": 418.5,
  "boll_mid": 394.1,
  "boll_lower": 369.7,
  "vol_ma20": 11200000,
  "ema5": 401.2, "ema10": 398.5, "ema15": 396.1, "ema20": 393.8, "ema25": 391.5, "ema30": 389.2,
  "updated_at": "2026-05-01T04:15:00"
}
```

**无数据时（HTTP 200）**：`{"data": null, "message": "US.FAKECODE 暂无数据，请等待历史数据导入完成"}`

---

### GET `/api/scores/latest`

返回某标的最新一次评分结果（个股级抄底信号评分）。

> **v2.3 变更**：评分系统从二值判断改为连续映射（6 维度加权，满分 100）。
> breakdown 字段结构从 `{score, value, triggered}` 改为 `{score, raw, ratio}`。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `code` | query | `string` | 必填，标的代码 |
| `date` | query | `string` | 可选，指定日期 `YYYY-MM-DD`。不传则返回最新评分 |

**示例调用**

```
GET /api/scores/latest?code=US.NVDA              → 最新评分
GET /api/scores/latest?code=US.NVDA&date=2026-03-27  → 查看 3月27日的评分
```

**响应 200**

```json
{
  "code": "US.NVDA",
  "date": "2026-05-04",
  "total_score": 39.6,
  "signal": "NO_ACTION",
  "breakdown": {
    "weekly_rsi":       {"score": 4.5,  "raw": 61.0,   "ratio": 0.18},
    "daily_macd_pct":   {"score": 15.3, "raw": 0.234,  "ratio": 0.766},
    "boll_position":    {"score": 7.4,  "raw": 0.506,  "ratio": 0.494},
    "daily_rsi":        {"score": 11.7, "raw": 40.8,   "ratio": 0.584},
    "weekly_macd_pct":  {"score": 0.7,  "raw": 0.926,  "ratio": 0.074},
    "ma250_deviation":  {"score": 0.0,  "raw": -0.128, "ratio": 0.0}
  },
  "updated_at": "2026-05-05 20:30:00"
}
```

**breakdown 字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `score` | float | 该维度实际得分（0 ~ 权重上限） |
| `raw` | float/null | 原始指标值（RSI 值 / 百分位 / %B / 偏离度） |
| `ratio` | float | 归一化比率 0~1（0=无信号，1=最强信号） |

**6 维度定义**（权重来自 `scorer.py` 的 `WEIGHTS`，合计 100）

| key | 维度 | 权重 | 满分条件 | raw 含义 |
|-----|------|------|----------|----------|
| `weekly_rsi` | 周线 RSI6 | **20** | RSI≤20 | RSI 原始值 |
| `daily_macd_pct` | 日线 MACD 百分位 | 20 | 百分位=0%(最弱) | 百分位排名(0~1) |
| `boll_position` | 布林带 %B | 15 | %B=0(下轨) | %B 值(0~1) |
| `daily_rsi` | 日线 RSI6 | 20 | RSI≤20 | RSI 原始值 |
| `weekly_macd_pct` | 周线 MACD 百分位 | 10 | 百分位=0%(最弱) | 百分位排名(0~1) |
| **`drawdown`** | **60 日回撤** | **15** | 回撤 ≥25% | 回撤比例(正=已从高点回落) |

> ⚠️ **勘误（2026-10-12）**：本表此前写作 `weekly_rsi = 25` 且第 6 项为 `ma250_deviation`（权重 10）。
> 实为 `weekly_rsi = 20`、第 6 项是 **`drawdown`（60 日回撤，权重 15）**，映射 `(drawdown - 0.05) / 0.20`。
> 依据 `scorer.py:28-35` 的 `WEIGHTS` 与模块 docstring。（旧表两项权重之和恰为 100，所以数字"看起来对"。）

**信号映射**（阈值来自 `config.SCORE_STRONG_BUY` / `SCORE_BUY`）

| 总分区间 | signal | 含义 |
|---------|--------|------|
| ≥ **80** | `STRONG_BUY` | 极度超卖，强烈买入 |
| ≥ **60** | `BUY` | 明显超卖，建议买入 |
| < **60** | `NO_ACTION` | 未达标，观望 |

> ⚠️ **勘误（2026-10-12）**：本表此前写作 `≥ 90 / ≥ 70 / < 70`，与 `config.py:99-100` 的 **80 / 60** 不符。

> 另有**大盘温度加成**：`composite > 60` 时最多 `+15` 分（恐慌加成；2026-10-19 温度口径镜像反转后，
> 数学上与旧口径 `composite < 40` 逐位等价，`scorer.py:181-186`），单项得分累加后再加成，总分可略超 100 的直觉上限。

**前端渲染建议**

- 每个维度用进度条展示 `ratio`（0~1），颜色按 ratio 高低映射
- `total_score` 用大号数字 + 环形图展示
- ratio > 0.7 的维度高亮（表示该因子强烈触发）
- 对比同一标的不同日期的 total_score 变化趋势

**无数据时（HTTP 200）**

```json
// 标的无数据
{"data": null, "message": "US.FAKECODE 暂无评分数据"}

// 指定日期无数据（如非交易日）
{"data": null, "message": "US.SPY 在 2026-04-03 暂无评分数据（可能为非交易日）"}
```

**前端对接建议**

- Dashboard 页面加一个日期选择器（DatePicker），默认不传 date（取最新）
- 用户选择日期后，请求 `/api/scores/latest?code=XXX&date=YYYY-MM-DD`
- 判断逻辑：`if (res.data.data === null)` 展示 message，否则渲染评分
- 同时可配合 `/api/indicators?code=XXX&days=1` 查看当天技术指标
- 评分数据覆盖范围约 2022-09 ~ 至今（取决于 backfill 范围）

---

### GET `/api/scores/overview`

返回所有标的的评分速览，按信号分组、分数降序。用于一眼看清当前有哪些买入机会。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `date` | query | `string` | 可选，指定日期 `YYYY-MM-DD`。不传则取各标的最新评分 |

**示例调用**

```
GET /api/scores/overview              → 最新全标的评分速览
GET /api/scores/overview?date=2026-03-27  → 查看暴跌日所有标的评分
```

**响应 200（有数据）**

```json
{
  "date": "2026-05-08",
  "total_count": 41,
  "strong_buy": [
    {"code": "US.MCD", "date": "2026-05-08", "total_score": 93.4, "signal": "STRONG_BUY",
     "above_ma5": false, "close": 275.75, "ma5": 280.1, "momentum_score": 9,
     "ema_ribbon": "red"}
  ],
  "buy": [
    {"code": "US.ASTS", "date": "2026-05-08", "total_score": 70.4, "signal": "BUY",
     "above_ma5": true, "close": 75.05, "ma5": 68.68, "momentum_score": 45,
     "ema_ribbon": "green"}
  ],
  "no_action": [
    {"code": "US.MU", "date": "2026-05-08", "total_score": 2.7, "signal": "NO_ACTION",
     "above_ma5": true, "close": 746.81, "ma5": 680.2, "momentum_score": 100,
     "ema_ribbon": "mixed"}
  ],
  "actionable": [
    {"code": "US.ASTS", "date": "2026-05-08", "total_score": 70.4, "signal": "BUY",
     "above_ma5": true, "close": 75.05, "ma5": 68.68, "momentum_score": 45,
     "ema_ribbon": "green"}
  ],
  "momentum_leaders": [
    {"code": "US.MU", "date": "2026-05-08", "total_score": 2.7, "signal": "NO_ACTION",
     "above_ma5": true, "close": 746.81, "ma5": 680.2, "momentum_score": 100},
    {"code": "US.SNDK", "date": "2026-05-08", "total_score": 0.6, "signal": "NO_ACTION",
     "above_ma5": true, "close": 1562.34, "ma5": 1394.89, "momentum_score": 95}
  ],
  "summary": {
    "strong_buy_count": 1,
    "buy_count": 4,
    "no_action_count": 36,
    "actionable_count": 1,
    "momentum_leaders_count": 16
  }
}
```

**无数据时（HTTP 200）**

```json
{"data": null, "message": "2026-04-03 暂无评分数据（可能为非交易日）"}
```

**字段说明**

| 字段 | 说明 |
|------|------|
| `date` | 数据对应日期 |
| `total_count` | 有评分数据的标的总数 |
| `strong_buy` | 强烈买入（≥80分）的标的列表 |
| `buy` | 建议买入（60~79分）的标的列表 |
| `no_action` | 观望（<60分）的标的列表 |
| `actionable` | **可执行机会**：同时满足 BUY/STRONG_BUY + 站上MA5（确认反转） |
| `momentum_leaders` | **主升浪龙头**：动量评分≥70 的标的，按动量分降序 |
| `summary` | 各分组数量统计 |

**每个标的新增字段（v2.9+）：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `above_ma5` | bool\|null | 收盘价是否站上 MA5（确认止跌反转） |
| `close` | float\|null | 最新收盘价 |
| `ma5` | float\|null | MA5 值 |
| `momentum_score` | int\|null | 动量/趋势强度评分 0-100 |
| `ema_ribbon` | `"green"`\|`"red"`\|null | EMA飘带方向：`ema5 > ema30` → green，否则 red（v3.6 去掉 mixed） |
| `ribbon_flip` | `"to_bull"`\|`"to_bear"`\|null | 近5日内飘带翻转：空转多 / 多转空 / 无翻转 |
| `dd60_pct` | float\|null | 60日跌幅%（从60日高点回撤），**<30 视为通过"过滤烂票"检查** |
| `dd60_ok` | bool\|null | 60日跌幅是否 <30% |
| `ms_discount_pct` | float\|null | 相对晨星公允价值的**上涨空间%** = `(fv − close) / close × 100`。正值=现价低于公允价值。**注意不是"折价率"**：58.2 表示"还有 58% 上行空间"，不是"比公允价值低 58%" |
| `ms_undervalued` | bool\|null | 是否晨星低估（close < morningstar_fair_value） |

**「3/3 全通过」的三项检查（2026-10-12 起）**

`GET /api/scores/overview` 与交易信号页对每只标的做三项独立检查，徽章显示通过数：

| # | 检查 | 判定字段 | 通过条件 |
|---|---|---|---|
| ① | 过滤烂票 | `dd60_ok` | 60 日跌幅 **< 30%**（跌太深的不碰） |
| ② | 晨星低估 | `ms_undervalued` | `close < morningstar_fair_value` |
| ③ | 评分确认 | `signal` | `total_score ≥ 80`（`STRONG_BUY`） |

- 徽章语义：**绿 3/3** / **黄 2/3** / **灰 0~1**
- 三项**同时**满足才叫「3/3 全通过」，是本系统最严格的一档筛子；`3/3` 的标的数量是日报固定字段
- 与「强买（STRONG_BUY）」的区别：强买只看 ③（评分≥80），3/3 还要求 ① 回撤可接受 + ② 有估值安全垫
- ⚠️ 高分可能来自单日暴跌（如财报暴雷），3/3 通过也不等于可以无脑买，需结合消息面打折（见 `docs/guides/troubleshooting.md` 第 16 条）

**前端展示建议：**

- **抄底机会区**：展示 `actionable` 列表（评分高 + 站上MA5 = 可执行）
- **主升浪区**：展示 `momentum_leaders` 列表（趋势追涨标的）
- `above_ma5=true` 的 BUY/STRONG_BUY 标的用绿色高亮
- `momentum_score>=70` 用火焰/火箭图标标识

**前端对接建议**

- 新增"机会速览"页面或 Dashboard 顶部卡片区
- 用 3 个区块/颜色分组展示：红色(STRONG_BUY) / 橙色(BUY) / 灰色(NO_ACTION)
- 加日期选择器可切换历史日期
- 点击标的跳转到该标的的详细评分页（调用 `/api/scores/latest?code=XXX&date=XXX`）
- 通用设计：接口只返回 code/score/signal，不关心评分具体怎么算，后续改评分规则不影响

---

### GET `/api/watchlist`

> **v2.6 变更**：数据来源从 `watchlist.json` 改为 SQLite `watchlist` 表，支持筛选参数。

返回标的池列表，支持按分类/状态/市场/关键词筛选。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `category` | query | `string` | 按分类过滤（如 `mag7`） |
| `status` | query | `string` | 按状态过滤: `watching` / `holding` / `exited` |
| `market` | query | `string` | 按市场过滤: `US` / `HK` |
| `search` | query | `string` | 模糊搜索 ticker/name/notes |

**响应 200**

```json
{
  "total": 40,
  "categories": { "mag7": "MAG7", "storage": "存储" },
  "watchlist": [
    {
      "code": "US.NVDA",
      "ticker": "NVDA",
      "name": "NVIDIA Corporation",
      "market": "US",
      "category": "mag7",
      "status": "watching",
      "tags": ["AI芯片", "GPU"],
      "target_price": null,
      "forward_pe": null,
      "trailing_pe": null,
      "market_cap": null,
      "current_price": null,
      "thesis": "",
      "notes": "",
      "recommended_strategy": "swing",
      "has_data": true,
      "created_at": "2026-05-06T00:00:00",
      "updated_at": "2026-05-06T00:00:00"
    }
  ]
}
```

> **`categories` 字段（2026-11-01 起）**：由 `config.get_categories()` 从 `watchlist` 表**实际存在的分类**聚合
> （按标的数降序，排除空分类与 `exited` 标的），标签取 `config._CATEGORY_LABELS`，未登记的分类直接回退为 key 本身。
> 此前该字段读自 `data/watchlist.json`（已删除），只包含 11 个过时分类。

**`recommended_strategy` 字段说明（v3.1+）：**

基于历史回测自动推荐的最优策略，可通过 `PATCH /api/watchlist/{code}` 手动修改。

| 值 | 含义 | 适合标的 | 回测参数 |
|-----|------|---------|---------|
| `hold_10d` | 买入持有10天 | 稳健大票(AAPL/SPY) | mode=hold, holding_days=10 |
| `hold_20d` | 买入持有20天 | 中长线标的(GOOGL/TSLA) | mode=hold, holding_days=20 |
| `swing` | 波段操作(恐慌买→恢复卖) | 周期性回调股(NVDA/MU/MCD) | mode=swing, threshold=60, exit_threshold=30 |
| `trend_ma5` | 趋势跟踪(止跌买+跌破MA5卖) | 高弹性成长股(AMD/INTC) | mode=trend, trail_ma=ma5, entry_confirm=above_ma5 |
| `trend_ma10` | 趋势跟踪(止跌买+跌破MA10卖) | 强势主线(META/IBIT) | mode=trend, trail_ma=ma10, entry_confirm=above_ma5 |
| `trend_ma20` | 趋势跟踪(止跌买+跌破MA20卖) | 长趋势(SNDK/MSTR/BABA) | mode=trend, trail_ma=ma20, entry_confirm=above_ma5 |

**前端展示建议：**
- 标的列表中用标签/颜色区分策略类型
- 点击标的时可用 `recommended_strategy` 对应参数自动填充回测面板
- 提供修改入口（下拉选择），调用 `PATCH /api/watchlist/{code} {"recommended_strategy": "trend_ma10"}`

---

### GET `/api/watchlist/{code}`

查询单只标的详情。

**Path Parameter:** `code` — Futu 格式代码（如 `US.AAPL`）

**响应 200:** 完整标的字段（同列表中的单条结构）

**不存在时:** `{"data": null, "message": "Stock US.XXXX not found in watchlist"}`

---

### POST `/api/watchlist`（需 OpenD 补全快照）

新增标的。自动从富途获取基础信息（name、sector、industry 等）。OpenD 离线时降级为手动填充。

**Request Body:**
```json
{
  "code": "US.PLTR",
  "category": "cloud",
  "tags": ["AI", "data"],
  "thesis": "Data analytics leader",
  "target_price": 30.0
}
```

**必填:** `code`

**响应 201:** `{"message": "Stock US.PLTR added to watchlist", "data": {...}}`

**已存在:** `{"data": null, "message": "Stock US.PLTR already exists in watchlist"}`

---

### PATCH `/api/watchlist/{code}`

修改标的可编辑字段（部分更新，只传需要改的字段）。

**可修改字段:** category, status, tags, target_price, stop_loss, analyst_target_mean, morningstar_fair_value, forward_pe, forward_eps, peg_ratio, revenue_growth, earnings_growth, profit_margin, roe, debt_to_equity, thesis, notes

**不可修改（返回 400）:** code, ticker, name, market, sector, industry, listing_date, trailing_pe, market_cap, current_price, dividend_yield, beta, created_at

**Request Body:**
```json
{"notes": "Q2 下调预期", "forward_pe": 25.0}
```

**响应 200:** `{"message": "Stock US.AAPL updated", "data": {...}, "updated_fields": ["notes", "forward_pe"]}`

---

### DELETE `/api/watchlist/{code}`

删除标的（仅从 watchlist 移除，不删历史 K 线/评分数据）。

**响应 200:** `{"message": "Stock US.PLTR removed from watchlist"}`

---

### POST `/api/watchlist/batch`

批量新增标的。

**Request Body:**
```json
{"codes": ["US.PLTR", "US.SNOW"], "category": "cloud", "tags": ["AI"]}
```

**响应 200:** `{"message": "2 stocks added, 0 skipped", "added": [...], "skipped": [...]}`

---

### POST `/api/watchlist/refresh-snapshot`（需 OpenD）

刷新标的静态快照字段（trailing_pe, market_cap, current_price 等）。需要 OpenD。

**Query Parameter:** `code`（可选，不传则刷新全部）

**响应 200:** `{"message": "Refreshed 38 stocks", "updated": 38, "failed": []}`

> 说明：`message` 由代码按 `f"Refreshed {updated} stocks"` 动态生成，`updated` 为成功刷新的只数，
> `failed` 为未取到快照的 code 列表。此前文档写的固定值 `40 / 38` 已改为与代码一致的形式。

---

### ~~GET `/api/stock-filter/search`~~ / ~~`/api/stock-filter/info`~~ — ⚠️ 从未实现，已删除

> **勘误（2026-10-12，2026-11-30 更新）**：本节此前记录了两个"条件选股"端点：
> `GET /api/stock-filter/search`（按市值/PE/价格/板块筛选）与 `GET /api/stock-filter/info`（单股信息预览）。
> 实测 `api_server.py` 的 **41 个路由中不存在这两个端点**；对应的前端选股页 `StockFilter.vue` 也已从仓库删除。
> 因此这两个端点属「文档写了、代码没有」，本文档已删除其参数与响应说明。
>
> 2026-11-30 起，原本「有实现但无路由」的 `stock_info_fetcher.search_stocks()` 已按决策**删除**，
> 条件选股功能彻底下线（无路由、无函数、无前端页面），不再保留。

---

### GET `/api/position-states`

返回持仓状态（来自 `position_state` 表）。

**请求参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|:---:|------|
| `code` | string | ✗ | 标的代码；不传则返回所有非 `EMPTY` 状态的持仓 |

**响应 200（传 code）**

```json
{"code": "US.AAPL", "state": "HOLDING", "entry_price": 210.5, "qty": 100, "updated_at": "2026-10-09 16:00:00"}
```

**响应 200（不传 code）**

```json
{"total": 3, "positions": [{"code": "US.AAPL", "state": "HOLDING", "...": "..."}]}
```

> `position_state` 表当前 **0 行**（模拟盘交易未产生状态记录时会为空），属正常。

---

### GET `/api/sell-log`

返回卖出日志，从 `config.TRADE_LOG_FILE`（`trade_log.jsonl`）读取 `type=SELL` 的记录。

**请求参数**

| 参数 | 类型 | 默认 | 约束 | 说明 |
|------|------|------|------|------|
| `code` | string | — | — | 标的代码，不传返回全部 |
| `days` | int | `30` | `1 ≤ days ≤ 365` | 回溯天数 |

**响应 200**

```json
{"total": 0, "records": []}
```

> 日志文件不存在时返回 `{"total": 0, "records": []}`。

---

### GET `/api/market-temperature`

返回最新一期的**指数温度**（6 个美股指数各一条），并附黄金/BTC 单资产温度。

> **2026-11-14 变更**：「标普-纳指温差」已**下线**（`spread` 字段从响应中移除）。
> 只有两个指数时它才有意义；扩到 6 个后它只是 15 个两两组合之一。相对强弱的替代方案见
> `GET /api/index-ytd-performance`（本文件下方）。详见 `specs/005-ytd-index-performance/`。

> **2026-11-14 扩展（当前契约）**：指数由 2 个扩到 **6 个**（新增 DIA / IWM / SOXX / RSP），
> 每条新增 `note` / `group` / `is_etf_proxy`；顶层新增 `groups` 供前端做三级导航。详见
> `specs/004-multi-index-temperature/`。**六个指数全部为 ETF 代理**——富途不提供
> `US.DJI` / `US.RUT` / `US.SOX` 的行情（实测 `last_price` 均为 0），因此 `indicators.price` 是
> ETF 价格，不是指数点位。
>
> **2026-11-10 结构变更**：市场温度已按指数拆分。顶层**不再返回** `composite_score` /
> `target_position_pct`（合并值已退役），改由 `indexes[]` 每条自带分数与仓位建议。详见
> `specs/003-split-market-temperature/`。
>
> **2026-10-19 口径反转**：**分数越高 = 越恐慌 = 越值得加仓**（与个股评分 `total_score` 同向）。
> 分数越低 = 越贪婪 = 应减仓。历史数据已做镜像迁移（`100-x`），全序列口径一致。

**请求参数**：无

**响应 200（2026-11-10 起）**

```json
{
  "date": "2026-11-09",
  "indexes": [
    {
      "key": "SPY",
      "code": "US.SPY",
      "label": "标普 500",
      "date": "2026-11-09",
      "composite_score": 70.3,
      "target_position_pct": 81.6,
      "market_status": "偏悲观",
      "action_suggestion": "积极加仓",
      "extreme_triggered": false,
      "extreme_level": "none",
      "leverage_tool": "none",
      "dimensions": [
        { "key": "daily_tech",     "label": "日线技术面", "score": 75.0, "weight": 0.50 },
        { "key": "weekly_tech",    "label": "周线技术面", "score": 81.9, "weight": 0.35 },
        { "key": "price_position", "label": "价格位置",   "score": 27.8, "weight": 0.15 }
      ],
      "indicators": {
        "price": 752.69,
        "daily_rsi": 48.7,
        "weekly_rsi": 26.4,
        "ma200_dev": 0.0306,
        "ath_drawdown": 0.037,
        "pos_52w": 0.81
      },
      "detail": {}
    },
    {
      "key": "QQQ",
      "code": "US.QQQ",
      "label": "纳斯达克 100",
      "date": "2026-11-09",
      "composite_score": 79.4,
      "target_position_pct": 91.6,
      "market_status": "偏悲观",
      "action_suggestion": "积极加仓",
      "extreme_triggered": true,
      "extreme_level": "light",
      "leverage_tool": "margin",
      "dimensions": [
        { "key": "daily_tech",     "label": "日线技术面", "score": 77.5, "weight": 0.50 },
        { "key": "weekly_tech",    "label": "周线技术面", "score": 92.7, "weight": 0.35 },
        { "key": "price_position", "label": "价格位置",   "score": 54.7, "weight": 0.15 }
      ],
      "indicators": {
        "price": 679.35,
        "daily_rsi": 45.6,
        "weekly_rsi": 24.3,
        "ma200_dev": -0.0025,
        "ath_drawdown": 0.1095,
        "pos_52w": 0.597
      },
      "detail": {}
    }
  ],
  "gld_temp": { "...": "结构见下方 gld_temp / btc_temp" },
  "btc_temp": { "...": "结构见下方 gld_temp / btc_temp" }
}
```

> 示例数据为虚构值（数值取自 2026-11-09 实盘库的实测结果，用于说明结构）。

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | string | 数据日期（最近一个已收盘交易日） |
| `indexes[]` | array | **固定 6 条**，顺序为 SPY、QQQ、DIA、IWM、SOXX、RSP（2026-11-14 起） |
| `indexes[].key` | string | `SPY` / `QQQ` / `DIA` / `IWM` / `SOXX` / `RSP` |
| `indexes[].group` | string | 固定 `us_index`，供前端分组 |
| `indexes[].is_etf_proxy` | bool | 固定 `true`：**点位是 ETF 价格，不是指数点位**（富途不提供 DJI/RUT/SOX 指数行情） |
| `indexes[].note` | string\|null | 口径提示；SOXX / RSP / DIA 非空，宽基为 `null` |
| `indexes[].composite_score` | float | 该指数温度 0~100（越高越恐慌、越值得加仓） |
| `indexes[].target_position_pct` | float | 该指数**自己**的建议仓位 30%~120%，**不是**组合闸门 |
| `indexes[].extreme_level` | string | `none` / `light` / `heavy`（按该指数自身日/周 RSI 判定） |
| `indexes[].dimensions[]` | array | 三维度分数与权重（50/35/15） |
| `indexes[].indicators` | object | 该指数关键指标快照 |
| `groups[]` | array | 三级导航的分组描述：`us_index`（美股，挂 6 个 key）/ `gold` / `btc` |
| `gld_temp` / `btc_temp` | object\|null | 单资产温度，实时计算；结构不变（见下） |

**六个指数清单（顺序即 `indexes[]` 顺序）**

| key | 代理 ETF | label | note |
|---|---|---|---|
| `SPY` | US.SPY | 标普 500 | — |
| `QQQ` | US.QQQ | 纳斯达克 100 | — |
| `DIA` | US.DIA | 道琼斯工业 | 30 只蓝筹、价格加权，与 SPY 相关性极高 |
| `IWM` | US.IWM | 罗素 2000 | — |
| `SOXX` | US.SOXX | 费城半导体 | **高波动周期行业，绝对水平不可与宽基比较** |
| `RSP` | US.RSP | 标普 500 等权 | 与 SPY 的背离反映市场宽度 |

`groups` 结构：

```json
"groups": [
  { "key": "us_index", "label": "美股",   "index_keys": ["SPY","QQQ","DIA","IWM","SOXX","RSP"] },
  { "key": "gold",     "label": "黄金",   "index_keys": [] },
  { "key": "btc",      "label": "比特币", "index_keys": [] }
]
```

> 顶层字段 `composite_score`、`target_position_pct`、`spy_price`、`qqq_price`、`spy_daily_rsi` 等
> **已全部移除**，对应数据改到 `indexes[].indicators`。

> ⚠️ **勘误（2026-11-10）**：以下为拆分**前**的旧结构，**已失效**，仅保留用于追溯历史响应。

> **v2.3 变更**：维度从 6 个精简为 3 个（移除了波动率/量能/避险维度）。
> `vol_score`、`volume_score`、`safe_haven_score`、`gld_price`、`vix_value` 字段保留但固定返回 `null`。
> 前端应只展示非 null 的维度。

**响应 200（旧结构，已失效）**

```json
{
  "date": "2026-10-16",
  "composite_score": 63.2,
  "target_position_pct": 76.3,
  "extreme_triggered": false,
  "leverage_tool": "none",
  "daily_tech_score": 84.7,
  "weekly_tech_score": 47.8,
  "vol_score": null,
  "price_score": 27.4,
  "volume_score": null,
  "safe_haven_score": null,
  "spy_price": 763.25,
  "qqq_price": 709.8,
  "gld_price": null,
  "vix_value": null,
  "spy_daily_rsi": 30.5,
  "qqq_daily_rsi": 15.5,
  "spy_weekly_rsi": 50.1,
  "qqq_weekly_rsi": 43.0,
  "spy_ma200_dev": 0.0535,
  "qqq_ma200_dev": 0.052,
  "spy_vol_ratio": 1.53,
  "qqq_vol_ratio": 1.86,
  "created_at": "2026-10-19 17:30:00",
  "detail": {
    "SPY_RSI": 30.5,
    "SPY_RSI_score": 70.0,
    "SPY_MACD_score": 63.1,
    "SPY_BB_pctB": 0.131,
    "SPY_BB_score": 86.9,
    "QQQ_RSI": 15.5,
    "QQQ_RSI_score": 90.0,
    "QQQ_MACD_score": 98.0,
    "QQQ_BB_pctB": -0.24,
    "QQQ_BB_score": 100.0,
    "SPY_Weekly_RSI": 50.1,
    "SPY_Weekly_RSI_score": 50.0,
    "SPY_Weekly_MACD_score": 50.0,
    "SPY_Weekly_BB_pctB": 0.642,
    "SPY_Weekly_BB_score": 35.8,
    "QQQ_Weekly_RSI": 43.0,
    "QQQ_Weekly_RSI_score": 60.0,
    "QQQ_Weekly_MACD_score": 32.7,
    "QQQ_Weekly_BB_pctB": 0.419,
    "QQQ_Weekly_BB_score": 58.1,
    "SPY_price": 763.25,
    "SPY_52w_score": 12.1,
    "SPY_ATH_drawdown": 0.0235,
    "SPY_ATH_score": 15.7,
    "SPY_MA200_dev": 0.0535,
    "SPY_MA200_score": 32.2,
    "QQQ_price": 709.8,
    "QQQ_52w_score": 25.6,
    "QQQ_ATH_drawdown": 0.0696,
    "QQQ_ATH_score": 46.4,
    "QQQ_MA200_dev": 0.052,
    "QQQ_MA200_score": 32.7
  }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `composite_score` | float | 综合评分 0~100（**越高越恐慌、越值得加仓**；2026-10-19 反转） |
| `target_position_pct` | float | 建议仓位 10%~120% |
| `extreme_triggered` | bool | 是否触发极端层（杠杆区） |
| `leverage_tool` | string | `none` / `margin` / `margin + OTM_call` |
| `daily_tech_score` | float | 日线技术面维度评分（权重 50%） |
| `weekly_tech_score` | float | 周线技术面维度评分（权重 35%） |
| `price_score` | float | 价格位置维度评分（权重 15%） |
| `vol_score` | null | 已废弃（v2.3 移除波动率维度） |
| `volume_score` | null | 已废弃（v2.3 移除量能维度） |
| `safe_haven_score` | null | 已废弃（v2.3 移除避险维度） |
| `detail` | object | 各子指标评分明细（供调试和前端展示） |

**v3.5 新增字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `gld_temp` | object\|null | 黄金（GLD）单资产温度评分，实时计算；数据不足时为 `null` |
| `btc_temp` | object\|null | 比特币（IBIT）单资产温度评分，实时计算；数据不足时为 `null` |

`gld_temp` / `btc_temp` 结构：

```json
{
  "label": "黄金",
  "code": "US.GLD",
  "composite_score": 59.2,
  "market_status": "略偏冷",
  "action_suggestion": "适度加仓",
  "price": 382.01,
  "daily_rsi": 50.4,
  "weekly_rsi": 39.9,
  "ma200_dev": -0.0795,
  "ath_drawdown": 0.2505,
  "pos_52w": 0.146,
  "daily_tech_score": 49.1,
  "weekly_tech_score": 62.6,
  "price_score": 85.1,
  "note": null
}
```

| 字段 | 说明 |
|------|------|
| `composite_score` | 综合温度 0~100 |
| `daily_tech_score` | 日线技术面维度（50%） |
| `weekly_tech_score` | 周线技术面维度（35%） |
| `price_score` | 价格位置维度（15%） |
| `ma200_dev` | MA200 偏离度（正=价格高于MA200） |
| `ath_drawdown` | 距历史最高价回撤（0=在ATH） |
| `pos_52w` | 52周位置（0=52w低，1=52w高） |
| `note` | 资产特殊说明（BTC 会提示"IBIT 历史样本有限"） |

> **阈值差异**：黄金 ATH 回撤满分线 25%（回撤 25% → 100 分，正常回调幅度大），MA200 偏离映射区间 ±20%；BTC 满分线 50%，映射区间 ±60%。方向均为「回撤越深/偏离越负 → 分越高」。

**无数据时（HTTP 200）**：`{"data": null, "message": "暂无市场温度数据，请先运行 trader-analysis temperature 命令"}`

---

### GET `/api/asset-temperature/history`

返回单资产（黄金 / 比特币）历史温度评分序列，用于趋势图。

> **注意**：接口实时滑窗计算，每次请求需遍历 N 个交易日逐一评分，响应时间约 1~2 秒。

**请求参数**

| 参数 | 位置 | 类型 | 默认值 | 约束 | 说明 |
|------|------|------|--------|------|------|
| `asset` | query | `string` | **必填** | `GLD` \| `BTC` | 资产 key |
| `days` | query | `integer` | `60` | 1 ≤ days ≤ 365 | 返回最近 N 个交易日 |

**响应 200**

```json
{
  "asset": "GLD",
  "history": [
    {"date": "2026-04-10", "composite_score": 68.8},
    {"date": "2026-04-11", "composite_score": 71.6},
    {"date": "2026-04-14", "composite_score": 77.3}
  ]
}
```

**数据不足时**：返回空数组 `{"asset": "GLD", "history": []}`

**前端调用示例**

```javascript
// trader.js
export const getAssetTemperatureHistory = (asset, days = 60) =>
  client.get('/api/asset-temperature/history', { params: { asset, days } })
```

#### 前端渲染映射规则

前端不做计算，只根据 `composite_score` 做查表映射：

**评分 → 市场状态 / 颜色 / 操作建议**（2026-10-19 镜像反转：高分=恐慌=加仓机会，蓝；低分=贪婪，红）：

| 评分区间 | 市场状态 | 颜色 | 背景色 | 操作建议 |
|---------|---------|------|--------|---------|
| 95 ~ 100 | 极端恐慌 | `#1a237e` | `#e8eaf6` | 融资+期权超配 |
| 85 ~ 95 | 极度恐慌 | `#1a5fb4` | `#d0e4f5` | 重仓逆势买入 |
| 70 ~ 85 | 偏悲观 | `#3584e4` | `#dbeafe` | 积极加仓 |
| 55 ~ 70 | 略偏冷 | `#62a0ea` | `#e0f2fe` | 适度加仓 |
| 45 ~ 55 | 中性 | `#9a9996` | `#f5f5f5` | 维持仓位 |
| 30 ~ 45 | 略偏热 | `#ff7800` | `#fff3e0` | 适度减仓 |
| 15 ~ 30 | 偏贪婪 | `#e66100` | `#fbe9e7` | 积极减仓 |
| 0 ~ 15 | 极度贪婪 | `#c01c28` | `#ffebee` | 大幅减仓 |

**杠杆工具文案映射：**

| `leverage_tool` 值 | 显示文案 | 补充说明 |
|-------------------|---------|---------|
| `"none"` | 不显示 | — |
| `"margin"` | 建议融资补仓（现货ETF） | 融资额度不超过净值30%，评分回升至45后偿还 |
| `"margin + OTM_call"` | 建议融资 + OTM Call期权超配 | 融资≤净值30% + 权利金≤净值10%，期权选30-60天轻度OTM |

**维度评分条颜色（通用）：**

| 评分 | 颜色 | 含义 |
|------|------|------|
| 0 ~ 20 | `#1565c0` | 深蓝（恐慌） |
| 20 ~ 40 | `#42a5f5` | 浅蓝 |
| 40 ~ 60 | `#9e9e9e` | 灰色（中性） |
| 60 ~ 80 | `#ff9800` | 橙色 |
| 80 ~ 100 | `#d32f2f` | 红色（贪婪） |

**前端仪表盘布局参考（v2.3 更新 — 3 维度）：**

```
┌─────────────────────────────────────────────────────────┐
│  市场温度仪表盘              更新时间: {created_at}       │
├─────────────────────────────────────────────────────────┤
│  综合评分: ████████████████░░░░  {composite_score} / 100│
│  市场状态: {查表得到的 label}                            │
│  建议仓位: {target_position_pct}%                       │
│  操作建议: {查表得到的 action}                           │
├─────────────────────────────────────────────────────────┤
│  维度拆解:                                              │
│  日线技术面 [50%]  ████████░░░░  {daily_tech_score}     │
│  周线技术面 [35%]  █████████░░░  {weekly_tech_score}    │
│  价格位置  [15%]  ███████░░░░░  {price_score}          │
├────────────────────────┬────────────────────────────────┤
│         SPY            │           QQQ                  │
│  价格: {spy_price}     │  价格: {qqq_price}            │
│  日RSI: {spy_daily_rsi}│  日RSI: {qqq_daily_rsi}       │
│  周RSI: {spy_weekly_rsi}│ 周RSI: {qqq_weekly_rsi}      │
│  MA200: {spy_ma200_dev}│  MA200: {qqq_ma200_dev}       │
└────────────────────────┴────────────────────────────────┘
```

---

### GET `/api/market-temperature/history`

返回各指数温度序列，用于趋势图。**2025-01-01 之前不提供**（更早的合并历史不做拆分回算）。温差序列已于 2026-11-14 下线。

**请求参数**

| 参数 | 位置 | 类型 | 默认值 | 约束 | 说明 |
|------|------|------|--------|------|------|
| `days` | query | `integer` | `465` | 1 ≤ days ≤ 600 | 每条序列最多返回最近 N 个点 |
| `start` | query | `string` | `2025-01-01` | YYYY-MM-DD | 起始日期；早于 2025-01-01 一律按 2025-01-01 处理 |

**响应 200**

```json
{
  "start": "2025-01-01",
  "series": [
    {
      "key": "SPY",
      "code": "US.SPY",
      "label": "标普 500",
      "points": [
        { "date": "2025-01-02", "composite_score": 52.1, "target_position_pct": 68.2 },
        { "date": "2026-11-09", "composite_score": 70.3, "target_position_pct": 81.6 }
      ]
    },
    {
      "key": "QQQ",
      "code": "US.QQQ",
      "label": "纳斯达克 100",
      "points": [
        { "date": "2025-01-02", "composite_score": 49.6, "target_position_pct": 66.4 },
        { "date": "2026-11-09", "composite_score": 79.4, "target_position_pct": 91.6 }
      ]
    }
  ]
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `start` | string | 实际生效的起始日期（已夹到 2025-01-01 之后） |
| `series[]` | array | 固定 6 条（SPY / QQQ / DIA / IWM / SOXX / RSP），`points` 按日期升序 |

> 示例数据为虚构值（日期与分数取自 2025-01-02 与 2026-11-09 的实测结果）。

> ⚠️ **勘误（2026-11-10）**：以下为拆分前的旧结构（`{"history": [...]}`），**已失效**，仅保留用于追溯。

**响应 200（旧结构，已失效）**

```json
{
  "history": [
    {
      "date": "2026-04-30",
      "composite_score": 72.5,
      "target_position_pct": 32.0,
      "extreme_triggered": false,
      "leverage_tool": "none",
      "daily_tech_score": 80.1,
      "weekly_tech_score": 62.3,
      "vol_score": null,
      "price_score": 85.2,
      "volume_score": null,
      "safe_haven_score": null
    }
  ]
}
```

> **前端注意**：`vol_score`、`volume_score`、`safe_haven_score` 固定为 `null`（已废弃维度），前端应跳过 null 值的维度不予渲染。

---

### GET `/api/index-ytd-performance`

各指数**今年以来涨跌幅**（YTD），以基准日收盘归一化为 0%。用于替代已下线的「标普-纳指温差」。

> **基准口径**：1 月 1 日美股休市，拿不到「1 月 1 日收盘价」，因此基准取
> **上年最后一个交易日收盘**（2026 年为 2025-12-31）。图上第一个点即基准日，恒为 0%；
> 第二个点（2026-01-02）已包含当天涨跌。

**请求参数**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `year` | integer | 当前年 | 年份；基准取该年的上年最后一个交易日 |

**响应 200**

```json
{
  "year": 2026,
  "base_date": "2025-12-31",
  "base_label": "以上年最后一个交易日（2025-12-31）收盘为 0 轴；1 月 1 日美股休市",
  "series": [
    {
      "key": "SPY",
      "code": "US.SPY",
      "label": "标普 500",
      "color": "#0550ae",
      "base_close": 680.06,
      "latest_pct": 10.93,
      "points": [
        { "date": "2025-12-31", "pct": 0.0 },
        { "date": "2026-01-02", "pct": 0.74 }
      ]
    }
  ],
  "ranking": [
    { "key": "SOXX", "label": "费城半导体", "pct": 48.99 },
    { "key": "RSP", "label": "标普 500 等权", "pct": 16.83 }
  ],
  "skipped": []
}
```

> 示例数据为虚构值（数值取自 2026-11-13 的实测结果，`points` 只列首两点示意）。

| 字段 | 类型 | 说明 |
|------|------|------|
| `year` | integer | 实际计算年份 |
| `base_date` | string\|null | 基准日（上年最后一个交易日）；无数据时为 `null` |
| `base_label` | string | 基准说明文案，前端直接展示 |
| `series[]` | array | 每条一个指数；`points` 按日期升序，首点恒为 `pct=0` |
| `series[].color` | string | 后端固定分配的线色，**不随排名变化** |
| `series[].base_close` | float | 基准日收盘价（分母） |
| `series[].latest_pct` | float | 最新一天的 YTD 百分比 |
| `ranking[]` | array | 按 `latest_pct` 降序，含 `key` / `label` / `pct` |
| `skipped[]` | array | 基准日缺失等原因未参与计算的指数，附 `reason`；前端不应为它们画线 |

**计算方式**：`pct = round((close / base_close − 1) × 100, 2)`，只读 `kline_indicators`，**不落库**。

---

### GET `/api/sector-rotation`

11 个行业板块的最新快照：温度、位置字段、相对强度、四象限归类、广度。

> **2026-11-14 新增（spec 006）**。板块温度与 6 个宽基指数**同算法、同阈值**，
> 因此板块温度可与指数温度直接比大小。全部为 SPDR ETF 代理（富途无行业指数行情）。
> 详见 `docs/modules/sector-rotation.md`。

**请求参数**：无

**响应 200**

```json
{
  "date": "2026-11-13",
  "sectors": [
    {
      "key": "XLK",
      "code": "US.XLK",
      "label": "科技",
      "note": null,
      "data_insufficient": false,
      "composite_score": 73.7,
      "target_position_pct": 84.0,
      "market_status": "偏悲观",
      "action_suggestion": "积极加仓",
      "extreme_triggered": false,
      "extreme_level": "none",
      "leverage_tool": "none",
      "vs_ma50_pct": -9.0,
      "vs_ma200_pct": -0.15,
      "ma50_above_ma200": true,
      "ath_drawdown_pct": 16.22,
      "pos_52w": 0.571,
      "rs_change_20d": -6.1,
      "quadrant": { "key": "oversold_weakening", "label": "超卖走弱" },
      "dimensions": [
        { "key": "daily_tech", "label": "日线技术面", "score": 67.6, "weight": 0.5 },
        { "key": "weekly_tech", "label": "周线技术面", "score": 86.3, "weight": 0.35 },
        { "key": "price_position", "label": "价格位置", "score": 64.5, "weight": 0.15 }
      ],
      "indicators": {
        "price": 170.28, "daily_rsi": 40.9, "weekly_rsi": 32.4,
        "ma200_dev": -0.0015, "ath_drawdown": 0.1622, "pos_52w": 0.571
      }
    }
  ],
  "breadth": { "ma200_above": 8, "total": 11 },
  "ranking": [ { "key": "XLK", "label": "科技", "composite_score": 73.7 } ],
  "notes": {
    "temperature": "温度越高 = 越恐慌 = 均值回归空间越大；与宽基指数同算法、同阈值",
    "rs": "RS = 板块 / SPY，20 日变化为正表示资金在流入、跑赢大盘",
    "quadrant": "阈值：温度 60 / RS20 的 0 轴；象限判定在后端统一完成，前端不重算",
    "threshold_shared": "板块与宽基共用同一套阈值（ATH 15% / MA200 ±15%），波动大的板块（能源/原材料/科技）会系统性偏高、防御类偏低"
  }
}
```

> 示例 `sectors` 只列 1 条，实际固定 11 条（`SECTOR_KEYS` 顺序）。

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | string | 数据日（各板块最新交易日的最大值） |
| `sectors[]` | array | **固定 11 条**，顺序即 `SECTOR_KEYS` |
| `sectors[].key` | string | `XLK`/`XLF`/`XLV`/`XLY`/`XLP`/`XLE`/`XLI`/`XLB`/`XLU`/`XLRE`/`XLC` |
| `sectors[].note` | string\|null | 口径提示；`XLE` / `XLB` 非空（高波动周期），其余 `null` |
| `sectors[].data_insufficient` | bool | 日线不足 200 根时为 `true`，此时 `composite_score` 为 `null` |
| `sectors[].composite_score` | float\|null | 温度 0~100，与指数温度同一套算法与阈值 |
| `sectors[].vs_ma50_pct` | float\|null | 相对 MA50 偏离（%） |
| `sectors[].vs_ma200_pct` | float\|null | 相对 MA200 偏离（%） |
| `sectors[].ma50_above_ma200` | bool\|null | 趋势排列；数据不足为 `null` |
| `sectors[].ath_drawdown_pct` | float\|null | 距历史最高收盘的回撤（%，正数） |
| `sectors[].pos_52w` | float\|null | 52 周区间位置 0~1 |
| `sectors[].rs_change_20d` | float\|null | **RS = 板块/SPY 的 20 日变化率（%）**；不足 21 点为 `null` |
| `sectors[].quadrant` | object | `{key, label}`；`key` 为 `oversold_improving` / `oversold_weakening` / `strong_improving` / `strong_weakening` / `unknown` |
| `breadth.ma200_above` | int | 11 个板块中 MA200 偏离为正的个数（0~11） |
| `breadth.total` | int | 有效板块总数（数据不足的不计） |
| `ranking[]` | array | 按 `composite_score` 降序 |
| `notes` | object | 四条口径说明文案，前端直接展示，不得自拼 |

**四象限方位**（图上）：温度向右增大，所以「超卖」在**右侧**。

| key | 条件 | 标签 | 方位 |
|---|---|---|---|
| `oversold_improving` | 温度 ≥ 60 且 RS20 > 0 | 超卖转强 | 右上 |
| `oversold_weakening` | 温度 ≥ 60 且 RS20 ≤ 0 | 超卖走弱 | 右下 |
| `strong_improving` | 温度 < 60 且 RS20 > 0 | 强势跑赢 | 左上 |
| `strong_weakening` | 温度 < 60 且 RS20 ≤ 0 | 强势转弱 | 左下 |

---

### GET `/api/sector-rotation/history`

板块广度历史 + SPY 收盘序列 + 各板块温度序列。

**请求参数**

| 参数 | 位置 | 类型 | 默认值 | 约束 | 说明 |
|------|------|------|--------|------|------|
| `days` | query | `integer` | `465` | 1 ≤ days ≤ 600 | 回溯交易日数 |
| `start` | query | `string` | `2025-01-01` | — | 起始日期；早于 2025-01-01 一律按 2025-01-01 处理 |

**响应 200**

```json
{
  "start": "2025-01-01",
  "total": 11,
  "breadth": [
    { "date": "2025-01-02", "above": 8, "total": 11 },
    { "date": "2026-11-13", "above": 8, "total": 11 }
  ],
  "spy": [
    { "date": "2025-01-02", "close": 588.2 }
  ],
  "series": [
    {
      "key": "XLK", "code": "US.XLK", "label": "科技", "note": null,
      "points": [
        { "date": "2025-01-02", "composite_score": 42.1, "target_position_pct": 60.9 }
      ]
    }
  ]
}
```

> 示例 `breadth` 与 `spy` 只列首末两点，实际各 465 点；`series` 固定 11 条。

| 字段 | 类型 | 说明 |
|------|------|------|
| `start` | string | 实际生效的起始日（已夹断到 2025-01-01） |
| `total` | int | 板块总数（11） |
| `breadth[]` | array | 每日广度：`above` = MA200 上方个数，`total` = 当日有效板块数 |
| `spy[]` | array | SPY 收盘，供广度图右轴叠加 |
| `series[]` | array | 11 条板块温度序列，`points` 按日期升序 |
| `series[].note` | string\|null | 同 `/api/sector-rotation` |

**计算方式**：温度取自 `market_temp_split`（`kind='sector'`，回算时写入）；
广度在同表按 `ma200_dev > 0` 统计，`ma200_dev` 为 `NULL` 的日期不出现（不伪造 0）。

---

## 信号回测

### GET `/api/backtest/run`

信号回测引擎，支持三种策略模式验证历史收益。

**请求参数**

| 参数 | 类型 | 默认值 | 约束 | 说明 |
|------|------|--------|------|------|
| `code` | string | **必填** | Futu格式 | 股票代码，如 `US.SNDK` |
| `mode` | string | `hold` | `hold`/`swing`/`trend`/`ribbon_long`/`ribbon_short` | 策略模式 |
| `threshold` | integer | `40` | 1-100 | 买入评分阈值 |
| `holding_days` | integer | `10` | 1-250 | [hold] 固定持有天数 |
| `exit_threshold` | integer | `30` | 1-100 | [swing] 评分回落卖出阈值 |
| `max_holding_days` | integer | `120` | 1-500 | [swing/trend] 最大持有天数 |
| `trail_ma` | string | `ma5` | `ma5`/`ma10`/`ma20` | [trend] 跟踪止盈均线 |
| `entry_confirm` | string | `none` | `none`/`above_ma5` | 买入确认：none=立即买, above_ma5=等站上MA5再买 |
| `cooldown` | string | `holding` | `none`/`holding`/`custom` | 冷却期策略 |
| `cooldown_days` | integer | — | 1-250 | [custom] 自定义冷却天数 |
| `start_date` | string | — | YYYY-MM-DD | 回测起始日 |
| `end_date` | string | — | YYYY-MM-DD | 回测截止日 |

**五种模式说明：**

| 模式 | 入场条件 | 出场条件 | 方向 | 适合场景 |
|------|---------|---------|------|---------|
| `hold` | 评分≥threshold | 固定持有N天后卖出 | 多头 | 验证信号质量 |
| `swing` | 评分≥threshold | 评分回落≤exit_threshold | 多头 | 情绪波段（恐慌买→恢复卖） |
| `trend` | 评分≥threshold | 收盘价跌破trail_ma | 多头 | 强势股趋势跟踪 |
| `ribbon_long` | EMA飘带空转多（ema5上穿ema30） | EMA飘带多转空（ema5下穿ema30） | 多头 | 大市值长牛股趋势确认，无需阈值参数 |
| `ribbon_short` | EMA飘带多转空（ema5下穿ema30） | EMA飘带空转多（ema5上穿ema30） | 空头 | 验证做空飘带策略，收益率=(入场价-出场价)/入场价 |

> `ribbon_long`/`ribbon_short` 模式不使用 `threshold` 参数，信号完全由 EMA 飘带翻转驱动。

**响应 200（有数据）：**

```json
{
  "code": "US.SNDK",
  "mode": "trend",
  "params": {
    "mode": "trend",
    "threshold": 40,
    "holding_days": null,
    "exit_threshold": null,
    "max_holding_days": 120,
    "trail_ma": "ma10",
    "cooldown": "holding",
    "start_date": "2025-05-05",
    "end_date": "2026-05-08"
  },
  "summary": {
    "total_signals": 20,
    "completed_trades": 18,
    "win_count": 11,
    "loss_count": 7,
    "win_rate": 61.1,
    "avg_return_pct": 16.06,
    "median_return_pct": 2.90,
    "max_return_pct": 161.88,
    "min_return_pct": -20.33,
    "total_return_pct": 289.10,
    "avg_holding_days": 8.5,
    "sharpe_like": 0.36,
    "profit_factor": 7.05
  },
  "trades": [
    {
      "signal_date": "2025-12-17",
      "entry_price": 206.83,
      "exit_date": "2026-02-10",
      "exit_price": 541.64,
      "return_pct": 161.88,
      "holding_days": 36,
      "entry_score": 60.7,
      "exit_score": null,
      "exit_reason": "below_ma10",
      "signal": "BUY",
      "status": "complete"
    }
  ]
}
```

**响应 200（无数据）：**

```json
{
  "data": null,
  "message": "US.SNDK 暂无评分数据"
}
```

**前端对接要点：**

- `params` 中不适用当前模式的字段为 `null`（如 hold 模式下 `exit_threshold=null`）
- `trades[].exit_reason` 取值：`hold`（固定天数）/ `score_drop`（评分回落）/ `below_ma5`/`below_ma10`/`below_ma20`（跌破均线）/ `max_holding`（超时强制卖出）/ `incomplete`（数据不足）
- `status="incomplete"` 的交易不计入 summary 统计
- 前端建议用 Tab 切换三种模式，每个模式展示对应参数输入框

---

## 止盈止损

### GET `/api/tp-sl`

基于 ATR（波动率）+ 支撑/阻力位（技术面）的混合算法，自动计算止盈止损价位。

**请求参数**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | string | 是 | - | 标的代码（Futu 格式，如 `US.AAPL`） |
| `atr_multiplier` | float | 否 | 2.0 | ATR 止损乘数（0.5~5.0） |
| `min_rr_ratio` | float | 否 | 2.0 | 最低风险回报比（1.0~10.0） |

**成功响应**

```json
{
  "code": "US.NVDA",
  "current_price": 219.44,
  "date": "2026-05-11",
  "atr14": 6.76,
  "stop_loss": {
    "price": 205.92,
    "method": "atr",
    "atr_stop": 205.92,
    "support_stop": 204.69,
    "support_type": "ma20",
    "distance_pct": 0.0616
  },
  "take_profit": {
    "price": 246.48,
    "method": "rr_ratio",
    "rr_target": 246.48,
    "resistance_target": null,
    "resistance_type": null,
    "distance_pct": 0.1232
  },
  "risk_reward_ratio": 2.0,
  "risk_per_share": 13.52,
  "reward_per_share": 27.04,
  "support_levels": {
    "ma20": 204.69,
    "ma60": 189.17,
    "boll_lower": 190.45,
    "swing_low_nearest": 194.74,
    "swing_low_strongest": 164.27
  },
  "resistance_levels": {
    "boll_upper": 218.92,
    "swing_high_nearest": 216.82,
    "swing_high_strongest": 216.82
  },
  "position_sizing": {
    "risk_1pct_of_10k": 7
  },
  "timestamp": "2026-05-12 21:13:59"
}
```

**无数据时**

```json
{"data": null, "message": "US.GDXU 暂无日线数据，请等待历史数据导入完成"}
```

**算法说明**

- **止损** = max(ATR止损, 支撑位止损) — 取较紧者，保证不低于波动率底线
- **止盈** = min(阻力位, R:R目标) — 取较保守者，阻力位优先
- **支撑候选**：MA20、MA60、布林下轨、近期 swing low
- **阻力候选**：布林上轨、近期 swing high
- **仓位建议**：以 $10,000 账户、1% 最大风险计算建议股数

---

## 网格交易

### GET `/api/grid/status`

查看网格交易引擎运行状态。

**请求参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `config_id` | integer（必填） | 网格配置 ID |

**响应 200：**

```json
{
  "config_id": 1,
  "code": "US.GLD",
  "status": "running",
  "env": "simulate",
  "params": {
    "price_upper": 260.0,
    "price_lower": 240.0,
    "grid_count": 10,
    "grid_spacing": 2.0,
    "order_qty": 10,
    "max_position": 100
  },
  "state": {
    "current_position": 30,
    "cost_basis": 245.20,
    "daily_pnl": 42.50,
    "daily_trades": 6,
    "last_price": 248.50,
    "grid_status": {"0":"bought","1":"bought","2":"bought","3":"empty","4":"empty"}
  },
  "grid_lines": [240.0, 242.0, 244.0, 246.0, 248.0, 250.0, 252.0, 254.0, 256.0, 258.0, 260.0]
}
```

### GET `/api/grid/orders`

查看网格交易历史记录。

**请求参数**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `config_id` | integer | **必填** | 网格配置 ID |
| `limit` | integer | `50` | 返回条数（1-500） |

**响应 200：**

```json
{
  "total": 128,
  "orders": [
    {
      "id": 128,
      "config_id": 1,
      "code": "US.GLD",
      "env": "simulate",
      "direction": "SELL",
      "grid_level": 4,
      "grid_price": 248.0,
      "order_qty": 10,
      "order_id": "123456",
      "fill_price": 248.05,
      "fill_qty": 10,
      "status": "filled",
      "pnl": 28.50,
      "triggered_at": "2026-05-06 14:23:15",
      "filled_at": "2026-05-06 14:23:16"
    }
  ]
}
```

---

---

## 技术分析辅助决策

### GET `/api/analysis`

基于本地 DB 中的 OHLCV + 技术指标，返回支撑/压力位、技术形态信号、趋势判断，无需 OpenD。

**请求参数**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 必填 | 标的代码，如 `US.MU` |
| `ktype` | string | `"1d"` | `1d` \| `1w`（`4h` 已于 2026-11-08 下线，传 `4h` 返回 422） |
| `date` | string | 不传取最新 | 指定日期 `YYYY-MM-DD` |

**响应 200**

```json
{
  "code": "US.MU",
  "ktype": "1d",
  "date": "2026-07-03",
  "close": 976.0,
  "supports": [
    {"price": 951.2, "strength": 3, "label": "近期低点×3", "type": "swing_low",
     "date": "2026-06-18", "bars_ago": 11, "pct": 2.5,
     "is_key": false, "is_nearest": true, "dow_context": "涨潮中支撑有效性较高"},
    {"price": 962.1, "strength": 1, "label": "MA250", "type": "ma",
     "date": null, "bars_ago": null, "pct": 1.4,
     "is_key": true, "is_nearest": false, "dow_context": "涨潮中支撑有效性较高"}
  ],
  "resistances": [
    {"price": 1064.0, "strength": 2, "label": "近期高点×2", "type": "swing_high",
     "date": "2026-06-30", "bars_ago": 3, "pct": 9.0, "is_key": false, "is_nearest": true},
    {"price": 1033.0, "strength": 1, "label": "MA20", "type": "ma",
     "date": null, "bars_ago": null, "pct": 5.8, "is_key": false, "is_nearest": false}
  ],
  "patterns": [
    {"id": "macd_bear", "label": "MACD死区", "bullish": false, "desc": "DIF<DEA，动量偏空"},
    {"id": "vol_spike", "label": "放量(2.1x均量)", "bullish": null, "desc": "成交量显著放大，注意结合价格方向判断"}
  ],
  "trend": {
    "primary": "up",
    "short_term": "down",
    "rsi12": 44.2,
    "macd_bias": "bearish",
    "bb_pct_b": 0.31,
    "vol_ratio": 1.85,
    "atr14": 38.5,
    "atr_pct": 0.039
  }
}
```

**supports / resistances 字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `price` | float | 价位（四位小数） |
| `strength` | int | 强度（命中次数 × 近期权重，近 30 根内的命中权重 ×2，越大越可靠） |
| `label` | string | 描述，如"近期低点×3"、"MA20" |
| `type` | string | `swing_low` / `swing_high` / `ma` |
| `pct` | float | 距现价百分比（绝对值） |
| `is_key` | bool | 是否为关键位（当前为 MA60） |
| `is_nearest` | bool | 是否为**离现价最近的一道**支撑/压力（前端用于高亮 + 只给它显示价格轴标签） |
| `date` | string\|null | 该关键位由哪根 K 线形成。MA 类为动态位，固定 `null`；4H 周期为完整时间戳 `"2026-10-08 16:00:00"` |
| `bars_ago` | int\|null | 距今多少根 K 线（**从尾部计数**，`0` = 最后一根）。MA 类为 `null`；4H 周期 1 天 4 根，故数值约为日线的 4 倍 |
| `dow_context` | string | 道氏层级上下文文案，**仅 supports 项携带**，如"涨潮中支撑有效性较高" |

> **前端定位 K 线的正确方式**：用 `bars_ago` 反推序号 `idx = data.length - 1 - bars_ago`，再取 `data[idx].date` 作为时间轴取值。
> 不要直接拿 `date` 字段去匹配 K 线时间轴 —— 日线的 `date` 是 `"2026-10-09"`，而 4H 的 `date` 是 `"2026-10-09 16:00:00"`，且 `/api/indicators` 返回的 4H 时间轴已转成 Unix 时间戳，格式对不上。

**⚠️ 算法来源（命名易误解）**

supports/resistances 由 `technical_analysis.find_support_resistance()` 计算，算法为：

1. **Swing Pivot 检测** — 左右各 `n=2` 根确认的分形极值（`high[i]` 不高于前后各 2 根 → swing high）
2. **价格聚类** — 按 `atr14 × 0.6` 的价格距离把邻近 pivot 合并，取簇内均价为价位，簇内命中次数为强度（近 30 根内的簇权重 ×2）
3. **均线动态位** — MA20/60/120/250 中距现价 ±25% 以内的并入，强度固定为 1
4. **过滤** — 距现价 ±25% 以外丢弃；支撑只保留现价下方的、压力只保留现价上方的（`type=ma` 除外）

这是**结构型/统计型支撑压力检测**，**不是利弗莫尔（Livermore）关键点模型**。两者常被混称，但语义不同：

| | 本接口的支撑/压力位 | 利弗莫尔关键点 |
|---|---|---|
| 定义 | 历史上被多次触及、经聚类平均的价格区域 | 一轮「正常回调」结束后趋势可望延续的**突破价位** |
| 方向 | 双向对称：下方=支撑（低吸参考），上方=压力（减仓参考） | **单向**：向上突破=买、向下跌破=离场 |
| 触发 | 价格**接近**该位 | 价格**穿越**该位（突破单） |
| 量能 | 不参与计算 | 必须放量确认 |
| 趋势前提 | 无 | 只在主要趋势方向上使用 |
| 产物 | 一组离散价位（每侧最多 5） | 单个「当前最关键的价位」+ 动作指令 |

因此前端 UI 与文档统一称「支撑压力位」，不冠以「利弗莫尔」之名。若要引入真正的利弗莫尔逻辑，
应作为**独立信号模块**（参照 `ema_cross_detector.py` 的独立信号日志模式），而不要并入
`total_score` —— 后者是纯均值回归范式，与突破买点在方向上相反。

**patterns 字段说明**

| 字段 | 说明 |
|------|------|
| `id` | 信号标识符 |
| `label` | 显示文案 |
| `bullish` | `true`=多头信号 / `false`=空头信号 / `null`=中性（需看方向） |
| `desc` | 详细描述 |

**支持的17类信号：** `ma_bull` / `ma_bear` / `ema_ribbon_bull` / `ema_ribbon_bear` / `golden_cross_fast` / `death_cross_fast` / `golden_cross_slow` / `death_cross_slow` / `macd_bull` / `macd_bear` / `macd_golden` / `macd_death` / `rsi_overbought` / `rsi_oversold` / `bb_upper_break` / `bb_lower_break` / `vol_spike`

**trend 字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `primary` | string | 主趋势：`up`/`down`/`sideways`（基于 MA20/60/120 排列） |
| `short_term` | string | 短期趋势：`up`/`down`/`sideways`（基于 close vs MA5/MA20） |
| `rsi12` | float\|null | RSI12 原始值 |
| `macd_bias` | string | MACD 偏向：`bullish`/`bearish`/`neutral` |
| `bb_pct_b` | float\|null | 布林带 %B（0=下轨，1=上轨） |
| `vol_ratio` | float\|null | 成交量比（volume / vol_ma20） |
| `atr14` | float\|null | ATR14 绝对值 |
| `atr_pct` | float\|null | ATR14 / close，波动率百分比 |

**数据不足时（HTTP 200）**

```json
{"data": null, "message": "US.MU 数据不足（需至少 20 根），请先更新行情"}
```

---

## 利弗莫尔关键点（独立信号体系）

> ⚠️ **体系定位**：本组接口对应的是**利弗莫尔式突破交易**，与项目主评分 `total_score`（6 因子均值回归）
> **方向相反** —— 评分买超卖、本模块买突破。因此：
>
> - **不并入 `total_score`**，也不参与 `/api/scores/*` 的任何计算
> - **不写 `top_signal_log` / `bottom_signal_log`**，独立落 `livermore_signal_log`
> - 与 `/api/analysis` 的支撑压力位**不是同一套算法**：后者是 Swing Pivot 聚类的双向静态价位，
>   本模块是带量能确认、只在顺势方向使用的**突破触发价**
>
> 实现见 `futu_strategy/livermore_detector.py`，核心概念映射：

| 利弗莫尔概念 | 本模块映射 |
|---|---|
| 关键点（Pivotal Point） | **整理平台（窄幅箱体）的上沿**，用箱体内**收盘价**最高点定义（抗插针影线） |
| 反转关键点 | 箱体建立时中期趋势未转多（MA20 ≤ MA60）→ 建仓点 |
| 连续关键点 | 趋势已向上（MA20 > MA60）→ 加仓点 |
| 量能确认 | `volume / vol_ma20 ≥ 1.5` |
| 顺势过滤 | 周线潮汐向上（`LIV_REQUIRE_TIDE_UP`） |
| 龙头股 | 60 日相对强度 ≥ 5%（`LIV_LEADER_RS60`） |
| 止损 | 关键点 − 0.5×ATR（下限为箱体下沿） |
| 金字塔加仓 | 关键点上方 1 / 2 / 3 × ATR |

**信号类型**

| signal_type | 方向 | 含义 |
|---|---|---|
| `LIV_PIVOT_BREAK_REVERSAL` | 做多 | 反转关键点突破（建仓） |
| `LIV_PIVOT_BREAK_CONTINUATION` | 做多 | 连续关键点突破（加仓） |
| `LIV_NEAR_PIVOT` | 做多 | 逼近关键点（下方 `LIV_NEAR_PIVOT_PCT` 以内，预备名单） |
| `LIV_FAILED_BREAKOUT` | 风险 | 假突破（近 3 根内曾突破、今日收回箱体内） |
| `LIV_STOP_TRIGGERED` | 风险 | 跌破关键点止损位（近 15 根内突破过才判定） |
| `LIV_CLIMAX_WARNING` | 风险 | 高位放量滞涨（量比 ≥2 + 高位 + RSI ≥70 + 涨幅有限） |

### GET `/api/livermore/signals`

全池扫描（按 `watchlist` 表当前标的数；2026-10 在 195 只规模下实测约 2.1 秒，数量变化后耗时随之变化），按四个分组返回。

**请求参数**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `date` | string | 不传取最新 | 指定日期回算 `YYYY-MM-DD`（回算时周线与基准 SPY **同步按日期截断**，避免前视偏差） |
| `source` | string | `"live"` | `live`=实时扫描（含全部四个分组）\| `db`=读 `livermore_signal_log` 历史（用于回溯/回测，需先跑过 `scan-signals`） |
| `all` | bool | `false` | `true`=关闭周线潮汐过滤，返回全部突破 |
| `refresh` | bool | `false` | `true`=忽略内存缓存强制重算（仅 `live`；缓存 TTL 见 `config.LIV_CACHE_TTL`，默认 300 秒） |

**响应 200**

```json
{
  "source": "live",
  "date": "2026-10-09",
  "require_tide_up": true,
  "universe": 195,
  "scanned": 183,
  "stats": {
    "breakouts": 10, "reversal": 1, "continuation": 9,
    "near_pivots": 11, "above_pivot": 10, "dangers": 11,
    "dangers_stop": 9, "dangers_failed": 2, "dangers_climax": 0,
    "leaders": 50, "filtered_by_tide": 25, "no_platform": 12,
    "tide_up": 85, "tide_down": 97, "tide_unknown": 1
  },
  "bench": {"ret_20": 1.87, "ret_60": 3.33},
  "available_dates": [{"date": "2026-10-09", "n": 54}],
  "breakouts": [...], "near_pivots": [...], "above_pivot": [...], "dangers": [...],
  "skipped": [{"code": "US.ARM", "name": "Arm Holdings", "reason": "近 60 根内无有效整理平台", "daily_bars": 119}],
  "message": null
}
```

**四个分组**

| 分组 | 含义 |
|------|------|
| `breakouts` | 关键点突破（今日首次收于箱体上沿之上，含量能/潮汐/强度） |
| `near_pivots` | 逼近关键点（在下方 2% 以内，尚未突破的预备名单） |
| `above_pivot` | 已在关键点上方（突破后延续，回踩加仓参考）—— **仅 `source=live` 有** |
| `dangers` | 风险信号（假突破 / 跌破止损 / 高位放量滞涨） |

**分组行字段**：四个分组的行都是 **`/api/livermore/detail` 的 panorama 全字段**，
外加 `signal_type` / `signal_label` / `strength` / `description` 四个信号字段：

`code / name / date / state / context / close / pivotal / dist_pct / days_above /
platform_upper / platform_lower / platform_bars / platform_range_pct / platform_amp_pct /
platform_start_date / platform_stop_date / platform_start_bars_ago / platform_end_bars_ago /
prior_high / prior_high_dist_pct / breakout_is_new_high / new_high_250 /
stop / stop_dist_pct / atr14 / pyramid / tide / tide_period / tide_note / wave / ma20 / ma60 /
vol_ratio / ret_20 / ret_60 / rs_20 / rs_60 / is_leader / daily_bars / weekly_bars /
range_high / range_high_bars / range_high_dist_pct / high_250 / has_250_bars`

> ⚠️ `above_pivot` 的行**没有 `signal_type`**（它是「状态」而不是一条信号），
> 只有 `signal_label`（固定为「已在关键点上方」）。前端渲染时不要假设该字段存在。

**`source=db` 的差异**：读 `livermore_signal_log`，行由 `_livermore_group_rows()` 组装，
字段集比 `live` 少（无 `pyramid` / `ma20/ma60` / `range_high*` 等），
且 `above_pivot` 恒为空、`scanned`/`universe`/`bench` 为 `null`/`{}`、`stats.filtered_by_tide` 为 0。

**幂等性**：`livermore_signal_log` 带 `UNIQUE(code, date, signal_type)`，落库用 `INSERT OR REPLACE`，
重复跑 `scan-signals` 不会翻倍（不同于 `top/bottom_signal_log`）。

#### 三个反直觉的坑（改 `livermore_detector.py` 前必读）

| # | 坑 | 为什么容易改错 |
|---|---|---|
| 1 | **止损位只在「突破之后」才有意义** | 未突破时价格天然低于止损位（止损 = 关键点 − 0.5×ATR）。若用「价格 < 止损」去否决 `NEAR_PIVOT`，会把所有逼近信号全部误杀 |
| 2 | **假突破 / 跌破止损必须先判定，并否决逼近名单** | 同一只票可能既满足「逼近关键点」又已 `STOP_TRIGGERED`。判定顺序错了，它就会同时出现在「预备买入」和「危险」两个名单里 |
| 3 | **危险信号必须按 `code` 去重** | 一只票可能同时触发 `FAILED_BREAKOUT` + `CLIMAX_WARNING`，不去重会让 `dangers` 长度虚高、`stats` 对不上 |

#### 改完必验的三条自洽不变量

```python
assert len(breakouts) + len(near_pivots) + len(above_pivot) + len(dangers) == 四分组实际长度
assert len(dangers) == len({d["code"] for d in dangers})        # 按 code 无重复
assert not ({p["code"] for p in near_pivots} & {d["code"] for d in dangers})  # 两集合不相交
assert stats["breakouts"] == len(breakouts)  # 各分组计数与 stats 一致
```

> 这三条不是「风格建议」，是**回归红线**：改动 detector 后先在本地跑一遍 `/api/livermore/signals`
> 再取数。另外 uvicorn 不带 `--reload` 时不会加载非入口文件，**改完必须按进程树重启后端**，
> 否则你看到的还是旧代码的输出（详见 `docs/guides/troubleshooting.md`）。

### GET `/api/livermore/detail`

单只标的的关键点全景，供 K 线图直接画线与抽屉展示。

**请求参数**

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 必填 | 标的代码，如 `US.AAPL` |
| `date` | string | 不传取最新 | 指定日期 `YYYY-MM-DD` |

**响应 200**

```json
{
  "code": "US.AAPL", "name": "Apple Inc.", "date": "2026-10-09",
  "panorama": {
    "state": "approaching", "context": "continuation",
    "pivotal": 341.07, "dist_pct": -1.3, "days_above": 0,
    "platform_upper": 341.07, "platform_lower": 314.58, "platform_bars": 25,
    "platform_range_pct": 8.02, "platform_amp_pct": 10.88,
    "platform_start_date": "2026-08-26", "platform_stop_date": "2026-09-18",
    "platform_start_bars_ago": 30, "platform_end_bars_ago": 6,
    "prior_high": 344.5699, "prior_high_dist_pct": -2.3, "breakout_is_new_high": false,
    "stop": 337.6977, "stop_dist_pct": -0.31, "atr14": 6.7447,
    "pyramid": [{"level": 1, "price": 347.8147, "pct_from_pivotal": 1.98, "reached": false}],
    "tide": "up", "tide_period": [20, 60], "tide_note": "标准周期", "wave": "up",
    "ma20": 330.56, "ma60": 330.78, "vol_ratio": 1.0,
    "rs_20": -0.55, "rs_60": -2.0, "is_leader": false,
    "daily_bars": 300, "weekly_bars": 128
  },
  "levels": [
    {"price": 341.07,   "role": "pivotal",        "label": "关键点",   "bars_ago": 6},
    {"price": 344.5699, "role": "prior_high",     "label": "前高",     "bars_ago": null},
    {"price": 314.58,   "role": "platform_lower", "label": "箱体下沿", "bars_ago": 6},
    {"price": 337.6977, "role": "stop",           "label": "止损",     "bars_ago": 6},
    {"price": 347.8147, "role": "pyramid_1",      "label": "加仓1",    "bars_ago": null}
  ],
  "signals": [
    {"signal_type": "LIV_NEAR_PIVOT", "label": "逼近关键点", "bullish": true,
     "strength": 0.59, "description": "...", "detail": {...}}
  ]
}
```

**`panorama.state` 取值**：`above`（关键点上方）/ `approaching`（关键点下方 2% 内）/ `below`（关键点下方）/
`platform`（箱体内震荡）/ `no_platform`（无有效平台）。

**`levels[].role` 取值**：`pivotal` / `prior_high` / `platform_lower` / `stop` / `pyramid_1..3`。
`bars_ago` 为**从尾部计数的根数**，前端定位 K 线统一用 `idx = data.length - 1 - bars_ago`
（**不要用 `date` 匹配时间轴**，日线是 `"2026-10-09"` 而 4H 是 `"2026-10-09 16:00:00"`）。

> ⚠️ **前端实际只绘制 3 个 role**：`pivotal` / `platform_lower` / `stop`。刻意不画 `prior_high`
> （通常与 `/api/analysis` 的压力位几乎重合，实测 AAPL 前高 344.57 vs 压力 344.30，差 0.08%）
> 与金字塔位（3 道线会让图面过载）。接口仍完整返回，供其他消费方使用。

**`panorama.pyramid[].level` 说明**：`reached=true` 表示现价已站上该级加仓位。

**无有效整理平台时（HTTP 200）**：仍返回 `panorama`，但 `pivotal == null`，
并在 `panorama.skip_reason` 里给出原因（如「近 60 根内无有效整理平台」），`levels` 与 `signals` 均为空数组。

**完全无日线数据时（HTTP 200）**

```json
{"data": null, "message": "US.AIQUY 无日线数据"}
```

---

## 内容生成（自媒体文案 + 复盘）

### GET `/api/content-generator`

生成单标的的自媒体发布文案（小红书/知乎/公众号），基于道氏趋势 + 估值信号。

**参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `code` | str | 是 | 标的代码，如 `US.AVGO` |
| `platform` | str | 否 | `xiaohongshu`/`zhihu`/`gongzhonghao`，不传返回全部 |
| `date` | str | 否 | 评分日期 `YYYY-MM-DD`，不传取最新 |

**响应 200**

```json
{
  "code": "US.AVGO",
  "date": "2026-08-19",
  "content": {
    "xiaohongshu": {"title": "...", "body": "...", "hashtags": ["量化交易", "..."]},
    "zhihu": {"title": "...", "body": "...", "hashtags": []},
    "gongzhonghao": {"title": "...", "body": "...", "hashtags": []}
  }
}
```

### GET `/api/review`

生成市场复盘报告（日复盘/周复盘），覆盖大盘（标普/纳指/黄金/比特币）+ 七姐妹 + 交易机会。

**参数**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | str | 否 | `daily`（日复盘）/ `weekly`（周复盘），默认 `daily` |
| `date` | str | 否 | 日期，不传取最新 |

**响应 200**

```json
{
  "type": "weekly",
  "date": "2026-08-17",
  "title": "市场周复盘（2026-08-17）",
  "body": "# 市场周复盘...（Markdown 格式）",
  "macro": [{"code": "US.SPY", "label": "标普500", "close": 769.06, "change_pct": -0.19, "trend": "多头", "rsi": 72.3}],
  "mag7": [{"code": "US.AAPL", "label": "苹果", "close": 316.83, ...}],
  "picks": [{"code": "US.AVGO", "score": 87.4, "discount_pct": 79.3, "signal": "顺势做多"}]
}
```

### 内容模板管理

文案与复盘的模板存储在 SQLite `content_templates` 表，使用 `{占位符}` 语法渲染，支持在线编辑。

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/content-templates` | GET | 列出所有模板 |
| `/api/content-templates/{key}` | PUT | 更新模板（body: `{title, body, hashtags}`） |
| `/api/content-templates/{key}` | DELETE | 删除自定义模板，回退默认 |

模板 key：`pick_xiaohongshu` / `pick_zhihu` / `pick_gongzhonghao` / `review_asset_line` / `review_skeleton`。

---

## 响应状态码

| HTTP 状态码 | 含义 |
|------------|------|
| `200` | 成功（含"无数据"情况） |
| `201` | `POST /api/watchlist` 新增成功时固定返回（端点 `status_code=201`） |
| `422` | 请求参数校验失败（如 ktype 传了非法值，FastAPI 标准格式） |

> **v2.3 变更**：所有"无数据"场景从 HTTP 404 改为 HTTP 200，前端不再需要 catch 404。
>
> ⚠️ **勘误（2026-11-30）**：此前写「所有无数据统一 `{data: null, message}`」过于绝对。实际分两类：
> **按标的查询**的端点（`indicators` / `scores/latest` / `fundamental` 等）返回 `{data: null, message}`；
> **列表 / 序列类**端点返回空数组（`[]`），例如 `/api/indicators`、`/api/asset-temperature/history`、`/api/grid/orders`；
> `/api/daily-picks` 无候选时返回 `{data: [], message}`。业务端点当前不主动抛 404。

---

## 附录：端点分组与实现说明

**按分组统计**（合计 **40 个业务端点 + 1 个健康检查 = 41 条路由**，其中 **8 个写端点**；2026-11-30 核对）

| 分组 | 端点数 | 说明 |
|------|--------|------|
| 健康检查 | 1 | `GET /health` |
| 指标 | 2 | `/api/indicators`、`/api/indicators/latest` |
| 个股评分 | 2 | `/api/scores/latest`、`/api/scores/overview` |
| 标的池 CRUD | 7 | `GET/POST /api/watchlist`、`GET/PATCH/DELETE /api/watchlist/{code}`、`batch`、`refresh-snapshot` |
| 市场温度 | 6 | `/api/market-temperature`、`/market-temperature/history`、`/asset-temperature/history`、`/index-ytd-performance`、`/sector-rotation`、`/sector-rotation/history` |
| 信号 | 6 | `top-signals`、`bottom-signals`、`ema-cross-signals`、`trade-signals`、`livermore/signals`、`livermore/detail` |
| 复盘与文案 | 7 | `analysis`、`daily-picks`、`content-generator`、`review`、`content-templates`、`PUT/DELETE content-templates/{key}` |
| 交易执行 | 5 | `position-states`、`sell-log`、`tp-sl`、`grid/status`、`grid/orders` |
| 回测 | 1 | `backtest/run` |
| 持仓与配置 | 3 | `position`、`GET/PUT allocation` |
| 基本面 | 1 | `fundamental` |

> 勘误（2026-11-30）：此前统计为「37 业务端点 + 1 健康检查 = 38 条路由」，且「市场温度」只列 3 个。
> 按 `api_server.py` 的装饰器实测为 41 条（33 读 + 8 写），差额来自 2026-11-14 板块轮动新增的
> `/api/sector-rotation`、`/api/sector-rotation/history` 与 `/api/index-ytd-performance`。

**实现要点**

- FastAPI 应用，自带 Swagger（`/docs`）
- 启动钩子 `@app.on_event("startup")` 依次执行 `storage.init_db()`、`watchlist_storage.init_watchlist_table()`、
  `template_store.init_templates_table()`，**幂等建表，无需手工初始化**
- **4 个端点会直连 OpenD**：`POST /api/watchlist`（`fetch_stock_info`）、`POST /api/watchlist/refresh-snapshot`（`fetch_snapshot_batch`）、`GET /api/position`（`position_fetcher.fetch_position`）、`GET /api/allocation`（`allocation.compute_allocation` → `fetch_position`）；其余端点只读本地 DB，可脱离 OpenD 独立跑
- CORS 全开放（`allow_origins/methods/headers` 均为 `*`），**不是仅 GET**
- **无鉴权，全开放** —— 不要直接暴露到公网

## 附录：API 层历史沿革（v2.0 设计 → 现状）

> 旧文档里「只有 4 个端点 / 纯只读 / 无数据返 404」等说法，都来自 v2.0 初版设计，**早已不成立**。

| 维度 | v2.0 初版设计 | 当前实现 |
|------|--------------|---------|
| 端点数 | 4 个 | **40 业务端点 + 1 健康检查 = 41 条路由**（33 读 + 8 写） |
| 无数据响应 | HTTP 404 + message | HTTP 200：按标的查询返回 `{data: null, message}`，列表/序列类返回空数组（见「响应状态码」） |
| `breakdown` 结构 | `{score, triggered}` | `{score, raw, ratio}` |
| 标的池存储 | `watchlist.json` / `config.WATCHLIST_DETAIL` | SQLite `watchlist` 表（2026-11-01 起 JSON 已删） |
| CORS | 仅 `GET` | 全方法 + 全 header |
| 指标列 | `rsi14` | `rsi6` / `rsi12` / `rsi24` |
| `ktype` | `1d` / `1w` | `1d` / `4h` / `1w` |
| 只读保证 | 全部只读 | `/api/position`、`/api/allocation` 依赖本机 OpenD |
| 鉴权 | 无 | 无（仍全开放） |

> ⚠️ 勘误（2026-11-08）：上表 `ktype` 一行描述的是 v2 当时的能力。4H 已于本日下线，
> **当前只支持 `1d` / `1w`**，传 `4h` 返回 422（见 `specs/002-remove-4h-cycle`）。

---

## 附录：市场温度字段速查

### 顶层字段（2026-11-10 起）

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | string | 数据对应的交易日（YYYY-MM-DD） |
| `indexes[]` | array | 固定 6 条（SPY / QQQ / DIA / IWM / SOXX / RSP） |
| `gld_temp` / `btc_temp` | object\|null | 单资产温度，结构不变 |

### `indexes[]` 内字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `key` / `code` / `label` | string | `SPY`/`US.SPY`/`标普 500`；`QQQ`/`US.QQQ`/`纳斯达克 100` |
| `composite_score` | float | 该指数温度 0~100 |
| `target_position_pct` | float | 该指数自己的建议仓位 30~120（**不是组合闸门**） |
| `market_status` / `action_suggestion` | string | 状态文案与建议动作 |
| `extreme_triggered` / `extreme_level` / `leverage_tool` | bool/string | 按该指数自身 RSI 判定 |
| `dimensions[]` | array | 三维度 `{key,label,score,weight}` |
| `indicators` | object | `price` / `daily_rsi` / `weekly_rsi` / `ma200_dev` / `ath_drawdown` / `pos_52w` |
| `detail` | object | 该指数的完整子指标明细 |

> ⚠️ **勘误（2026-11-10）**：以下「顶层字段」与「detail 明细」两节描述的是**拆分前**的合并结构，
> **已失效**（`composite_score`、`target_position_pct`、`spy_price`、`qqq_price`、`spy_daily_rsi` 等顶层字段均已移除）。
> 保留原文仅用于追溯；当前实现以本节上方的表格为准。

### 旧结构：顶层字段（已失效，仅追溯）

| 字段 | 类型 | 说明 |
|------|------|------|
| `date` | string | 数据对应的交易日（YYYY-MM-DD） |
| `composite_score` | float | 综合评分 0~100 |
| `target_position_pct` | float | 建议仓位百分比 10~120 |
| `extreme_triggered` | bool | 极端层是否触发 |
| `leverage_tool` | string | 杠杆工具建议 |
| `daily_tech_score` | float | 日线技术面维度评分（权重 50%） |
| `weekly_tech_score` | float | 周线技术面维度评分（权重 35%） |
| `price_score` | float | 价格位置维度评分（权重 15%） |
| `vol_score` | null | 已废弃 |
| `volume_score` | null | 已废弃 |
| `safe_haven_score` | null | 已废弃 |
| `spy_price` | float | SPY 最新收盘价 |
| `qqq_price` | float | QQQ 最新收盘价 |
| `gld_price` | null | 已废弃 |
| `vix_value` | null | 已废弃 |
| `spy_daily_rsi` | float | SPY 日线 RSI6 |
| `qqq_daily_rsi` | float | QQQ 日线 RSI6 |
| `spy_weekly_rsi` | float | SPY 周线 RSI6 |
| `qqq_weekly_rsi` | float | QQQ 周线 RSI6 |
| `spy_ma200_dev` | float | SPY 相对 MA200 偏离度（如 0.08 = +8%） |
| `qqq_ma200_dev` | float | QQQ 相对 MA200 偏离度 |
| `spy_vol_ratio` | float | SPY 当日量比（volume / vol_ma20） |
| `qqq_vol_ratio` | float | QQQ 当日量比 |
| `created_at` | string | 计算时间 |
| `detail` | object | 完整子指标评分明细（见下表） |

### detail 字段明细（v2.3 — 3 维度）

**维度 1：日线技术面（SPY + QQQ 各 3 项取平均）**

| 键 | 说明 |
|----|------|
| `SPY_RSI` / `QQQ_RSI` | 日线 RSI6 原始值 |
| `SPY_RSI_score` / `QQQ_RSI_score` | RSI 分档评分（每10点一档，<10→0, 10-20→10, ..., >90→100） |
| `SPY_MACD_score` / `QQQ_MACD_score` | MACD histogram 在近 252 天中的百分位 × 100 |
| `SPY_BB_pctB` / `QQQ_BB_pctB` | 布林带 %B 值（0~1，0=下轨，1=上轨） |
| `SPY_BB_score` / `QQQ_BB_score` | %B × 100 |

**维度 2：周线技术面（SPY + QQQ 各 3 项取平均）**

| 键 | 说明 |
|----|------|
| `SPY_Weekly_RSI` / `QQQ_Weekly_RSI` | 周线 RSI6 原始值 |
| `SPY_Weekly_RSI_score` / `QQQ_Weekly_RSI_score` | 周线 RSI 分档评分 |
| `SPY_Weekly_MACD_score` / `QQQ_Weekly_MACD_score` | 周线 MACD 百分位评分（lookback=52） |
| `SPY_Weekly_BB_pctB` / `QQQ_Weekly_BB_pctB` | 周线布林 %B |
| `SPY_Weekly_BB_score` / `QQQ_Weekly_BB_score` | 周线布林评分 |

**维度 3：价格位置（SPY + QQQ 各 3 项取平均）**

| 键 | 说明 |
|----|------|
| `SPY_price` / `QQQ_price` | 当前收盘价 |
| `SPY_52w_score` / `QQQ_52w_score` | 52 周位置评分（0=52w低，100=52w高） |
| `SPY_ATH_drawdown` / `QQQ_ATH_drawdown` | 距 ATH 回撤比例（0=在ATH） |
| `SPY_ATH_score` / `QQQ_ATH_score` | ATH 回撤评分（回撤15%=0分） |
| `SPY_MA200_dev` / `QQQ_MA200_dev` | MA200 偏离度原始值 |
| `SPY_MA200_score` / `QQQ_MA200_score` | MA200 偏离度评分（偏离±15%=0/100） |

---

## 前端对接指南

### 新增 API 调用函数

在 `src/api/trader.js` 中需新增：

```javascript
// 市场温度 — 最新评分
export function getMarketTemperature() {
  return api.get('/api/market-temperature')
}

// 市场温度 — 历史趋势
export function getMarketTemperatureHistory(days = 30) {
  return api.get('/api/market-temperature/history', { params: { days } })
}
```

### 页面：MarketTemperature.vue

**路由**：`/market-temperature`

**页面结构（2026-11-14 起 — 三级导航 + YTD）**：

1. **一级 tab（资产大类）**：`美股` / `黄金` / `比特币`
2. **二级 tab（仅「美股」分组显示）**：6 个指数 + `今年以来走势`，共 7 个
   - 标签取自后端 `indexes[].label`；切走再回来保留上次选中的二级 tab
3. **指数视图**
   - Hero：该指数温度 + 状态标签 + 建议动作 + `note` 提示条（SOXX/RSP/DIA 有）
   - 维度拆解：日线 50% / 周线 35% / 价格位置 15%
   - 页脚：该指数建议仓位、数据日期、杠杆提示、K 线跳转
   - 技术指标卡片：**ETF 价格（代理）** / 日RSI / 周RSI / MA200 偏离 / ATH 回撤 / 52 周位置
   - 历史趋势图：该指数温度 + 建议仓位双轴折线
4. **今年以来走势视图**
   - 排名条：6 个指数按最新 YTD 降序，正负分色
   - 多线图：6 条归一化曲线（颜色取后端 `series[].color`），0% 处虚线参考
   - 底部标注基准日（`base_label`）
5. **黄金 / 比特币视图**：结构不变，仍消费 `gld_temp` / `btc_temp`

> ⚠️ **温度与 YTD 不可混读**：温度是恐慌程度（越高越该加仓），YTD 是动量（越高代表今年涨得越多）。
> 两者可以矛盾，页面上已写明。

### 数据刷新策略

| 场景 | 行为 |
|------|------|
| 页面加载 | 依次调用 `getMarketTemperature()`；非 `indexes[]` 结构视为无数据 |
| 温度曲线 | `getMarketTemperatureHistory()` 一次拿 6 条序列 |
| YTD 曲线 | `getIndexYtdPerformance()`，与温度历史并行请求 |
| 数据为空 | 显示「暂无指数温度数据，请确认后端已运行 temperature 命令」 |
| 自动刷新 | 不需要轮询，数据每日更新一次 |

### 前端无需计算

所有评分、仓位建议、状态标签、提示文案、YTD 百分比与排名均由后端完成。前端只做：
1. 调接口拿 JSON
2. 根据 `composite_score` 查映射表得到颜色/文案
3. 按后端给的 `color` 画线、按 `pct` 正负上色

### 完整映射代码参考（JS — 2026-10-19 口径反转后）

```javascript
// 高分=恐慌=加仓机会（min 制，score >= l.min 匹配）
const TEMPERATURE_LEVELS = [
  { min: 95,  label: '极端恐慌', color: '#1a237e', bg: '#e8eaf6', action: '融资+期权超配' },
  { min: 85,  label: '极度恐慌', color: '#1a5fb4', bg: '#d0e4f5', action: '重仓逆势买入' },
  { min: 70,  label: '偏悲观',   color: '#3584e4', bg: '#dbeafe', action: '积极加仓' },
  { min: 55,  label: '略偏冷',   color: '#62a0ea', bg: '#e0f2fe', action: '适度加仓' },
  { min: 45,  label: '中性',     color: '#9a9996', bg: '#f5f5f5', action: '维持仓位' },
  { min: 30,  label: '略偏热',   color: '#ff7800', bg: '#fff3e0', action: '适度减仓' },
  { min: 15,  label: '偏贪婪',   color: '#e66100', bg: '#fbe9e7', action: '积极减仓' },
  { min: 0,   label: '极度贪婪', color: '#c01c28', bg: '#ffebee', action: '大幅减仓' },
]

// v2.3: 只有 3 个维度，按此顺序展示
const DIMENSIONS = [
  { key: 'daily_tech_score',  label: '日线技术面', weight: '50%' },
  { key: 'weekly_tech_score', label: '周线技术面', weight: '35%' },
  { key: 'price_score',       label: '价格位置',   weight: '15%' },
]

function getTemperatureLevel(score) {
  return TEMPERATURE_LEVELS.find(level => score <= level.max)
}

function getDimensionColor(score) {
  if (score <= 20) return '#1565c0'
  if (score <= 40) return '#42a5f5'
  if (score <= 60) return '#9e9e9e'
  if (score <= 80) return '#ff9800'
  return '#d32f2f'
}

const LEVERAGE_LABELS = {
  none: null,
  margin: { text: '建议融资补仓（现货ETF）', detail: '融资额度不超过净值30%' },
  'margin + OTM_call': { text: '建议融资 + OTM Call期权超配', detail: '融资≤净值30% + 权利金≤净值10%' },
}

// 渲染维度时过滤 null 值
function renderDimensions(data) {
  return DIMENSIONS.filter(dim => data[dim.key] !== null)
}
```

---

### GET `/api/trade-signals`

实时运行或查询历史交易信号（顶部预警 + 底部买入），供 Dashboard 交易信号面板使用。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `code` | query | `string` | 必填，标的代码 |
| `date` | query | `string` | 可选，`YYYY-MM-DD`。传入则从 DB 读取该日已存储的信号；不传则实时计算最新 |

**示例调用**

```
GET /api/trade-signals?code=US.AAPL           → 实时计算最新信号
GET /api/trade-signals?code=US.AAPL&date=2026-07-08  → 查询历史信号
```

**响应 200**

```json
{
  "code": "US.AAPL",
  "date": "2026-07-08",
  "top_signals": [
    {
      "signal_type": "NEAR_HIGH",
      "category": "top",
      "triggered": true,
      "strength": 0.955,
      "description": "价格接近120日内前高: 距前高0.2%",
      "label": "接近前高",
      "action": "注意减仓",
      "action_type": "sell_warn"
    }
  ],
  "bottom_signals": [
    {
      "signal_type": "DEEP_V",
      "category": "bottom",
      "triggered": true,
      "strength": 0.862,
      "description": "深V确认: 跌破ma60(1520.13)后收回，下影线占比86%",
      "label": "深V确认",
      "action": "试探建仓",
      "action_type": "buy_1"
    }
  ],
  "top_triggered_count": 1,
  "bottom_triggered_count": 1
}
```

**顶部信号类型（11 个）**

| signal_type | label | action | action_type |
|-------------|-------|--------|-------------|
| NEAR_HIGH | 接近前高 | 注意减仓 | sell_warn |
| RSI_TOP_DIV | RSI顶背离 | 建议减仓1/3 | sell_1 |
| MACD_TOP_DIV | MACD顶背离 | 建议减仓1/3 | sell_1 |
| VOLUME_STALL | 天量滞涨 | 注意减仓 | sell_warn |
| UPPER_SHADOW | 连续长上影线 | 注意减仓 | sell_warn |
| BOLL_SQUEEZE | 布林高位收口 | 注意减仓 | sell_warn |
| ACCELERATION | 加速赶顶 | 注意减仓 | sell_warn |
| BREAK_MA5 | 跌破MA5 | 减仓2/3 | sell_2 |
| MA5_DEATH_CROSS | MA5死叉MA10 | 建议清仓 | sell_3 |
| MA5_NO_RECOVERY | 持续调整 | 观望 | sell_warn |
| EMERGENCY_STOP | 紧急止损 | 立即清仓 | sell_emergency |

**底部信号类型（7 个）**

| signal_type | label | action | action_type |
|-------------|-------|--------|-------------|
| NEAR_SUPPORT | 均线支撑 | 关注 | buy_watch |
| DEEP_V | 深V确认 | 试探建仓 | buy_1 |
| VOLUME_SHRINK | 缩量企稳 | 关注 | buy_watch |
| RSI_BOTTOM_DIV | RSI底背离 | 加仓确认 | buy_2 |
| W_BOTTOM | W底形态 | 加仓确认 | buy_2 |
| SUPPORT_CONFIRM | 支撑确认 | 关注 | buy_watch |
| RECLAIM_MA5 | 站上MA5 | 建仓完成 | buy_3 |

---

### GET `/api/top-signals`

查询顶部信号历史记录（从 `top_signal_log` 表）。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `code` | query | `string` | 可选，标的代码。不传则返回所有标的 |
| `days` | query | `int` | 可选，回看天数，默认 7，范围 1-90 |

**响应 200**

```json
{
  "code": "US.AAPL",
  "days": 7,
  "count": 5,
  "signals": [
    {
      "id": 1,
      "code": "US.AAPL",
      "date": "2026-07-10",
      "signal_type": "NEAR_HIGH",
      "strength": 0.955,
      "detail": {"all_time_high": 316.94, "close": 316.22, "distance_pct": 0.0023},
      "created_at": "2026-07-10 09:07:34"
    }
  ]
}
```

---

### GET `/api/bottom-signals`

查询底部信号历史记录（从 `bottom_signal_log` 表）。参数和响应格式同 `/api/top-signals`。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `code` | query | `string` | 可选，标的代码。不传则返回所有标的 |
| `days` | query | `int` | 可选，回看天数，默认 7，范围 1-90 |

---

### GET `/api/ema-cross-signals`

查询 EMA5/EMA30 交叉信号（**仅日线**）。

> 4H 维度已于 2026-11-08 下线（`specs/002-remove-4h-cycle`）：不再计算、不再返回；
> 库中历史 4H 信号保留，但读取层已过滤。

**请求参数**

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `date` | query | `string` | 可选，指定日期 YYYY-MM-DD。不传则实时计算最新信号 |

**响应示例**

```json
{
  "bull_1d": [{"code": "US.GEV", "date": "2026-07-21", "signal_type": "EMA_CROSS_BULL_1D", "strength": 0.54, "detail": {"close": 1079.18, "ema5": 1064.24, "ema30": 1059.65, "spread_pct": 0.433}}],
  "bear_1d": [{"code": "US.ASML", "date": "2026-07-21", "signal_type": "EMA_CROSS_BEAR_1D", "strength": 0.51, "detail": {"close": 1739.02, "ema5": 1768.27, "ema30": 1769.61}}],
  "total": 12
}
```

**信号类型说明**

| signal_type | 含义 | 存入表 |
|-------------|------|--------|
| `EMA_CROSS_BULL_1D` | 日线 EMA5 上穿 EMA30（空转多） | bottom_signal_log |
| `EMA_CROSS_BEAR_1D` | 日线 EMA5 下穿 EMA30（多转空） | top_signal_log |

> 历史行 `EMA_CROSS_*_4H` 仍在库中（各 295 / 331 条），但 `/api/top-signals`、
> `/api/bottom-signals`、本端点均不再返回。

---

## v3 新增 API（2026-07-31）

### GET `/api/fundamental`

返回分析师目标价、晨星公允价值等基本面估值数据。

**请求参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `code` | string | 标的代码 |
| `date` | string | 可选，指定日期 YYYY-MM-DD。不传取最新收盘价 |

**响应 200**

```json
{
  "code": "US.TSLA",
  "current_price": 308.85,
  "analyst_target": 436.33,
  "analyst_upside_pct": 41.3,
  "morningstar_value": 450.0,
  "morningstar_discount_pct": 45.7,
  "forward_pe": null,
  "peg_ratio": null,
  "roe": null,
  "market_cap": null
}
```

无数据时返回 `{"data": null, "message": "..."}`。

---

### GET `/api/daily-picks`

高置信度低估做多机会——巴菲特原则筛选。

**筛选逻辑**：晨星公允价值 > 当前价（低估）+ 周线涨潮 + 日线回调 + 6因子评分 >= 70

**请求参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `date` | string | 可选，指定评分日期。不传自动取最近完整评分日（>=10只） |

**响应 200**

```json
{
  "date": "2026-07-30",
  "total": 5,
  "picks": [
    {
      "code": "US.TSM",
      "score": 73.4,
      "close": 403.31,
      "morningstar": 534.0,
      "discount_pct": 32.4,
      "tide": "up",
      "wave": "down",
      "ripple_rsi": 45.8,
      "signal": "回调加仓",
      "trade_hint": "日线回调至支撑位可加仓"
    }
  ]
}
```

---

### GET `/api/watchlist`（v2 增强）

标的管理列表新增 `latest_close`（最新日线收盘价）和 `ms_discount_pct`（晨星折价率，ETF 为 null）。

### GET `/api/indicators`（v2 增强）

ktype 正则扩展为 `^(1d|4h|1w)$`。4H 数据 date 字段自动转为 Unix 时间戳（秒），供图表正确显示时间轴。

> ⚠️ 勘误（2026-11-08）：4H 已下线（`specs/002-remove-4h-cycle`），正则回退为 `^(1d|1w)$`，
> 时间戳转换已删除；库中历史 4H 行保留但不再对外提供。

### GET `/api/analysis`（v3 更新）

新增 `date` 参数、`dow_theory` 道氏三层趋势、`risk_reward` 盈亏比、patterns 中的 `confidence` 置信度、supports/resistances 中的 `is_key`/`pct`/`dow_context`。详见接口详情。

### GET `/api/analysis`（2026-10-12 更新）

ktype 正则扩展为 `^(1d|4h|1w)$`（原先只支持 `1d|1w`），前端 K 线页的三个周期切换现均可用关键位标注。

> ⚠️ 勘误（2026-11-08）：4H 已下线，正则现为 `^(1d|1w)$`，前端周期切换只剩日K / 周K。

supports/resistances 每个元素新增三个字段，用于前端在 K 线图上定位与高亮关键位：

| 字段 | 说明 |
|------|------|
| `date` | 该关键位由哪根 K 线形成；MA 类动态位为 `null` |
| `bars_ago` | 距今根数，**从尾部计数**（`0`=最后一根）；MA 类为 `null` |
| `is_nearest` | 是否离现价最近的支撑/压力位，每侧最多一个为 `true`；**已强转为原生 `bool`**（原 `price` 为 `numpy.float64`，比较结果 `numpy.bool_` 无法被 FastAPI 序列化） |

同时修复 `technical_analysis.py` 的既有缺陷：4H/1W 的均线列 dtype 为 `object` 且含 `None`（指标未算全），`_cross_up` / `_cross_down` 直接比较会抛 `TypeError: '<' not supported between instances of 'NoneType' and 'NoneType'`。已新增 `_clean_series()` 用 `pd.to_numeric(errors="coerce")` 归一化并在比较前用 `pd.isna()` 跳过缺值根。

---

## v4 新增 API（2026-08-26）

> ⚠️ 以下端点依赖本机富途 OpenD（127.0.0.1:11111），每次调用实时刷新，仅本地开发环境可用。

### GET `/api/position`

实时查询富途账户持仓 + 配比。

**参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `env` | string | `REAL` 实盘（默认）/ `SIMULATE` 模拟盘 |
| `currency` | string | `base` 账户记账币种（默认，如 HKD）/ `USD` 美元计价 |

**响应**（`data` 字段）

> ⚠️ **示例数据为虚构值**，账户号、金额、持仓数量均非真实。任何情况下不要把真实 `acc_id` / 资产金额写进仓库。

```json
{
  "env": "REAL",
  "acc_id": 123456789012345678,
  "base_currency": "HKD",
  "display_currency": "USD",
  "usd_hkd_rate": 7.8,
  "cash": 47487.91,
  "total_assets": 50000.0,
  "cash_pct": 95.0,
  "position_pct": 5.0,
  "position_count": 1,
  "positions": [
    {
      "code": "US.AVGO", "name": "博通", "qty": 7,
      "cost_price": 300.0, "price": 358.87,
      "market_value": 2512.09, "weight_pct": 5.0, "pl_pct": 19.6
    }
  ]
}
```

**说明**：OpenD 不可用或未装 futu-api 时返回 `{"data": null, "message": "..."}`。实盘持仓需 `refresh_cache=True` 才有实时市值；`accinfo_query` 金额为账户记账币种（HKD），美股持仓为 USD，统一按近似汇率 7.8 换算。

### GET `/api/allocation`

目标仓位（永久投资组合）vs 实际持仓对比。

**参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `env` | string | `REAL` 实盘（默认）/ `SIMULATE` 模拟盘 |

**响应**（`data` 字段，截取）

```json
{
  "env": "REAL", "currency": "USD",
  "total_assets": 50000.0,
  "groups": [
    {
      "key": "stock", "label": "美股", "weight": 70,
      "target_value": 35000.0, "actual_value": 2512.09, "gap": 32487.91,
      "subgroups": [
        {"label": "大科技", "weight": 28, "target_value": 14000.0, "actual_value": 2512.09, "items": [...]}
      ],
      "items": [...],
      "batch_plan": {
        "current_spot": 4583, "bottom": 4000, "top": 4600,
        "position_pct": 97, "exec_amount": 755, "exec_pct": 20,
        "tiers": [
          {"tier": 1, "price_range": "4000~4198", "pct": 50, "amount": 1887, "executable": false}
        ]
      }
    }
  ],
  "buy_priority": [...]
}
```

**每只标的 items 字段**：`code/name/weight/target_value/actual_value/gap/qty/price/pl_pct` + 加仓建议 `score/rsi/action/level/reasons`，其中 `level` 取值：

| level | 含义 |
|-------|------|
| `strong_buy` | 评分≥80 且 低于晨星公允价值 → 强烈建议加仓 |
| `buy` | 评分高/RSI 超卖/低估 → 建议加仓 |
| `watch` | 有差距但未到时机 → 等回调 |
| `expensive` | 价格高于公允价值 → 回调再买 |
| `hold` | 已达标或超配 |

**batch_plan**（黄金/比特币分批加仓计划）：按现货区间分 3 批，现货价由 ETF 价经两点线性校准（`calib_etf1/fut1/etf2/fut2`）换算，当前价 ≤ 批次顶部即可执行。

### PUT `/api/allocation`

保存目标仓位配置（页面编辑权重/现货区间/校准点）。

**请求体**：与 GET 返回的 `groups` 结构一致（含 subgroups、short_bottom/short_top、calib 字段）。

**校验**：各子类权重 = 组权重、各组总和 = 100，不满足返回 400。配置存 `data/target_allocation.json`。

> **定位（2026-11-01 明确）**：该文件是**运行时缓存**（cache），页面可随时改写，**不入库、不跟踪变化**。
> 文件缺失时回退到 `allocation.DEFAULT_ALLOCATION` 并记 warning —— 内置默认值与当前意图可能不一致，
> 缓存丢失后请在页面上重新保存一次以重建。


