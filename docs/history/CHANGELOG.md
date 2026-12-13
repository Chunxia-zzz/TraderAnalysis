# Changelog

本文件记录项目的重大版本变更。格式参考 [Keep a Changelog](https://keepachangelog.com/)。

---

## [2026-12-13] WeKnora 接入 P0-P4（对外只读 MCP 服务）

**为什么做**：把 TraderAnalysis 静态知识（docs + 认可问答）接进 WeKnora 语义检索，最终通过只读 MCP 端点对外提供「带出处、可信度可判断」的问答服务。

分五阶段落地（详见 `docs/proposals/weknora-p0-p4-acceptance.md` 验收文档）：

- **P0 部署验证**（`specs/007-weknora-p0-validation`）：WSL Docker + 本地 Ollama 部署，验证「静态知识接入语义检索」可行，暴露「检索好≠回答好（生成不可控）」问题。
- **P1 文档修正**：消除 `scoring.md` 因子编号 F1~F6 与代码 C1~C6 不一致；加概念消歧（个股评分 vs 市场温度）；补证据锚定（文件:行号）。
- **P2 增量同步**（`specs/009-weknora-doc-sync`）：新增 `scripts/weknora_sync_docs.py`，hash 基线对比，docs 变更自动同步到 WeKnora（幂等、红线排除 reports-index.md）。
- **P3 状态管理**（`specs/010-weknora-status-mgmt`）：文档加「状态：有效」字段 + 重点结论 `[需确认]` 标注；新建认可问答库（3 条 QA 验证问答）。
- **P4 对外 MCP**（`specs/011-weknora-mcp-expose`）：发布只读 MCP 端点（9 读工具、关 3 写工具、限流 60/分钟、库隔离 2 库）。

**新增文件**：`scripts/weknora_sync_docs.py`、`docs/guides/weknora-env-startup.md`、`docs/guides/weknora-mcp-access.md`、`docs/proposals/weknora-p0-validation-report.md`、`docs/proposals/weknora-p0-p4-acceptance.md`。

**环境依赖**：WSL Ubuntu-24.04（迁移至 F 盘）+ Docker + 本地 Ollama（qwen2.5:3b / nomic-embed-text / Qwen3-Reranker-0.6B）。

---

## [2026-11-30] 文档与代码一致性全量治理 + 决策落地

**为什么做**：以真实代码反查架构 / 路由 / 数据模型，逐份核对根目录入口层与 `docs/`，修正
「文档写了但代码已变」「代码有但文档没写」「同一文档内部自相矛盾」三类问题，并把审计依据固化下来。
第一轮**只改文档**；9 项待决策经用户拍板后，第二轮按决策落地（D4 删死代码、D5 改注释、D6 重写文档、D9 改版本声明）。
全过程记录见 `docs/history/audits/2026-11-30-consistency.md`。

**核对基线（2026-11-30）**：16 个 CLI 命令、41 条 API 路由（33 读 + 8 写）、
源码可建 15 张表（`storage.py` 10 + 其他模块 5）、当前本地库 16 张（多 1 张遗留 `users`）、
`watchlist` 198 行、pytest 141 项。

**改动范围（均为 Markdown）**

- `README.md` / `AGENTS.md`：标的池数量改为动态口径（本地快照 198）、CLI 16 个、API 41 条、
  上线方式改为 GitHub Actions `deploy` job、删除 `git add .` 与已停用的 `post-receive` 描述、Python 3.11+
- `docs/overview/architecture.md`：41 路由、`create-admin` 已删、
  **替换带 `_WATCHLIST_FROM_JSON` 回退的旧示例代码**（与同节勘误自相矛盾）、Python 3.11+、无数据响应口径收窄
- `docs/reference/storage.md`：`_CREATE_TABLES_SQL` 实建 **10 张**（原写 9），
  厘清「代码可建 15 张 / 当前实例 16 张（含遗留 `users`）」两种口径
- `docs/reference/api.md`：41 路由、分组统计补 3 个温度/轮动端点、
  **补正 4 个直连 OpenD 的端点**（原只写 2 个）、`create-admin` 已删、
  响应状态码细分（`data:null` vs 空数组 vs 201）
- `docs/modules/scoring.md`：恐慌加成真实取数入口（`query_panic_composite_map`，split 优先、回落冻结表）
- `docs/modules/trade-executor.md`：标注调度器**代码未内置**，`schedule` 方案为设计建议
- `docs/modules/watchlist.md` / `docs/guides/troubleshooting.md`：分类与数量改为动态 / 历史快照口径
- `docs/README.md`：索引数字同步 + 登记本次审计报告
- 新增 `docs/history/audits/2026-11-30-consistency.md`：全量审计基线、架构与六条主链路、
  功能→核心代码位置映射、已修正项、**9 项待用户决策**、持续审查要点

**按决策落地（第二轮，含代码改动）**

- **D4** 删除 `stock_info_fetcher.search_stocks()` 死代码（无路由/无调用方），同步 `api.md` / `watchlist.md` / `architecture.md` 标注「已删除」
- **D5** 改代码注释以当前实现为准：`cli.py backtest` 的 help/docstring 改为 5 种模式；
  `market_scorer.py` 头部注释与 `api_server.py` docstring 改为 6 宽基（并修正「温差已于 spec 005 下线」）
- **D6** 全文重写 `docs/modules/market-temperature.md`：删六维度 / VIX / 量能 / 避险旧设计，以三维 50/35/15、
  6 宽基 + 11 板块 + 单资产、口径反转、仓位映射、YTD 为准
- **D9** `pyproject.toml`：`requires-python` 与 ruff `target-version` 统一为 3.11；同步 `README` / `AGENTS` / `architecture`
- **D2** `users` 表标注「暂时不读写、保留备用、后续可能重新开发用户功能」

**未纳入提交**：`docs/proposals/` 与 `specs/007-weknora-p0-validation/`（D1，正在开发的功能，本次不提交）。

---

## [2026-11-14]（第三轮）

### 新增板块温度与轮动定位

**为什么做**：宽基指数彼此高度相关，指数距 ATH 仅 3.5% 时，六个指数给出几乎同一个答案，
看不出内部结构。真正分化的是板块——同一时点，科技可能距 ATH −16% 且仍在跑输，
而医疗、日常消费、金融贴着 ATH 且持续跑赢。

**两套度量并存**：温度衡量恐慌程度（均值回归空间），RS 衡量相对强弱（资金流向）。
温度高 + RS 负 = 跌得多但还在更弱，不构成机会；温度高 + RS 正 = 均值回归与轮动的共振区。

规范：`specs/006-sector-rotation/`。2026-11-15 已上线（前端 `602ebd5` → 后端 `baeb02f` → 同步 DB）。

**改动范围**

- **后端**：新增 `sector_scorer.py`（11 板块配置 / 温度 / RS / 四象限 / 广度 / 回算），
  `market_scorer.py` 一行未改（复用其三维算法，避免污染指数路径）
- **存储**：`market_temp_split` 新增 `kind` 列（`index` / `sector`）；所有温度查询显式加 kind 过滤；
  新增 `query_sector_breadth_history()`
- **接口**：新增 `GET /api/sector-rotation`、`GET /api/sector-rotation/history`
- **CLI**：`temperature --scope index|sector|all`（默认 index，行为不变）
- **前端**：新增 `SectorRotation.vue` + 路由 + 导航「板块轮动」
- **数据**：11 板块 + GDX 补齐历史（各 1000 根日线 / 254 根周线，2022-11-18 起）；
  板块温度回算 5159 行
- **测试**：111 → **141 项**

**关键发现（补数的真实影响）**

11 只板块原先只有 144 根日线，导致 MA200 那一项恒为 50 分（`len >= 200` 不满足走 else，
偏差被强制写 0），周线 MACD 也因 EMA26 未收敛而不可靠。补齐后温度变化 3~15 分：

| | 补数前 | 补数后 | 信号 |
|---|---|---|---|
| XLK 科技 | 56.9 | **72.1** | NO_ACTION → **BUY** |
| GDX 金矿 | 55.6 | **62.3** | NO_ACTION → **BUY** |

（此处为个股 6 因子评分 `total_score`，与板块温度是两套体系。）

**两个口径易错点（已写进文档与注释）**

1. 四象限「超卖」在**右侧**——温度轴向右增大，容易记反成左上。
2. 板块温度与个股 `total_score` 是两套不同度量，数值接近但含义不同，不可混用。

---

## [2026-11-14]（第二轮）

### 下线「标普-纳指温差」，替换为 6 指数 YTD 走势

**为什么删温差**：它只有两个指数时才有意义（能量化「标普强于纳指」）。指数扩到 6 个后，
「SPY − QQQ」只是 15 个两两组合里的一个，既不代表市场宽度，也回答不了「今年谁在领跑」。

**替代方案**：6 条归一化曲线画在一张图上——今年以来涨跌幅。一眼看出领跑者、掉队者与分化时点。

规范：`specs/005-ytd-index-performance/`。2026-11-15 与 006 同批上线（前端 `602ebd5` → 后端 `baeb02f` → 同步 DB）。

**改动范围**

- **后端**：删除 `compute_temperature_spread` / `spread_label` / `compute_spread_history`；
  `SPREAD_HISTORY_START` 改名 `HISTORY_START`；`/api/market-temperature` 去 `spread` 字段；
  `/api/market-temperature/history` 去 `spread` 序列；新增 `GET /api/index-ytd-performance`
- **CLI**：`temperature` 不再打印温差
- **前端**：二级 tab 末位由「标普-纳指温差」改「今年以来走势」；新视图 = 排名条 + 6 线图；
  删除温差视图、温差图、footer 温差项与相关工具函数
- **文档**：api / market-temperature / README（两端）/ CHANGELOG；`specs/003` 加勘误指向 005

**基准口径（必须写清的坑）**

「1 月 1 日收盘价」在美股**不存在**（元旦休市）。本 feature 取**上年最后一个交易日收盘**
（2026 年 = 2025-12-31）作为 0 轴——这是 YTD 的通行算法：图上第一个点恒为 0%，
第二个点（1 月 2 日）即包含当天涨跌。页面与接口都显式返回并展示 `base_date` / `base_label`。

**为什么不落库**

YTD 可以由 K 线随时重算（6 × 220 点，接口 0.3s），落库反而制造一份会过期的派生数据。
基准日缺失的指数会被跳过并在 `skipped` 标注，**不画假线**。

**踩到的两个小坑**

1. ECharts 里用第二次 `setOption({series:[{data:[], markLine}]})` 想单独画 0% 参考线，
   会因为**按索引合并**把第一条曲线清空。正确做法是把 `markLine` 挂在第一条 series 上。
2. 图例默认在底部，1280 宽下会和横轴日期标签重叠；改为置顶 + `hideOverlap`。

**测试数**：113 → **111**（删 4 例温差、加 2 例 YTD）。前端 63 项不变，
其中 `docs-api-sync.spec.js` 会校验 README 端点表与 `trader.js` 导出一致——本次正是它抓到漏文档。

---

## [2026-11-14]

### 美股指数温度扩到 6 个（新增 DIA / IWM / SOXX / RSP）+ 三级导航

**为什么加**：2026-11-10 拆成 SPY / QQQ 两套后，只能看到「大盘 vs 科技」。用户要看结构：
小盘（罗素 2000）、半导体（费半）、蓝筹（道指）、等权（RSP）各自处在什么位置。

**关键取舍：六个指数共用同一套阈值**（用户明确要求）。好处是六个分数可以互相比大小、温差有意义；
代价是波动越大的指数越偏高（SOXX 正常回调就吃满 ATH 分项），波动越小越偏低（DIA）。
**因此 SOXX 必须带 `note` 提示**：半导体属高波动周期行业，温度的绝对水平不可与宽基直接比较。

规范：`specs/004-multi-index-temperature/`。

**改动范围**

- **数据**：DIA / IWM / RSP 入池（`category='指数ETF'`）；四只标的（含 SOXX）按 QFQ 全量重拉，
  各 971 根日线（2023-01-03 起）+ 202 根周线。SOXX 由 256 根扩到 971 根，3:1 拆股断层未复发（dd60 保持 −24.0%）
- **计算**：`_INDEX_CONFIGS` 2 → 6 条，阈值全部 `0.15 / 0.15`；`INDEX_KEYS` 顺序即接口顺序；
  `note` / `is_etf_proxy` 透传到降级结果（数据不足时提示也不消失）
- **接口**：`indexes[]` 2 → 6 条，新增 `note` / `group` / `is_etf_proxy`；顶层新增 `groups`（美股/黄金/比特币）
- **前端**：三级导航——一级 3 个大 tab，二级 7 个小 tab（6 指数 + 温差）；切走再回来保留上次选中的小 tab；
  SOXX/RSP/DIA 显示提示条；「点位」文案改为 **ETF 价格（代理）**
- **回算**：`temperature --since 2025-01-01`，6 指数 × 469 交易日 = 2814 行（5m40s）

**为什么不用 VIXY 做波动率**

VIXY 是 VIX 期货的滚动组合，存在 contango 损耗，净值长期下行，与 VIX 指数不是 1:1 关系。
拿它当波动率基准会系统性失真。系统虽保留 `MARKET_TEMP_VOL_CODE` 定义，但**不参与任何计算**，本次也不引入。

**副产品：`refetch_klines.py` 补了 `--start`**

原脚本传 `max_count=1000` 但不传 `start`，实测**只回来 251 根**（富途不传 start 时忽略 max_count）。
更隐蔽的是：传了 `start` 后一次也只给 250 根且**不给下一页游标**，必须自己按窗口往前推
（每次把 start 挪到最后一天 +1 天）。这两条都写进脚本注释了——「数据看起来补上了、其实只有第一年」比不补更危险。

**测试数**：110 → **112 项**（新增「六份阈值完全一致」「SOXX 必须带高波动提示」两条）。

---

## [2026-11-10]

### 市场温度按指数拆分：SPY / QQQ 各自计算与展示，合并值退役冻结

**为什么拆**：原先三个维度内部都把「SPY 三项 + QQQ 三项」做算术平均，即两个指数在**每一维都各占 50%**。
后果是一个指数深度超卖、另一个没有时，合并值永远落在中间 —— **分化被抹平**，无法回答「标普和纳指谁更恐慌」。
用户观察到最近几个月标普持续强于纳指，要求分开展示、单独计算。

**等价性（本次最重要的不变量）**：拆分不新造口径，只把平均值展开。
实测 2026-11-09：SPY **70.3** / QQQ **79.4** → 平均 **74.85**，拆分前 `market_score` 记录 **74.9**（差 0.05，来自四舍五入）。
拆分后两端仍用**同一套阈值**（ATH 满分线 15%、MA200 ±15%），因此两个分数可跨指数比大小、差值（温差）才有意义。

规范：`specs/003-split-market-temperature/`（spec / plan / tasks）。

**改动范围**

- **计算**：`market_scorer` 新增 `_INDEX_CONFIGS` / `compute_index_temperature` / `compute_index_temperature_history` /
  `compute_temperature_spread` / `spread_label` / `calculate_index_temperatures` / `backfill_index_temperatures`；
  删除合并路径（`_score_daily_tech` / `_score_weekly_tech` / `_score_price_position` / `_compute_score` /
  `calculate_market_temperature` / `backfill_market_temperature`）
- **存储**：新增 `market_temp_split(date, code)` 复合主键表；删除 `upsert_market_score`（不再有写入口）；
  `market_score` / `market_score_detail` 冻结为只读，956 行（2022-09-30 ~ 2026-11-09）原样保留
- **接口**：`/api/market-temperature` 改为 `{date, indexes[], spread, gld_temp, btc_temp}`，
  顶层不再有 `composite_score` / `target_position_pct`（破坏性变更）；
  `/api/market-temperature/history` 改为 `{start, series[], spread[]}`，默认起点 2025-01-01，更早一律夹断
- **命令行**：`trader-analysis temperature` 输出两指数 + 温差；新增 `--since YYYY-MM-DD`（与 `--backfill` 互斥）
- **前端**（独立仓库）：温度页视图改为 `标普500 / 纳指100 / 标普-纳指温差 / 黄金 / 比特币`，
  新增温差卡片与温差折线；删除「美股大盘」合并视图与对顶层 `composite_score` 的引用
- **文档**：api / storage / market-temperature / README 同步；历史段落保留原文 + 加「⚠️ 勘误（2026-11-10）」

**为什么恐慌加成改用「两指数平均」而不是某个单一指数**

`scorer.calculate_score` 的温度加成（`market_composite > 60` 时最多 +15 分）原先读合并温度。
若改读 SPY 或 QQQ 任一个，全池 `total_score` 会在同一数据日整体位移，历史评分序列失去可比性。
因此新增唯一取数入口 `storage.query_panic_composite_map()`：**拆分表两指数平均优先，2025-01-01 之前回落旧合并值**。
实测 2026-11-09 全池 **192 只**重算，`total_score` 与变更前 **0 处不一致**。

**为什么合并历史不删**

删数据不可逆，而它是「拆分前后是否等价」的唯一对照物。冻结后它只是不再增长，不产生运行成本；
反过来说，只要它还在，将来任何人对拆分口径有疑问都能自己验一遍。

**测试数校正**：本次实测 `pytest -q` = **95 项**（`specs/002/plan.md` 曾记为 97，`AGENTS.md` 记 95 —— 两份不一致）。
本次新增 15 项后为 **110 项**，以实测为准统一 `AGENTS.md` 与 `constitution.md`。这不是覆盖率回退，是**校正历史笔误**。

---

## [2026-11-08]

### 下线 4H 周期：删除采集 / 策略 / 接口 / 前端入口，库中历史数据冻结保留

**为什么删**：4H EMA5/EMA30 交叉（空转多 / 多转空）自 2026-07-21 上线后，实测没有边际价值。

- 全库 4H 复算（50,395 根 / 199 只 / 2,592 次交叉）：空转多 10 根后 **−0.29%**（基准 +0.26%），
  多转空 10 根后 **+0.85%**（方向相反），多空差在所有持有周期均为负，胜率 47–50%。
  对照日线同口径：20 根多空差 **+1.78pp**、胜率 53.5%——日线仍有残余信息，4H 没有。
- 采集本身还有结构性偏差：`scan-signals` 只判定「每个交易日最后一根 4H」，
  而 **61.5%（1,594/2,592）的交叉发生在当日 13:30 / 12:00 那根**，永远采不到。
- 成本：日更每标的 1 次 `K_240M` 请求（199 次/天，占 1/3 额度）；库里 56,166 行，约占 `kline_indicators` 的 43.5%。

规范：`specs/002-remove-4h-cycle/`（spec / plan / tasks）。

**改动范围**

- **采集**：`daily_update` 只拉 `1d` / `1w`；删 `config.FOUR_HOUR_INDICATOR_CONFIG`、`INIT_4H_KLINE_COUNT`；
  三条脚本（`refetch_klines` / `backfill_klines` / `verify_market_clock_live`）同步去 4H
- **策略**：`ema_cross_detector` 收敛为日线单周期（删 `timeframe` 参数，信号固定 `_1D`）；
  `scan-signals` 两条路径各删 4H 判定块
- **接口**：`/api/indicators`、`/api/indicators/latest`、`/api/analysis` 的 `ktype` 收敛为 `^(1d|1w)$`（传 `4h` → 422）；
  `/api/ema-cross-signals` 响应删 `bull_4h` / `bear_4h`；顶/底信号查询在 SQL 层加 `NOT LIKE '%4H%'` 过滤
- **收盘规则**：`market_clock.is_bar_closed` 白名单收敛为 `1d/1w`，删 4H 分支与 `_to_local_datetime`
- **前端**（独立仓库）：K 线页删 4H 周期选项；交易信号页删 4H 切换 tab、默认周期改日线、计数只算日线、清理 `.ema-tab` 死样式
- **文档**：api / storage / architecture / troubleshooting / watchlist / data-fetcher / README 同步；
  历史段落一律保留原文 + 加「⚠️ 勘误（2026-11-08）」

**为什么保留库里的 4H 数据（不删不迁移）**

删数据不可逆，而这 56,166 行 K 线与 626 条信号是「当初那套策略到底表现如何」的唯一原始凭证。
它们冻结为只读：不再新增、不再计算、不再被任何接口返回。`trader-analysis init` 本来就不拉 4H，
所以这批数据从一开始就只能靠日更累积——留着不增加任何运行成本。

**测试数变化（97 → 95）**

删 4 个 4H 用例（盘中拦截 / 收盘放行 / 港股时区 / 半日市 13:00），
新增 2 个：`test_4h_is_no_longer_policed`（防 4H 规则被悄悄加回的回归锁）、
`test_daily_half_day_still_waits_until_1600`（半日市 1d 仍按 16:00 判定）。
数字下降是功能下线所致，不是覆盖率回退。

**验证**

- `pytest -q` **95 passed**
- 接口：`/api/indicators?ktype=4h` → **422**、`/api/analysis?ktype=4h` → **422**；
  `/api/ema-cross-signals` 键只剩 `bull_1d` / `bear_1d` / `total`；`/api/top-signals?days=90` 含 4H 记录 **0** 条
- 数据：4H 行数 **56,166**（±0）、`min/max date` 不变、4H 信号 295 + 331 条仍在库；1d / 1w 行数不变
- 策略：在库副本上跑 `scan-signals`，写入 8 条 EMA 信号全部为 `_1D`，4H 信号数 626 → 626（未增长）
- 前端：`npm run build` 通过；两页人工走查无 4H 入口、默认日线、无控制台异常

## [2026-11-04]

### CI 首跑红灯排查：requirements-dev 只装依赖、不装项目本身

首跑 `check` job 红（exit 2、2 秒即挂），本地全绿。排查结论与修复：

- **根因**：`ModuleNotFoundError: No module named 'trader_analysis'`——`requirements-dev.txt` 只装第三方依赖，
  不装项目本身；本地 venv 因早先 `pip install -e .`（README 部署路径）有可编辑安装而掩盖了问题。
  CI 全新环境收集期 6 个测试模块全部 import 失败 → pytest exit 2（先实证了「收集期 import 错误 = exit 2」再定位）。
  干净 venv 复现（只装 requirements-dev）100% 复刻，补 `pip install -e .` 后 97 passed。
- **修复**：`ci.yml` 增加 `Install project (editable)` 步骤；`check.sh` 增加前置守卫——
  解释器找不到 `trader_analysis` 时直接给出清晰错误（`请先 pip install -e .`）并 exit 1，不再抛 exit 2 的迷惑签名。

**验证（skill 第 5 步清单全部打勾）**：
- 修复后首跑（run #2）check + security 全绿，每个步骤绿。
- **门禁反向验证**（run #3/#4）：故意在 `tests/test_api.py` 引入 F401 → check job 的 ruff 步骤 1 秒内红灯、
  security 独立保持绿 → revert → 复绿。红灯真的会亮。
- **paths-ignore 验证**：本条目所在 commit（`11654b5`）为纯文档改动，路径过滤生效——
  **未产生任何 run**（GitHub 对 path 过滤的事件不创建 run，而不是「skipped」记录），已与 API 核对。
- 本地等价物：`scripts/check.sh` 与 CI 同一份脚本（Windows Git Bash + Linux runner 双端实测）；push 前跑一遍即预检。
- pip 缓存已配置（key=requirements-dev.txt）；今日 GitHub 故障波动，提速幅度暂不可测，属加速项不影响正确性。

### L3：ruff 存量债清零、覆盖率门禁、OS 矩阵（skill 渐进路线收尾）

- **ruff 清零**：全库 282 条存量违规全部清零——E501×178、E702×16、F841×8、E741、UP031 手工修复 +
  F401/I001/UP045/F541/E401 自动修复。行为零变化：所有字符串常量经 AST 与 HEAD 逐字符比对，
  97 项测试全程护航；`stock_names.py` 删除重复键 `"HOOD"`（两处值相同）；cli.py 的 8 条 B008
  （`typer.Option` 默认参数）是框架惯用法，pyproject `per-file-ignores` 文档化豁免。
  lint 门禁随之从「只查变更文件」升级为**全库**（check.sh 与 CI 同源同一份脚本）。
- **覆盖率门禁**：pytest-cov 7.1.0；用**总覆盖率**（不用逐包阈值——单包受平台分支影响，总覆盖率摊薄）；
  CI 实测水位 ubuntu/windows 均为 15%（本地有真实 DB 为 16%，多出的 1pp 来自空库 CI 跳过的 5 项数据断言），
  阈值 12%（= −3pp 余量，只能涨不能跌）；check.sh 把各平台实测总数写进 CI annotations（已用该机制核对双腿水位）。
- **OS 矩阵**：check job 扩为 ubuntu + windows 双腿（`fail-fast: false`，代码双端运行故第一天就加）；
  bash 步骤在 Windows runner 显式 `shell: bash`（默认是 pwsh）；首跑双腿全绿。
- README「CI 与本地预检」同步新门槛。

## [2026-11-03]

### 接入 GitHub Actions CI（L1 检查流水线 + L2 安全扫描）

按 `ci-onboarding` 技能五步（信息收集 → 平台选择 → 编排 → 密钥 → 验证）接入，**首跑目标就是全绿**。

- **`.github/workflows/ci.yml`**：`check` job（Python 3.13 + pip 缓存 + ruff + pytest，与 `scripts/check.sh` 同源）+
  `security` job（gitleaks 全历史扫描）；`concurrency` 串行化同分支 run；纯文档改动 `paths-ignore` 跳过。
  actions 用当前大版本：`checkout@v7` / `setup-python@v7` / `gitleaks-action@v2`。
- **`scripts/check.sh`**：本地预检，与 CI 同一份脚本；默认只 lint 相对 `BASE_REF` 变更的 `.py`（全库 282 条存量违规以 E501 为主，
  一次清零属跨模块重构，另行排期；新代码必须干净），`--all` 可全量。
- **`tests/test_api.py`**：修「本地绿 ≠ CI 绿」——原测试直连本地 `data/indicators.db`（断言 watchlist 非空），
  全新 checkout 必红；改为临时库 + 预置一条标的 + lifespan TestClient（与 `test_storage.py` 等既有隔离模式一致）。
  空库模拟 CI：92 passed / 5 skipped（skipped 为 `test_config.py` 既有「无数据库跳过数据断言」设计）。
- **`requirements.txt`**：补 `scipy==1.17.1`——4 个模块（`top_detector`/`bottom_detector`/`tp_sl`/`indicators`）
  import scipy 但清单缺失，全新环境 `import` 即挂；本地按 `pip download` 探针确认 numpy/pandas/scipy 锁都有 cp313 Linux wheel。
- **`.env.example`**：只保留代码实际读取的字段（`TA_DB_PATH`/`TA_LOG_DIR`/`TA_ALLOW_PARTIAL_BAR`）——原样例里的
  `TA_HOST`/`TA_PORT`（serve 的 host/port 实为 CLI 参数）与 `FUTU_OPEND_HOST/PORT`（config.py 常量）是死字段；
  并注明项目不自动加载 `.env`（未依赖 python-dotenv），变量须是真实进程环境变量。
- **`README.md`**：CI 徽章 + 「CI 与本地预检」小节；前置条件 Python 版本 3.10+ → 3.11+（锁定 pandas 3.0.1 要求 ≥3.11）。

**验证**：本地 `pytest -q` 97 passed；空库 `TA_DB_PATH` 模拟 CI 92 passed / 5 skipped；`ruff check tests/test_api.py` 通过；
push 后首跑 `security`（gitleaks）绿、`check` **红**（根因与修复见 2026-11-04 记录）。

> 未改 `docs/reference/api.md`：本次没有任何接口变更，无需修改。

## [2026-11-01]

### 引入 Spec-Driven Development — 建立原则层与事前规格层

此前的开发都是「口头描述 → 直接写代码」，需求只活在对话里：事后无法判定「当初打算做什么」，
也就无从核对实现是否跑偏。本次引入 GitHub Spec Kit（`specify-cli` 1.2.5）补齐**事前**那一段。

- **初始化**：`specify init --here --force --non-interactive --integration claude --script sh`，
  只新增 `.specify/`，**未改动任何已跟踪文件**（`AGENTS.md` 执行前后 sha256 一致）。
- **`.specify/memory/constitution.md`**：6 条原则，**全部从既有 `AGENTS.md` 硬约定提炼，未新造标准**。
  每条带「判定」（可执行检查）——做不到可判定的规则不写入，否则只会产生噪音。
  含冲突优先级：constitution > `AGENTS.md` > `docs/` > `specs/<feature>/` > 单次对话。
- **`specs/README.md`**：三件套边界（`spec.md` 只写做什么、`plan.md` 才写怎么做、`tasks.md` 每条可独立验证）、
  目录命名（`NNN-<ascii-slug>`；**实测中文描述会生成中文目录名**，故要求 `--short-name`）、生命周期（不删除，下线加横幅）。
- **`AGENTS.md`**：§5.10 新增「非平凡变更先写 spec」（含豁免清单）、§7 新增 `/speckit-*` 命令表、
  §3/§9 目录与索引条目、§4 clone 后重建命令层的步骤；**§5.9「仓位意图不入文档」延伸到 `specs/`**。
- **`.claude/skills/speckit-*`（10 个）不入库**：第三方生成物，与 `skills/futuapi/` 同类，`specify init` 可重建。

**验证**：`git status` 仅 `M AGENTS.md` / `?? .specify/` / `?? specs/`；`pytest --collect-only` **97 项**（未动代码）；
`create-new-feature.sh --dry-run` 在 Git Bash 下中英文均正常产出编号与路径；`specify init` 未触碰
`.claude/settings.local.json`（已预先备份并比对）。

> 未改 `docs/reference/api.md`：本次没有任何接口变更，无需修改。

### 文档重构 — 按用途分层，合并重复，删未实现章节

旧结构是「开发顺序」：`docs/` 根下 20 个文件平铺，`part_a~part_f` 是当年的施工编号，
外加 `futu_strategy_docs/futu_strategy_docs/` 双层同名目录。找文档得先猜它属于哪个阶段。

- **分层**（全部 `git mv`，历史可追溯）：
  `overview/`（刚接手）· `guides/`（动手：troubleshooting / ops / reports-index）·
  `reference/`（查询：api / storage）· `modules/`（改功能：9 份模块文档）·
  `history/`（CHANGELOG / audits）· `archive/`（过时留证，附规则说明）
- **新增 `docs/README.md` 总索引**：按「我现在要做什么」导航，而不是按目录猜
- **合并删除 `modules/api-server.md`**：与 `reference/api.md` 重复（端点清单、通用约定、响应示例）。
  保留唯一价值——**端点分组统计表**与**历史沿革（v2.0 设计 → 现状）**——并入 `api.md` 两个新附录，原文件删除
- **`modules/market-temperature.md` 精简 1721 → 1241 行**：
  - 删 §4.3 波动率(VIX) / §4.5 量能 / §4.6 避险 三节正文（代码从未实现，`vol_score`/`volume_score` 恒为 `None`），
    保留编号与 3 行说明，避免下文引用错位
  - 删 §8「指标计算代码参考」（约 320 行 v1.0 示例，文内自述与当前代码不一致，且与 `indicators.md` 重复），
    改为指向 `indicators.md` 与本文 §4.0
- **`modules/watchlist.md`**：`§8 兼容性与迁移策略`、`§12 验收标准` 标记作废（迁移早已完成，JSON 已删）
- **`overview/architecture.md`**：
  - 「本文档是历史设计稿，部分内容已与代码不符」→ 改为「架构与分层仍有效，实现细节已拆分到 modules」，
    避免作为入口文件却先声明自己不可信
  - 模块索引表全部指向新文件名；CLI 命令数 18 → **16**（实测）
- **`history/audits/2026-10-19-consistency.md`**：加「已归档，结论不保证正确」声明，
  点名两处已失效结论（16 张表、create-admin 断链）
- **引用同步**：`AGENTS.md`（§3 目录表 / §6 文档规则 / §9 索引）、`README.md`（5 处）、
  `docs/guides/ops/README.md`、`docs/reference/api.md`、`skills/trader-daily-update/SKILL.md`

**验证**：24 个 markdown、35 条相对链接，**断链 0**（脚本逐条解析，非目测）；
`pytest` 97 passed（未动代码）。

> 遗留：`CHANGELOG.md` 内的历史条目仍指向旧路径（如 `part_b_storage.md`），
> 按「不改写历史」原则保留，新增一条说明即可。

### 文档修复 — 示例脱敏 + 补齐温度/信号/关键点口径 + 新增排坑手册

以「`docs/` 为唯一权威来源」做了一轮审计（对照本地记忆与资料库），按审计结论逐条修。**只改文档，不动代码。**

- **D1（红线）脱敏 `api.md`**：示例响应里含**真实** `acc_id`、`total_assets`、`cash_pct`、`position_count`，
  已全部换成虚构值，并在该节顶部加「示例数据为虚构值」警示。
  （此前已推送 GitHub，属历史泄漏，建议另行评估是否需要清理 git 历史。）
- **A1 温度口径**：`position-sizing-strategy.md` 的公式与映射表仍是 2026-10-19 反转**之前**的（低分=恐慌），
  与同文件「已简化为三维」及 CHANGELOG 的反转记录自相矛盾。修法：
  - 新增 **§4.0 口径快照**：6 个子项的当前公式、状态分档（95/85/70/55/45/30/15）、三段仓位映射、
    `composite_new = 100 − composite_old` 的等价性说明与「跨 10-19 不可比大小」的警示
  - **§5.2 重写**：三段映射公式改为 `30 + c×55/75` / `85 + (c−75)×1.5` / `100 + (c−85)×4/3`，
    状态-仓位对照表整体镜像（0~15 极度贪婪 30~41% ↔ 95~100 极端恐慌 113~120%）
  - **§4.1 顶部加醒目横幅**：4.1~4.4 为反转前历史口径，勿直接用于实现
  - **§8 差异表**补「评分方向」行，并把 RSI/ATH/MA200/极端条件四行更新为当前实现
- **A2 3/3 规则补进 `api.md`**：`/api/scores/overview` 下新增「3/3 全通过」定义——
  ① `dd60_ok`（60 日跌幅 <30%）② `ms_undervalued`（close < 晨星 fv）③ `signal=STRONG_BUY`（≥80），
  含徽章语义（绿 3/3、黄 2/3、灰 0~1）与「与强买的区别」。
- **A3 利弗莫尔**：`api.md` 新增「三个反直觉的坑」（止损位只在突破后有意义 / 假突破必须否决逼近名单 /
  危险信号按 code 去重）与「改完必验的三条自洽不变量」（分组长度与 stats 一致、dangers 无重复、
  `near_pivots ∩ dangers = ∅`）。
- **B6 命名陷阱**：`ms_discount_pct` 的字段说明从「晨星折价率」改为「**上涨空间%**」，
  并点明 `58.2` 的含义，避免与「折价 58%」混淆。
- **新增 `docs/troubleshooting.md`**（18 条，症状 → 原因 → 解法 → 验证）：PATH 损坏、APPDATA、
  `npm run dev` 被拒、PowerShell 无输出、进程树与端口、uvicorn 不 reload 非入口文件、scp 静默失败、
  8000 端口 502、服务器 `git log` 不推进、信号翻倍、盘中半截 K 线、回填前视偏差、长周期指标为空、
  QFQ 复权断层、晨星口径、高分陷阱、allocation 缺口、温度跨期不可比。顶部带速查表。
- **D2** `README.md` 删除 `create-admin` 行（该命令已于 2026-10-19 删除），改为一行说明。
- **D3** 表数量订正：`part_b_storage.md` 从「全库 16 张」改为 **15 张业务表** ——
  实测 `sqlite_master` 非系统表恰 15 张（storage.py 9 + watchlist/content_templates/grid×3/users 6），
  16 是把 `sqlite_sequence` 也算进去了。
- **D5** `consistency-audit-2026-10-19.md` 的「代码 > docs > 记忆」加注：该优先级只适用于核对场景，
  对外交付以 docs 为权威；同时把 `create-admin` 条目标为作废。
- **A4 复核为误报**：`level` 的第五档 `hold`（已达标/超配）**本来就在** `api.md` 的表里，
  上一轮审计因 grep 窗口取窄而误判，本次不改。

**验证**：四个改动文件代码块围栏数均为偶数（api.md 100 / troubleshooting 16 / position-sizing 106 / part_b 10）；
排坑手册 18 条锚点与标题一一对应；`pytest` 97 passed（本次未动代码）。

### 可移植性 P1 — 建立跨 agent 入口，技能迁入仓库

**背景**：技能与项目记忆此前只存在于 agent 私有目录（`~/.workbuddy/skills/`、`.claude/skills/`），
这些目录被 gitignore，换 agent / 换机器即归零。本次把「可执行流程」迁进仓库，并建立唯一入口。

- **`AGENTS.md`（新增，140 行）**：项目定位、三条易错约束（双信号体系不合并 / 支撑压力位≠利弗莫尔关键点 /
  温度分数越高=越恐慌）、目录地图、clone 后四步、8 条硬性约定、文档与提交规则、技能索引表、Windows 环境坑、索引表。
  **只放指针不抄正文**——正文复制两份必然漂移。
- **`CLAUDE.md` / `GEMINI.md`（新增）**：Claude Code 与 Gemini CLI 默认不读 `AGENTS.md`，故各放一个桥接。
  `CLAUDE.md` 首行用 Anthropic 官方的 `@AGENTS.md` **导入语法**（机制），而不是「请先读取」这类祈使句。
- **`skills/`（新增，技能唯一真相源）**：`trader-daily-update`（24.9 KB）、`doc-code-consistency-audit` 逐字迁入。
  - 删除 frontmatter 的 `agent_created` 字段：开放规范只有 6 个字段（name/description/license/compatibility/metadata/allowed-tools），
    其余字段在严格客户端上是 **hard error 而非忽略**。
  - **3 处路径修正**（唯一允许动正文的地方）：
    1. 富途脚本路径 `C:\Users\...\.claude\skills\futuapi\scripts\quote\` → `skills/futuapi/scripts/quote/`
    2. PATH 修复不再写死 PortableGit 版本号（原文写死 `1.2.0`，实际已升级到 `1.3.0`，**该路径早已失效**），
       改为 `ls -d .../versions/*/usr/bin | tail -1` 自适应
    3. 关键路径表下补「路径口径」注记：仓库内引用一律以仓库根为基准
- **`scripts/agent/sync_skills.py`（新增）**：把 `skills/` 物化到 `.claude/skills/`、`.agents/skills/`、`.workbuddy/skills/`。
  默认**目录联结点**（Windows `mklink /J`，无需管理员）/ symlink（POSIX），使「改副本 = 改源文件」，
  从根上消除两份不同步；`--copy` 兜底，`--check` 逐文件 sha256 比对，`--dry-run` 预览。
- **`scripts/agent/fetch_futu_skills.py`（新增）**：`futuapi` / `install-opend` 是富途官方包（58 文件 / 420 KB），
  随包只有免责声明、**无再分发授权**，故不入库，改按官方 URL 拉取。
- **`.gitattributes`（新增）**：`skills/**`、`docs/**` 统一 `eol=lf`，避免 Windows 换行污染 diff。
- **`.gitignore`**：新增 `.agents/`（sync 生成物）与第三方技能目录。
- **用户级同名技能改为「占位入口」**：`~/.workbuddy/skills/<name>/SKILL.md` 只留 4 行指针。
  原因是产品优先级 **enterprise > personal > project**，**同名时个人级覆盖项目级**——
  个人级若留着完整旧正文，改仓库那份也不会生效，旧副本会静默胜出。原件归档在 `~/.workbuddy/_skills-archive-20261101/`。
- **文档同步**：`README.md` 顶部加 agent 入口指引；`docs/futu_strategy_docs/.../README.md` 的文件树补
  `AGENTS.md`/`skills/`，并修正两处过期表述（CLI 命令数 18 → **16**；`config.py`「JSON 仅作回退」→ 已移除）。

**验证**：`sync_skills.py` 生成 6 项（2 技能 × 3 目录）；`--check` 通过（退出码 0）；重复执行 0 改动（幂等）；
人为把某副本改成普通目录并改动内容 → `--check` 报「1 个文件内容不同」并退出码 1，重跑 sync 后恢复；
经联结点读取 `SKILL.md` 正常且 `os.path.samefile()` 为真；`.claude/skills/futuapi` 58 个文件未被触碰。

### 重构 — 标的池数据源收敛为 SQLite 单一真相，删除 `data/watchlist.json`

- **问题**：标的池存在**两个同时在服役的数据源**。`data/watchlist.json`（49 条，`last_updated` 停在 2026-06-18）已入库，
  而真实数据是 SQLite `watchlist` 表 **195 条**。`config.py` 在**模块导入时**读 JSON，
  `GET /api/watchlist` 的 `categories` 直接取该 JSON 的 11 个分类 → **前端筛选器比实际数据少了 15 个分类**，
  且 git 里那份因「已入库」而显得权威，实际是废的。
- **变更**：
  - `config.py`：删除 `WATCHLIST_JSON_PATH` / `_load_watchlist()` / `_to_futu_code()` /
    `_WATCHLIST_FROM_JSON` / `_WATCHLIST_DETAIL_FROM_JSON` / `WATCHLIST_DETAIL` / `WATCHLIST_CATEGORIES`；
    `get_watchlist()` 与 `get_watchlist_detail()` 改为**只读 DB**（不再 `try/except` 回退）；
    新增 `get_categories()`（从表内实际分类聚合）+ `_CATEGORY_LABELS`（26 个分类的中文标签，其中 11 个沿用旧文案）
  - `watchlist_storage.py`：新增 `list_categories()`；删除 `migrate_from_json()`
  - `api_server.py`：`categories` 改取 `config.get_categories()`（分类数 11 → **25**，排除空分类）
  - `cli.py`：删除 `migrate-watchlist` 命令（一次性迁移早已完成，JSON 删除后无输入源）
  - `config.py` 新增 `_db_ready()`：DB 文件不存在时直接返回空集并记 warning，避免在全新环境里**意外创建空库文件**
  - 3 处 help 文案（`init_history` / `runner` / `daily_update`）不再提 JSON
  - 删除 `data/watchlist.json`（git rm）
- **行为变化（需注意）**：
  - DB 不存在或表为空时，标的池为**空**并记 warning（旧实现会回退到 49 条静态列表）→ 全新 clone 需先导入标的池
  - `GET /api/watchlist` 的 `categories` 从 11 个变为 25 个，且顺序按标的数降序
  - `tests/test_config.py` 数据类断言改为「表为空则 skip」，`test_smoke.py` 只断言导入类型（便于 CI 无库运行）
- **删除前校验**：JSON 49 条 vs DB 195 条，交集 45，**4 个仅存在于 JSON**：
  `HK.07709` / `US.EUV` / `US.FOTO` / `US.SOXL`。四者在 `watchlist` 表均无记录（早已移出标的池），
  但其历史 K 线仍保留在 `kline_indicators`（775 / 255 / 204 / 800 根），**未被本次删除影响**；
  如需重新纳入，走 `POST /api/watchlist`。
- **验证**：`pytest` **97 passed**；API 实测 `/api/watchlist` → `total=195`、`categories=25`、首条 `HK.00700`；
  `config.get_watchlist()` / `get_watchlist_detail()` 均 195 条；全仓 `grep` 确认代码中无 JSON 引用残留。

### 明确 — 目标仓位配置定位为运行时缓存（cache）

- `data/target_allocation.json` **不进版本控制**，页面可随时改写、无需跟踪变化；`.gitignore` 显式登记（此前只是「未跟踪」，容易误提交）。
- `allocation.load_allocation()` 在**缓存文件不存在**时新增 warning（原先静默回退）：
  `DEFAULT_ALLOCATION` 的 BTC 段是 IBIT 10 / MSTR 6 / CRCL 4，与当前缓存里的 4 / 8 / 8 **不一致**，
  静默回退会算出与实际意图不同的加仓建议。缓存丢失后请在页面上重新保存一次以重建。
- 相关文档（`docs/api.md`、`docs/futu_strategy_docs/.../README.md`）同步标注「运行时缓存」定位。

### 运维与清理 — P0 收尾（快照归档 / logs 分目录 / 服务器配置入库）

- **数据库快照归档**：4 个 `data/indicators.db.bak-*`（合计 286 MB）移入 `data/_backup/`，**只移动不删除**。
  `.gitignore` 补 `data/_backup/` —— 原规则 `data/*.db.bak-*` 只匹配一层，**子目录会漏网**。
- **`logs/` 按用途分目录**（根目录不再堆文件）：
  - `logs/reports/` 报告类：日更日报、晨星核对明细
  - `logs/scratch/` 一次性排查物：图表截图、临时 json、诊断文本（13 个）
  - `logs/serve/` 进程输出：`api_server.log` / `be_*.log` / `fe_*.log` / `local_cron.log`（11 个）
  - 根目录只保留代码固定写入的 `score_log.jsonl`（`config.SCORE_LOG_FILE`）与 `trade_log.jsonl`
- **两处写日志的路径同步**（否则下次运行又会在根目录生成）：
  - `scripts/daily_sync.bat`：输出改到 `logs\serve\local_cron.log`，并加一行 `mkdir` 保证目录存在
  - `scripts/audit_morningstar.py`：输出改到 `logs/reports/morningstar_audit.json`，写入前 `os.makedirs`
- **服务器配置入库 `docs/ops/`**（此前只存在于服务器，重装即失传）：
  `trader-api.service`、`nginx-trader.conf`、`nginx-gzip.conf` + `README.md`
  （抓取命令、部署链路、以及「核验部署要看文件内容，别信服务器 `git log`」这个坑）
- **`docs/reports/INDEX.md`**：日报索引。**正文不入库**（含账户 ID 与总资产），只登记位置与云端链接；
  同时写明 `logs/` 的新目录约定与「确需入库必须先脱敏」的红线。
- **校验**：三份配置与服务器 `diff` **逐字节一致**；`py_compile` 通过；`git check-ignore` 确认
  `data/_backup/`、`logs/`、`data/target_allocation.json` 均已忽略。

---

## [2026-10-31]

### 修复 — `temperature` / `score` 回填的周线前视偏差

- **问题**：`1w` 的 `date` 记录该周**周一**，但 OHLC 是整周聚合、**周五收盘才成立**。
  回填/补算历史时用 `weekly["date"] <= 当前日` 判断可用性，于是**周一当天就取用了「周五才成型」的周线**
  → 补算「刚结束那一周」内的历史日时，周二到周四的温度与个股评分都掺入了未来数据。
- **触发条件**：只有**补算「刚结束那一周」内的历史日**才会踩到。当天跑当天时，库中最新周线是上一周，
  `<=` 恰好取对，因此该缺陷长期未暴露。
- **影响**：中间日温度虚高（周线维度权重 35%）、个股评分虚高（周线因子合计 30 分），
  且 `upsert` 会**覆盖**原本正确的历史行；**最新交易日始终正确**（周五收盘 = 本周收盘）。
- **修复**：`futu_strategy/market_clock.py` 新增 `weekly_bar_usable()` / `filter_week_closed()`
  （先把 `date` 归一化到周一、再 +4 天比较，解析失败放行），复用 `is_bar_closed()` 已确立的
  「周一 + 4 天 = 周五 16:00」规则。4 处调用点改为该过滤器：
  - `market_scorer.backfill_market_temperature`（SPY / QQQ）
  - `market_scorer.compute_asset_temperature_history`（GLD / BTC 历史温度）
  - `cli.score --backfill`
  - `cli.score` 增量补算
- **验证**：
  - 新增 6 项单测（`tests/test_market_clock.py`），全套 **96 passed**
  - 10/26 重算回到修复前原始值 **60.9**（分毫不差）；10/27~10/29 由 56.8/53.3/56.3 修正为 **53.6/50.1/53.1**
  - **10/30 的 70.1 与 39 只 STRONG_BUY / 18 只 3/3 名单逐项未变**
  - `scripts/verify_market_clock_live.py` 33 通过 / 2 失败；**回滚改动后同为 33/2**
    → 该 2 项失败是脚本硬编码 `BAR_DATE=2026-10-16` 的陈旧断言，与本次改动无关

### 待办

- `scripts/verify_market_clock_live.py` 的 `BAR_DATE` / `BACKDATE` 改为从 DB 最新交易日推导，
  否则数据每前进一天就固定报 2 个假失败。
- `api_server.py:1373` 存在同类写法（`ktype="1w"` 且传入周中日期时会多显示当周那根），
  属图表展示口径，改动会影响前端周线图，暂未处理。

---

## [2026-10-19]

### 变更 — 市场温度分数口径镜像反转（高分=恐慌=加仓，与个股评分同向）

- **动机**：个股评分 `total_score` 是「高分=跌得狠=值得加仓」，而市场温度 `composite`
  旧口径是「低分=恐慌=值得加仓」，两者方向相反，每次看都要做心理换算。
  温度作为**决策工具**（映射仓位 30%~120%、极端层杠杆、个股恐慌加成），应与人性直觉及个股评分同向。
- **新口径**：**分数越高 = 越恐慌 = 越值得加仓；分数越低 = 越贪婪 = 应减仓**。
  - `market_scorer.py` 全部 9 个子项镜像（大盘 6 项 + GLD/BTC 单资产共享 3 项）：
    RSI 分档 `100-int(rsi/10)*10`、MACD `(1-百分位)*100`、布林 `(1-%B)*100`、
    52w 位置 `(1-pos)*100`、ATH 回撤 `dd/满分线*100`（回撤深=高分）、MA200 `(下限-dev)/带宽*100`
  - `_STATUS_LEVELS` 阈值镜像（≥95 极端恐慌 … ≤5 极度贪婪），`_map_status` 改 `>=` 匹配
  - 极端层：`heavy: composite≥85 且日/周 RSI<30`、`light: composite≥75`
  - 仓位映射抽为纯函数 `_map_position()`：0→75 → 30→85%，75→85 → 85→100%，85→100 → 100→120%
  - `scorer.py` 温度加成触发条件 `<40` → `>60`
- **数学等价性（零决策漂移）**：所有子项对指标均为线性映射 → `composite_new = 100 - composite_old`，
  故仓位映射 `(c_new-60)/40*15` ≡ 旧 `(40-c_old)/40*15` 等完全一致，
  **个股 total_score、信号、建议仓位、极端标记逐位不变**。
  - 单测实证：`TestMirrorEquivalence`（新旧 composite/dimension 镜像）、
    `TestMapPosition.test_mirror_equivalence_with_legacy`、`TestMarketBonus.test_mirror_equivalence_with_legacy`
- **历史数据迁移**：`market_score` 表有 940 天历史（2022-09-30 起），重跑 backfill 会新旧断裂，
  故采用**镜像迁移**（与全量重算严格等价）：`scripts/migrate_market_score_flip.py` 一次性执行，
  4+3 个 `*_score` 列 + `detail_json` 内全部 `*_score` 键做 `100-x`。
  迁移验证：940 行 composite 镜像误差 0，仓位/极端标记不一致 0，detail 各项 sum=100。
  迁移后新代码对 2026-10-16 重算 = 63.2 / 76.3%，与迁移值完全一致。
- **前端** `MarketTemperature.vue`：`TEMPERATURE_LEVELS` 改 min 制、`getLevel`/`pillStyle`/`dimColor`
  镜像（高分=蓝=机会，低分=红=贪婪）、ECharts markArea 机会区移到 70-100、
  hero 区新增口径说明「分数越高 = 越恐慌 = 越值得加仓」
- **备份**：`data/indicators.db.bak-20261019-preTempFlip`（迁移前快照）
- **测试**：`tests/test_market_scorer.py` 更新为新口径并新增镜像等价性/极端层/单资产/温度加成
  4 组测试，全量 90 passed

### 移除 — `create-admin` 命令（清理认证断链）

- **`trader-analysis create-admin` 已删除**。该命令此前 `from ...auth import hash_password` /
  `from ...auth_storage import create_user`，但这两个模块早在 v2.8+ 随认证系统一并删除，
  命令一执行即 `ModuleNotFoundError`。
- **原因**：鉴权功能与管理员体系当前不需要；如需重新引入登录，后续再连同 `auth.py` /
  `auth_storage.py` / `users` 表一起重建。
- 相关：全端点本就无需鉴权（认证层 v2.8+ 已彻底移除，见下文 [2026-10-12] 之前的勘误块）。

---

## [2026-10-17]

### 新功能 — K 线完整性守卫 `market_clock`（只落已收盘 K 线）

> ⚠️ 动机：**增量更新是 `date > last_date`（严格大于），写入后永不覆盖**。北京时间 21:30 之后
> （= 美东盘中）跑 `update`，Futu 会把当天进行中的那根 K 线一并返回，一旦落库就会污染
> 评分/温度/信号，且**再跑 `update` 也修不回来**（日志全是「无新增数据」），只能手工 `DELETE` 重拉。
> 10/16 实测：盘中快照给 40.6 分 / 强买 22 只，收盘后重算是 **36.8 分 / 强买 33 只**。

- **新增 `futu_strategy/market_clock.py`**（纯计算、无 IO、无网络）
  - `is_bar_closed(ktype, bar_value, code, now=None)` —— 单根判定，`now` 可注入（便于测试）
  - `filter_closed_bars(df, ktype, code, now=None)` —— DataFrame 过滤，不改原对象
  - `market_tz(code)` —— `HK.` 前缀走 `Asia/Hong_Kong`，其余（含无前缀）按 `America/New_York`
  - 判定规则（均按**该市场本地时间**）：
    | ktype | `date` 语义 | 视为已收盘 |
    |---|---|---|
    | `1d` | 交易日 | 本地时间已过该日 **16:00** |
    | `1w` | 该周**周一** | 本地时间已过该周**周五 16:00** |
    | `4h` | K 线**结束时刻** | 本地时间已过该时刻 |
  - **4H 的 `date` 是结束时刻，不是开始时刻**（实测：美股 `13:30`+`16:00`，港股 `12:00`+`16:00`）
  - **半日市 4H 标签是 `13:00`**（实测 500 根 SPY 4H 里恰有 2 天：`2025-11-28` 感恩节次日、`2025-12-24` 平安夜，
    当天只有 1 根）→ 4H 在半日市准时入库；但 **1d 仍按 16:00 判定，会晚 3 小时**，方向安全（只晚不写错）
  - **周线 date 不依赖「必须是周一」**：先归一化到周一再 +4 天，任何 weekday 都算得出正确周五
  - 解析失败**放行**（宁可多写一根历史，也不静默丢整批）；未知 ktype 一律放行
  - 开关：环境变量 `TA_ALLOW_PARTIAL_BAR=1` 或 `config.ALLOW_PARTIAL_BAR=True` → 恢复旧行为

- **接入 4 个写入路径**：`daily_update._update_ktype()`（增量更新，主路径）、
  `init_history.run_init()`（1d/1w）、`scripts/refetch_klines.py`（全量重拉）、
  并在 `run_update()` 末尾输出一行汇总「已跳过 N 根尚未收盘的 K 线」
- **新增 `config.ALLOW_PARTIAL_BAR`**（默认 `False`）
- **`trader-analysis update` 新增 `--allow-partial`**（强制写入盘中那根，仅调试/补偿）
- **新增 `tests/test_market_clock.py`（20 项）**：覆盖盘中/收盘后/16:00 边界/周末回看/港股时区/
  周线周一周五/周线非周一归一化/4H 结束时刻/半日市 13:00/跨市场同一时刻结论相反/解析失败兜底/开关

### 联网端到端验证（2026-10-17 实测，`scripts/verify_market_clock_live.py`）

> 不 mock 判定函数，而是直接跑真实的 `daily_update._update_ktype()`，只把「当前时间」注入成盘中时刻，
> 落库指向临时 DB 副本 → **既不污染生产库，又验证了真实 Futu 返回格式**。结果 **35/35 通过**。

- **格式核对**：SPY/AAPL/00700 各拉 1d/1w/4h 真实数据，确认 4H 标签是结束时刻、周线 date 全是周一
- **不误杀**：真实时间（周六）跑，9 个「标的×周期」组合零丢弃
- **拦截生效**：注入 `2026-10-16 12:19 ET`（正是踩坑那一刻）→ 美股 SPY/AAPL 的 1d/1w/4h
  **写入数全为 0**，DB 最新日仍停在 `2026-10-15`，共拦下 8 根
- **时区分支生效（关键反证）**：同一时刻 = 香港 `2026-10-17 00:19`（港市早已收盘）→
  `HK.00700` 的 1d/1w/4h **正常写入**。若这里也被拦，说明时区逻辑是坏的
- **恢复后正常**：真实时间重跑 → 美股写入 1d 1 根 + 1w 1 根 + 4h 2 根（`13:30`/`16:00`），拦截数归 0
- **开关有效**：`TA_ALLOW_PARTIAL_BAR=1` 时恢复旧行为（照旧写入、不拦截）
- **真实 CLI**：`python -m trader_analysis update --codes US.SPY --codes HK.00700` 跑通，
  周末无新增数据、生产库 10/16 完好（SPY 量比 1.49）

### 行为变更（⚠️ 影响日常流程）

- **盘中跑 `update` 不再产生「半截 K 线」**，DB 最新交易日会停在「上一个完整交易日」。
  因此 `score` / `temperature` / `scan-signals` 无需再人工区分「盘中值」，也**不再需要**
  「删 1d/1w/4h 三张表对应行 + 重拉」这种补救操作。
- **周线也要一起看**：修订当天若本周周线（日期=周一）未满，会被一并跳过，避免 score 用到半截周线基准。

---

## [2026-10-12]

### 新功能 — 利弗莫尔关键点模块（独立信号体系）

> ⚠️ 动机：核实确认主评分 `total_score` 是**纯均值回归**（6 因子全部「越低分越高」，无任何动量项），
> 与利弗莫尔体系世界观相反，且系统把「突破前高」归入 **顶部预警**。因此本模块**独立成体系**：
> 不并入 `total_score`、不写 `top/bottom_signal_log`，独立落库、独立 API、独立前端页面。

- **新增 `futu_strategy/livermore_detector.py`**（约 800 行，纯计算层，`analyze_livermore()` 无 IO）
  - **关键点 = 整理平台（窄幅箱体）上沿**，用箱体内**收盘价**最高点定义（抗插针影线，且与突破判定口径一致）
  - 箱体识别（**自研，非 Swing Pivot**）：从右往左扩展窗口，三约束 — 真实振幅 `(max(high)−min(low))/close ≤ 14%`、
    `≤ ATR×5`、`净位移/真实振幅 ≤ 0.60`（排除单边趋势被误判为箱体）；多锚点取「根数最多、同根数取更新」
  - 两类关键点：`reversal`（MA20 ≤ MA60，中期未转多 → 建仓）/ `continuation`（MA20 > MA60 → 加仓）
  - 配套规则：量能确认（`volume/vol_ma20 ≥ 1.5`）、周线潮汐顺势、龙头（RS60 ≥ 5%）、
    止损 = 关键点 − 0.5×ATR（下限为箱体下沿）、金字塔 = 关键点上方 1/2/3×ATR
  - 六类信号：`LIV_PIVOT_BREAK_REVERSAL` / `LIV_PIVOT_BREAK_CONTINUATION` / `LIV_NEAR_PIVOT`（做多）、
    `LIV_FAILED_BREAKOUT` / `LIV_STOP_TRIGGERED` / `LIV_CLIMAX_WARNING`（风险）
  - **周线潮汐周期降级**：`WEEKLY_INDICATOR_CONFIG` 未配 `ma` → 1w 的 ma20/ma60 全为 NULL，
    改用周线收盘价现算并降级 `(20,60) → (10,30) → (5,20)`（实测 136/176 只落在 (5,20)）
  - **数据深度现状**：日线 145/195 只仅约 119 根 → 不假设 52 周新高，改报 `range_high` + `has_250_bars`
  - 实测**全池 195 只 2.1 秒**，183 只有箱体
- **新增 `livermore_signal_log` 表**（`storage.py`）：带 `UNIQUE(code, date, signal_type)`，
  落库走 `INSERT OR REPLACE` → **天然幂等**，规避 `top/bottom_signal_log`「重跑 scan-signals 信号翻倍」的既有坑
  （已验证连跑两次均为 54 行）。新增 4 个函数：`insert_/delete_/query_livermore_signals()`、`query_livermore_dates()`
- **新增 `config.py` 参数组**：`LIV_REQUIRE_TIDE_UP`、`LIV_PLATFORM_*`、`LIV_BREAKOUT_BUFFER`、
  `LIV_VOL_CONFIRM_RATIO`、`LIV_STOP_ATR_MULT`、`LIV_LEADER_RS60`、`LIV_DAILY_BARS`、`LIV_CACHE_TTL`
- **新增 CLI `trader-analysis livermore`**（`--date` / `--all` / `--persist` / `--backfill N` / `--top N`），
  并接入 `scan-signals`（含 `--backfill` 逐日回填）。
  落库存的是**未按潮汐过滤**的全量信号，便于日后回测「潮汐过滤本身是否有效」；展示时才过滤

### 新功能 — 前端利弗莫尔页面与 K 线叠加

- **新增独立页面 `/livermore`**（`views/Livermore.vue`，顶栏「利弗莫尔」入口）
  - 工具栏（日期选择 + 潮汐过滤开关 + 刷新 + `?` 口径提示）、口径说明卡（4 行，含「⚠️ 独立体系」警示）、
    结论条（扫描数/无平台数/突破/逼近/风险/潮汐分布/龙头数/SPY 基准）
  - 四分组切换（`seg` 控件带计数），**表头列按分组自适应**：风险分组隐藏「箱体」「强度」列、改显示「信号」列
  - 行内点开抽屉详情（5 块：当前信号含 action → 关键点全景 → 金字塔加仓位 → 趋势与相对强度 → 打开 K 线图）
  - 空分组自动跳到第一个有内容的分组
- **K 线图叠加利弗莫尔关键点**（`IndicatorChart.vue` 新增 `livermore` prop + `drawLivermore()`）
  - 只画 3 个 role：`pivotal`（关键点，深金加粗）/ `platform_lower`（箱体下沿，褐色点线）/ `stop`（止损，暗红虚线）
  - 刻意**不画 `prior_high`**（通常与 `/api/analysis` 压力位几乎重合，实测 AAPL 前高 344.57 vs 压力 344.30，差 0.08%）
    与金字塔位（3 道线会让图面过载）
  - **只给这两个「买入触发价 / 离场价」占价格轴标签**：lightweight-charts v4 的 `title`
    **只通过价格轴标签渲染**，置 `axisLabelVisible=false` 等于连标题一起消失
  - `Chart.vue` 三路并行拉取（`/api/indicators` + `/api/analysis` + `/api/livermore/detail`），
    后两者失败都不影响 K 线渲染；**仅日线周期请求**（箱体/潮汐/ATR 都建立在日线尺度上）
  - 新增「利弗莫尔关键点」开关（与「支撑压力位」并列）+ 明细卡（关键点/状态/整理箱体/止损位/周线潮汐/量能相对强度），
    无有效平台时收窄为「原因提示 + 潮汐 + 数据深度」避免一整片 `--` 占位

### Bug 修复

- **激活分组文字隐形**：`views/Livermore.vue` 的 `.seg-item.active:not(.danger)` 用了 `color: var(--text)`
  配 `background: var(--bg-emphasis)` —— 本主题里两者**都是 `#1f2328`**，文字完全不可见。改用浅色前景，
  并在验收脚本里加了 **WCAG 对比度断言**兜底同类问题
- **加仓位数字可读性**：`.lv-py` 的 muted 灰压在 `rgba(128,128,128,.08)` 上只有 2.82 对比度 →
  改用淡边框（纯白底回到 3.08），并让数字用正文色
- **明细卡数值格式**：量比 `1.0` 原样输出成「量比 1」、RS60 `-2.0` 输出成「-2%」、潮汐周期写成「MA20/60」→
  统一补小数位与符号，周期改为「MA20 / MA60」
- **模板里残留 markdown 粗体**：`Livermore.vue` / `Chart.vue` 有 `**收盘价**`、`**独立信号体系**`
  直接写在模板中，Vue 不会渲染成粗体 → 改为 `<b>`
- **`numpy` 类型序列化**：`np.bool_` / `np.float64` 无法被 FastAPI `jsonable_encoder` 处理 →
  `livermore_detector._to_native()` 递归转原生类型（`NaN` → `None`）
- **危险信号同标的重复**：ETN / EWT 同时出现在「跌破止损」与「假突破」，页面噪声 →
  按 `止损 > 假突破 > 放量滞涨` + 强度排序后**按 code 去重只留最严重一条**
  （DB 里两条都保留，供回测分别统计）
- **`_resolve_params()` 误收常量**：原用 `globals()` 大写名过滤，会把 `SIG_*` / `SIGNAL_*` / `_TIDE_PERIODS`
  一起收进参数字典 → 改为显式 `TUNABLE_PARAMS` 白名单
- **假突破 / 止损判定互相干扰**：`close >= stop` 用错会误杀逼近名单（NVDA 曾同时出现在「逼近关键点」与「假突破」），
  且「止损位只在**突破之后**才有意义」—— 未突破时价格低于止损位属正常，不能据此否决 →
  提取 `is_failed` / `is_stopped` 两个布尔先算后统一判定
- **`prior_high` 取错**：原用 `_swing_highs()` 找「平台起点前最近的 swing high」，实测无意义
  → 改为「平台起点之前的**区间最高点**」，并新增 `prior_high_dist_pct` / `breakout_is_new_high` / `new_high_250`
- **`bench` 未 round**：CLI 打印出 `1.8684007379397989%` → 返回前 `round(..., 2)`

### 测试

- 新增零依赖 CDP 端到端验收 `TraderAnalysisFrontend/scripts/smoke-livermore.mjs`（**98 项，全绿**）：
  - 页面契约：口径卡 4 行 / 结论条统计 / 四分组切换与表头列自适应 / 行内容 / 抽屉 5 区块 / 潮汐开关联动
  - **K 线叠加用 canvas 指纹验证**（关开关 → 画面必变 → 再开还原），DOM 看不到的 canvas 绘制也能被断言覆盖
  - **对比度断言**（激活分组 ≥4.5、标签与明细卡 ≥3.0），背景色按 alpha 逐层合成
  - **后端自洽不变量**（直连接口算交集，不经页面）：四个分组列表长度 == `stats` 对应计数、
    `dangers` 内 code 无重复、`near_pivots ∩ dangers == ∅`、`breakouts ∩ dangers == ∅`、
    `dangers_stop + dangers_failed + dangers_climax == stats.dangers`
  - 边界：**无整理平台**（US.ARM，断言不出现 `--` 占位、字段收窄为 2）、**港股**（HK.01211）、
    **4H 周期不再请求利弗莫尔**
  - 踩坑记录：ant-design 会在两个中文字间插空格（按钮文本是「查 询」），比较前须去空白；
    ant-design Drawer 关闭后**不移除 DOM**，只能按可见性断言
- **⚠️ 联调期抓到的一类事故（已写进验收断言）**：本地 uvicorn **不带 `--reload` 时不会加载后续代码改动**，
  于是本地一直跑旧 detector —— `dangers` 出现 `ETN×2 / EWT×2` 且与 `near_pivots` 重叠（13 条 / 逼近 14），
  而线上（新代码）是正确的 11 / 11，**页面照样正常渲染，只有算交集才看得出来**。
  现已把上述不变量固化进验收脚本；**改完 detector 必须按进程树杀后端再重启**。

### 实测数据（2026-10-09 收盘，周线潮汐过滤开）

以线上接口与重启后的本地接口双向核对，结果完全一致：

| 指标 | 值 |
|---|---|
| 扫描 / 标的池 | 183 / 195（12 只因近期无有效整理平台跳过） |
| 关键点突破 | **10**（反转 1 / 连续 9） |
| 逼近关键点 | **11** |
| 已在关键点上方 | **10** |
| 风险信号 | **11**（跌破止损 9 / 假突破 2 / 高位放量滞涨 0） |
| 因潮汐被挡 | 25 |
| 龙头（RS60 ≥ 5%） | 50 |
| 潮汐分布 | 涨 85 / 退 97 / 不明 1 |
| 基准 SPY | 20 日 +1.87% / 60 日 +3.33% |
| 全池耗时 | 2.1 秒（无缓存） |

### 新功能 — K 线支撑压力位标注

- **K 线图关键位标注**（`IndicatorChart.vue`）：在 K 线主图上绘制支撑/压力水平线 + pivot 标记
  - 每侧最多绘制 3 道（`MAX_LEVEL_LINES`），选取优先级 = 最近一道 > 强度降序，防止图面过载
  - **最近一道**（`is_nearest`）与 MA60 关键位（`is_key`）用实线 + 加粗 + 显示价格轴标签；其余用虚线且不占轴标签
  - pivot 标记落在关键位**形成的那根 K 线**上（支撑在下方 `arrowUp`、压力在上方 `arrowDown`），强度 ≥2 的才带文字标签
- **K 线页接入分析接口**（`Chart.vue`）：原先只调 `/api/indicators`，现与 `/api/analysis` **并行拉取**（关键位失败不影响 K 线渲染）
  - 新增「支撑压力位」显示开关 + 数量提示（`N 压力 / M 支撑`）
  - 图表下方新增关键位明细卡片（压力位/支撑位双栏）：价格、label、距现价 pct、强度、MA60/最近徽章、道氏上下文，以及盈亏比区域
  - 明细卡片与显示开关联动，关闭即隐藏

### 后端增强

- **`GET /api/analysis` 支持 4H 周期**：ktype 正则由 `^(1d|1w)$` 扩展为 `^(1d|4h|1w)$`，K 线页三个周期切换均可用关键位标注
- **supports/resistances 新增 3 个字段**：`date`（关键位形成日期，MA 类为 `null`）、`bars_ago`（距今根数，从尾部计数）、`is_nearest`（是否离现价最近的一道，每侧最多一个为 `true`）

### Bug 修复

- **`numpy.bool_` 序列化失败**：`is_nearest` 由 `numpy.float64` 比较得出，FastAPI 无法序列化 → 外层强转原生 `bool`
- **`_cross_up` / `_cross_down` 遇 `None` 抛 TypeError**（既有缺陷）：4H/1W 均线列 dtype 为 `object` 且含 `None`（指标未算全），直接比较报 `'<' not supported between instances of 'NoneType' and 'NoneType'` → 新增 `_clean_series()` 用 `pd.to_numeric(errors="coerce")` 归一化，比较前用 `pd.isna()` 跳过缺值根

### 文档勘误（前端仓库 `TraderAnalysisFrontend`）

本次核对「文档 vs 代码」时发现前端文档存在多处**与代码矛盾**的历史描述，均已按代码实况更正：

| # | 文档原述 | 代码实况 |
|---|---|---|
| 1 | K 线图"已改用 ECharts 而非 LightweightCharts" | 实为 **lightweight-charts v4**；ECharts 只用于 `MarketTemperature.vue` 的温度趋势图。**`lightweight-charts` 不可从 `package.json` 移除** |
| 2 | 路由表列 `/scores-overview`、`/fundamental`、`/grid-trading` | 三条路由**均未注册**；漏记 `/momentum-leaders`、`/review`、`/position`、`/allocation` |
| 3 | `api/trader.js` 导出 `getFundamentalLatest` / `getFundamentalOverview` / `stockFilterSearch` / `stockFilterInfo` / `getGridStatus` / `getGridOrders` | 以上 **6 个函数代码中均不存在** |
| 4 | 项目树列出 `components/KLineChart.vue`、`views/` 下 `GridTrading.vue` / `Login.vue` / `StockFilter.vue` / `Settings.vue` | 这些**文件在仓库中均不存在**（`src/` 实测仅 18 个文件） |
| 5 | 「认证暂时禁用，Login.vue 与拦截器代码保留」 | 认证相关代码（页面/拦截器/后端端点）**已彻底移除**，非"暂时禁用" |
| 6 | 顶栏「个股分析」下拉含"基本面"入口 | 代码中**只有 2 项**：`/dashboard`、`/chart` |

**连带处理**：`views/Fundamental.vue` 唯一引用第 3 条中不存在的两个函数，且其依赖的后端端点
`/api/fundamental/overview`、`/api/fundamental/latest` 从未实现，`watchlist.forward_pe`/`peg_ratio`/`roe`/`market_cap`
填充率为 0/195（`fundamental_data` 表仅 1 行测试数据）→ **该页面已删除**（Git 可恢复）。

### 命名更正

UI 与文档此前称「利弗莫尔关键位」，**名称不准确**：该价位由 `find_support_resistance()` 的
Swing Pivot 聚类得出，是双向对称的静态支撑/压力位；利弗莫尔的关键点（Pivotal Point）则是
带量能确认、只在顺势方向上使用的**突破触发价**。已统一改称「支撑压力位」，
并在 `docs/api.md` 与前端 `docs/architecture.md` 增加算法来源说明。

### 说明
- 前端定位 pivot K 线统一用 `bars_ago` 反推序号（`idx = data.length - 1 - bars_ago`），不直接匹配 `date` 字段 —— 日线 `date` 为 `"2026-10-09"`，4H 为 `"2026-10-09 16:00:00"`，且 `/api/indicators` 的 4H 时间轴已转为 Unix 时间戳，格式对不上
- EMA 翻转标记与关键位 pivot 标记**统一写入缓冲区后按 K 线序号升序一次性提交** —— `setMarkers()` 每次调用会覆盖前值，分两次调用会丢标记
- 验收：CDP 端到端脚本 `smoke-keylevels.mjs` 14/14、`smoke-ktype.mjs` 12/12 全通过，三周期关键位数值与 API 实测逐一吻合（日K 344.30 / 4H 342.79 / 周K 342.89），无 JS 异常

---

### 部署 — Nginx 开启 gzip 与静态缓存（性能）

> 起因：排查用户提出的「构建警告 `chunks are larger than 500 kB` 要不要管」。
> 结论是**主包大小本身可以不管**（500 kB 只是 Vite 默认建议阈值，不影响功能与正确性，
> 实测线上拉 1.53 MB 耗时 0.08–0.14 s），但**顺带查出一个独立的、免费的真实问题**。

- **发现**：`/etc/nginx/nginx.conf:29` 的 `#gzip  on;` **一直是注释状态** →
  线上所有 JS/CSS **原样传输**，index 主包 1531 KB 未压缩
- **改动（纯服务器配置，未改一行前端代码、未重新构建产物）**：
  - 新增 `/etc/nginx/conf.d/gzip.conf`：`gzip on` + `gzip_vary` + `gzip_proxied any`
    + `gzip_comp_level 5` + `gzip_min_length 1024`；`gzip_types` 显式列出
    `application/javascript` 等（nginx 默认只压 `text/html`，`.js` 的 MIME 是
    `application/javascript`，不写等于没压）
  - `/etc/nginx/conf.d/trader.conf` 新增两个 location：
    `/assets/` → `Cache-Control: public, max-age=31536000, immutable`（Vite 产物名带内容 hash）；
    `index.html` → `Cache-Control: no-cache`（否则新部署后引用已删除的旧 chunk **会白屏**）
  - 新增独立文件而非改 `nginx.conf`，删除即可回滚；原配置备份于服务器 `/root/nginx-backup/`
- **实测效果**（浏览器 Performance API 真实测量，/livermore 冷缓存首访）：

  | 指标 | 改动前 | 改动后 |
  |---|---|---|
  | index 主包传输 | 1 531 KB | **480 KB** |
  | 整页首屏下载 | 1 688 KB | **575 KB（省 66%）** |
  | `/api/livermore/signals` 响应 | 55.4 KB | **10.7 KB** |

- **踩坑**：`expires 1y` 自带 `Cache-Control: max-age=...`，再 `add_header Cache-Control "...immutable"`
  会让 nginx 输出**两个 Cache-Control 头** → 本项目只用 `add_header`，并断言该头出现次数为 1
- **回归**：7 个 SPA 路由全部 200、`/api` 反代正常、`/livermore` 渲染 4 分组 10 行、0 JS 异常
- 服务器 nginx 配置此前**只存在于服务器上、仓库无记录** → 已在 `README.md` 新增「### 5. Nginx 层」
  章节固化（含回滚方式与验证命令）

### 文档 — 全量代码 ↔ 文档一致性审计（后端 + 前端）

> 范围：后端 13,603 行 Python / 4,521 行文档，前端 8,053 行源码 / 880 行文档，**逐文件通读**。
> 方法：先建行数基线 → 子代理并行普查 → 高影响项逐条回读源码核验 → 就地修正。

**重大失真（已修正）**

| # | 文档 | 原文 | 代码实况 |
|---|---|---|---|
| 1 | `position-sizing-strategy.md` | 市场温度**六维**权重 `30/15/25/15/8/7` | **三维** `50/35/15`（`config.py:196-200`） |
| 2 | 同上 | 波动率(VIX)/量能/避险(GLD) 三维度有公式与阈值 | **已删除**，对应得分恒为 `NULL`（`market_scorer.py`） |
| 3 | 同上 | RSI(14) + 线性映射 `(RSI−20)/60×100` | **`rsi6`** + 分档 `int(rsi/10)*10` |
| 4 | 同上 | 极端层 `spy_rsi<25 and vix>35`、两段式仓位公式 | 三段式、**无 VIX**（`market_scorer.py:269-287`） |
| 5 | `part_c_api.md` | 4 个端点 / 404 无数据 / breakdown `{score,triggered}` | **37 端点**（+1 健康检查） / HTTP 200 + `{data:null,message}` / `{score,raw,ratio}` |
| 6 | `part_b_storage.md` | 2 张表、9 个函数、`DB_PATH` 环境变量 | **9 张表、35+ 函数**、环境变量为 **`TA_DB_PATH`**、连接函数是私有 `_get_conn()` |
| 7 | `part_e_..._management.md` | `GET /api/stock-filter/{search,info}` 两个端点 + 409/400 | 端点**不存在**；实际 **201/200** + message |
| 8 | `part_f_fundamental.md` | `/api/fundamental/latest`、`/overview` + 分组响应 | 仅 1 个**扁平**端点 `GET /api/fundamental` |
| 9 | `signal-backtest-engine-design.md` | `run_backtest() -> BacktestResult` 核心类 | **无 `BacktestResult` 类**，返回 `dict`；`Trade.total_score` 实为 `entry_score` |
| 10 | `grid-trading-engine-design.md` | 状态「P0 已实现」 | **部分实现**：`order_handler.py` 不存在、撤单/同步持仓/限频器均未实现 |

**新增可信度锚点**：3 份设计文档（网格 / 回测 / 仓位框架）文末各加 `## 实现现状核对表`，
逐条标注 已实现✅ / 部分⚠️ / 未实现❌ 并给出代码位置 —— 合计 90 项（✅42 / ⚠️36 / ❌12）。

**口径固化（易误读，务必记住）**
- `ms_discount_pct` = `(晨星公允价值 − 现价) / 现价 × 100`，即「**上涨空间%**」，**不是折价率**
  （TMUS 148.58 / fv 235 → 58.2% 表示还有 58% 上行空间）。已写入 `part_f_fundamental.md` 新增第 18 节
- `top/bottom_signal_log` **无唯一约束**（重跑 `scan-signals` 会翻倍）；
  `livermore_signal_log` **有** `UNIQUE(code,date,signal_type)`，重跑幂等

**历史条目勘误**：`v2.6.0`（`/api/stock-filter/*`、400 状态码）、`v2.7.0`（`/api/fundamental/{latest,overview}`）
两条变更记录描述的端点**从未实现**，已在原条目下就地加 ⚠️ 勘误块（保留历史，不做删除）。

---

## [2026-08-28]

### 新功能 — 主跌浪超卖 check 标识

- **交易信号页 · 主跌浪超卖**：每只标的加 3 项 check（① 60日跌幅<30% 过滤烂票 ② 晨星低估 ③ 评分≥80 STRONG_BUY 确认），徽章显示通过数（绿 3/3 / 黄 2/3 / 灰），行内直接显示跌幅%与低估/溢价%数值
- 后端 `/api/scores/overview`：批量拉 60 根日线，新增 `dd60_pct/dd60_ok`（60日跌幅）、`ms_discount_pct/ms_undervalued`（晨星折价）
- 依据回测：RSI<25 反弹率 92-93%，叠加"排除 60 日跌>30%"可将最惨续跌从 -56% 收窄至 -33%，反弹率提至 94.7%（详见日志）

---

## [2026-08-26]

### 新功能 — 实时持仓与目标仓位（永久投资组合）

- **实时持仓查询**（`position_fetcher.py` + `GET /api/position`）：调用富途 OpenD 实时刷新实盘/模拟盘持仓（`accinfo_query` 资产 + `position_list_query(refresh_cache)` 持仓），支持本币/美元双计价，返回现金占比与每只标的市值占比
- **目标仓位（永久投资组合）**（`allocation.py` + `GET/PUT /api/allocation`）：美股 70%（大科技 28 + 半导体 21 + 灵活板块 21）/ 黄金 10%（GDX 为主）/ 比特币 20%（IBIT:MSTR:CRCL = 2:4:4），目标 vs 实际持仓对比，结合评分/RSI/晨星折价生成四级加仓建议（强烈建议加仓 / 建议加仓 / 等回调 / 高于公允价值回调再买）
- **分批加仓计划**：黄金/比特币按现货价格区间（ETF↔期货两点线性校准）分 3 批（底部区买 50% / 中部 30% / 顶部 20%），当前价低于批次顶部即可执行
- **目标配置可编辑**：`data/target_allocation.json` 存储，页面在线调整权重/现货区间/校准点
- **标的管理**：移除 ZURVY（富途不提供美股 OTC 行情，无法拉取数据）
- **前端**：新增「我的持仓」「目标仓位」页面，导航整合为「持仓配置」下拉；市场复盘打 beta 标签

### 说明

- `/api/position`、`/api/allocation` 依赖本机富途 OpenD（127.0.0.1:11111），仅本地开发环境可用；线上服务器返回引导提示
- 实盘账户查询需 `security_firm=FUTUSECURITIES` 且持仓需 `refresh_cache=True` 才有实时市值

---

## [2026-08-20]

### 新功能 — 自媒体内容生成

- **自媒体文案生成器**（`content_generator.py` + `GET /api/content-generator`）：基于交易信号（道氏趋势 + 估值）生成小红书/知乎/公众号三套发布文案，纯模板渲染零成本
- **市场复盘报告**（`review_generator.py` + `GET /api/review`）：日复盘/周复盘，固定覆盖大盘（标普/纳指/黄金/比特币）+ 七姐妹 + 交易机会（放最后）
- **内容模板可编辑**（`template_store.py` + `content_templates` 表）：文案与复盘模板从代码抽离到 DB，`{占位符}` 渲染，支持页面在线编辑 + 恢复默认（`GET/PUT/DELETE /api/content-templates`）
- **标的中文名映射**（`stock_names.py`）：196 只标的 ticker→中文名（如 AVGO→博通），文案优先用中文名

### 后端增强

- **评分/信号自动补算**：`score` 和 `scan-signals` 自动检测「上次结果日期 vs K 线最新日期」，补算中间缺失的交易日的评分/信号（几天没跑也不留缺口）
- **新增 5 个交易信号**：底部 RSI上穿50中轴 / 布林收口放量突破 / 向上跳空缺口；顶部 向下跳空缺口 / 突破52周新高
- **增量更新优化**：`update` 只拉最近 30 根而非全量 250 根，节省富途行情额度
- **清理**：market_scorer 移除未使用的 gld/vix 参数；detect_all 静默异常改为记日志；daily-picks 阈值统一为 `config.DAILY_PICKS_MIN_SCORE`

### Bug 修复

- RSI 除零：纯上涨时 RSI 返回 NaN → 修复为 100
- `runner` 评分缺 `market_composite` → 与 `score` 命令结果一致
- `sell_advisor` SELL_3 阶段不可达 → 状态机精简为 HOLD→SELL_1→SELL_2→EMPTY
- `detect_ma5_no_recovery` 空序列 `all()` 恒 True → 修复误报
- `_score_drawdown` high 全 NaN 边界 → 修复
- `scan-signals` 信号日期用 `date.today()` → 改为 K 线最新日期（修复美股时差下日期错位一天）

### 前端

- **市场复盘页**（`Review.vue`）：日/周复盘切换、大盘/七姐妹结构化卡片、交易机会可展开生成荐股文案、模板编辑弹窗
- 文案生成合并进市场复盘页，删除独立文案生成页

### 标的池

- 剔除 7 只杠杆/重复 ETF（YINN/SOXL/KORU/HK.07709/GDXU/EUV/FOTO），203 → 196 只
- 标的池加入规则写入 `part_e_watchlist_management.md`（纳入标准 + 排除项）

---

## [Unreleased] — 2026-07-31

### 后端

- **道氏理论三层趋势分析**（`analyze_dow_trend`）：潮汐（周线 MA20/60）+ 波浪（日线 MA20/60）+ 涟漪（RSI + BB位置）
  - 整合估值维度，输出 8 种核心策略场景（顺势做多/回调加仓/等回踩做多/空仓等待/反弹做空 等）
  - 周线 MA 无数据时自动 on-the-fly 计算（fallback）
- **基本面估值 API**（`GET /api/fundamental`）：分析师目标价 + 晨星公允价值 + 折价率，支持日期筛选
- **高置信度低估做多 API**（`GET /api/daily-picks`）：巴菲特原则筛选——晨星低估 + 周线涨潮 + 日线回调 + 评分≥70
  - 自动取最近完整评分日（HAVING COUNT >= 10），避免部分评分日遗漏
- **形态信号置信度评分**（`_score_pattern_confidence`）：根据道氏趋势给每个技术形态标注置信度（高/中/低）
- **量能上下文解读**：成交量比结合趋势阶段（涨潮回调缩量=健康 / 退潮反弹放量=短期底）
- **关键位置增强**：MA60 标记为关键位 + 道氏上下文描述 + 做多做空盈亏比计算
- **标的管理 API 增强**（`GET /api/watchlist`）：批量查询最新收盘价 + 晨星折价率，ETF 不展示折价
- **K 线图表支持 4H**（`GET /api/indicators`）：4H 日期自动转 Unix 时间戳，正则扩展为 `^(1d|4h|1w)$`
- **基本面估值日期联动**：`/api/fundamental` 支持 `?date=` 参数
- **技术分析日期联动**：`/api/analysis` 支持 `?date=` 参数，切片到指定日期
- 修复 `analyze_dow_trend` 中 valuation 变量提前引用导致的 UnboundLocalError

### 前端

- **个股技��分析页（Dashboard）全面重构**：
  - 删除"最新技术指标""均线&布林带""MACD&RSI"三个券商可获得的数据卡片
  - 新增 **基本面估值** 卡片（分析师目标价 + 晨星公允价值 + 折价率）
  - 新增 **道氏技术面** 卡片：三层趋势 + 综合策略 + 关键位置 + 盈亏比 + 形态信号（带置信度点）+ 量能信号
  - 删除 BB位置(%B)（券商可见），替换为量能上下文解读
  - 综合评分移到页面底部作为结论
  - 所有卡片支持日期联动 + 标的切换
- **交易信号页新增"低估做多"tab**：高置信度低估做多机会，显示晨星折价 + RSI + 策略信号
- **标的管理页**：新增晨星折价列 + 排序功能（默认折价高→低），隐藏空数据列（Forward PE、推荐策略）
- **个股图表支持 4H K 线**：时间段新增 4H 选项 + 日期显示 YYYY-MM-DD 格式 + 悬停十字光标格式修复
- 修复 `<a-spin>` 多根元素 `patchKeyedChildren` 错误 + `<a-empty :image="null">` Antd 兼容问题

## [Unreleased] — 2026-07-30

### 前端

- **"交易信号"页面重构（原"个股主升趋势"）**：导航名更新，整合转势+动量+超卖三合一
  - 拆分"牛熊转换"为独立 **空转多 / 多转空** 两个 tab，各含 4H/日线周期切换
  - 新增 **主跌浪超卖** tab：显示 6 因子评分 ≥ 60 的超卖标的，按评分降序
  - 移除 **多头飘带** 区块（冗余）
  - 移除 **牛熊转换5根回看** 模糊逻辑，统一使用 EMA 交叉精确检测
- **下架 `/scores-overview` 路由**：功能已合并到交易信号页面，导航栏合并为"交易信号"
- **修复** `<a-spin>` 多根元素导致的 `patchKeyedChildren` Vue 运行时错误
- **修复** `<a-empty :image="null">` 导致的 `Cannot use 'in' operator` Ant Design Vue 错误

## [Unreleased] — 2026-07-21

### 后端

- **标的池扩充至 203 只**：新增标普/纳斯达克 $50B+ 市值龙头股（金融/医疗/消费/工业/能源/国际），11 只 S&P 行业 ETF，商品对冲 ETF
- **4H K 线支持**：新增 `FOUR_HOUR_INDICATOR_CONFIG`，`daily_update.py` 增量更新支持 4H（KLType.K_240M），ktype="4h" 存入 `kline_indicators` 表
- **EMA 交叉信号引擎**（`ema_cross_detector.py`）：检测 EMA5/EMA30 金叉死叉，支持日线+4H 双维度
  - 信号类型：`EMA_CROSS_BULL_1D` / `EMA_CROSS_BULL_4H`（空转多）、`EMA_CROSS_BEAR_1D` / `EMA_CROSS_BEAR_4H`（多转空）
  - 集成到 `scan-signals` 命令（含 `--backfill` 回溯）
- **新增 `GET /api/ema-cross-signals` 端点**：按日期查询 EMA 交叉信号，支持 `?date=YYYY-MM-DD`
- **基本面目标价批量拉取脚本**（`scripts/fetch_fundamental_targets.py`）：拉取分析师平均目标价 + 晨星公允价值，写入 watchlist 表
- **`/api/scores/overview` 性能优化**：从逐标的查询改为批量查询，响应时间 4s → 0.2s
- **新增一次性脚本** `scripts/backfill_klines.py`：补全新标的日线/周线/4H 数据

### 前端

- **"个股主升趋势"页面新增 EMA 交叉信号 section**：4H/日线 tab 切换，显示空转多/多转空信号
- **日期筛选改为按钮触发**：选择日期后点"查询"按钮执行，EMA 信号跟随日期联动
- **标的池管理页面分页**：默认 20 条/页，可切换 50/100

---

## [v0.9] — 2026-07-10

### 后端

- **底部信号系统重写**（`bottom_detector.py`）：按技术方案实现 7 个底部信号
  - NEAR_SUPPORT（均线支撑）、DEEP_V（深V确认）、VOLUME_SHRINK（缩量企稳）、RSI_BOTTOM_DIV（RSI底背离）、W_BOTTOM（W底形态）、SUPPORT_CONFIRM（支撑确认）、RECLAIM_MA5（站上MA5）
  - DEEP_V 不依赖距离门槛，适配高波动动量资产（low < MA < close 即可）
- **新增 `BOTTOM_DETECTION_CONFIG`**（`config.py`）：7 个信号的独立配置参数
- **新增 `bottom_signal_log` 表**（`storage.py`）：底部信号持久化存储 + 查询函数
- **新增 `scan-signals` CLI 命令**（`cli.py`）：支持 `--backfill N` 回溯历史顶部+底部信号
- **`/api/trade-signals` 支持 date 参数**：传入日期查历史已存信号，不传则实时计算
- **新增 `/api/bottom-signals` 端点**：底部信号历史查询（镜像 `/api/top-signals`）
- **`runner.py` 集成底部信号检测**：每日循环中自动检测并存储底部信号
- **`serve` 命令启用热重载**：`reload=True`，开发时改代码自动生效
- **"持续调整"标签调整**：MA5_NO_RECOVERY 从"建议清仓"改为"观望"

### 前端

- **交易信号按日期筛选**（`Dashboard.vue`）：切换日期时信号面板同步更新
- **底部信号从 4 个升级到 7 个**：适配后端新信号系统
- **信号加载合并到 loadData**：移除独立 loadSignals，信号与评分/分析统一加载
- **新增 `getBottomSignals` API 函数**（`trader.js`）

---

## [Previous] — 2026-07-05

### 前端

- **首页全面重设计**（`Home.vue`）：参考优质前端视觉效果，用纯 CSS + IntersectionObserver 重写，零新依赖
  - 6 个全屏全宽 Section（Hero / 核心能力 / 市场温度展示 / 评分雷达 / 工作流 / CTA），通过 `width: 100vw; left: calc(-50vw + 50%)` 突破父容器 `max-width: 1400px` 限制
  - 双主题（暗色/亮色）独立 CSS 变量体系，切换状态持久化到 `localStorage`，不影响全局主题
  - 滚动动画：`IntersectionObserver` 驱动的 fade+slide 入场效果、SVG 仪表盘弧线填充、雷达多边形描边、时间线渐进显示
  - 数字滚动特效：缓动函数驱动的计数动画（`easeOutCubic`）

- **Dashboard 个股技术分析集成**（`Dashboard.vue`）：新增支撑/压力位和形态趋势两张卡片
  - **支撑 & 压力位** 卡：支撑（绿色）/ 压力（红色）分组，显示价格、标签、与当前价的百分比距离、强度点（●●○ 样式）
  - **技术形态 & 趋势** 卡：命中形态以 Tag 展示（多头绿/空头红，悬停显示详细描述）；趋势数据含主趋势、短期趋势、RSI12、MACD偏向、%B、成交量比、ATR14 及 ATR 波动率
  - 修复 MACD & RSI 卡中 `rsi14` → `rsi12` 字段名

- **API 模块扩展**（`trader.js`）：新增 `getAnalysis(code, ktype)` 函数，调用 `/api/analysis` 端点

- **个股主升趋势页增强**（`MomentumLeaders.vue`）：
  - 新增「多头飘带」Section：EMA5 > EMA30 的全部标的，按动量评分降序
  - 新增「牛熊转换」Section：近5日内 EMA5/EMA30 发生金叉（空转多）或死叉（多转空）的标的，分别标注 ↑/↓
  - 工具栏统计同步显示三类数量

- **EMA 飘带判断逻辑优化**（`api_server.py`）：
  - 旧逻辑：6条EMA全部严格排列才算 green/red，否则 mixed
  - 新逻辑：`ema5 > ema30` → green，否则 red，去掉 mixed 分类
  - 多头飘带标的从 7 只增加到 22 只（覆盖过渡期标的）

- **飘带翻转检测**（`api_server.py`）：`/api/scores/overview` 每条记录新增 `ribbon_flip` 字段：`"to_bull"`（空转多）/ `"to_bear"`（多转空）/ `null`（无翻转），检测窗口为近5个交易日

- **页面与分组重命名**：
  - 导航：机会速览 → 个股超买超卖；主升浪龙头 → 个股主升趋势
  - 分组 Tab：可执行 → 严重超卖且站上MA5；强烈买入 → 严重超卖；建议买入 → 超卖；观望 → 中性
  - Section 标题同步更新

### 新增

- **技术分析辅助决策模块**（`futu_strategy/technical_analysis.py`，新建）：纯计算层，基于本地 DB 数据提供三类分析：
  - `find_support_resistance(df)`：Swing Pivot 检测（左右各 n 根确认），ATR×0.6 距离聚类合并，近期命中点权重×2；叠加 MA20/MA60/MA250 动态均线位，过滤 ±25% 以外的无效位，各返回最多 5 个支撑/压力位（含价格、强度、标签、类型）
  - `detect_patterns(df)`：检测 17 类技术信号，包括均线多/空头排列、MA5/MA20 金死叉、MA20/MA60 金死叉、EMA 飘带多/空、MACD 金区/死区/金叉/死叉、RSI 超买超卖、布林带突破、放量异动；仅返回命中信号
  - `analyze_trend(df)`：返回主趋势（up/down/sideways）、短期趋势、RSI12、MACD 偏向、%B 布林带位置、成交量比、ATR14 及 ATR 波动率百分比

- **新 API 端点**（`api_server.py`）：`GET /api/analysis?code=US.MU&ktype=1d`，聚合以上三个函数输出，返回格式：
  ```json
  {
    "code": "US.MU", "ktype": "1d", "date": "...", "close": 975.56,
    "supports": [...], "resistances": [...],
    "patterns": [{"id", "label", "bullish", "desc"}, ...],
    "trend": {"primary", "short_term", "rsi12", "macd_bias", "bb_pct_b", "vol_ratio", "atr14", "atr_pct"}
  }
  ```
  无需 OpenD，纯读本地 SQLite

---

## [v3.5.0] — 2026-06-18

### 新增

- **黄金 / 比特币温度评分**（`market_scorer.py`）：新增 `compute_asset_temperature(asset_key)` 函数，对 GLD（黄金）和 BTC（IBIT 代理）独立计算三维度温度评分（日线技术面 50% + 周线技术面 35% + 价格位置 15%），阈值按资产波动特性独立校准（GLD 回撤零分线 25%/MA200 ±20%；BTC 50%/±60%）
- **资产历史温度评分**（`market_scorer.py`）：新增 `compute_asset_temperature_history(asset_key, days)` 函数，对最近 N 个交易日逐日滑窗计算，返回评分序列
- **新 API 端点**（`api_server.py`）：`GET /api/asset-temperature/history?asset=GLD&days=60`，返回单资产历史温度序列
- **市场温度 API 扩展**（`api_server.py`）：`/api/market-temperature` 响应新增 `gld_temp` / `btc_temp` 字段，实时附加黄金和比特币温度
- **新增标的 SOXX / SOXL**（`watchlist.json`）：iShares 半导体 ETF + Direxion 半导体三倍 ETF，分类 `semiconductor`，已拉取近一年 K 线并计算写入评分

### 前端

- **MarketTemperature.vue 三 Tab 视图**：顶部新增视图切换（美股大盘 / 黄金 / 比特币），黄金和比特币各有独立 Hero 卡片（综合评分 + 三维度进度条）、六指标网格（价格/日RSI/周RSI/MA200偏离/ATH回撤/52周位置）以及 60 天历史趋势折线图；Tab 颜色：黄金 `#946800`，比特币 `#f7931a`
- **市场大盘快捷跳转**：Hero 卡片底部新增 SPY K线 / QQQ K线 链接，与 CNN 指数链接并排
- **主升浪龙头导航修复**（`MomentumLeaders.vue`）：点击标的由跳转评分页改为跳转 K 线图页（与机会速览行为一致）
- **图表切换 ECharts 复用修复**（`MarketTemperature.vue`）：视图切换时先 dispose 旧实例再重建，解决切回大盘视图历史趋势消失的问题

### 图表增强（`IndicatorChart.vue`）

- **指标数值悬浮层**：仿富途风格，每个子图（价格/成交量/MACD/RSI）顶部显示当前鼠标悬停 bar 的数值；不悬停时显示最新一根数据，使用 DM Mono 等宽字体
- **EMA 多空带实体填充**：使用 Lightweight Charts `ISeriesPrimitive` 接口直接在 canvas 绘制 EMA5~EMA30 之间的色带，多头（EMA5 > EMA30）蓝色半透明，空头（EMA5 < EMA30）红色半透明，交叉点线性插值处理
- **RSI 字段修复**：`rsi14` 改为 `rsi6`（数据库实际存储字段名）

---

## [v3.4.0] — 2026-05-28

### 新增
- **EMA 飘带回测策略**（`backtest.py`）：新增 `ribbon_long`（空转多买入/多转空卖出）和 `ribbon_short`（多转空做空/空转多平空）两种模式，不依赖评分系统，由 ema5/ema30 翻转驱动
- **EMA 飘带状态字段**（`api_server.py`）：`/api/scores/overview` 响应新增 `ema_ribbon` 字段（`green`/`red`/`mixed`），标识各标的当前 EMA 多空排列状态
- **机会速览 EMA 飘带徽标**（`ScoresOverview.vue`）：每张股票卡片显示飘带状态（多头带/空头带/纠缠中），空头带卡片有警示背景
- **K 线图飘带翻转标记**（`IndicatorChart.vue`）：开启 EMA 多空带后，在翻转日显示绿色向上三角（空转多）和红色向下三角（多转空），悬停显示日期
- **新增标的 US.KORU**：加入标的池（半导体分类），拉取近一年日线（270根）+ 周线（52根）数据
- **Chart.vue 默认指标**：从机会速览跳转时自动读取 URL `code` 参数；默认开启 EMA 多空带，关闭 MA5/MA10/BOLL
- **机会速览点击跳转**：由个股技术分析页改为跳转至 K 线图页面（`/chart?code=...`）

### 变更
- **移除认证系统**（`api_server.py`）：删除 `/api/auth/*` 和 `/api/users/*` 所有端点及 `get_current_user`/`require_admin` 依赖，全端点无需鉴权
- **前端认证清理**（`trader.js`、`router/index.js`、`App.vue`）：移除 Bearer token 拦截器、401 跳转、路由守卫、登录/用户管理路由及导航入口
- **storage.py**：新增 `query_ema_ribbon_data()` 函数，供飘带回测模式读取 ema5/ema30 历史数据

### 修复
- 修复 `App.vue` 重构后 `computed`/`useRoute` 未 import 导致的启动报错

---

## [v3.3.0] — 2026-05-23

### 前端：机会速览拆分为两个独立页面

**背景：** 原 ScoresOverview 页同时展示价值评分和主升浪龙头，两类逻辑定位不同，混在一起不便于快速判断。

**新增页面 `MomentumLeaders.vue`（路由 `/momentum-leaders`）：**

- 专门展示动量评分 ≥ 70 的主升浪龙头标的
- 展示：动量评分（大字红色）、价值评分、MA5状态（上/下）
- 复用 `getScoresOverview()` API，从 `momentum_leaders` 字段取数，从 `actionable` 匹配 `above_ma5`
- 点击卡片跳转个股技术分析页

**修改 `ScoresOverview.vue`（路由 `/scores-overview`）：**

- 移除「主升浪龙头」分区和头部汇总中的「主升浪 X 只」标签
- 保留全部价值评分分区：可执行机会、强烈买入、建议买入、观望

**导航栏（`App.vue`）：**

- 「机会速览（价值）」右侧新增「主升浪龙头」导航链接

---

## [v3.2.0] — 2026-05-12

### 新增：止盈止损自动计算 (TP/SL)

**新模块 `tp_sl.py`：**

- 基于 ATR（波动率）+ 支撑/阻力位（技术面）的混合算法
- 止损 = max(ATR止损, 支撑位止损) — 取较紧者
- 止盈 = min(阻力位, R:R目标) — 取较保守者
- 输出：止损/止盈价、方法来源、盈亏比、仓位建议

**新 API 端点 `GET /api/tp-sl?code=US.NVDA`：**

- 参数：`atr_multiplier`(默认2.0)、`min_rr_ratio`(默认2.0)
- 返回完整风险评估 JSON（支撑位、阻力位、R:R、仓位建议）

**新指标 ATR14：**

- `indicators.py` 新增 `_atr()` 函数（Wilder smoothing）
- `config.py` 日线配置新增 `"atr": [14]`
- `storage.py` 新增 `atr14` 列
- 已全量回填 41 只标的历史 ATR 数据

### 新增：多空飘带指标 (MA Ribbon)

**后端：**

- `config.py`：日线/周线配置新增 `"ema": [5, 10, 15, 20, 25, 30]`
- `indicators.py`：EMA 计算逻辑已有，现通过配置激活
- `storage.py`：`kline_indicators` 表新增 `ema5`~`ema30` 六列
- `/api/indicators` 响应新增 `ema5`~`ema30` 字段，前端可直接使用

**用途：**

多空飘带是一组 EMA 形成的带状区域，用颜色区分多空趋势：
- 短 EMA（ema5）> 长 EMA（ema30）→ 红色飘带（多头）
- 短 EMA（ema5）< 长 EMA（ema30）→ 绿色飘带（空头）
- 飘带宽度反映趋势强度，收窄为方向选择信号

### 修复

- `runner.py`：修复评分后日志 `KeyError: 'triggered'`（v4 评分 breakdown 不再含 triggered 字段，改为展示得分最高的前 3 因子）

---

## [v3.1.0] — 2026-05-11

### 新增：趋势跟踪策略 + 动量评分 + 买入确认

**回测引擎新增两种策略模式：**

- `trend`：趋势跟踪模式——评分达标买入，收盘跌破 MA（ma5/ma10/ma20）时卖出。适合强势股吃主升浪
- `entry_confirm=above_ma5`：买入确认——评分达标后不立即买，等收盘站上 MA5（确认止跌反转）再买入

**机会速览接口增强（`GET /api/scores/overview`）：**

- 每个标的新增 `above_ma5`(bool)、`close`、`ma5`、`momentum_score`(0-100) 字段
- 新增 `actionable` 分组：评分高 + 站上MA5 = 确认反转可执行
- 新增 `momentum_leaders` 分组：动量分≥70 = 主升浪龙头

**动量评分 5 维度（满分100）：**

| 维度 | 分值 | 逻辑 |
|------|------|------|
| 均线多头排列 | 25 | MA5>MA10>MA20>MA60 |
| RSI强势区 | 20 | RSI 50-90 线性给分 |
| MACD方向 | 20 | DIF>0 且 DIF>DEA |
| 20日涨幅 | 20 | 0-30% 线性映射 |
| 量能配合 | 15 | 量比≥1.5 满分 |

---

## [v3.0.0] — 2026-05-10

### 新增：日内网格交易引擎 (P0)

基于 Futu OpenD 实时行情推送的自动网格交易引擎，支持模拟盘/实盘切换。

**新模块 `grid_trader/`：**

- `engine.py`: 主引擎（行情订阅 → 网格决策 → 自动下单 → 状态持久化）
- `strategy.py`: 网格线计算 + 穿越检测 + 状态决策
- `executor.py`: 富途下单封装（限价单）
- `risk_control.py`: 仓位/亏损/次数/时段 四重风控
- `state_manager.py`: 3 张新表（grid_config/grid_orders/grid_state）
- `quote_handler.py`: 实时报价回调

**新 CLI 命令：**

- `trader-analysis grid-create`: 创建网格配置
- `trader-analysis grid-start <id>`: 启动引擎（长驻进程）
- `trader-analysis grid-stop <id>`: 停止引擎
- `trader-analysis grid-status [id]`: 查看状态

**新 API 端点：**

- `GET /api/grid/status?config_id=1`: 网格运行状态
- `GET /api/grid/orders?config_id=1`: 交易记录

---

## [v2.9.0] — 2026-05-10

### 新增：信号回测引擎 + 个股评分 v4

**信号回测引擎：**

- 新模块 `backtest.py`：验证"评分达标时买入，持有N天后卖出"的历史收益
- CLI: `trader-analysis backtest US.SNDK --threshold 40 --holding-days 10`
- API: `GET /api/backtest/run?code=US.SNDK&threshold=40&holding_days=10`
- 支持冷却期去重（none/holding/custom）
- 输出：胜率、平均收益、Sharpe-like、Profit Factor 等完整统计

**个股评分 v4 重构：**

- RSI 映射放宽：(70-RSI)/50 → (80-RSI)/60，更早识别回调
- 新增 C6 回撤因子（替代 MA250偏离）：60日回撤 5%~25% 线性给分，强势股回调也能触发
- 新增大盘温度加成：market composite < 40 时最多 +15 分
- 信号阈值降低：BUY 70→60，STRONG_BUY 90→80
- 回测验证：2025-04关税冲击时 NVDA/META/AMD 从 NO_ACTION 升级为 BUY

**Bug 修复：**

- `daily_update.py`: 修复 `timeframe` 参数缺失 + `timestamp`/`date` 列名映射
- `storage.py`: 修复 `batch_upsert` 中 col_map 导致 date NULL 的问题
- `providers.py`: 移除 `max_count` 参数（Futu QFQ 模式下行为异常）
- 增量更新增加 1s 间隔避免 Futu API 限频

---

## [v2.8.0] — 2026-05-10

### 变更：市场温度仓位映射重构（Breaking Change）

仓位范围从 [10%, 90%] 扩展为 [30%, 120%]，极端层从单级改为两级。

**仓位映射三层结构：**

- 正常区（composite > 25）：`target = 85 - (composite - 25) × (55/75)`，范围 30%~85%
- 轻度极端（composite ≤ 25）：`target = 85 + (25 - composite) × (15/10)`，范围 85%~100%
- 重度极端（composite ≤ 15 AND SPY日RSI<30 AND SPY周RSI<30）：`target = 100 + (15 - composite) × (20/15)`，范围 100%~120%

**变更理由：**

- 美股长牛前提下，最低 30% 底仓保证不踏空（原 10% 过于保守）
- 两级极端层让加仓节奏更平滑（轻度极端 14天触发 vs 旧方案仅1天）
- 重度极端 RSI 门槛从 <25 放宽至 <30，避免极端恐慌时因条件过严错失加仓窗口

**回测验证（900天 2022-09~2026-05）：**

- 均值仓位从 39.3% 提升至 56.9%
- 2025-04 关税冲击（SPY -14%）：仓位 48%→79%，节奏合理
- 2025-11 回调（SPY -4.5%）：仓位 54%→85%
- 2026-03 大跌（SPY -15%+）：轻度极端 13天 + 重度极端 1天，最高 104%

---

## [v2.7.0] — 2026-05-07

### 新增：基本面分析模块（yfinance + 5因子评分）

为系统新增基本面评估能力，与现有技术面评分互补。数据源为 yfinance，不依赖 Futu OpenD。

**新 API 端点：**

- **`GET /api/fundamental/latest?code=US.NVDA`**：单标的基本面数据 + 评分（分组结构化响应）
- **`GET /api/fundamental/overview`**：全标的基本面速览（UNDERVALUED / FAIR / OVERVALUED 分组）

> ⚠️ **勘误（2026-10-12）**：上述 **两个端点从未实现**。实际只落地了一个**扁平**端点
> `GET /api/fundamental`（`code` 必填、`date` 可选），响应为 10 个扁平字段，
> **无** `valuation{}`/`growth{}`/`analyst{}` 分块、**无** `breakdown`。
> 另：文档所述「yfinance 为数据源」亦已失效——估值以富途拉取的晨星公允价值
> (`morningstar_fair_value`) + 分析师目标价 (`analyst_target_mean`) 为准。详见 `part_f_fundamental.md`。

**新 CLI 命令：**

- **`trader-analysis fundamental`**：批量拉取基本面数据并评分（`--codes` 可选）
  - 自动同步 forward_pe/eps/roe 等到 watchlist 表
  - 自动刷新快照字段（trailing_pe, market_cap 等）

**5 因子评分体系（满分 100）：**

| 因子 | 权重 | 逻辑 |
|------|------|------|
| 估值折价 | 30 | 目标价上行空间 |
| PE 合理性 | 20 | Forward PE 越低越好 |
| 成长性 | 20 | 营收+盈利双增长 |
| 财务健康 | 15 | ROE+利润率+低负债 |
| 分析师共识 | 15 | 推荐等级×覆盖人数 |

**架构变更：**

- 新增 `fundamental_fetcher.py`：yfinance 批量采集 + code 映射 + 限频重试
- 新增 `fundamental_scorer.py`：5 因子连续映射评分引擎
- `storage.py`：新增 `fundamental_data` 表 + upsert/query 函数
- 新增依赖：`yfinance>=0.2.36`

**技术方案**：`docs/futu_strategy_docs/futu_strategy_docs/part_f_fundamental.md`

---

## [v2.6.0] — 2026-05-07

### 新增：标的池管理模块（SQLite CRUD + 富途选股）

将标的池从静态 `data/watchlist.json` 迁移到 SQLite，支持动态 CRUD 管理和富途选股填充。

**新 API 端点：**

- **`GET /api/watchlist`**：改为从 DB 读取，支持 `?category=&status=&market=&search=` 筛选
- **`GET /api/watchlist/{code}`**：查询单只标的详情
- **`POST /api/watchlist`**：新增标的（admin），自动从富途填充基础信息
- **`PATCH /api/watchlist/{code}`**：修改可编辑字段（admin），只读字段返回 400
- **`DELETE /api/watchlist/{code}`**：删除标的（admin），不删历史数据
- **`POST /api/watchlist/batch`**：批量新增（admin）
- **`POST /api/watchlist/refresh-snapshot`**：刷新静态快照字段（admin，需 OpenD）
- **`GET /api/stock-filter/search`**：条件选股（需 OpenD）
- **`GET /api/stock-filter/info`**：单股信息查询

> ⚠️ **勘误（2026-10-12）**：`/api/stock-filter/*` 两个端点**从未实现**——
> `stock_info_fetcher.search_stocks()` / `fetch_stock_info()` 函数已就绪，但 `api_server.py` 未注册任何路由。
> 另：本条所述「只读字段返回 400」**不准确**，`PATCH /api/watchlist/{code}` 实际返回
> **HTTP 200** + `{"data": null, "message": "Fields not editable: ..."}`；新增重复 code 也仍是 **201** 而非 409。
> 当前可编辑字段为 **18 个**（含 `recommended_strategy`）。详见 `part_e_watchlist_management.md`。

**新 CLI 命令：**

- **`trader-analysis migrate-watchlist`**：从 JSON 一次性迁移到 SQLite（`--dry` 预览）
- **`trader-analysis refresh-snapshot`**：刷新快照字段（`--codes` 可选）

**架构变更：**

- 新增 `watchlist_storage.py`：watchlist 表 DDL + 完整 CRUD
- 新增 `stock_info_fetcher.py`：富途 `get_stock_basicinfo` / `get_market_snapshot` / `get_stock_filter` 封装
- `config.py`：`WATCHLIST` 改为动态代理，从 DB 读取（表为空时回退 JSON）
- 字段分层：静态（自动填充，不可改）vs 动态（用户手动维护）

**技术方案**：`docs/futu_strategy_docs/futu_strategy_docs/part_e_watchlist_management.md`

---

## [v2.5.0] — 2026-05-06

### 新增：JWT 认证体系（P0）

为上云部署添加最小化认证层，阻止未授权公网访问。

**新功能：**

- **`POST /api/auth/login`**：用户登录，返回 JWT access_token（7 天有效期）
- **`GET /api/auth/me`**：获取当前登录用户信息
- **`POST /api/auth/change-password`**：修改当前用户密码
- **`trader-analysis create-admin` CLI 命令**：首次部署创建管理员账号
- **所有 `/api/*` 端点**：需要携带 `Authorization: Bearer <token>` 才能访问
- **公开端点白名单**：`/health`、`/api/auth/login`、`/docs`、`/openapi.json`

**架构变更：**

- 新增 `auth.py`：JWT 签发/验证、密码哈希（bcrypt）、FastAPI 认证依赖
- 新增 `auth_storage.py`：users 表（SQLite）CRUD 操作
- CORS `allow_methods` 从 `["GET"]` 改为 `["*"]`（支持 POST）
- 新增依赖：`python-jose[cryptography]`、`passlib[bcrypt]`

**环境变量：**

- `JWT_SECRET_KEY`（必须设置，生产环境通过环境变量注入）
- `JWT_EXPIRE_DAYS`（可选，默认 7）

**技术方案**：`docs/futu_strategy_docs/futu_strategy_docs/part_d_auth.md`

---

## [v2.4.0] — 2026-05-05

### 个股评分系统重写（Breaking Change）

**从二值判断改为连续映射评分**，6 维度加权求和，满分 100：

| 维度 | 权重 | 算法 |
|------|------|------|
| 周线 RSI6 | 25 | `(70 - rsi) / 50` |
| 日线 MACD 百分位 | 20 | `1 - percentile_rank(252)` |
| 布林带 %B | 15 | `1 - %B` |
| 日线 RSI6 | 20 | `(70 - rsi) / 50` |
| 周线 MACD 百分位 | 10 | `1 - percentile_rank(52)` |
| MA250 偏离 | 10 | `deviation / 0.15` |

**移除的维度**：VIX（需 OpenD）、CNN F&G（需翻墙）、MACD 底背离（不稳定）、恐慌放量（宽基 ETF 无效）

### 新增

- **`trader-analysis score` CLI 命令**：纯本地评分，从 DB 读指标直接计算，不依赖 OpenD
  - 支持 `--backfill N` 回溯 N 天历史评分
- **`GET /api/scores/overview`**：全标的评分速览，按信号分组（STRONG_BUY / BUY / NO_ACTION），支持日期参数
- **`GET /api/scores/latest` 支持 `date` 参数**：查询历史任意交易日的评分
- **`init` 命令支持 `--start` 参数**：按日期范围分段拉取更长历史（已拉取 ~4 年数据）
- VIXY 从标的池移除（40 只标的），VIX 由用户肉眼观察

### API 变更

- **所有接口无数据时统一返回 HTTP 200 + `{data: null, message: "..."}`**（不再返回 404）
- 前端判断逻辑：`if (res.data.data === null)` 展示 message，否则正常渲染
- `breakdown` 字段结构从 `{score, value, triggered}` 改为 `{score, raw, ratio}`

### 前端

- 主题从暗色（黑底金字）切换为白底清爽风格
- 机会速览页标的名称颜色修复（从浅灰改为黑色）

---

## [v2.3.0] — 2026-05-05

### 变更：市场温度评分系统精简（Breaking Change）

**维度从 6 个精简为 3 个**，移除了实际验证中信号价值不足的维度：

| 维度 | 旧权重 | 新权重 | 状态 |
|------|--------|--------|------|
| 日线技术面 | 40% | **50%** | 保留，RSI 改为分档制 |
| 周线技术面 | 20% | **35%** | 保留，新增布林 %B |
| 价格位置 | 20% | **15%** | 保留，阈值收窄 |
| 波动率(VIXY) | 25% | — | **移除**：VIXY contango 衰减不适合评分 |
| 量能确认 | 8% | — | **移除**：宽基 ETF 流动性充裕，量比无信号价值 |
| 避险信号(GLD) | 7% | — | **移除**：流动性危机时黄金同跌产生误导信号 |

### 评分公式调优

- **RSI**：RSI14 → RSI6，评分改为分档制（每 10 点一档，更离散更敏感）
- **周线技术面**：新增布林 %B 子项（3 项取平均：RSI + MACD百分位 + BB%B）
- **价格位置 ATH 回撤**：零分线从 -20% 收窄至 **-15%**（大盘回撤 15% 即极端恐慌）
- **价格位置 MA200 偏离**：映射区间从 ±20% 收窄至 **±15%**

### API 变更（前端需适配）

- `vol_score`、`volume_score`、`safe_haven_score` 字段保留但固定返回 **`null`**
- `gld_price`、`vix_value` 固定返回 **`null`**
- `dimensions` 数组从 6 项减为 **3 项**
- 前端应**过滤 null 维度**，只渲染非 null 的 3 个维度评分条
- 标的指标卡片从 4 列（SPY/QQQ/GLD/VIXY）改为 **2 列（SPY/QQQ）**

### 测试修复

- 所有测试改用 `monkeypatch.setattr` 隔离数据库，不再使用 `os.environ` 模块级设置
- 移除测试中直接 DELETE 真实数据库的代码，防止误清本地数据

### 回测验证

- 评分区间：11.1 ~ 90.4（合理覆盖恐慌到贪婪全区间）
- 2026-03-27（SPY -8.9%）：composite=11.1，极端层触发，建议仓位 97.8%
- 2026-05-04（高位）：composite=82.2，偏贪婪，建议仓位 24.3%
- 极端层在真正暴跌时可触发（之前因维度过多被稀释无法触发）

---

## [v2.2.0] — 2026-05-04

### 新增
- **`/health` 端点**：健康检查，供前端启动时检测后端是否在线
- **市场温度评分系统**（`market_scorer.py`）：6 维度加权评估市场情绪冷热
  - 日线技术面（30%）：SPY/QQQ 的 RSI + MACD 百分位 + 布林 %B
  - 周线技术面（15%）：SPY/QQQ 的周线 RSI + MACD 百分位
  - 波动率（25%）：VIXY 百分位排名（反向，纯百分位方案，自适应 contango 衰减）
  - 价格位置（15%）：52 周位置 + ATH 回撤 + MA200 偏离度
  - 量能确认（8%）：量比 + 5 日量能趋势（结合涨跌方向）
  - 避险信号（7%）：GLD RSI/MACD/BB 全部反向映射
- 仓位映射公式：`target = 90 - composite × 0.8`（常规）；极端层 90%~120%（需 4 条件同时满足）
- CLI 新命令：`trader-analysis temperature` — 计算并打印市场温度评分
- API 新端点：`GET /api/market-temperature`（最新评分）、`GET /api/market-temperature/history`（历史趋势）
- SQLite 新表：`market_score`（扁平字段）+ `market_score_detail`（完整明细 JSON）
- `config.py` 新增 `MARKET_TEMP_CODES`、`MARKET_TEMP_WEIGHTS`、`MARKET_TEMP_VOL_CODE`
- `watchlist.json` 新增 VIXY（VIX 短期期货 ETF，作为波动率代理）
- 测试：`test_market_scorer.py`（31 个）+ `test_market_api.py`（4 个），全部通过

### 设计决策
- 波动率维度使用 VIXY 而非 VIX：Futu 不支持 VIX K 线拉取，VIXY 与 VIX 高度正相关
- VIXY 只用百分位排名（不用绝对值公式）：避免 contango 衰减导致的绝对值失真
- 极端层 VIX>35 条件改为 VIXY 百分位>90%：等效语义，不依赖固定阈值
- 市场温度与个股评分（scorer.py）完全独立，互不影响

### 文档
- `docs/api.md` 更新：新增 market-temperature 相关端点文档
- `position-sizing-strategy.md` 移至 `docs/futu_strategy_docs/futu_strategy_docs/`

---

## [v2.1.0] — 2026-04-23

### 重构
- 删除已废弃模块：`indicators/`、`signals/`、`notify/`、`backtest/`、`strategy/`、`api/`、`examples/`
- 合并 `data/providers.py` + `data/schemas.py` → `futu_strategy/providers.py`（只保留 FutuLiveDataProvider）
- 删除无用数据源：CSVDataProvider、FutuJsonDataProvider、ParquetDataProvider
- CLI 从 3 命令（backtest/signals/serve）改为 4 命令（serve/init/update/run）
- 项目结构精简为：`cli.py` + `futu_strategy/`（完整三层架构）

### 新增
- `config.py`：WATCHLIST 从 `data/watchlist.json` 动态加载（40 只标的，10 个分类）
- `api_server.py`：`/api/watchlist` 返回完整标的信息（name/category/tags/has_data）
- `api_server.py`：指标/评分接口无数据时返回 HTTP 404 + 描述性提示
- `init_history.py`：断点续传（自动跳过已有数据）+ 频率控制（3 秒间隔）+ `--force` 参数
- 新测试套件：test_smoke / test_config / test_storage / test_api（25 个测试）

### 变更
- `__init__.py` 版本号修正为 `0.2.0`（与 pyproject.toml 一致）
- `pyproject.toml` 描述更新为 Futu 量化评分系统
- `.env.example` 更新为当前可用的环境变量

### 文档
- 主技术方案 README.md 重写：删除 v1→v2 迁移指引和已删模块说明，更新项目结构和 CLI 命令
- API 文档 api.md 重写：删除废弃的 api/app.py 服务，更新响应格式
- part_c_api.md 更新 watchlist 响应格式和 404 处理
- part_b_storage.md 更新 init_history 断点续传说明

---

## [v2.0.0] — 2026-04-20

### 架构变更
- futu_strategy 模块从单层架构升级为**三层架构**：后端核心层(Part A) → 持久化存储层(Part B) → API 服务层(Part C)
- 指标计算与评分逻辑解耦：`indicators.py` 只追加数值列，`scorer.py` 只做阈值判断

### 新增
- `futu_strategy/storage.py` — SQLite 持久化层（`kline_indicators` + `score_results` 两张表）
- `futu_strategy/indicators.py` — 配置驱动的通用指标计算函数 `calc_indicators(df, config)`
- `futu_strategy/init_history.py` — 一次性历史数据初始化脚本
- `futu_strategy/daily_update.py` — 每日增量更新脚本（拼接历史后重算指标）
- `futu_strategy/api_server.py` — FastAPI 只读 API（4 个端点，独立于 Futu OpenD）
- `config.py` 新增 `DAILY_INDICATOR_CONFIG`、`WEEKLY_INDICATOR_CONFIG`、`DB_PATH`、`INIT_*_KLINE_COUNT`
- `pyproject.toml` 新增 `scipy` 依赖

### 变更
- `scorer.py` — 不再自行调用 `calc_*` 计算指标，改为从预计算好的 DataFrame 直接读值评分
- `runner.py` — 主流程改为：增量更新存储层 → 从 storage 读指标 → 评分 → 写回存储 → 交易
- 项目版本号从 `0.1.0` 升至 `0.2.0`

### 文档
- 合并旧 `docs/architecture.md` 内容到 `docs/futu_strategy_docs/futu_strategy_docs/README.md`，作为项目整体技术方案
- 删除 `docs/architecture.md`（内容已合并）

---

## [v1.0.0] — 2026-04-14

### 新增
- futu_strategy 模拟盘策略包：9 项指标加权评分（0~100），70 分触发买入，90 分强烈买入
- 数据获取：K 线（日线 250 根 + 周线 60 根）、VIX 快照、CNN Fear & Greed
- 评分引擎：周线 RSI、日线 MACD 背离、VIX、布林带、日线 RSI、CNN F&G、恐慌放量缩量、MA200 偏离、周线 MACD 缩小
- 模拟盘交易执行：限价单下单、持仓检查、防重复买入
- JSONL 日志：评分记录 + 交易记录
- HTTP API 服务：FastAPI 实时指标查询（/v1/indicators/\*、/v1/signals/\*）
- 共享层：OHLCV Schema、多数据源（CSV/JSON/Parquet/Live Futu）、IndicatorSpec 流水线
- 信号模块、策略框架、回测引擎
- CLI 入口（typer）
