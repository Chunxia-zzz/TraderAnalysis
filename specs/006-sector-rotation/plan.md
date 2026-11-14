# Implementation Plan: 板块温度与轮动定位

**Spec**: `specs/006-sector-rotation/spec.md`
**Created**: 2026-11-14

---

## 1. 技术方案总览

新增一层「板块」维度，复用现有温度算法，但**独立成模块**，避免污染指数温度路径。

```
market_scorer.py（不动核心）
    ├── _score_asset_daily / _score_asset_weekly / _score_asset_price_position  ← 被复用
    ├── _map_position / _map_status / _safe_score                              ← 被复用
    └── _INDEX_CONFIGS / INDEX_KEYS                                            ← 不动

sector_scorer.py（新增）
    ├── SECTOR_CONFIGS / SECTOR_KEYS      11 个板块配置
    ├── _compute_sector_temperature()     复用三维算法
    ├── _compute_rs_series()              RS = 板块 / SPY
    ├── _classify_quadrant()              四象限判定
    ├── compute_sector_rotation()         最新快照
    ├── compute_breadth_history()         广度历史
    └── backfill_sector_temperatures()    历史回算
```

**为什么不改 `market_scorer.py`**：指数温度已被 5 个接口、3 个测试文件依赖，
在上面加板块分支会让「指数 vs 板块」的差异散落在同一个文件里。
新建模块后，指数侧一行不改，回归风险最低。

## 2. 数据模型

### 2.1 `market_temp_split` 加 `kind` 列

```sql
ALTER TABLE market_temp_split ADD COLUMN kind TEXT DEFAULT 'index';
```

- 现有 6 个指数的 2814 行自动获得 `'index'`
- 板块行写入 `kind='sector'`
- 所有既有查询（`query_latest_market_temp_split`、`query_panic_composite_map`、
  `query_market_temp_split_history`）**必须显式加 `kind` 过滤**，否则板块行会混进指数结果

> ⚠️ 这是本次最容易出错的地方：`query_panic_composite_map()` 虽然已限定
> `code IN ('US.SPY','US.QQQ')`（spec 004 修复），但若哪天有人改成按 kind 过滤，
> 必须确认仍是 SPY/QQQ 两个。

### 2.2 历史行补写位置字段

`upsert_market_temp_split_point()` 当前只写 `date / code / composite_score / target_position_pct`，
**不写 `ma200_dev`**。广度历史需要它，因此：

```python
def upsert_market_temp_split_point(
    index_key: str,
    point: dict,
    kind: str = "index",
    indicators: dict | None = None,   # 新增：ma200_dev / ath_drawdown / pos_52w
) -> None:
```

回算时把 `_score_asset_price_position` 的 breakdown 一并写入。

### 2.3 不新增表

板块温度为 11 × 465 ≈ 5115 行，与指数温度同构，直接复用一张表。
RS、广度、象限均**实时计算不落库**（派生数据，避免双份真相）。

## 3. 计算口径

### 3.1 板块温度

与 `compute_index_temperature` 完全同构，只是配置源换成 `SECTOR_CONFIGS`：

```python
SECTOR_CONFIGS = {
    "XLK":  {"label": "科技",       "code_daily": "US.XLK",  "code_weekly": "US.XLK",
             "ath_drawdown_zero": 0.15, "ma200_range": 0.15, "note": None},
    ...
}
SECTOR_KEYS = ("XLK","XLF","XLV","XLY","XLP","XLE","XLI","XLB","XLU","XLRE","XLC")
```

阈值与宽基完全一致（FR-004），换取分数可比。

### 3.2 RS（相对强度）

```python
def _compute_rs_series(sector_df, spy_df) -> pd.Series:
    """RS = 板块收盘 / SPY 收盘，按日期内连接。基准日归一化为 1.0 不影响变化率。"""
    s = sector_df.set_index("date")["close"]
    m = spy_df.set_index("date")["close"]
    idx = s.index.intersection(m.index)
    return (s.loc[idx] / m.loc[idx]).dropna()

rs_change_20d = (rs.iloc[-1] / rs.iloc[-21] - 1) * 100   # 需 ≥ 21 个点
```

- 不足 21 个点 → 返回 `None`（FR-023）
- SPY 为空 → 全部 `None`

### 3.3 位置字段

```python
vs_ma50_pct  = (close / ma50  - 1) * 100      # ma50  = close.tail(50).mean()
vs_ma200_pct = (close / ma200 - 1) * 100      # ma200 = close.tail(200).mean()
ma50_above_ma200 = ma50 > ma200
```

`ath_drawdown_pct` / `pos_52w` 直接取自 `_score_asset_price_position` 的 breakdown，
不重复实现。

### 3.4 四象限

```python
def _classify_quadrant(temperature: float, rs_change_20d: float | None) -> dict:
    if rs_change_20d is None:
        return {"key": "unknown", "label": "数据不足"}
    if temperature >= 60:
        return ({"key": "oversold_improving", "label": "超卖转强"} if rs_change_20d > 0
                else {"key": "oversold_weakening", "label": "超卖走弱"})
    return ({"key": "strong_improving", "label": "强势跑赢"} if rs_change_20d > 0
            else {"key": "strong_weakening", "label": "强势转弱"})
```

阈值 `60` 与 0 轴定义在此一处（FR-013）。

### 3.5 广度

```python
breadth_ma200 = sum(1 for s in sectors if (s["vs_ma200_pct"] or 0) > 0)
```

历史序列从 `market_temp_split` 查 `kind='sector'` 且 `ma200_dev IS NOT NULL` 的行，
按 `date` 分组统计 `ma200_dev > 0` 的个数。

## 4. API 契约

### 4.1 `GET /api/sector-rotation`

```json
{
  "date": "2026-11-13",
  "sectors": [
    {
      "key": "XLK", "code": "US.XLK", "label": "科技",
      "composite_score": 72.1,
      "target_position_pct": 78.3,
      "market_status": "偏悲观",
      "vs_ma50_pct": -9.0,
      "vs_ma200_pct": -0.2,
      "ma50_above_ma200": true,
      "ath_drawdown_pct": -16.2,
      "pos_52w": 0.571,
      "rs_change_20d": -6.1,
      "quadrant": { "key": "oversold_weakening", "label": "超卖走弱" },
      "data_insufficient": false
    }
  ],
  "breadth": { "ma200_above": 4, "total": 11 },
  "notes": {
    "temperature": "温度越高 = 越恐慌 = 均值回归空间越大",
    "rs": "RS = 板块/SPY，20 日变化为正表示资金在流入、跑赢大盘",
    "quadrant": "阈值：温度 60 / RS20 的 0 轴；判定在后端统一完成",
    "threshold_shared": "板块与宽基共用同一套阈值，波动大的板块（XLK/XLE）会系统性偏高"
  }
}
```

### 4.2 `GET /api/sector-rotation/history`

```json
{
  "start": "2025-01-01",
  "breadth": [ { "date": "2025-01-02", "value": 9 }, { "date": "2026-11-13", "value": 4 } ],
  "spy":     [ { "date": "2025-01-02", "close": 588.2 } ],
  "series":  [ { "key": "XLK", "label": "科技", "points": [ { "date": "...", "composite_score": 72.1 } ] } ]
}
```

`spy` 序列单独给，供前端把广度和 SPY 画在同一张图（双 Y 轴）。

## 5. 前端结构

新增 `src/views/SectorRotation.vue`，四块：

| 区块 | 实现 |
|---|---|
| 四象限散点 | ECharts `scatter`，X=温度(0~100)、Y=RS20；背景用 `markArea` 分四块；气泡颜色按象限 |
| 位置明细表 | 纯表格，11 行；温度列按 `TEMPERATURE_LEVELS` 上色；RS 正负用 `.up`/`.down` |
| 广度折线 | ECharts 双 Y 轴：左轴广度 0~11，右轴 SPY 价格；`markLine` 标 11 与 0 |
| 单板块温度 | 下拉选中板块 → ECharts 单线（数据来自 history.series） |

复用现有 CSS 变量与 `.card` / `.card-title` / `.up` / `.down` 样式，不新造设计语言。

**导航**：`App.vue` 在「市场温度」后插入 `<router-link to="/sector-rotation">板块轮动</router-link>`。

**接口封装**：`src/api/trader.js` 追加两个函数，并同步 `README.md` 端点表
（`docs-api-sync.spec.js` 会强制校验，漏改会红）。

## 6. CLI

`temperature` 命令增加 `--scope` 参数：

```bash
trader-analysis temperature --scope index     # 默认，行为不变
trader-analysis temperature --scope sector    # 只算 11 个板块
trader-analysis temperature --scope all       # 两者都算
```

回算沿用 `--since`。

## 7. 改动清单

| 文件 | 改动 |
|---|---|
| `futu_strategy/sector_scorer.py` | **新增** ~260 行 |
| `futu_strategy/storage.py` | 加 `kind` 列迁移；`upsert_market_temp_split_point` 加参数；查询加 kind 过滤 |
| `futu_strategy/api_server.py` | 新增 2 个端点 |
| `cli.py` | `temperature` 加 `--scope` |
| `tests/test_sector_rotation.py` | **新增**：象限判定、RS 计算、广度、降级、接口 |
| `tests/test_split_market_temperature.py` | 补 `kind` 过滤相关断言 |
| `TraderAnalysisFrontend/src/views/SectorRotation.vue` | **新增** |
| `TraderAnalysisFrontend/src/api/trader.js` | 加 2 个函数 |
| `TraderAnalysisFrontend/src/router/index.js` | 加路由 |
| `TraderAnalysisFrontend/src/App.vue` | 加导航 |
| `TraderAnalysisFrontend/README.md` | 端点表 + 函数计数 |
| `docs/reference/api.md`、`docs/reference/storage.md`、`docs/modules/sector-rotation.md` | 新增/更新 |
| `docs/history/CHANGELOG.md`、`README.md`、`AGENTS.md`、`constitution.md` | 版本与测试数 |

## 8. 风险与对策

| 风险 | 对策 |
|---|---|
| `kind` 列迁移在旧库失败 | 用 `PRAGMA table_info` 先检测列是否存在，幂等加列；上线前备份 DB |
| 板块行混入指数查询 | 所有既有查询加 `kind` 过滤，并补测试锁死「指数接口不返回板块」 |
| 恐慌加成被板块污染 | SC-004 逐只比对 183 只评分；补一条「板块行存在时加成不变」的测试 |
| 11 只板块温度回算慢 | 参考 004：6 指数 × 469 天用 5m40s，11 板块预计 ~10 分钟，后台跑 |
| 四象限图在小屏挤成一团 | 气泡半径固定 12px，`label` 只显示 key；窄屏切换为表格优先 |
| 前端 docs-api-sync 测试红 | 改 `trader.js` 的同一次提交里改 `README.md` |

## 9. 分阶段实施

1. **Phase 1**：`kind` 列迁移 + `storage` 查询过滤（含回归测试）
2. **Phase 2**：`sector_scorer.py` + 单测（象限 / RS / 广度 / 降级）
3. **Phase 3**：回算 11 板块 × 465 天，验证幂等与耗时
4. **Phase 4**：两个 API 端点 + 接口测试
5. **Phase 5**：CLI `--scope`
6. **Phase 6**：前端页面 + 路由 + 导航 + README
7. **Phase 7**：文档同步（api / storage / 模块 / CHANGELOG / constitution）
8. **Phase 8**：全量验证（pytest / check.sh / 前端三件套 / 无头走查）
9. **Phase 9**：本地提交，**不推送**（用户要求）
