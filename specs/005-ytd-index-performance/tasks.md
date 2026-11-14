# Tasks: 用 6 指数 YTD 走势替换温差

**Input**: `/specs/005-ytd-index-performance/`（spec.md + plan.md）

**Tests**: 后端 pytest（删 3 例温差、加 4 例 YTD）；前端 vitest + 无头走查。

**本次不推送、不部署**（用户要求统一指令后再推）。

---

## Phase 1: 计算端（US1 / US2）

- [x] T001 `market_scorer.py` — 删除 `compute_temperature_spread` / `spread_label` / `compute_spread_history`
- [x] T002 `market_scorer.py` — `SPREAD_HISTORY_START` 改名 `HISTORY_START`（语义仍是温度历史起点）
- [x] T003 `market_scorer.py` — 新增 `YTD_COLORS`（按 key 固定分配）
- [x] T004 `market_scorer.py` — 新增 `compute_index_ytd(year=None)`：基准 = 上年最后一个交易日收盘，返回 series + ranking + base_date/base_label

**Checkpoint**: 直接调用 `compute_index_ytd()` 得 6 条序列，首点 pct=0，SPY 的 latest_pct 与手算一致

---

## Phase 2: 接口端（US1 / US2 / US3）

- [x] T005 `api_server.py` — `/api/market-temperature` 删除 `spread` 字段
- [x] T006 `api_server.py` — `/api/market-temperature/history` 删除 `spread` 序列，默认 start 用 `HISTORY_START`
- [x] T007 `api_server.py` — 新增 `GET /api/index-ytd-performance?year=`
- [x] T008 全仓 `grep -rn "spread"` 收尾，除文档勘误外应为 0

**Checkpoint**: 两个老接口无 spread；新接口 200 且 6 条序列

---

## Phase 3: 测试（US1~US4）

- [x] T009 `tests/test_split_market_temperature.py` — 删 `TestSpreadSemantics` 与 spread 相关用例
- [x] T010 `tests/test_market_api.py` — 删 spread 断言；新增 YTD 端点用例（基准 0 / 点数 / pct 公式 / ranking 降序 / 缺基准跳过）
- [x] T011 `pytest -q` 全绿

---

## Phase 4: 前端（US1 / US2 / US3）

- [x] T012 `MarketTemperature.vue` — 二级 tab 末位改「今年以来走势」（key `ytd`）
- [x] T013 视图：排行榜（涨红跌绿）+ 6 线图（0% 虚线、tooltip）+ 基准说明
- [x] T014 删除温差相关代码（视图/图表/footer/工具函数/状态）
- [x] T015 `api/trader.js` — 新增 `getIndexYtdPerformance(year)`；`getMarketTemperatureHistory` 不再依赖 spread
- [x] T016 前端 `lint + test:unit + build` 全绿；无头走查 6 条线、图例、悬停、0 控制台错误

---

## Phase 5: 文档（US4）

- [x] T017 `docs/reference/api.md` — 删 spread、加 YTD 章节
- [x] T018 `docs/modules/market-temperature.md` — 温差下线说明 + YTD 口径
- [x] T019 `docs/history/CHANGELOG.md` — 为什么删、基准为何是上年末
- [x] T020 `README.md` — 端点表补 YTD
- [x] T021 `specs/003-*/spec.md` — 顶部加勘误：FR-006/FR-007 被 005 废止

---

## Phase 6: 收尾

- [x] T022 本地提交（两个仓库各一次），**不 push**
- [x] T023 converge：FR-001~FR-014 / SC-001~SC-007 逐条核对

## Dependencies

- Phase 2 依赖 Phase 1；Phase 4 依赖 Phase 2；Phase 3 可与 Phase 4 并行
- T021 必须在文档改完后做（否则勘误指向的内容还不存在）

## 风险提示

- **T008 是关键收尾**：删 `spread` 最容易漏在「前端 footer / 历史接口注释 / 测试」三处
- **T004 基准取法**：取「年份 < year 的最后一条日线」，不是「当年第一条」
- 本次不部署，因此**不需要 scp DB**（YTD 只读 K 线，无新数据）


---

## 收敛记录（2026-11-14，本地完成）

| 项 | 结论 |
|---|---|
| FR-001~FR-014 | 全部满足 |
| SC-001 | 二级 tab 7 个（6 指数 + 今年以来走势），页面全文无「温差」✅ |
| SC-002 | YTD 返回 6 条序列、各 220 点（基准 2025-12-31 起）、首点均 0.0 ✅ |
| SC-003 | SPY 10.93% = 754.37/680.06−1（手算一致）✅ |
| SC-004 | ranking 降序：SOXX 48.99 → RSP 16.83 → IWM 13.51 → SPY 10.93 → QQQ 10.81 → DIA 10.07 ✅ |
| SC-005 | 后端 111 passed / 前端 lint+63+build 全绿 ✅ |
| SC-006 | 本地无头走查：6 线、图例置顶不压字、0% 虚线、0 控制台错误 ✅ |
| SC-007 | `grep -rn spread src/` 仅剩 EMA 的 `spread_pct`（无关概念）✅ |

**本轮踩到的两个前端坑**

1. ECharts 用第二次 `setOption({series:[{data:[], markLine}]})` 单独画 0% 线，
   会**按索引合并**把第 1 条曲线清空 → 改成把 `markLine` 挂在第一条 series 上。
2. 图例默认在底部，1280 宽下与横轴日期标签重叠 → 图例置顶 + `hideOverlap`。

**前端 `docs-api-sync.spec.js` 立功**：新增 `getIndexYtdPerformance` 后它立刻红了，
提示 README 端点表缺这条、且表头「30 个导出函数」要改 31 —— 这类文档漂移靠人眼很难发现。

**未做（等指令）**：T022 的 push、线上部署、scp DB。本次无新增数据（YTD 只读 K 线），所以不需要同步 DB。
