# Implementation Plan: 用 6 指数 YTD 走势替换温差

**Branch**: `005-ytd-index-performance` | **Date**: 2026-11-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-ytd-index-performance/spec.md`

## Summary

两件事：**删掉温差（端到端）** + **新增 6 指数 YTD 走势**（新接口 + 新视图）。

- 温差：`compute_temperature_spread` / `spread_label` / API `spread` 字段 / 历史 `spread` 序列 / 前端视图与 footer，全部移除
- YTD：新增 `GET /api/index-ytd-performance`，按「上年最后一个交易日收盘」归一化，返回 6 条 `{date, pct}` 序列 + 最新排名

## Technical Context

**Language/Version**: Python 3.10+ / Vue 3 SFC

**Primary Dependencies**: FastAPI、pandas；Vue 3 + Vite + ECharts

**Storage**: SQLite 只读（`kline_indicators` 取收盘价）；**不新增表、不写入任何数据**

**Testing**: pytest（新增 YTD 用例、删温差用例）；前端 vitest + 无头走查

**Constraints**:
- 指数清单仍以 `INDEX_KEYS` 为唯一源；前端不得硬编码
- 不引入新依赖（ECharts 已用于温度趋势图）
- **本次不推送、不部署**，只到本地提交

**Scale/Scope**: 后端 3 个文件（`market_scorer` / `api_server` / 测试）+ 前端 1 个文件 + 文档 4 处

## Constitution Check

| 原则 | 判定 | 结论 |
|---|---|---|
| **I. 两套信号体系不可合并** | 只删「温差」这一派生指标、新增展示型 YTD 曲线；不触碰 `total_score` 与利弗莫尔。YTD 属「动量」语义，与温度（恐慌）分离，**更要防止被误读成温度**。 | ✅ 通过 |
| **II. 口径是事实** | 温度三维/方向/阈值全不动。删除的 `spread` 不是温度口径的一部分，只是两个温度的差；删它不改变任何温度数值。YTD 不参与温度、不写库。 | ✅ 通过 |
| **III. 术语精确** | 新增「YTD 涨跌幅」必须与「温度」严格区分：文案不得出现「YTD 温度」；图例写「今年以来涨跌幅」。`spread` 相关术语全部下线，文档加勘误。 | ⚠️ 文案逐处核对 |
| **IV. 单一真相源** | 指数清单、颜色、基准算法都在后端；前端只渲染。YTD 不落库（可随时用 K 线重算，落库反而是派生数据） | ✅ 通过 |
| **V. 文档与代码同时为真** | `api.md`（删 spread、加 ytd）、`market-temperature.md`（温差下线说明 + YTD 口径）、`CHANGELOG`、`README` 同步 | ⚠️ 重点执行 |
| **VI. 规范先行** | 本 spec 先于实现；属「删端点字段 + 加端点 + 改页面」，必须走 SDD | ✅ 通过 |

**连带影响**：`specs/003` 的 FR-006/FR-007（温差与其历史）被本 feature 废止，需在 003 的 spec 顶部加一行勘误指向 005。

## 技术方案

### 1. 计算端（`market_scorer.py`）

删除：

- `compute_temperature_spread()` / `spread_label()`
- `compute_spread_history()`（只服务前端温差图）
- `SPREAD_HISTORY_START` → 重命名为 `HISTORY_START`（历史起点语义仍在，供 `/history` 默认值用）

新增：

```python
YTD_COLORS = {  # 固定颜色，不随排序变化
    "SPY": "#0550ae", "QQQ": "#8250df", "DIA": "#1f883d",
    "IWM": "#bf3989", "SOXX": "#cf222e", "RSP": "#9a6700",
}

def compute_index_ytd(year: int | None = None) -> dict:
    """当年 YTD 归一化涨跌幅。基准 = 上年最后一个交易日收盘（元旦休市）。

    只读 kline_indicators，不落库。基准缺失的指数被跳过（data_insufficient 标注），
    不影响其余指数。
    """
```

实现要点：

- 基准日：取「年份 < year 的最后一条日线」的日期（即上年最后一个交易日），用它的收盘做分母
- 每个指数取 base 之后（**含 base**）的收盘序列；`pct = round((close/base - 1) * 100, 2)`
- 返回：

```json
{
  "year": 2026,
  "base_date": "2025-12-31",
  "base_label": "以上年最后一个交易日（2025-12-31）收盘为 0 轴；1 月 1 日休市",
  "series": [
    {"key":"SPY","code":"US.SPY","label":"标普 500","color":"#0550ae",
     "base_close":685.14,"latest_pct":10.1,
     "points":[{"date":"2025-12-31","pct":0.0}, ...]}
  ],
  "ranking": [{"key":"SOXX","label":"费城半导体","pct":47.1}, ...]
}
```

- `ranking` 由 `series` 按 `latest_pct` 降序生成，后端算（前端不再排序）

### 2. 接口端（`api_server.py`）

| 端点 | 改动 |
|---|---|
| `GET /api/market-temperature` | 删除 `spread` 字段（`groups` / `indexes` / `note` 全保留） |
| `GET /api/market-temperature/history` | 删除 `spread` 序列，`start` 默认改用 `HISTORY_START` |
| `GET /api/index-ytd-performance` | **新增**，参数 `year`（默认当前年） |

### 3. 前端（`MarketTemperature.vue`）

- 二级 tab 末位由「标普-纳指温差」改为「今年以来走势」（key `ytd`）
- 视图内容：
  1. 排行榜横条：6 个指数按 YTD 降序，正红负绿（**A 股/中文习惯：涨红跌绿**）
  2. 多线图：6 条曲线，0% 处水平虚线；tooltip 显示当日各指数百分比
  3. 底部一行基准说明（取 `base_label`）
- 删除：`spreadHistory`、`renderSpreadChart`、`spreadChartRef`、`spreadColor`、`formatSpread`、温差模板块、footer 温差项
- 新增：`getIndexYtdPerformance(year)` 封装；`ytdData` 状态；`renderYtdChart()`
- 颜色直接用后端 `color` 字段，前端不维护色表

### 4. 测试

| 文件 | 改动 |
|---|---|
| `tests/test_split_market_temperature.py` | 删 `TestSpreadSemantics`（3 例）与 `test_spread_*`，保留其余 |
| `tests/test_market_api.py` | 删 `spread` 断言；新增 YTD 端点用例（基准 0、点数、pct 公式、ranking 降序） |
| `tests/test_market_scorer.py` | 若引用 spread 一并删除 |
| 前端 `tests/unit/api.spec.js` | 新增 `getIndexYtdPerformance` 参数断言 |

### 5. 文档

| 文件 | 改法 |
|---|---|
| `docs/reference/api.md` | 删 `spread` 字段与示例；新增 YTD 端点章节（字段表 + 示例 + 基准口径） |
| `docs/modules/market-temperature.md` | §4.0.1 的温差定义改「已于 2026-11-14 下线，见 specs/005」；新增 YTD 口径段 |
| `docs/history/CHANGELOG.md` | 新增 2026-11-14 条目：为什么删温差、YTD 基准为何是上年末 |
| `README.md` | 端点表补 YTD |
| `specs/003-*/spec.md` | 顶部加勘误：FR-006/FR-007 被 005 废止 |

## Project Structure

```text
specs/005-ytd-index-performance/{spec.md, plan.md, tasks.md}

src/trader_analysis/futu_strategy/
├── market_scorer.py   # 删 spread*，加 YTD_COLORS + compute_index_ytd
└── api_server.py      # 删 spread 字段，加 /api/index-ytd-performance

(F:\TraderAnalysisFrontend)
src/views/MarketTemperature.vue
src/api/trader.js
```

## 风险与回滚

| 风险 | 影响 | 处置 |
|---|---|---|
| 基准日取错（取成本年首个交易日） | 全图差一天 | 单测锁 `base_date == 上年最后一个交易日`；接口返回 `base_date` 供页面显示 |
| 删 spread 时漏改历史接口 | 前端拿到 undefined | 全仓 `grep -rn spread` 收尾，命中应为 0（文档勘误除外） |
| 颜色随排序变化 | 刷新后线换色 | 颜色由后端按 key 固定分配 |
| YTD 与温度混读 | 误判买卖点 | 页面文案明确「涨跌幅，不参与温度计算」 |
| 某指数无基准 | 画出假线 | 跳过该指数并在 ranking 标注「基准缺失」 |

**回滚**：纯代码 + 文档改动，`git revert` 即可；无数据变更，无需回滚 DB。

## Complexity Tracking

无违反项，本表不填。
