# Tasks: 板块温度与轮动定位

**Spec**: `specs/006-sector-rotation/spec.md` ｜ **Plan**: `plan.md`
**Created**: 2026-11-14

> 本地完成，**不推送、不部署**（用户要求：功能全部开发完再统一推）。

---

## Phase 0: 前置（已完成）

- [x] T001 12 只标的（11 板块 + GDX）历史回补至 2022-11-18（各 1000 根日线 + 254 根周线）
- [x] T002 补数后重跑全池评分并落库（195 条），记录补数后基线
- [x] T003 备份数据库 `data/_backup/indicators.pre-006-backfill-20261114.db`

## Phase 1: 存储层（kind 列 + 查询过滤）

- [x] T004 `storage.py` 加 `_ensure_market_temp_split_kind()`：`PRAGMA table_info` 检测后 `ALTER TABLE ADD COLUMN kind TEXT DEFAULT 'index'`，`init_db()` 中调用
- [x] T005 `_upsert_market_temp_split_row()` 增加 `kind` 参数并写入
- [x] T006 `upsert_market_temp_split()` / `upsert_market_temp_split_point()` 透传 `kind`，后者增加 `indicators` 参数写 `ma200_dev` / `ath_drawdown` / `pos_52w`
- [x] T007 `query_latest_market_temp_split()` 加 `kind="index"` 默认参数
- [x] T008 `query_market_temp_split_history()` 加 `kind` 过滤参数
- [x] T009 新增 `query_sector_breadth_history(start_date)`：按 date 统计 `kind='sector'` 且 `ma200_dev>0` 的个数
- [x] T010 回归测试：`query_latest_market_temp_split()` 在库中存在板块行时仍只返回 6 条指数

## Phase 2: 计算层（sector_scorer.py）

- [x] T011 新建 `sector_scorer.py`：`SECTOR_CONFIGS`（11 个）+ `SECTOR_KEYS` + `SECTOR_CODES`
- [x] T012 `_compute_sector_temperature(key)`：复用 `_score_asset_daily/weekly/price_position` + `_map_position` + `_map_status`，返回结构对齐 `compute_index_temperature`
- [x] T013 `_compute_rs_series(sector_df, spy_df)` + `_rs_change(rs, window=20)`
- [x] T014 `_classify_quadrant(temperature, rs_change_20d)`：阈值 60 / 0 轴定义在此一处
- [x] T015 `_compute_position_fields(daily_df)`：vs_ma50 / vs_ma200 / ma50_above_ma200（不重复实现 ATH 与 52w）
- [x] T016 `compute_sector_rotation()`：组装 11 个板块快照 + 广度 + notes
- [x] T017 `compute_breadth_history(start_date)`：从 `market_temp_split` 查，附 SPY 收盘序列
- [x] T018 `backfill_sector_temperatures(start_date, days)`：滑窗回算，落库带 `kind='sector'` + 位置字段，幂等
- [x] T019 降级：日线 < 200 根 → `data_insufficient=true`、`composite_score=null`，不伪造中性分

## Phase 3: 回算与验证

- [x] T020 执行 `trader-analysis temperature --scope sector --since 2025-01-01`，记录耗时
- [x] T021 校验：`kind='sector'` 行数 = 11 × 交易日数；重跑 2 次行数不变
- [x] T022 校验：`kind='index'` 行数仍为 2814，`query_panic_composite_map()` 值不变（59.3）
- [x] T023 校验：11 个板块温度与独立手算一致（抽查 XLK / XLP / XLRE）

## Phase 4: API

- [x] T024 `GET /api/sector-rotation`：返回 date / sectors[] / breadth / notes
- [x] T025 `GET /api/sector-rotation/history`：返回 start / breadth[] / spy[] / series[]
- [x] T026 接口测试：象限归类、广度值、降级板块、空库不报错

## Phase 5: CLI

- [x] T027 `temperature` 加 `--scope index|sector|all`（默认 index，行为不变）
- [x] T028 `--scope sector` 输出 11 行：板块名、温度、状态、仓位、vs MA200、RS20、象限

## Phase 6: 前端

- [x] T029 新建 `SectorRotation.vue`：四象限散点（markArea 背景 + 按象限着色）
- [x] T030 位置明细表 11 行：温度 / 距 ATH / vs MA50 / vs MA200 / 50>200 / RS20 / 象限
- [x] T031 广度折线：左轴广度 0~11、右轴 SPY，双 Y 轴
- [x] T032 单板块温度历史：下拉切换，复用 history.series
- [x] T033 口径说明区：四条 notes 由后端给，前端只渲染
- [x] T034 `api/trader.js` 加 `getSectorRotation` / `getSectorRotationHistory`
- [x] T035 `router/index.js` 加 `/sector-rotation`；`App.vue` 加导航「板块轮动」
- [x] T036 前端 `README.md` 端点表 + 导出函数计数（docs-api-sync 测试要求）

## Phase 7: 文档

- [x] T037 新增 `docs/modules/sector-rotation.md`：口径、四象限定义、阈值共用说明
- [x] T038 `docs/reference/api.md`：两个端点完整契约 + 端点索引 + 字段速查
- [x] T039 `docs/reference/storage.md`：`market_temp_split` 加 `kind` 列说明
- [x] T040 `docs/history/CHANGELOG.md`、`README.md`、`AGENTS.md`、`constitution.md`（测试数）

## Phase 8: 验证

- [x] T041 `bash scripts/check.sh` 全绿
- [x] T042 前端 `npm run lint && npm run test:unit && npm run build` 全绿
- [x] T043 无头走查 `/sector-rotation`：11 个点、11 行、广度折线、切换生效、0 控制台错误
- [x] T044 回归走查：温度页 5 个视图 + 首页不受影响
- [x] T045 SC-004：除 12 只补数标的外，183 只评分逐只与补数后基线一致

## Phase 9: 收尾

- [x] T046 清理临时脚本与日志
- [x] T047 更新 spec/tasks 收敛记录
- [x] T048 后端 + 前端本地提交（**不 push**）
- [x] T049 写 `.workbuddy/memory/2026-11-14.md` 追加记录


---

## 收敛记录（2026-11-14，本地完成）

| 项 | 结论 |
|---|---|
| FR-001 ~ FR-023 | 全部满足 |
| SC-001 | `kind='sector'` 5159 行 = 11 × 469；每板块 469 行；幂等（测试覆盖）✅ |
| SC-002 | 象限分布 超卖转强 0 / 超卖走弱 1 / 强势跑赢 8 / 强势转弱 2，合计 11，与（温度, RS20）逐条核对一致 ✅ |
| SC-003 | 广度 8/11，与手工统计 `ma200_dev > 0` 一致 ✅ |
| SC-004 | 195 只评分与补数后基线**逐只一致**（0 处差异）；恐慌加成仍 59.3 ✅ |
| SC-005 | `pytest -q` = 141 passed（原 111 + 新增 30）✅ |
| SC-006 | 走查：11 个散点带标签、表格 11 行、广度双轴图、单板块温度图、0 控制台错误、无 undefined/NaN ✅ |
| SC-007 | 首页 / 温度页 / 板块页三页回归，0 控制台错误 ✅ |
| SC-008 | `api.md` 两个端点契约与实测响应一致 ✅ |

**性能**

| 端点 | 耗时 | 大小 |
|---|---|---|
| `/api/sector-rotation` | 0.26s | — |
| `/api/sector-rotation/history` | 0.19s | 465 点 × 11 序列 |

**本轮踩到 / 纠正的三件事**

1. **补数的影响被我低估过一次**：最初只按「价格位置」估算，得出「±2.5 分、不改变结论」；
   实测 3~15 分，XLK 与 GDX 直接跨过 BUY 阈值。原因是**周线维度**也变了——29 根周线时
   MACD 的 EMA26 全在初始化期，254 根后才可靠。教训：评估「数据长度」影响时，
   要覆盖所有依赖长历史的子项，不能只算权重最大的那个。
2. **四象限方位容易记反**：温度轴向右增大，所以「超卖」在**右侧**（右上=超卖转强）。
   第一版文案写成「左上」，靠截图走查才发现。
3. **两套评分体系不可混用**：`score_results.total_score`（个股 6 因子）与
   板块温度（三维 50/35/15）数值接近但含义不同。向用户汇报时必须说清用哪一套，
   否则会被误读成「同一指标的两个值」。

**未做（等指令）**：push、线上部署、`scp` DB（本次新增 5159 行板块温度 + 12 只 K 线，
上线时必须同步数据库，否则页面同样会报「暂无数据」）。


---

## 上线记录（2026-11-15）

| 项 | 值 |
|---|---|
| 部署顺序 | **前端先、后端后**（先推后端会让线上 004 前端读 `data.spread` 白屏） |
| 前端 | `602ebd5`，42s 完成，产物 `SectorRotation-CX2fVXWi.js` / `MarketTemperature-CE-ioCz9.js` |
| 后端 | `baeb02f`，3m33s 完成，`grep -c sector-rotation` = 2，service active |
| 数据 | `scp` DB 97,296,384 字节（旧库留 `.pre-006`）；**新表不随代码部署，这一步漏了就报「暂无数据」** |
| 线上接口 | market-temperature 0.15s / ytd 0.29s / sector-rotation 0.24s / history 0.28s |
| 线上走查 | 温度页 7 小 tab + 温度 52.7；YTD 6 排名（SOXX +48.99%）；板块页 11 行 / 3 图 / 广度 8/11；0 控制台错误 |

**这次顺手修掉的一个隐患**：日更 skill 原用裸 `temperature`（默认 `--scope index`），
跑一次日更板块温度就停在旧日期且页面不报错。已在 `baeb02f` 改为 `--scope all`。
