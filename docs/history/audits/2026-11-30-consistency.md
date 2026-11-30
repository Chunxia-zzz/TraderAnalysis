# 2026-11-30 全量文档 / 代码一致性审计报告

> **性质**：一次性全量核对快照，但**本份是当前有效结论**（`2026-10-19-consistency.md` 已过时，仅作历史证据）。
> **触发**：用户要求对全项目执行「文档优先」的一致性治理，验收标准是**系统可审计**——从文档中能清楚看出
> 架构、调用链路、主要功能、核心代码依据与审查要点。
> **口径**：以**真实代码为事实源**反查，再逐份文档双向核对。文档可以写「规划中 / 尚未实现」，
> 但**不得遗漏或错误描述现有代码行为**；代码与文档冲突时，能明确判定的按代码修正文档，
> 涉及产品口径或需改代码的**不擅自决定**，集中列在 §5 交由用户拍板。
> **边界**：本次**只改文档，未改任何业务代码**；`git status` 里的未跟踪目录未纳入本次提交。

---

## 0. 结论摘要

| 项 | 结果 |
|---|---|
| 核对基线 | **16 个 CLI 命令**、**41 条 API 路由（33 读 + 8 写）**、源码可建 **15 张表**（`storage.py` 10 + 其他模块 5）、当前本地库 **16 张**（多 1 张历史遗留 `users`）、`watchlist` **198 行**、pytest **141 项** |
| 文档规模 | 入库 Markdown 约 40 份（`docs/` 分层 + `specs/` + 根目录入口层），本次逐份核对 |
| 已修正 | **9 个文件**的口径错误 / 滞后描述 / 自相矛盾示例代码（见 §4） |
| 待你决策 | **9 项**（见 §5），已于 2026-11-30 全部拍板；其中 D4/D5/D6/D9 已执行 |
| 可审计性 | §2 架构与链路、§3 功能→核心代码位置映射、§6 持续审查要点 |
| 验证 | 相对链接全部有效；`pytest --collect-only` 141 项；`git diff` 仅文档改动 |

**最重要的三个发现**：
1. 文档里「38 路由 / 195 只 / 9 张核心表 / 15 张全库」是**同一批旧审计结论**反复出现在 README、architecture、api、storage、docs/README 五处，已按 2026-11-30 实测统一。
2. `architecture.md` 存在**自相矛盾**：勘误块写「代码中不再有 JSON 回退」，紧接着的「`config.py` 实际实现」示例却仍返回 `_WATCHLIST_FROM_JSON`。该示例已按真实 `get_watchlist()` 重写。
3. 「15 张 vs 16 张表」不是谁写错，而是**两个口径混用**：15 = 新库代码能建出来的表数；16 = 当前实例（含 2026-10-19 遗留的 `users`）。已在 `storage.md` 显式区分。

---

## 1. 审计基线（可复现）

| 口径 | 数值 | 取数方式 |
|---|---|---|
| CLI 命令 | 16 | AST 解析 `src/trader_analysis/cli.py` 的 `@app.command()` |
| API 路由 | 41（GET 33 / 写 8） | AST 解析 `api_server.py` 的 `@app.{get,post,put,patch,delete}` 装饰器 |
| 源码建表 | 15 张唯一表 | 正则扫 `src/**/*.py` 的 `CREATE TABLE`；`storage.py:_CREATE_TABLES_SQL` 单独确认 10 张 |
| 本地库表 | 16 张非系统表 | `sqlite_master` 查询 `data/indicators.db`，扣除 `sqlite_%` |
| 标的池 | 198 行 | `SELECT count(*) FROM watchlist` |
| 测试 | 141 项 | `.venv/Scripts/python.exe -m pytest --collect-only -q` |
| 前端 | 独立仓库 | `F:\TraderAnalysisFrontend`（`src/router/index.js`、`src/api/trader.js`） |
| 上线 | GitHub Actions | `.github/workflows/ci.yml` 的 `deploy` job（`needs: check`） |

**两条易错的基线口径**（后续审计必读）：
- `market_score` / `market_score_detail` **已冻结**（2022-09-30~2026-11-09 共 956 行只读，无写入口）；
  现行温度写 `market_temp_split`（6 指数 `kind='index'` + 11 板块 `kind='sector'`）。
- 温度是**三维 50/35/15**，且 **2026-10-19 口径反转：分数越高 = 越恐慌 = 越该加仓**；
  个股 `total_score` 是**纯均值回归 6 因子**，无动量项。两套信号（6 因子 vs 利弗莫尔关键点）刻意不合并。

---

## 2. 真实架构与调用链路

### 2.1 分层（以代码为准）

```
Part A 后端核心层   cli.py / runner.py + futu_strategy/{providers,data_fetcher,
                    indicators,scorer,market_scorer,sector_scorer,*_detector,
                    trade_executor,sell_*,backtest,allocation,content_*,grid_trader}
        │ 写
        ▼
Part B 持久化层     data/indicators.db（SQLite，15 张代码表）
                    storage.py / watchlist_storage.py / template_store.py /
                    grid_trader/state_manager.py / init_history.py / daily_update.py
        │ 读
        ▼
Part C API 服务层   api_server.py（FastAPI，41 路由）→ 前端独立仓库
```

> Part C **不是纯只读、也不是完全脱离 OpenD**：8 个写端点；4 个端点在请求时直连 Futu OpenD
> （`POST /api/watchlist`、`POST /api/watchlist/refresh-snapshot`、`GET /api/position`、`GET /api/allocation`）。
> 其余 37 条只读本地 DB。

### 2.2 六条主链路（审计时按此逐段查代码）

| # | 链路 | 调用路径 | 落库 / 输出 |
|---|---|---|---|
| L1 | **日更** | `cli.py update` → `daily_update.py` → `market_clock.filter_closed_bars()`（拦半截 K 线）→ `providers.FutuLiveDataProvider.get_kline` → `indicators.calc_indicators` → `storage.batch_upsert` | `kline_indicators`（`1d` / `1w`，`4h` 已冻结） |
| L2 | **评分** | `cli.py score` → `storage.query_panic_composite_map()`（split 优先、回落冻结表）→ `scorer.calculate_score(market_composite=...)` → `storage.upsert_score` | `score_results` |
| L3 | **温度 / 轮动** | `cli.py temperature [--scope index\|sector\|all]` → `market_scorer.py`（6 宽基）/ `sector_scorer.py`（11 板块）→ `storage.upsert_market_temp_split` | `market_temp_split`；`market_score*` 不再写 |
| L4 | **信号** | `cli.py scan-signals` / `livermore` / `scan-top` → `top_detector` / `bottom_detector` / `ema_cross_detector` / `livermore_detector` → `storage.insert_*` | `top_signal_log` / `bottom_signal_log` / `livermore_signal_log` |
| L5 | **API / 前端** | 前端 `src/api/trader.js` → `api_server.py` → `storage` / `watchlist_storage` / `template_store` / `allocation` | JSON；`Review.vue` 的模板走 `content_templates` |
| L6 | **发布** | `git push origin main` → `ci.yml: check`（双平台 ruff + pytest + 覆盖率）+ `security`（gitleaks）→ `deploy`（仅 push main）→ 推裸库 → `checkout -f <sha>` → 按需 `pip install` → `systemctl restart trader-api` → 轮询 `/health` | 线上 <http://47.106.175.84/>；失败自动 checkout 回上一 sha |

> **L1 的守卫**：增量过滤是 `date > last_date`（严格大于）且写入后永不覆盖；盘中那根 K 线一旦落库
> 会永久污染评分/温度/信号。现由 `market_clock.filter_closed_bars()` 在写入前拦截，
> 强制写入需 `update --allow-partial` 或 `TA_ALLOW_PARTIAL_BAR=1`。
> **L2 的取数**：`scorer.py` 本身不读表，`market_composite` 由 CLI / `runner.py` 传入；
> `query_panic_composite_map()` 必须限定 `code IN ('US.SPY','US.QQQ')`，否则 6 指数均值会把全池分数静默拉低。

### 2.3 两套信号体系（刻意不合并）

| | `total_score` / 6 因子 | 利弗莫尔关键点 |
|---|---|---|
| 方向 | 均值回归：越跌分越高，买超卖 | 买突破：平台整理上沿 + 量能 + 周线潮汐 |
| 落库 | `score_results` / `top_signal_log` / `bottom_signal_log` | `livermore_signal_log`（独立） |
| API | `/api/scores/*` | `/api/livermore/*` |
| 前端 | Dashboard / MomentumLeaders | `/livermore`、Chart.vue 的 K 线叠加 |
| 关系 | **不并入、不互相写表**；「支撑压力位」是 Swing Pivot 聚类，≠ 利弗莫尔关键点 | |

---

## 3. 功能 → 核心代码位置映射（审计依据）

| 功能域 | 入口 | 核心文件（`src/trader_analysis/`） | 输出 / 表 |
|---|---|---|---|
| CLI / 编排 | `cli.py`（16 命令） | `cli.py`、`futu_strategy/runner.py` | — |
| API | `futu_strategy/api_server.py`（41 路由） | `api_server.py` | HTTP JSON |
| 配置 / 标的池 | `config.py:get_watchlist()` | `config.py`、`futu_strategy/watchlist_storage.py` | `watchlist`（唯一数据源，表空返回 `[]`） |
| 行情接入 | `providers.py` | `providers.py`（`normalize_ohlcv` / `FutuLiveDataProvider`）、`data_fetcher.py`、`stock_info_fetcher.py` | `kline_indicators` |
| 指标 | `indicators.calc_indicators` | `futu_strategy/indicators.py` | 数值列（纯函数，不感知标的/周期） |
| 初始化 / 增量 | `init` / `update` | `futu_strategy/init_history.py`、`daily_update.py`、`market_clock.py` | `kline_indicators` |
| 个股评分 | `score` | `futu_strategy/scorer.py`（6 因子 + 恐慌加成 180~185 行） | `score_results` |
| 市场温度 | `temperature` | `futu_strategy/market_scorer.py`、`sector_scorer.py` | `market_temp_split` |
| 信号检测 | `scan-signals` / `livermore` / `scan-top` | `top_detector.py`、`bottom_detector.py`、`ema_cross_detector.py`、`livermore_detector.py` | 3 张 `*_signal_log` |
| 技术面 / 止盈止损 | `/api/analysis`、`/api/tp-sl` | `technical_analysis.py`、`tp_sl.py` | 计算型，不落库 |
| 交易执行 | `run` | `trade_executor.py`、`sell_executor.py`、`sell_advisor.py`、`position_state.py` | `position_state`、`logs/trade_log.jsonl` |
| 回测 | `backtest` / `/api/backtest/run` | `futu_strategy/backtest.py`（`BacktestParams.mode` 5 种；`_run_ribbon_*` 465/513 行，dispatch 574~588 行） | 计算型 |
| 网格 | `grid-*` | `futu_strategy/grid_trader/engine.py`、`state_manager.py` | `grid_config` / `grid_orders` / `grid_state` |
| 基本面 | `fundamental` / `/api/fundamental` | `fundamental_fetcher.py`、`fundamental_scorer.py` | `fundamental_data` |
| 持仓 / 配置 | `/api/position`、`/api/allocation` | `position_fetcher.py`、`allocation.py`（`compute_allocation` → `fetch_position`，274 行） | `data/target_allocation.json`（运行时缓存，不入库） |
| 内容 / 复盘 | `/api/content-*`、`/api/review` | `content_generator.py`、`review_generator.py`、`template_store.py` | `content_templates` |
| 存储 | `storage.init_db()` | `futu_strategy/storage.py`（`_CREATE_TABLES_SQL` 10 张、`query_panic_composite_map` 647 行） | 全库 |
| 规范 / 意图 | — | `.specify/memory/constitution.md`（原则层）、`AGENTS.md`（操作层）、`specs/`（事前意图） | — |
| CI / CD | — | `.github/workflows/ci.yml`、`scripts/check.sh` | 线上部署 |

---

## 4. 已修正项（本次文档改动）

| 文件 | 原问题 | 修正 | 代码依据 |
|---|---|---|---|
| `README.md` | 「195 只」「18 个 CLI」「38 路由」「6 个指数各一套温度」「所有接口无数据 `data:null`」「`git add .`」「post-receive 自动部署」 | 标的池改动态口径（快照 198）、16 CLI、41 路由、温度 `--scope` 说明、scan-signals 不需 OpenD、响应约定细分、上线改 CI `deploy` job、禁 `git add -A` | `cli.py`、`api_server.py`、`config.py`、`ci.yml` |
| `AGENTS.md` | 「195 只」固定值、Python 3.10+ | 动态口径、Python 3.11+ | `config.py`、`requirements*.txt` |
| `docs/overview/architecture.md` | 195 只、38 路由、`create-admin` 断链、**带 `_WATCHLIST_FROM_JSON` 回退的旧示例代码与勘误自相矛盾**、Python 3.10+、无数据响应绝对化 | 全部按代码更正；旧示例替换为真实 `get_watchlist()`（表空返回 `[]`） | `config.py:61-72`、`api_server.py` |
| `docs/reference/storage.md` | 「`storage.py` 建 9 张核心表」「全库共 15 张」与「16 张」自相矛盾、195 行、`users` 表口径不清 | 10 张核心表；显式区分「代码可建 15 张 / 当前实例 16 张（含遗留 `users`）」；watchlist 动态 | `_CREATE_TABLES_SQL`、`sqlite_master` |
| `docs/reference/api.md` | 38 路由（4 处）、`create-admin` ImportError、分组统计「市场温度 3」、只写 2 个 OpenD 端点、「所有无数据 `data:null`」、195 只 | 41 路由、4 个 OpenD 端点、补 3 个温度/轮动端点、响应状态码细分（含 201 / 空数组） | `api_server.py`、`allocation.py:274` |
| `docs/README.md` | 索引写「37 端点」「15 张业务表」 | 同步为 40+1 / 代码可建 15 张，并登记本报告 | — |
| `docs/modules/scoring.md` | 「从 `market_score` 表读取最新综合评分」 | 改为 `query_panic_composite_map()`：split（SPY/QQQ 平均）优先、回落冻结表；`scorer.py` 不读表 | `storage.py:647-669`、`cli.py:92-122` |
| `docs/modules/trade-executor.md` | E1/E2 写「系统定时任务 / schedule 库」，易误读为已实现 | 明确**代码未内置调度器**，`schedule` 方案为设计建议 | `runner.py` 头部注释、全库无 `schedule` 依赖 |
| `docs/modules/watchlist.md` | 「11 个分类（`watchlist.json` 口径）」、195 只当固定值、性能表含已删的 `migrate-watchlist` | 分类改 DB 动态聚合、数量标注为历史快照、删除线标注未实现/已删命令 | `watchlist_storage.py`、`config.py` |
| `docs/guides/troubleshooting.md` | 「195 只里有约 145 只」 | 标注为 2026-10 快照值 | — |

> 历史文件 `docs/history/CHANGELOG.md` 的既有段落、`docs/history/audits/2026-10-19-consistency.md`
> 按项目规则**不删改原文**，只在 CHANGELOG 顶部追加本次记录（见 §7）。

---

## 5. 待用户决策清单（2026-11-30 已逐项决策）

> **决策结果（2026-11-30）**：用户对 9 项全部拍板，执行情况如下表；下文的「可选方案」保留作决策依据。

| # | 决策 | 执行状态 |
|---|---|---|
| D1 | 正在开发的功能，先忽略，本次不提交 | ⏸️ 未动（`docs/proposals/`、`specs/007-*` 保持未跟踪） |
| D2 | 保留 `users` 表，标注「暂时不读写、后续可能重新开发」 | ✅ 已更新 `storage.md` / `api.md` 措辞 |
| D3 | 保留冻结表 | ✅ 无需改动（文档已标注冻结保留） |
| D4 | 删除死代码，不做选股功能 | ✅ 已删 `search_stocks()` + 同步 `api.md` / `watchlist.md` / `architecture.md` |
| D5 | 改代码注释，以当前实现为准 | ✅ 已改 `cli.py` help/docstring、`market_scorer.py` 头注释、`api_server.py` docstring（含修正「温差已下线」） |
| D6 | 全文重写，以当前实现为准 | ✅ 已重写 `market-temperature.md`（删六维度旧设计） |
| D7 | 保留标注，暂不实现调度 | ✅ 无需改动（已标注） |
| D8 | 前端未使用封装留着备用 | ✅ 无需改动 |
| D9 | 以 ≥3.11 为标准 | ✅ 已改 `pyproject.toml`（`requires-python` + ruff `target-version`），同步 `README` / `AGENTS` / `architecture` |

> 这些项的共同点：**要么需要改业务代码，要么涉及产品/规划口径**，超出「只修文档」的授权边界。

| # | 现象 | 代码事实 | 文档现状 | 可选方案 |
|---|---|---|---|---|
| **D1** | `docs/proposals/weknora-integration.md` 与 `specs/007-weknora-p0-validation/`（spec/plan/tasks）是**未跟踪文件**，描述 WeKnora 知识库集成 | 全库 `*.py/*.js/*.vue` **零 `weknora` 引用**，未实现 | 规划文档已存在，但**未标注「规划中 / 未实现」**，也未入库 | ① 标注为规划中并 `git add` 入库；② 归档到 `history/`；③ 删除 |
| **D2** | `users` 表仍有 2 行历史数据，是 16 张表的来源 | 代码已不建表、不读写（认证层 v2.8+ 移除，`create-admin` 2026-10-19 删除） | `storage.md` / `api.md` 已如实标注为遗留 | ① 保留（现状，推荐，零风险）；② 迁移后 `DROP TABLE`，让实例回到 15 张 |
| **D3** | `market_score` / `market_score_detail` 冻结表 956 行 | 只读、无写入口；`query_panic_composite_map()` 仍会读它回填 2025-01-01 以前日期 | `storage.md` 已标注冻结 | ① 保留（推荐，历史对照 + 回算回落依赖）；② 归档后清理 |
| **D4** | `stock_info_fetcher.search_stocks()` 已实现但**无任何路由调用** | 死代码；`api.md` 已标注「两个选股端点从未实现」 | 已标注 | ① 补 `/api/stock-filter/*` 路由 + 前端页面；② 删除该函数与相关文档段 |
| **D5** | 两处**代码内 help / docstring / 注释滞后**：① `cli.py backtest` 的 `--mode` help 写 3 种、docstring 写「支持 hold/swing 两种」；② `market_scorer.py` 头部注释仍写「SPY 与 QQQ 各一套三维温度」 | ① 引擎 `backtest.py` 实支持 **5 种**（`hold/swing/trend/ribbon_long/ribbon_short`）；② `market_scorer.py` 实配 **6 个指数**（SPY/QQQ/DIA/IWM/SOXX/RSP，另 `sector_scorer.py` 11 板块） | `README` / `backtest-engine.md` / `api.md` / `architecture.md` 已写 5 种与六指数，**只有代码注释没跟上** | ① 改这几处 help/docstring/注释（属代码改动，需你确认）；② 保持现状，仅靠文档标注 |
| **D6** | `docs/modules/market-temperature.md` 正文仍是「六维度」设计 + 旧口径方向描述 | 现行是三维 50/35/15，且 2026-10-19 口径反转 | 头部已有**醒目勘误**声明「正文为旧设计，以代码为准」 | ① 保留标注（现状）；② 全文重写为三维口径（工作量较大） |
| **D7** | `trade-executor.md` 的「`schedule` 库定时调度」方案 | 代码无 `schedule` 依赖、无内置调度器，靠外部 crontab / 任务计划程序 | 本次已标注为设计建议 | ① 保持设计标注；② 实现内置调度；③ 删除该方案段落 |
| **D8** | 前端 `src/api/trader.js` 中 `getIndicatorsLatest` / `getWatchlistDetail` / `batchAddWatchlist` / `getBottomSignals` / `getTradeSignals` 已定义但未使用 | 后端对应端点均存在且可用 | `api.md` 概览表已逐条标注「当前无页面引用」 | ① 保留封装备用；② 清理未使用封装与对应文档标注 |
| **D9** | `pyproject.toml` 声明 Python `>=3.10`，但锁定的 pandas 3.0.1 要求 `>=3.11` | 实际运行环境 / CI 为 3.11+（CI 用 3.13） | 本次已在 README / AGENTS / architecture **如实标注差异** | ① 改 `pyproject.toml` 为 `>=3.11`（属代码/配置改动）；② 保持并继续标注 |

> 另有 `docs/archive/README.md`（空归档说明）、`docs/guides/reports-index.md`（日报索引）核对无冲突，无需决策。

---

## 6. 审查要点（后续如何持续验证）

### 6.1 每次结构性变更后跑这四条

```bash
# 1) 路由 / CLI 数量与清单
python - <<'PY'
import ast
from pathlib import Path
for f,attr in [('src/trader_analysis/futu_strategy/api_server.py','app'),('src/trader_analysis/cli.py','app')]:
    t=ast.parse(Path(f).read_text(encoding='utf-8'))
    ...  # 见 §1：AST 数装饰器
PY
# 2) 表结构：源码 CREATE TABLE vs sqlite_master
# 3) 相对链接：遍历 docs/ 与 specs/ 的 ](path) 目标是否存在
# 4) 测试与静态检查
bash scripts/check.sh
```

核对结果必须与 `README.md`（CLI/API 两张表）、`docs/reference/api.md` 概览与附录分组统计、
`docs/reference/storage.md` 表结构三处**同时一致**——本次问题的根源就是旧数字在这三处各留了一份。

### 6.2 高频易错口径（改任何一处都要同步其余）

| 不变量 | 值 / 说法 |
|---|---|
| 温度 | 三维 **50/35/15**；分数越高 = 越恐慌 = 越加仓；SPY/QQQ 各自一套，合并值冻结 |
| 个股评分 | `total_score` 纯均值回归 6 因子、**无动量项**；高分 = 跌得狠 |
| 两套信号 | 6 因子（买超卖）与利弗莫尔关键点（买突破）**不合并、不互相写表** |
| 标的池 | SQLite `watchlist` 表唯一数据源，**数量是动态的**，不写固定数字；无 JSON 回退 |
| 半截 K 线 | `market_clock.filter_closed_bars()` 已在代码层拦住，盘中跑只落到上一交易日属正常 |
| 表数量 | 代码可建 **15**；当前实例 **16**（含遗留 `users`）；`storage.py` 建 **10** |
| 端点数 | **41**（33 读 + 8 写）；**4 个**直连 OpenD |
| 上线 | 唯一入口是 GitHub Actions `deploy` job；`post-receive` 已停用，`deploy` remote 只更新裸库 |
| 回滚 | 用 sha 重新 `checkout -f`，不重新构建 |
| Python | 运行要求 **3.11+**（`pyproject.toml` 仍写 ≥3.10，属已知差异 D9） |

### 6.3 文档纪律（来自 `AGENTS.md` / `docs/README.md`）

1. **历史段落不删改**：结论被推翻时保留原文 + 加 `> ⚠️ 勘误（日期）：…`；本报告的修正全部采用此形式。
2. **一次性过程物不进 `modules/`**：审计报告、迁移方案归 `history/audits/`，并在 `docs/README.md` 登记。
3. **仓位意图不入文档**：目标权重、标定区间、分批比例、加仓闸门只看 `data/target_allocation.json` 与 `GET /api/allocation`，
   **不要**因为「文档没写」就当成文档缺失去补。
4. **`specs/` 与文档不写账户信息**；提交禁用 `git add -A`；前端是独立仓库。
5. 每次开发结束统一更新 `CHANGELOG.md`、`docs/reference/api.md`、`README.md`，且必须与当前代码一致。

---

## 7. 本次记录与边界

- `docs/history/CHANGELOG.md` 顶部已追加 `[2026-11-30]` 条目（含文档治理与 D4/D5/D9 代码清理）。
- 本报告已登记进 `docs/README.md` 导航表与目录树。
- **代码改动**（按用户决策）：`pyproject.toml`（Python ≥3.11）、`stock_info_fetcher.py`（删 `search_stocks()`）、
  `cli.py` / `market_scorer.py` / `api_server.py`（仅注释/help/docstring，无逻辑变更）。其余改动均为 Markdown。
- `docs/proposals/`、`specs/007-weknora-p0-validation/` 为**未跟踪文件**，本次未纳入、未提交（见 D1）。
- 前端仓库 `F:\TraderAnalysisFrontend` 仅用于核对，**未做任何改动**。

> 复核命令：`git diff --stat` → 应只见 Markdown + `pyproject.toml` + `src/trader_analysis/**` 的三处注释/删除改动；
> `git status --short` → 未跟踪目录仍为 D1 所列两项。
