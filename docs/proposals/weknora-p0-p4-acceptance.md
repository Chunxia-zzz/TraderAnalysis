# WeKnora 接入 P0-P4 验收文档

> 生成日期：2026-12-13
> 审计方式：以「运行时真相 + 代码」反查「spec / 方案 / 报告 / 指南」，逐份核对
> 审计范围：`specs/007~011` + `docs/proposals/weknora-*` + `docs/guides/weknora-*` + `scripts/weknora_sync_docs.py`
> 结论：**P0-P4 功能已全部交付并验证通过，但存在 4 类文档不一致（详见 §四），需按 §六 修正**

---

## 一、需求范围

| 阶段 | 目标 | spec | 状态 |
|---|---|---|---|
| P0 | 本地部署 WeKnora + 手动上传 docs 试问答，验证「静态知识接入语义检索」可行性 | `007-weknora-p0-validation` | ✅ 已验证通过 |
| P1 | 修文档（消除编号不一致 + 概念消歧 + 证据锚定） | （未单独立 spec，并入 007 报告 §五） | ✅ 已完成 |
| P2 | docs 增量同步脚本 | `009-weknora-doc-sync` | ✅ 已完成 |
| P3 | 状态管理 + 认可问答库 | `010-weknora-status-mgmt` | ✅ 已完成 |
| P4 | 对外只读 MCP 服务 | `011-weknora-mcp-expose` | ✅ 已完成 |

## 二、验收项与核对结果

### P0 验收（spec 007）

| 验收项 | 判据 | 核对结果 | 结论 |
|---|---|---|---|
| SC-001 部署 | WeKnora 本机启动、Web 可访问 | 运行时 6 容器 healthy，`/health` 返回 ok | ✅ |
| SC-002 入库 | ≥3 篇 docs 解析/分块/向量化 | 主库 24 篇文档 completed | ✅ |
| SC-003 检索命中 | 温度口径 + 评分因子，命中率 100% | 纯检索精确命中 50/35/15（P0 实测） | ✅ |
| SC-004 可复现文档 | 他人照做能跑通 | `weknora-env-startup.md` + `weknora-p0-validation-report.md` | ✅ |

### P1 验收（并入 007 报告）

| 验收项 | 核对结果 | 结论 |
|---|---|---|
| 消除编号不一致 | scoring.md F1~F6 → C1~C6，与 scorer.py 对齐 | ✅ |
| 概念消歧 | scoring/market-temperature 顶部加「概念区分」块 | ✅ |
| 证据锚定 | 因子表加 `文件:行号` 引用（**格式偏离 `repo://`，见 §四-10**） | ⚠️ 格式偏差 |

### P2 验收（spec 009）

| 验收项 | 核对结果 | 结论 |
|---|---|---|
| 变更检测 | hash 基线对比，识别增/改/删 | ✅ |
| 增量同步 | 删旧传新，24 篇全量同步成功 | ✅ |
| 幂等 | 二次运行「无变更」跳过 | ✅ |
| 红线排除 | reports-index.md 硬编码排除 | ✅ |

### P3 验收（spec 010）

| 验收项 | 核对结果 | 结论 |
|---|---|---|
| 状态字段 | market-temperature/scoring 头部「状态：有效」 | ✅ |
| 重点结论标注 | 3 个改口径结论 `[需确认]` | ✅ |
| 认可问答库 | 独立库 + 3 条 QA 问答（带认可日期+代码依据） | ✅ |

### P4 验收（spec 011）

| 验收项 | 判据 | 核对结果 | 结论 |
|---|---|---|---|
| SC-001 只读 | 工具清单无 destructive 写工具 | 运行时端点 9 读工具，无 add/update/delete | ✅ |
| SC-002 库隔离 | 只授权 2 库 | 运行时 kbs = [主库, 认可问答库] | ✅ |
| SC-003 限流 | 非 0 | rate_limit_per_minute=60 | ✅ |
| SC-004 接入文档 | token 不入库 | `weknora-mcp-access.md` 只写 id/路径，无 token 值 | ✅ |

## 三、运行时真相（审计基线）

| 项 | 实际值 |
|---|---|
| 主库 | `8e6f6968-15ff-442b-a623-e35d98dea801`，名 **`Traderalaysis知识库`**（错拼） |
| 认可问答库 | `40e6fc78-a128-4aa3-acf2-875090ac32eb`，名 `TraderAnalysis认可问答库` |
| MCP 端点 | `6eb5f4c3-371b-49b4-850b-fb8ae17905b2`，9 读工具，限流 60 |
| 对话模型 | `qwen2.5:3b`（KnowledgeQA） |
| embedding | `nomic-embed-text:latest`（Embedding） |
| rerank | Ollama 内 `dengcao/Qwen3-Reranker-0.6B:Q8_0`（未注册进 WeKnora model 表，属正常） |
| 端口 | app=8090、frontend=8081、ollama=11434 |

## 四、不一致点清单（10 项）

### A 类：拼写错误（1 项）

| # | 文件/位置 | 问题 | 影响 | 建议 |
|---|---|---|---|---|
| 1 | 运行时库名 + `weknora-mcp-access.md` + `weknora-p0-validation-report.md` + `specs/009/010/011` | 知识库名 **`Traderalaysis`** 少字母 `n`（应 `TraderAnalysis`） | 文档间一致，但值本身错；第三方按名检索会困惑 | 建库时拼错已成事实，建议在文档里加勘误注记，或重建库改正名（需评估迁移成本） |

### B 类：spec007 tasks 是草案，与落地偏离（5 项）

| # | 文件/位置 | 草案写 | 实际落地 | 影响 | 建议 |
|---|---|---|---|---|---|
| 2 | `007/tasks.md` T001-T003 | Docker Desktop + Hyper-V | WSL Docker | 误导新读者按错方案部署 | tasks 顶部补「实际走 WSL Docker，见 report」勘误 |
| 3 | `007/tasks.md` T008 | `curl 8080/health` | 8090 | 端口错 | 改 8090 |
| 4 | `007/tasks.md` T010/T011 | `qwen3:8b` / `bge-m3` | `qwen2.5:3b` / `nomic-embed-text` | 模型名错 | 改实际模型名 |
| 5 | `007/tasks.md` T013 | 库名「交易系统知识」 | 「Traderalaysis知识库」 | 库名错 | 改实际库名 |
| 6 | `007/tasks.md` T021 | `weknora-p0-deploy.md` | `weknora-env-startup.md` | 文档名错 | 改实际文件名 |

### C 类：遗留事项未勾选（1 项）

| # | 文件/位置 | 问题 | 影响 | 建议 |
|---|---|---|---|---|
| 7 | `weknora-p0-validation-report.md` §六 | 4 个待办未勾选，但 P1-P4 已实际完成（scoring 已补、search_knowledge 已验证、部署文档已写、CHANGELOG 未更） | 「未做」假象 | 勾选已完成项，仅剩「更新 CHANGELOG」真未做，标注为遗留 |

### D 类：方案与落地偏离（2 项）

| # | 文件/位置 | 问题 | 影响 | 建议 |
|---|---|---|---|---|
| 8 | `weknora-integration.md` §9 P2 | 写「CI 加 re-index job」 | 实际是「手动/脚本 `weknora_sync_docs.py`」，非 CI | 方案 P2 描述与实现不符 | 方案 P2 行补「实际落地为同步脚本，CI job 未做」 |
| 9 | `weknora-integration.md` §9 P1 | 写「注入 `repo://` 出处」 | 实际用 `文件:行号` 格式 | 证据锚定格式与方案不一致 | 统一口径：要么改方案，要么补 `repo://` 前缀 |

### E 类：CHANGELOG 缺失（1 项）

| # | 文件/位置 | 问题 | 影响 | 建议 |
|---|---|---|---|---|
| 10 | `docs/history/CHANGELOG.md` | 整个 WeKnora P0-P4（12-07~12-13）无任何记录，最后停在 11-30 | 违反 AGENTS.md 第 6 条「每次开发结束更新 CHANGELOG」 | 补一段 2026-12 的 WeKnora 接入记录 |

## 五、遗留问题

1. **知识库错拼名 `Traderalaysis`** 是否重建改正？（需你决策：重建需迁移 24 篇文档 + 重配端点，成本中等；或保留并在文档勘误）
2. **`repo://` 证据锚定格式** 未真正落地（实际用 `文件:行号`），是否补 `repo://` 前缀统一格式？（P1 的验收口径）
3. **P2 的 CI 增量同步** 未做（方案里 P2 定义是 CI job，实际是手动脚本）——是否补 CI job，还是接受「手动脚本」为 P2 最终形态？
4. **rerank 模型** 未注册进 WeKnora model 表（只在 Ollama 里），主库配置无 rerank 字段——retrieval 是否真的用了 rerank，需进一步确认（可能检索链路实际没启用 rerank）。

## 六、建议修正内容（待确认后执行）

以下修正**只改文档，不改代码**（符合项目约定）：

1. **spec007/tasks.md** 顶部加一行勘误：实际走 WSL Docker（非 Docker Desktop），端口 8090，模型 qwen2.5:3b/nomic-embed-text，库名 Traderalaysis知识库，沉淀文档 weknora-env-startup.md。
2. **weknora-p0-validation-report.md** §六 勾选已完成的 3 项，仅留「更新 CHANGELOG」。
3. **weknora-integration.md** §9 P2 补「实际为同步脚本，CI job 未做」；§9 P1 补「证据锚定实际用文件:行号格式」。
4. **docs/history/CHANGELOG.md** 补 2026-12 WeKnora P0-P4 接入记录。
5. **知识库错拼名** 的勘误注记（加在各引用处或统一一份说明）。

## 七、最终结论

**P0-P4 五个阶段的功能全部交付并验证通过**，核心目标达成：TraderAnalysis 静态知识已通过只读 MCP 端点对外提供「带出处、可信度可判断」的语义检索服务。

**但文档层面存在 10 项不一致**，集中在：
- spec007 tasks 是「Docker Desktop 草案」，未同步到「WSL Docker 实际」
- 知识库名错拼 `Traderalaysis`（少 n）
- CHANGELOG 完全缺失 WeKnora 记录
- `repo://` 证据锚定格式未真正落地

这些**不影响功能可用性**（运行时一切正常），但影响「文档与代码一致」的项目纪律。建议按 §六 修正（纯文档改动，风险低）。
